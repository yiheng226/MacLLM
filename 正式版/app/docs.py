"""文件：分析、切段、建立比對資料、版本切換，以及給找資料用的索引。"""
import json
import re
import secrets
import threading
import traceback

import pymupdf

from . import access, db, layout, ollama, search, word
from .chunking import Doc

PENDING = {}            # 已分析、等管理員選切法的文件：token → {doc, data, name}
_index_lock = threading.RLock()
INDEX = {"chunks": [], "by_id": {}, "docs": {}, "pages": {}}   # 目前生效版本的所有段落


def migrate_titles():
    """舊版把「（等 3 節）」「（目錄之前）」寫進段落標題。啟動時換成英文，不必重新處理文件。"""
    def fix(t):
        t = re.sub(r"（等 (\d+) 節）", lambda m: f" (+{int(m.group(1)) - 1} more)", t or "")
        return t.replace("（目錄之前）", "(Before the table of contents)")
    for r in db.q("SELECT id, title FROM chunks WHERE title LIKE '%（%'"):
        db.ex("UPDATE chunks SET title = ? WHERE id = ?", (fix(r["title"]), r["id"]))
    for r in db.q("SELECT id, sources FROM messages WHERE sources LIKE '%（%' OR sources LIKE '%\\uff08%'"):
        src = json.loads(r["sources"])
        for x in src:
            x["title"] = fix(x.get("title"))
        db.ex("UPDATE messages SET sources = ? WHERE id = ?", (json.dumps(src), r["id"]))


# ---------------------------------------------------------------- 索引（生效中的段落）
_build_lock = threading.Lock()


def rebuild_index():
    """從資料庫重建索引。處理完成、切換版本、改設定之後都要呼叫。
    一次只做一個：好幾份同時處理完時，先開始的（還沒看到後來那幾份）可能比較晚做完，會把新的蓋掉。"""
    with _build_lock:
        _rebuild()


def _rebuild():
    model = db.settings()["embModel"]
    chunks, docs, sheets, had = [], {}, {}, INDEX["pages"]
    for d in db.q("SELECT d.id, d.name, d.kind, d.folder_id, v.id AS ver_id, v.labels, v.page_sizes, v.caption, v.item, v.path FROM docs d JOIN versions v ON v.id = d.active_ver WHERE v.status = 'ready'"):
        labels, sizes = json.loads(d["labels"] or "[]"), json.loads(d["page_sizes"] or "[]")
        docs[d["id"]] = {"id": d["id"], "name": d["name"], "kind": d["kind"], "folder_id": d["folder_id"], "ver_id": d["ver_id"], "labels": labels, "sizes": sizes, "path": d["path"], "caption": d["caption"], "item": json.loads(d["item"] or "{}")}
        old = had.get(d["id"])        # 同一版的頁面內容不會變，不用重讀
        sheets[d["id"]] = old if old and old["ver_id"] == d["ver_id"] and old["lines"] else {"ver_id": d["ver_id"], "lines": {r["page"]: json.loads(r["lines"]) for r in db.q("SELECT page, lines FROM pages WHERE ver_id = ?", (d["ver_id"],))}}
        vecs = {r["chunk_id"]: db.unpack(r["vec"]) for r in db.q("SELECT e.chunk_id, e.vec FROM embeddings e JOIN chunks c ON c.id = e.chunk_id WHERE c.ver_id = ? AND e.model = ?", (d["ver_id"], model))} if model else {}
        for c in db.q("SELECT * FROM chunks WHERE ver_id = ? AND enabled = 1 ORDER BY idx", (d["ver_id"],)):
            pages = json.loads(c["pages"])
            chunks.append({"cid": c["id"], "doc_id": d["id"], "doc": d["name"], "kind": d["kind"], "title": c["title"], "text": c["text"], "words": c["words"],
                           "pages": pages, "rects": {int(k): v for k, v in json.loads(c["rects"]).items()},
                           "labels": [labels[p - 1] if 0 < p <= len(labels) and labels[p - 1] is not None else str(p) for p in pages], "vec": vecs.get(c["id"])})
    for i, c in enumerate(chunks):
        c["idx"] = i
    search.prepare(chunks)
    with _index_lock:
        INDEX.update(chunks=chunks, by_id={c["cid"]: c for c in chunks}, docs=docs, pages=sheets)


def index():
    with _index_lock:
        return INDEX


def chunk_full(cid):
    """單獨拿一個段落，格式和索引裡的一樣。舊版本的、修正時自己框的都拿得到（索引裡只有目前生效的）。文件被刪除就是 None。"""
    c = db.one("SELECT c.*, d.name, d.kind, v.labels, v.page_sizes FROM chunks c JOIN docs d ON d.id = c.doc_id JOIN versions v ON v.id = c.ver_id WHERE c.id = ?", (cid,))
    if not c:
        return None
    pages, labels = json.loads(c["pages"]), json.loads(c["labels"] or "[]")
    return {"cid": c["id"], "doc_id": c["doc_id"], "doc": c["name"], "kind": c["kind"], "title": c["title"], "text": c["text"], "words": c["words"], "pages": pages, "vec": None, "idx": -c["id"],
            "rects": {int(k): v for k, v in json.loads(c["rects"]).items()}, "sizes": json.loads(c["page_sizes"] or "[]"),
            "labels": [labels[p - 1] if 0 < p <= len(labels) and labels[p - 1] is not None else str(p) for p in pages]}


# ---------------------------------------------------------------- 上傳：先分析
def analyse(data, name):
    s = db.settings()
    doc = Doc(data, name, s["fxSize"], s["fxOver"], s["maxWords"])
    tok = secrets.token_urlsafe(12)
    PENDING.clear()                 # 一次只保留一份等待中的文件
    PENDING[tok] = {"doc": doc, "data": data, "name": name}
    out = doc.summary()
    out["token"] = tok
    return out


# ---------------------------------------------------------------- 處理（背景執行）
def _new_version(doc_id, name, kind, folder_id=None, **fields):
    if not doc_id and access.name_taken(name, folder_id):
        raise ValueError("Something with that name is already here. Rename it first, or use Replace on the existing file.")
    if doc_id:
        ver = (db.one("SELECT MAX(version) AS m FROM versions WHERE doc_id = ?", (doc_id,))["m"] or 0) + 1
        db.ex("UPDATE docs SET kind = ?, updated = ? WHERE id = ?", (kind, db.now(), doc_id))
    else:
        doc_id, ver = db.ex("INSERT INTO docs(name, kind, updated, folder_id) VALUES(?, ?, ?, ?)", (name, kind, db.now(), folder_id)), 1
    cols = {"doc_id": doc_id, "version": ver, "status": "processing", "progress": 0, "created": db.now(), **fields}
    ver_id = db.ex(f"INSERT INTO versions({', '.join(cols)}) VALUES({', '.join('?' * len(cols))})", tuple(cols.values()))
    return doc_id, ver_id, ver


def _embed_version(ver_id, set_progress):
    """替某個版本的所有段落建立比對資料。找資料的方式是「關鍵字」而且沒選比對模型時可以略過。"""
    s = db.settings()
    model = s["embModel"]
    rows = db.q("SELECT id, title, text FROM chunks WHERE ver_id = ? AND idx >= 0 ORDER BY idx", (ver_id,))     # idx 是 -1 的是修正時自己框的，不拿來找
    if not model:
        if s["mode"] == "kw":
            return
        raise ollama.OllamaError("No matching model has been chosen. Choose one in Settings, or set the search method to Keywords.")
    have = {r["chunk_id"] for r in db.q("SELECT e.chunk_id FROM embeddings e JOIN chunks c ON c.id = e.chunk_id WHERE c.ver_id = ? AND e.model = ?", (ver_id, model))}
    todo = [r for r in rows if r["id"] not in have]
    for i in range(0, len(todo), 16):
        batch = todo[i:i + 16]
        vecs, _ = ollama.embed(model, [((r["title"] + "\n") if r["title"] else "") + r["text"] for r in batch], "doc")
        db.many("INSERT OR REPLACE INTO embeddings(chunk_id, model, vec) VALUES(?, ?, ?)", [(r["id"], model, db.pack(search.normalize(v))) for r, v in zip(batch, vecs)])
        set_progress(20 + int(80 * min(len(todo), i + 16) / max(1, len(todo))))


def _activate(doc_id, ver_id):
    old = db.one("SELECT active_ver FROM docs WHERE id = ?", (doc_id,))["active_ver"]
    db.ex("UPDATE versions SET status = 'ready', progress = 100, error = NULL WHERE id = ?", (ver_id,))
    db.ex("UPDATE docs SET active_ver = ?, updated = ? WHERE id = ?", (ver_id, db.now(), doc_id))
    if old and old != ver_id:      # 新版處理完才切換。舊版的段落和檔案留著，舊對話裡的引用才打得開；只清掉用不到的比對資料
        db.ex("DELETE FROM embeddings WHERE chunk_id IN (SELECT id FROM chunks WHERE ver_id = ?)", (old,))
        db.ex("DELETE FROM pages WHERE ver_id = ?", (old,))
        db.ex("UPDATE versions SET status = 'old' WHERE id = ?", (old,))
    rebuild_index()


def _run(ver_id, doc_id, work):
    def prog(p):
        db.ex("UPDATE versions SET progress = ? WHERE id = ?", (int(p), ver_id))
    try:
        work(prog)
        _embed_version(ver_id, prog)
        _activate(doc_id, ver_id)
    except Exception as e:
        traceback.print_exc()
        msg = str(e) if isinstance(e, ollama.OllamaError) else f"{type(e).__name__}: {e}"
        db.ex("UPDATE versions SET status = 'error', error = ? WHERE id = ?", (msg, ver_id))


def _store_chunks(ver_id, doc_id, lst):
    db.many("INSERT INTO chunks(ver_id, doc_id, idx, title, text, pages, rects, words) VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
            [(ver_id, doc_id, c["idx"], c["title"], c["text"], json.dumps(c["pages"]), json.dumps({str(p): r for p, r in c["rects"].items()}), c["words"]) for c in lst])


def commit_pdf(token, replace_id=None, background=True, folder_id=None, brand_model=None):
    """管理員看過檢查結果之後，開始處理。怎麼切由檢查結果決定。回傳文件編號。"""
    item = PENDING.get(token)
    if not item:
        raise ValueError("This upload has expired. Please add the file again.")
    doc = item["doc"]
    cut = doc.rec["m"]
    if not cut:
        raise ValueError("No text can be read from this PDF. It may be a scan.")
    doc_id, ver_id, ver = _new_version(replace_id, item["name"], "pdf", folder_id, cut=cut, pages=doc.an["pages"],
                                       labels=json.dumps([pg["label"] for pg in doc.pages]), page_sizes=json.dumps([[pg["w"], pg["h"]] for pg in doc.pages]), params=json.dumps(doc.params), item=doc_item(brand_model, replace_id))
    PENDING.pop(token, None)
    path = db.DATA / "files" / f"doc{doc_id}_v{ver}.pdf"
    path.write_bytes(item["data"])
    db.ex("UPDATE versions SET path = ? WHERE id = ?", (str(path), ver_id))

    def work(prog):
        _store_chunks(ver_id, doc_id, doc.chunks[cut])
        db.many("INSERT OR REPLACE INTO pages(ver_id, page, lines) VALUES(?, ?, ?)", [(ver_id, p, json.dumps(ls, ensure_ascii=False)) for p, ls in doc.page_lines().items()])
        db.ex("UPDATE versions SET reader = ? WHERE id = ?", (layout.READER, ver_id))
        prog(20)
    t = threading.Thread(target=_run, args=(ver_id, doc_id, work), daemon=True)
    t.start()
    if not background:
        t.join()
    return doc_id


def commit_word(data, name, replace_id=None, background=True, folder_id=None, brand_model=None):
    """Word：直接讀文字、自動決定切法後開始處理。回傳文件編號。沒有讀到任何文字時不建立文件。"""
    s = db.settings()
    chunks, cut = word.cut(word.read(data), s["fxSize"], s["fxOver"], s["maxWords"])
    if not chunks:
        raise ValueError("No text could be read from this file.")
    doc_id, ver_id, ver = _new_version(replace_id, name, "docx", folder_id, cut=cut, pages=None, labels="[]", page_sizes="[]",
                                       params=json.dumps({"fx_size": s["fxSize"], "fx_over": s["fxOver"], "max_words": s["maxWords"]}), item=doc_item(brand_model, replace_id))
    path = db.DATA / "files" / f"doc{doc_id}_v{ver}.docx"
    path.write_bytes(data)
    db.ex("UPDATE versions SET path = ? WHERE id = ?", (str(path), ver_id))

    def work(prog):
        _store_chunks(ver_id, doc_id, chunks)
        prog(20)
    t = threading.Thread(target=_run, args=(ver_id, doc_id, work), daemon=True)
    t.start()
    if not background:
        t.join()
    return doc_id


ITEM_FIELDS = ("brand", "model", "group", "category", "item_name", "item_code", "weight", "unit", "color")
ITEM_LABELS = {"brand": "Brand", "model": "Model", "group": "Group", "category": "Category", "item_name": "Item name", "item_code": "Item code", "weight": "Weight", "unit": "Unit", "color": "Color"}


def clean_item(item):
    """只留認得的欄位，去掉前後空白，空的不存。"""
    item = item or {}
    return {k: str(item.get(k) or "").strip()[:200] for k in ITEM_FIELDS if str(item.get(k) or "").strip()}


def models_of(item):
    """Model 可以填好幾個，用逗號分開：一份檔案常常是好幾台共用的。"""
    return [m for m in (x.strip() for x in re.split(r"[,，、;；\n]", (item or {}).get("model") or "")) if m]


def doc_item(item, replace_id=None):
    """PDF 和 Word 的牌子、型號。取代檔案時沒有另外給，就沿用原本的。"""
    if item is None and replace_id:
        old = db.one("SELECT v.item FROM docs d JOIN versions v ON v.id = d.active_ver WHERE d.id = ?", (replace_id,))
        item = json.loads(old["item"] or "{}") if old else {}
    return json.dumps({k: v for k, v in clean_item(item).items() if k in ("brand", "model")})


def check_item(item, caption):
    """照片必填之外，牌子、型號、描述至少要有一個，不然沒有任何東西可以拿來找到這張圖。"""
    if not (item.get("brand") or item.get("model") or (caption or "").strip()):
        raise ValueError("Fill in at least one of Brand, Model or Description.")


def image_text(item, caption):
    """圖片那一段的文字：品項資料加描述。找資料和比對都看這段文字。"""
    lines = [f"{ITEM_LABELS[k]}: {item[k]}" for k in ITEM_FIELDS if item.get(k)]
    if caption:
        lines.append(caption)
    return "\n".join(lines)


def commit_image(data, name, caption, ext, replace_id=None, background=True, folder_id=None, item=None):
    item, caption = clean_item(item), (caption or "").strip()
    check_item(item, caption)
    doc_id, ver_id, ver = _new_version(replace_id, name, "img", folder_id, cut=None, pages=1, caption=caption, labels="[]", page_sizes="[]", item=json.dumps(item))
    path = db.DATA / "files" / f"doc{doc_id}_v{ver}.{ext}"
    path.write_bytes(data)
    db.ex("UPDATE versions SET path = ? WHERE id = ?", (str(path), ver_id))
    text = image_text(item, caption)

    def work(prog):   # 單張圖片本身就是一段，靠品項資料和描述被找到
        db.ex("INSERT INTO chunks(ver_id, doc_id, idx, title, text, pages, rects, words) VALUES(?, ?, 0, ?, ?, '[1]', '{}', ?)", (ver_id, doc_id, name, text, len(text.split())))
        prog(20)
    t = threading.Thread(target=_run, args=(ver_id, doc_id, work), daemon=True)
    t.start()
    if not background:
        t.join()
    return doc_id


# ---------------------------------------------------------------- 連結（網址，或電腦、公用資料夾裡的路徑）：只有位置和描述，靠描述被找到
def check_link(url, caption):
    url, caption = re.sub(r"\s+", " ", url or "").strip().strip('"').strip(), (caption or "").strip()      # Windows「複製路徑」會在前後加引號
    if not url:
        raise ValueError("Enter a link or a file path.")
    if not caption:
        raise ValueError("Links need a description.")
    return url[:2000], caption[:2000]


def link_name(caption, folder_id, except_node=None):
    """卡片名稱自動用描述的前幾個字；同一個位置已經有同名的，就加上 (2)、(3)。"""
    base = re.sub(r"\s+", " ", caption).strip()
    base = base if len(base) <= 40 else base[:40].rstrip() + "…"
    name, n = base, 2
    while access.name_taken(name, folder_id, except_node):
        name, n = f"{base} ({n})", n + 1
    return name


def commit_link(url, caption, replace_id=None, background=True, folder_id=None):
    url, caption = check_link(url, caption)
    if replace_id:
        folder_id = db.one("SELECT folder_id FROM docs WHERE id = ?", (replace_id,))["folder_id"]
    name = link_name(caption, folder_id, f"d:{replace_id}" if replace_id else None)
    doc_id, ver_id, ver = _new_version(replace_id, name, "link", folder_id, cut=None, pages=None, caption=caption, labels="[]", page_sizes="[]", item=json.dumps({"url": url}))
    if replace_id:
        db.ex("UPDATE docs SET name = ? WHERE id = ?", (name, doc_id))

    def work(prog):
        db.ex("INSERT INTO chunks(ver_id, doc_id, idx, title, text, pages, rects, words) VALUES(?, ?, 0, ?, ?, '[]', '{}', ?)", (ver_id, doc_id, name, caption, len(caption.split())))
        prog(20)
    t = threading.Thread(target=_run, args=(ver_id, doc_id, work), daemon=True)
    t.start()
    if not background:
        t.join()
    return doc_id


def edit_item(doc_id, item, caption, background=True):
    """不用重新上傳照片，直接改品項資料和描述：改目前這一版的文字，重做比對。"""
    d = db.one("SELECT d.kind, d.folder_id, v.id AS ver_id, v.status FROM docs d JOIN versions v ON v.id = d.active_ver WHERE d.id = ?", (doc_id,))
    if not d:
        raise ValueError("No such file.")
    if d["status"] == "processing":
        raise ValueError("This file is still being processed. Try again when it has finished.")
    if d["kind"] in ("pdf", "docx"):      # 牌子和型號不在內文裡，改了不用重新處理
        db.ex("UPDATE versions SET item = ? WHERE id = ?", (doc_item(item or {}), d["ver_id"]))
        return rebuild_index()
    if d["kind"] == "link":       # 連結只有網址和描述；名稱跟著描述改
        url, caption = check_link((item or {}).get("url"), caption)
        item, text = {"url": url}, caption
        db.ex("UPDATE docs SET name = ? WHERE id = ?", (link_name(caption, d["folder_id"], f"d:{doc_id}"), doc_id))
    else:
        item, caption = clean_item(item), (caption or "").strip()
        check_item(item, caption)
        text = image_text(item, caption)
    db.ex("UPDATE versions SET item = ?, caption = ?, status = 'processing', progress = 20 WHERE id = ?", (json.dumps(item), caption, d["ver_id"]))
    db.ex("DELETE FROM embeddings WHERE chunk_id IN (SELECT id FROM chunks WHERE ver_id = ?)", (d["ver_id"],))
    db.ex("UPDATE chunks SET text = ?, words = ? WHERE ver_id = ?", (text, len(text.split()), d["ver_id"]))
    db.ex("UPDATE docs SET updated = ? WHERE id = ?", (db.now(), doc_id))
    t = threading.Thread(target=_run, args=(d["ver_id"], doc_id, lambda prog: None), daemon=True)
    t.start()
    if not background:
        t.join()


def reprocess(recut, only=None):
    """設定改了之後重新處理現有文件。recut 為真時重切再比對（PDF 和 Word）；否則只重做比對。only：只處理這幾份。"""
    s = db.settings()
    for d in db.q("SELECT d.id, d.name, d.kind, v.id AS ver_id, v.path, v.cut, v.caption FROM docs d JOIN versions v ON v.id = d.active_ver WHERE v.status = 'ready'"):
        if only is not None and d["id"] not in only:
            continue
        if recut and d["kind"] in ("pdf", "docx") and not (d["path"] and db.Path(d["path"]).is_file()):
            print(f"  {d['name']}: the original file is missing, so it was not read again.")          # 原檔不見了：照舊用，不要擋到其他份
            continue
        if recut and d["kind"] == "pdf":
            data = open(d["path"], "rb").read()
            doc = Doc(data, d["name"], s["fxSize"], s["fxOver"], s["maxWords"])
            tok = secrets.token_urlsafe(12)
            PENDING[tok] = {"doc": doc, "data": data, "name": d["name"]}
            commit_pdf(tok, d["id"])
        elif recut and d["kind"] == "docx":
            commit_word(open(d["path"], "rb").read(), d["name"], d["id"])
        else:
            db.ex("UPDATE versions SET status = 'processing', progress = 20 WHERE id = ?", (d["ver_id"],))
            threading.Thread(target=_run, args=(d["ver_id"], d["id"], lambda prog: None), daemon=True).start()
    rebuild_index()


def reread_old():
    """更新後第一次啟動：舊版讀過的 PDF，可能把左右兩欄讀混、表格的欄名讀錯。在背景用新的讀法重讀一次，讀好之前先用舊的。"""
    old = [r["id"] for r in db.q("SELECT d.id FROM docs d JOIN versions v ON v.id = d.active_ver WHERE d.kind = 'pdf' AND v.status = 'ready' AND COALESCE(v.reader, 0) < ?", (layout.READER,))]
    if old:
        threading.Thread(target=reprocess, args=(True, old), daemon=True).start()


def list_docs():
    out, live = [], index()["docs"]
    for d in db.q("SELECT * FROM docs ORDER BY id"):
        latest = db.one("SELECT * FROM versions WHERE doc_id = ? ORDER BY id DESC LIMIT 1", (d["id"],))
        act = db.one("SELECT * FROM versions WHERE id = ?", (d["active_ver"],)) if d["active_ver"] else None
        n = db.one("SELECT COUNT(*) AS n FROM chunks WHERE ver_id = ? AND idx >= 0", ((act or latest)["id"],))["n"]
        if latest["status"] == "ready" and live.get(d["id"], {}).get("ver_id") != latest["id"]:
            latest = dict(latest, status="processing", progress=99)          # 處理好了，但還找不到它（索引正在更新）：先不要說完成
        out.append({"id": d["id"], "name": d["name"], "kind": d["kind"], "folder_id": d["folder_id"], "updated": d["updated"], "version": (act or latest)["version"], "pages": (act or latest)["pages"] if d["kind"] == "pdf" else None,
                    "cut": (act or latest)["cut"], "caption": (act or latest)["caption"], "item": json.loads((act or latest)["item"] or "{}"), "chunks": n, "usable": bool(act),
                    "status": latest["status"] if latest["status"] in ("processing", "error") else "ready", "progress": latest["progress"], "error": latest["error"],
                    "pending_version": latest["version"] if latest["status"] in ("processing", "error") and act and latest["id"] != act["id"] else None})
    return out


# ---------------------------------------------------------------- 預覽、停用、刪除（管理員）
def preview(doc_id):
    d = db.one("SELECT d.id, d.name, d.kind, v.id AS ver_id, v.pages, v.labels, v.page_sizes, v.caption, v.item, v.cut FROM docs d JOIN versions v ON v.id = d.active_ver WHERE d.id = ?", (doc_id,))
    if not d:
        return None
    labels, sizes = json.loads(d["labels"] or "[]"), json.loads(d["page_sizes"] or "[]")
    out = []
    for c in db.q("SELECT * FROM chunks WHERE ver_id = ? AND idx >= 0 ORDER BY idx", (d["ver_id"],)):
        pages = json.loads(c["pages"])
        rects = {}
        for p, r in json.loads(c["rects"]).items():
            w, h = sizes[int(p) - 1]
            rects[p] = [r[0] / w, r[1] / h, (r[2] - r[0]) / w, (min(r[3], h) - r[1]) / h]
        out.append({"cid": c["id"], "n": c["idx"] + 1, "title": c["title"], "words": c["words"], "pages": pages, "enabled": bool(c["enabled"]), "rects": rects, "preview": c["text"][:200], "text": c["text"] if d["kind"] == "docx" else None,
                    "labels": [labels[p - 1] if 0 < p <= len(labels) and labels[p - 1] is not None else str(p) for p in pages]})
    return {"doc": {"id": d["id"], "name": d["name"], "kind": d["kind"], "pages": d["pages"], "labels": labels, "caption": d["caption"], "item": json.loads(d["item"] or "{}"), "cut": d["cut"]}, "chunks": out}


def set_chunk_enabled(cid, enabled):
    db.ex("UPDATE chunks SET enabled = ? WHERE id = ?", (1 if enabled else 0, cid))
    rebuild_index()


def active_file(doc_id):
    return db.one("SELECT v.path, v.pages, d.kind FROM docs d JOIN versions v ON v.id = d.active_ver WHERE d.id = ?", (doc_id,))


def delete_doc(doc_id):
    """整份刪除：段落、比對資料、每個版本的檔案。舊對話裡的引用會顯示成「已移除」。"""
    vers = db.q("SELECT id, path, status FROM versions WHERE doc_id = ?", (doc_id,))
    if any(v["status"] == "processing" for v in vers):
        raise ValueError("This file is still being processed. Try again when it has finished.")
    for v in vers:
        db.ex("DELETE FROM embeddings WHERE chunk_id IN (SELECT id FROM chunks WHERE ver_id = ?)", (v["id"],))
        db.ex("DELETE FROM chunks WHERE ver_id = ?", (v["id"],))
        db.ex("DELETE FROM pages WHERE ver_id = ?", (v["id"],))
        try:
            if v["path"]:
                db.Path(v["path"]).unlink(missing_ok=True)
        except OSError:
            pass
    db.ex("DELETE FROM versions WHERE doc_id = ?", (doc_id,))
    db.ex("DELETE FROM docs WHERE id = ?", (doc_id,))
    access.forget(f"d:{doc_id}")
    THUMBS.pop(doc_id, None)
    rebuild_index()


def rename_doc(doc_id, name):
    d = db.one("SELECT folder_id FROM docs WHERE id = ?", (doc_id,))
    if access.name_taken(name, d["folder_id"], f"d:{doc_id}"):
        raise ValueError("Something with that name is already here.")
    db.ex("UPDATE docs SET name = ? WHERE id = ?", (name, doc_id))
    rebuild_index()


def move_doc(doc_id, folder_id):
    d = db.one("SELECT name FROM docs WHERE id = ?", (doc_id,))
    if access.name_taken(d["name"], folder_id, f"d:{doc_id}"):
        raise ValueError("Something with that name is already there.")
    db.ex("UPDATE docs SET folder_id = ? WHERE id = ?", (folder_id, doc_id))
    rebuild_index()


THUMBS = {}   # 縮圖：文件編號 → (版本, PNG)


def thumb(doc_id):
    f = db.one("SELECT v.id AS ver_id, v.path, d.kind FROM docs d JOIN versions v ON v.id = COALESCE(d.active_ver, (SELECT MAX(id) FROM versions WHERE doc_id = d.id)) WHERE d.id = ?", (doc_id,))
    if not f or not f["path"] or f["kind"] == "docx":
        return None
    hit = THUMBS.get(doc_id)
    if hit and hit[0] == f["ver_id"]:
        return hit[1]
    try:
        if f["kind"] == "img":
            pix = pymupdf.Pixmap(f["path"])
            if pix.width > 360:
                k = max(1, round(pix.width / 360))
                pix.shrink(k.bit_length() - 1)
            png = pix.tobytes("png")
        else:
            png = page_png(f, 1, dpi=36)
    except Exception:
        return None
    THUMBS[doc_id] = (f["ver_id"], png)
    return png


# ---------------------------------------------------------------- 頁面圖片（引用用）
def page_png(doc, p, clip=None, dpi=120):
    pdf = pymupdf.open(doc["path"])
    try:
        return pdf[p - 1].get_pixmap(dpi=dpi, clip=pymupdf.Rect(*clip) if clip else None).tobytes("png")
    finally:
        pdf.close()
