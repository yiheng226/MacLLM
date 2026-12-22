"""修正：有人按「答案不對」，寫下正確答案，並指出手冊裡是哪一段。

一筆修正指向一個段落（chunks 的一列）：
- 從系統列出的幾段裡挑的 → 直接指向那一段。
- 自己在頁面上框的 → 新增一列段落（idx 是 -1），記下頁數、框的位置、框裡的文字。
這樣引用畫面、權限、文件被刪除的處理都和一般段落走同一套，不另外做。

一般使用者送出的修正要等管理員同意才會用到；管理員自己寫的直接生效。
"""
import json
import re

import pymupdf

from . import access, chat, db, docs, ollama, search

N_OPTIONS = 5          # 列出幾段給他挑
MIN_SIM = 0.65         # 問題和修正過的問題至少這麼像，才把那一筆交給模型看（要不要用由模型判斷）
MAX_USE = 2            # 一次最多交給模型幾筆


# ---------------------------------------------------------------- 找出可能是哪一段
def options(user, question, answer):
    """用「正確答案」去找，也用「問題＋正確答案」再找一次，兩份排名合併：答案很短的時候才找得到。"""
    s, ix = db.settings(), docs.index()
    can = access.allowed_docs(user)
    pool = [c for c in ix["chunks"] if c["doc_id"] in can and c["kind"] != "link"]
    if not pool:
        return []
    lists = [chat._rank_one(pool, answer, s["mode"], s["embModel"])]
    if question.strip():
        lists.append(chat._rank_one(pool, question + "\n" + answer, s["mode"], s["embModel"]))
    return [view(docs.chunk_full(c["cid"])) for c in chat._fuse(lists)[:N_OPTIONS]]


def view(c):
    """給畫面用：哪一份文件、第幾頁、框在哪裡、開頭的文字。"""
    return {"cid": c["cid"], "doc_id": c["doc_id"], "doc": c["doc"], "kind": c["kind"], "title": c["title"], "pages": c["pages"], "labels": c["labels"],
            "rects": chat._norm_rects(c, c), "text": c["text"][:600]}


def doc_info(doc_id):
    """自己選文件時要知道的：幾頁、每頁印的頁碼；Word 沒有頁面圖，改給每一段的文字。"""
    v = db.one("SELECT d.id, d.name, d.kind, v.id AS ver_id, v.pages, v.labels FROM docs d JOIN versions v ON v.id = d.active_ver WHERE d.id = ?", (doc_id,))
    if not v or v["kind"] == "link":
        return None
    n, labels = v["pages"] or 0, json.loads(v["labels"] or "[]")
    out = {"id": v["id"], "name": v["name"], "kind": v["kind"], "pages": n, "labels": [str(labels[i]) if i < len(labels) and labels[i] is not None else str(i + 1) for i in range(n)], "parts": []}
    if v["kind"] != "pdf":
        out["parts"] = [{"cid": c["id"], "title": c["title"], "text": c["text"]} for c in db.q("SELECT id, title, text FROM chunks WHERE ver_id = ? AND idx >= 0 ORDER BY idx", (v["ver_id"],))]
    return out


def _box(doc_id, page, rect):
    """把自己框的地方存成一個段落。rect 是佔整頁的比例 [左, 上, 寬, 高]。"""
    v = db.one("SELECT v.id, v.path, v.pages, v.page_sizes, d.kind FROM docs d JOIN versions v ON v.id = d.active_ver WHERE d.id = ?", (doc_id,))
    if not v or v["kind"] != "pdf":
        raise ValueError("Choose a file.")
    if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= v["pages"]:
        raise ValueError("No such page.")
    if not (isinstance(rect, list) and len(rect) == 4 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and -0.001 <= x <= 1.001 for x in rect) and rect[2] >= 0.01 and rect[3] >= 0.004):
        raise ValueError("Draw a box around the right part of the page.")
    w, h = json.loads(v["page_sizes"])[page - 1]
    r = [rect[0] * w, rect[1] * h, min(1, rect[0] + rect[2]) * w, min(1, rect[1] + rect[3]) * h]
    pdf = pymupdf.open(v["path"])
    try:                                       # 字的中心點在框裡就算，框得不夠準也不會漏掉半行
        words = [x for x in pdf[page - 1].get_text("words", sort=True) if r[0] <= (x[0] + x[2]) / 2 <= r[2] and r[1] <= (x[1] + x[3]) / 2 <= r[3]]
    finally:
        pdf.close()
    lines = {}
    for x in words:
        lines.setdefault((x[5], x[6]), []).append(x[4])
    text = "\n".join(" ".join(x) for x in lines.values())
    return db.ex("INSERT INTO chunks(ver_id, doc_id, idx, title, text, pages, rects, words, enabled) VALUES(?, ?, -1, '', ?, ?, ?, ?, 0)",
                 (v["id"], doc_id, text, json.dumps([page]), json.dumps({str(page): r}), len(text.split())))


def _place(user, b):
    """他指出的那一段。只能指到自己看得到的文件。"""
    can = access.allowed_docs(user)
    cid = b.get("cid")
    if cid is not None:
        c = db.one("SELECT c.doc_id, d.kind FROM chunks c JOIN docs d ON d.id = c.doc_id WHERE c.id = ?", (cid,)) if isinstance(cid, int) else None
        if not c or c["doc_id"] not in can or c["kind"] == "link":
            raise ValueError("Choose the right part of the manual.")
        return cid
    if b.get("doc_id") not in can:
        raise ValueError("Choose a file.")
    return _box(b["doc_id"], b.get("page"), b.get("rect"))


def _texts(b):
    q, a = re.sub(r"\s+", " ", str(b.get("question") or "")).strip(), str(b.get("answer") or "").strip()
    if not q:
        raise ValueError("Type the question.")
    if not a:
        raise ValueError("Type the correct answer.")
    return q[:500], a[:4000]


# ---------------------------------------------------------------- 存、改、刪
def add(user, b):
    q, a = _texts(b)
    m = db.one("SELECT m.text FROM messages m JOIN conversations c ON c.id = m.conv_id WHERE m.id = ? AND m.role = 'bot' AND c.user_id = ?", (b.get("message_id"), user["id"]))
    if not m:
        raise ValueError("No such answer.")
    cid, ok = _place(user, b), user["role"] == "admin"
    fid = db.ex("INSERT INTO fixes(question, answer, wrong, chunk_id, user_id, status, created) VALUES(?, ?, ?, ?, ?, ?, ?)", (q, a, m["text"], cid, user["id"], "on" if ok else "wait", db.now()))
    return {"id": fid, "status": "on" if ok else "wait"}


def edit(user, fid, b):
    old = db.one("SELECT * FROM fixes WHERE id = ?", (fid,))
    if not old:
        raise ValueError("No such correction.")
    q, a = _texts(b)
    cid = _place(user, b) if b.get("cid") != old["chunk_id"] else old["chunk_id"]
    db.ex("UPDATE fixes SET question = ?, answer = ?, chunk_id = ?, status = 'on', vec = NULL, vec_model = NULL WHERE id = ?", (q, a, cid, fid))
    if cid != old["chunk_id"]:
        _drop_box(old["chunk_id"])


def approve(fid):
    db.ex("UPDATE fixes SET status = 'on' WHERE id = ?", (fid,))


def delete(fid):
    f = db.one("SELECT chunk_id FROM fixes WHERE id = ?", (fid,))
    db.ex("DELETE FROM fixes WHERE id = ?", (fid,))
    if f:
        _drop_box(f["chunk_id"])


def _drop_box(cid):
    """自己框的段落沒有別人在用了（別筆修正、舊對話的引用），就一起刪掉。"""
    if not db.one("SELECT 1 AS x FROM fixes WHERE chunk_id = ? UNION SELECT 1 FROM msg_sources WHERE chunk_id = ?", (cid, cid)):
        db.ex("DELETE FROM chunks WHERE id = ? AND idx = -1", (cid,))


def all_fixes():
    """設定頁的清單：等管理員看的排最前面，其餘新的在前。"""
    out = []
    for f in db.q("SELECT f.*, u.name, u.username FROM fixes f LEFT JOIN users u ON u.id = f.user_id ORDER BY f.status = 'on', f.id DESC"):
        c = docs.chunk_full(f["chunk_id"])
        out.append({"id": f["id"], "question": f["question"], "answer": f["answer"], "wrong": f["wrong"], "status": f["status"], "created": f["created"],
                    "by": f["name"] or f["username"] or "", "place": view(c) if c else None})
    return out


# ---------------------------------------------------------------- 回答時拿來用
def _vectors(rows, model):
    """修正過的問題的比對資料。換了比對模型、或剛改過的，用到時才補算。"""
    todo = [r for r in rows if r["vec"] is None or r["vec_model"] != model]
    if todo:
        vecs, _ = ollama.embed(model, [r["question"] for r in todo], "query")
        for r, v in zip(todo, vecs):
            r["vec"] = db.pack(search.normalize(v))
            db.ex("UPDATE fixes SET vec = ?, vec_model = ? WHERE id = ?", (r["vec"], model, r["id"]))
    return [db.unpack(r["vec"]) for r in rows]


def matching(user, queries, scope=None):
    """和這一題很像、已經生效的修正，連同它指的那一段。這個人看不到那份文件，就不會拿到。"""
    can = access.allowed_docs(user)
    pick = can if scope is None else can & set(scope)
    rows = [r for r in db.q("SELECT f.*, c.doc_id FROM fixes f JOIN chunks c ON c.id = f.chunk_id WHERE f.status = 'on'") if r["doc_id"] in pick]
    if not rows:
        return []
    model = db.settings()["embModel"]
    if model:
        vecs, best = _vectors(rows, model), {}
        for qv in ollama.embed(model, queries, "query")[0]:
            for r, sc in search.rank_embedding(rows, vecs, search.normalize(qv)):
                best[r["id"]] = max(best.get(r["id"], 0), sc)
        rows = sorted((r for r in rows if best[r["id"]] >= MIN_SIM), key=lambda r: (-best[r["id"]], -r["id"]))
    else:                                      # 沒有比對模型：用關鍵字
        rows = [r for r, _ in search.rank_keyword([dict(r, title="", text=r["question"]) for r in rows], queries[0])]
    out = []
    for r in rows[:MAX_USE]:
        c = docs.chunk_full(r["chunk_id"])
        if c:
            out.append(dict(c, fix={"q": r["question"], "a": r["answer"]}))
    return out
