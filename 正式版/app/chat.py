"""問答：一次提問從頭到尾（修正、讓模型自己查手冊、附上的圖和連結），存進對話紀錄。怎麼查手冊在 agent.py。"""
import json
import re
import threading
import time

from . import access, db, docs, ollama, search

NOT_FOUND = "Not found in the manual."
SYSTEM = ("You answer questions about product manuals. Use only the excerpts provided in the latest message. "
          "After each statement, cite the excerpt it came from as [1], [2]. "
          "Put every number in its own brackets: write [2][3], never [2, 3] or [2-3]. "
          f"If the excerpts do not contain the answer, reply with exactly this sentence and nothing else: {NOT_FOUND} "
          "Earlier messages in the conversation are only context for understanding what the question refers to; never use them as a source for the answer. "
          "Answer in the same language as the question. Be concise.")
FIXED = ("Each excerpt marked CORRECTION holds a question and an answer that a person has checked. First decide whether one of them is about the same product and the same matter as the question.\n"
         "- If so, give that checked answer in full: keep every step, number, limit and condition in it, add nothing, and cite the excerpt.\n"
         f"- If they are about a different product, model or matter, reply with exactly: {NOT_FOUND}")
STOP = set()            # 被要求停止的對話
_stop_lock = threading.Lock()


def request_stop(conv_id):
    with _stop_lock:
        STOP.add(conv_id)


def _stopping(conv_id):
    with _stop_lock:
        return conv_id in STOP


_CITE_GROUP = re.compile(r"\[\s*(\d+(?:\s*(?:,|，|、|;|；|&|and|-|–|—|to)\s*\d+)+)\s*\]", re.I)


def split_cites(text, n):
    """模型有時把好幾個編號寫在同一個括號裡，例如 [2, 3] 或 [2-4]。統一拆成 [2][3]，畫面才認得出每一個是哪個來源。

    n 是這次交給模型的段落數。括號裡只要有一個數字不在 1 到 n 之間（例如年份、尺寸），就當它不是引用，原樣保留。
    """
    def fix(m):
        nums = []
        for part in re.split(r"\s*(?:,|，|、|;|；|&|and)\s*", m.group(1), flags=re.I):
            r = re.split(r"\s*(?:-|–|—|to)\s*", part, flags=re.I)
            if len(r) == 2 and r[0].isdigit() and r[1].isdigit() and int(r[0]) <= int(r[1]) <= int(r[0]) + 20:
                nums.extend(range(int(r[0]), int(r[1]) + 1))          # 2-4 → 2、3、4
            elif len(r) == 1 and r[0].isdigit():
                nums.append(int(r[0]))
            else:
                return m.group(0)
        if not nums or any(not (1 <= x <= n) for x in nums):
            return m.group(0)
        return "".join(f"[{x}]" for x in dict.fromkeys(nums))
    return _CITE_GROUP.sub(fix, text)


def _real_cites(text, groups):
    """模型偶爾不寫來源編號，而是寫頁碼 [335] 或檔名 [Manual.pdf]。對得到就換成編號，對不到就拿掉。"""
    def fix(m):
        w = m.group(1).strip().lower()
        if w.isdigit() and 1 <= int(w) <= len(groups):
            return m.group(0)
        if w.isdigit():
            n = next((i for i, g in enumerate(groups) if w in [str(x) for x in g["labels"]] or int(w) in g["pages"]), None)
        elif re.search(r"\.(pdf|docx)$", w):
            n = next((i for i, g in enumerate(groups) if g["doc"].lower() == w), None)
        else:
            return m.group(0)
        return f"[{n + 1}]" if n is not None else ""
    return re.sub(r"\[(?:page |p\.? ?)?([^\[\]\n]{1,80})\]", fix, text, flags=re.I)


def said_not_found(ans):
    return "not found in the manual" in ans.lower()


# ---------------------------------------------------------------- 找資料
def _fuse(lists):
    """把多份排名合併（每份排名各自的第 i 名加 1/(60+i)）。"""
    score, by = {}, {}
    for arr in lists:
        for i, c in enumerate(arr):
            score[c["idx"]] = score.get(c["idx"], 0) + 1 / (60 + i + 1)
            by[c["idx"]] = c
    return [by[i] for i in sorted(score, key=lambda k: -score[k])]


def _rank_one(pool, query, mode, emb_model):
    lists = []
    if mode in ("kw", "both"):
        lists.append([c for c, _ in search.rank_keyword(pool, query)])
    if mode in ("emb", "both"):
        with_vec = [c for c in pool if c["vec"] is not None]
        if with_vec and emb_model:
            v, _ = ollama.embed(emb_model, [query], "query")
            lists.append([c for c, _ in search.rank_embedding(with_vec, [c["vec"] for c in with_vec], search.normalize(v[0]))])
        elif mode == "emb":
            raise ollama.OllamaError("The files have not been matched yet. Ask an administrator to check the matching model in Settings and wait for processing to finish.")
    return lists[0] if len(lists) == 1 else _fuse(lists)


def retrieve(user, q, depth, scope=None, kinds=("pdf", "docx", "img")):
    """照意思找，回傳排好名次的段落。kinds：只在哪幾種文件裡找。連結不是內容，不拿來回答，只在回答後列出來。"""
    s = db.settings()
    ix = docs.index()
    can = access.allowed_docs(user)           # 沒權限的文件在這一步就排除，後面的回答與引用都碰不到
    pick = can if scope is None else can & set(scope)
    pool = [c for c in ix["chunks"] if c["doc_id"] in pick and c["kind"] in kinds]
    if not pool:
        return []
    return _rank_one(pool, q, s["mode"], s["embModel"])[:depth]


def build_user(q, hits, tail=""):
    """把幾則修正和問題寫成一段給模型看。不附手冊原文：兩邊不一樣時（手冊寫錯、已經過時），模型會改信手冊。原文只用來顯示出處。"""
    ex = "\n\n".join(f"[{i + 1}] CORRECTION\nQuestion: {h['fix']['q']}\nChecked answer: {h['fix']['a']}" for i, h in enumerate(hits))
    return f"Excerpts:\n{ex}\n\nQuestion: {q}" + (f"\n\n{tail}" if tail else "")


def _maybe_not_found(buf):
    t = re.sub(r"^[\s\"'“”*_`]+", "", buf).lower()
    nf = NOT_FOUND.lower()
    return nf.startswith(t) or t.startswith(nf.rstrip("."))


def _norm_rects(c, d):
    rects = {}
    sizes = c.get("sizes") or d.get("sizes") or []          # 修正指到的段落可能是舊版本的，自己帶著頁面大小
    for p, r in c["rects"].items():
        w, h = sizes[p - 1] if p <= len(sizes) else (1, 1)
        rects[str(p)] = [r[0] / w, r[1] / h, (r[2] - r[0]) / w, (min(r[3], h) - r[1]) / h]
    return rects


def source_view(c, n):
    ix = docs.index()
    d = ix["docs"].get(c["doc_id"], {})
    rects = _norm_rects(c, d)
    return {"n": n, "cid": c["cid"], "doc_id": c["doc_id"], "doc": c["doc"], "kind": c["kind"], "title": c["title"], "pages": c["pages"], "labels": c["labels"], "rects": rects,
            "caption": c["text"] if c["kind"] == "img" else None}


# ---------------------------------------------------------------- 推薦問題（打字時）
def _key(q):
    return re.sub(r"\s+", " ", q).strip().lower()


def record_question(q):
    k = _key(q)
    if len(k) < 2:
        return
    db.ex("INSERT INTO asked(key, text, n, last) VALUES(?, ?, 1, ?) ON CONFLICT(key) DO UPDATE SET n = n + 1, text = excluded.text, last = excluded.last",
          (k, re.sub(r"\s+", " ", q).strip()[:300], time.strftime("%Y-%m-%d %H:%M:%S")))


def suggestions(prefix, n=5):
    """打的字是開頭、不分大小寫；至少兩個字才給。和打的字完全一樣的不給（給了也沒用）。"""
    k = _key(prefix)
    if len(k) < 2:
        return []
    esc = k.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = db.q("SELECT text, n FROM asked WHERE key LIKE ? ESCAPE '\\' AND key <> ? ORDER BY n DESC, last DESC LIMIT ?", (esc + "%", k, n))
    return [{"text": r["text"], "n": r["n"]} for r in rows]


def all_suggestions(find="", n=200):
    k = _key(find)
    esc = k.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return db.q("SELECT text, n, last FROM asked WHERE key LIKE ? ESCAPE '\\' ORDER BY n DESC, last DESC LIMIT ?", ("%" + esc + "%", n))


def delete_suggestion(text):
    db.ex("DELETE FROM asked WHERE key = ?", (_key(text),))


# ---------------------------------------------------------------- 出圖（回答下面的相關品項）
ITEM_MAX = 4
def expand(q, groups):
    """對照表：問題裡出現某一組的字，就把同一組的其他字也加進去一起找（只是多加字，不會只在那一組裡找）。
    groups 是管理員在設定頁填的，例如 [["red", "magenta", "紅色"], ["blue", "cyan"]]。英文要整個字對上，中文直接找。"""
    extra = []
    for g in groups or []:
        hit = any((re.search(r"(?<![A-Za-z0-9])" + re.escape(w) + r"(?![A-Za-z0-9])", q, re.I) if re.search(r"[A-Za-z0-9]", w) else w in q) for w in g)
        if hit:
            extra += [w for w in g if w.lower() not in q.lower()]
    return q + (" (" + ", ".join(dict.fromkeys(extra)) + ")" if extra else "")


def _model_hit(model, text):
    return any(re.search(r"(?<![A-Za-z0-9])" + re.escape(m) + r"(?![A-Za-z0-9])", text, re.I) for m in docs.models_of({"model": model}))


def _item_view(c, d, how):
    it = d.get("item") or {}
    return {"cid": c["cid"], "doc_id": c["doc_id"], "doc": c["doc"], "brand": it.get("brand", ""), "model": it.get("model", ""), "item_name": it.get("item_name", ""),
            "caption": d.get("caption") or "", "how": how}


def _label(it, d, c):
    return it.get("model") or it.get("item_name") or (d.get("caption") or "")[:60] or c["doc"]


CTX_GAP = 0.05     # 接著前面講的型號問「它…」：機器本身和它的耗材分數差這麼多以內，就兩個都列出來請客戶選


def _cos(q, s, chunks, sims):
    """這一句和每張圖（或每個連結）有多像。sims 是測試時傳進來的，避免重複計算。"""
    if sims is not None:
        return sims
    with_vec = [c for c in chunks if c["vec"] is not None]
    if not with_vec or not s["embModel"]:
        return {}
    v, _ = ollama.embed(s["embModel"], [expand(q, s.get("synonyms"))], "query")
    return {c["cid"]: sc for c, sc in search.rank_embedding(with_vec, [c["vec"] for c in with_vec], search.normalize(v[0]))}


def _ranked(q, s, chunks, sims):
    """先把意思分數不到 itemSim 的去掉（不夠像的不管關鍵字對到多少都不算），
    剩下的再用關鍵字排名＋意思排名合在一起排（和找手冊段落一樣）。
    回傳 (留下來的 [(項目, 意思分數, 關鍵字分數)] 照合併名次排, 全部裡最高的意思分數, 每一個的意思分數)。"""
    sims = _cos(q, s, chunks, sims)
    best = max((sims.get(c["cid"], 0) for c in chunks), default=None)
    keep = [c for c in chunks if sims.get(c["cid"], 0) >= s["itemSim"] / 100]
    kw = {c["cid"]: sc for c, sc in search.rank_keyword(keep, expand(q, s.get("synonyms")))} if keep else {}
    score = {}
    for arr in (sorted(keep, key=lambda c: -kw.get(c["cid"], 0)), sorted(keep, key=lambda c: -sims.get(c["cid"], 0))):
        for i, c in enumerate(arr):
            score[c["cid"]] = score.get(c["cid"], 0) + 1 / (60 + i + 1)
    keep.sort(key=lambda c: -score[c["cid"]])
    return [(c, sims.get(c["cid"], 0), round(kw.get(c["cid"], 0), 3)) for c in keep], best, sims


def related_items(user, q, answer, s, scope=None, sims=None, ctx=(), pick_cid=None, pending=()):
    """回答之後找要附上的品項圖。回傳 (要出的圖, 要客戶選的候選, 花了幾秒, 最好那張的意思分數)。
    最後一個值給連結比較用：比對相似度才有，靠型號直接找到的是 None。

    1. 客戶點了候選（pick_cid）→ 出那一張。
    2. 上一則列了候選、客戶打型號回答（pending）→ 對到候選本身的型號，或描述寫到這個型號的那一張。
    3. 客戶這一句有某張圖的型號（整個詞）→ 出那幾張。回答裡順口提到的型號不算。
    4. 這一句沒講型號：接「最後講的那個型號」（ctx 是前幾則訊息照時間排，客戶打的字、或已經出過的圖的型號），
       只在那個型號和描述寫到它的圖裡找。中途換了型號，就接新的。
    5. 在「全部的圖」裡找（包括這個人看不到的）：意思分數不到 itemSim 的先去掉，剩下的用關鍵字＋意思合併排名。
       - 第一名是這個人看不到的 → 什麼都不出，也不列候選（不拿別的圖頂替）。
       - 只有它明顯最像 → 出它；好幾張差不多（差 itemGap 以內）→ 列這個人看得到的那幾張請他選。
       - 接著前面的型號問：第一名是機器本身、它的耗材也差不多像（或反過來），而且客人的話裡沒有字只對到其中一個
         （兩個的關鍵字分數一樣）→ 兩個都列出來請客戶選；客人的話已經指向其中一個（例如說了 cartridge）→ 只出那一個。
    """
    t0 = time.time()
    took = lambda: round(time.time() - t0, 2)
    if s["itemMode"] == "off":
        return [], [], 0.0, None
    ix = docs.index()
    can = access.allowed_docs(user)
    pick = can if scope is None else can & set(scope)
    every = [c for c in ix["chunks"] if c["kind"] == "img" and (scope is None or c["doc_id"] in set(scope))]
    pool = [c for c in every if c["doc_id"] in pick]
    if not pool:
        return [], [], 0.0, None
    docs_ = ix["docs"]
    item = lambda c: docs_[c["doc_id"]].get("item") or {}
    view = lambda c, how: dict(_item_view(c, docs_[c["doc_id"]], how), label=_label(item(c), docs_[c["doc_id"]], c))
    if pick_cid is not None:
        return [view(c, "chosen") for c in pool if c["cid"] == pick_cid], [], took(), None
    by_model = [c for c in pool if _model_hit(item(c).get("model"), q)]
    if pending and by_model:
        waiting = [c for c in pool if c["cid"] in set(pending)]
        own = [c for c in waiting if _model_hit(item(c).get("model"), q)]
        said = own or [c for c in waiting if any(_model_hit(item(m).get("model"), c["text"]) for m in by_model)]
        if len(said) == 1:
            return [view(said[0], "answered")], [], took(), None
    if by_model:
        return [view(c, "model") for c in by_model][:ITEM_MAX], [], took(), None

    cand = every
    ctx_models = []
    for said in reversed(list(ctx)):        # 從最新的一則往回找，找到有型號的那一則就停
        ctx_models = [item(c)["model"] for c in pool if _model_hit(item(c).get("model"), said)]
        if ctx_models:
            break
    if ctx_models:
        near = [c for c in every if any(_model_hit(m, c["text"]) for m in ctx_models)]
        cand = near or every
    ranked, high, sims = _ranked(q, s, cand, sims)
    if not ranked:
        return [], [], took(), high
    best, top, best_kw = ranked[0]
    if best["doc_id"] not in pick:
        return [], [], took(), top                     # 最符合的是這個人看不到的：不出，也不拿別的頂替
    close = [c for c, sc, _ in ranked if abs(sc - top) <= s["itemGap"] / 100]     # 和第一名的意思分數差不多（高一點低一點都算）
    if ctx_models:
        own = lambda c: item(c).get("model") in ctx_models
        # 機器的耗材（或反過來）只要和第一名差 CTX_GAP 以內就算，不用另外過 itemSim（第一名已經過了）
        kw_all = {c["cid"]: round(sc, 3) for c, sc in search.rank_keyword(cand, expand(q, s.get("synonyms")))}
        oc = next((c for c in sorted(cand, key=lambda c: -sims.get(c["cid"], 0)) if c is not best and own(c) != own(best) and abs(sims.get(c["cid"], 0) - top) <= CTX_GAP), None)
        if oc is not None:
            ok_, best_kw = kw_all.get(oc["cid"], 0), kw_all.get(best["cid"], 0)
            if ok_ == best_kw:
                if oc not in close:
                    close.append(oc)                   # 機器本身和它的耗材都差不多像，客人的話也沒指向哪一個：兩個都列
            elif ok_ > best_kw:
                close = [oc if c is best else c for c in close if c is not oc]     # 客人的話對到的是另一個（例如說了 cartridge）：出那一個
    close = [c for c in close if c["doc_id"] in pick]
    if len(close) == 1:
        return [view(close[0], "similar")], [], took(), top
    return [], [view(c, "choice") for c in close[:5]], took(), top


def related_links(user, q, s, scope=None, sims=None):
    """回答之後找要附上的連結（客戶自己放的資料庫網址）。只看描述，規則和出圖一樣：
    在全部的連結裡找（包括這個人看不到的）：意思分數不到 itemSim 的先去掉，剩下的用關鍵字＋意思合併排名；
    第一名是這個人看不到的 → 不出；只有它明顯最像 → 出它；好幾個差不多（差 itemGap 以內）→ 列出看得到的請客戶選。
    回傳 (連結清單, 是不是「好幾個差不多、請客戶選」, 花了幾秒, 最好那個的意思分數)。
    """
    t0 = time.time()
    if s["itemMode"] == "off":
        return [], False, 0.0, None
    ix = docs.index()
    can = access.allowed_docs(user)
    pick = can if scope is None else can & set(scope)
    every = [c for c in ix["chunks"] if c["kind"] == "link" and (scope is None or c["doc_id"] in set(scope))]
    if not any(c["doc_id"] in pick for c in every):
        return [], False, 0.0, None
    ranked, high, _ = _ranked(q, s, every, sims)
    if not ranked:
        return [], False, round(time.time() - t0, 2), high
    best, top, _ = ranked[0]
    if best["doc_id"] not in pick:
        return [], False, round(time.time() - t0, 2), top
    close = [c for c, sc, _ in ranked if abs(sc - top) <= s["itemGap"] / 100 and c["doc_id"] in pick][:5]
    view = lambda c: {"cid": c["cid"], "doc_id": c["doc_id"], "url": (ix["docs"][c["doc_id"]].get("item") or {}).get("url", ""), "caption": ix["docs"][c["doc_id"]].get("caption") or c["text"]}
    return [view(c) for c in close], len(close) > 1, round(time.time() - t0, 2), top


# ---------------------------------------------------------------- 一次提問
def history_for(conv_id, n):
    """最近 n 則訊息（只帶問題和回答的文字，不帶先前找到的手冊段落）。"""
    if n <= 0:
        return [], None
    rows = db.q("SELECT role, text, state, meta FROM messages WHERE conv_id = ? ORDER BY id DESC LIMIT ?", (conv_id, n))[::-1]
    for r in rows:                                    # 反問過的，把列出的選項也帶著，才看得懂客人接著回答的是什麼
        w = (json.loads(r["meta"] or "{}") or {}).get("which") if r["role"] == "bot" else None
        if w:
            r["text"] = (r["text"] or "Which one do you mean?") + " " + " / ".join(w["models"])
    hist = [{"role": "user" if r["role"] == "user" else "assistant", "content": (r["text"] or "")[:600]} for r in rows if r["text"]]
    prev_q = next((r["text"] for r in reversed(rows) if r["role"] == "user"), None)
    return hist, prev_q


def _one_answer(system, user, s, hist, should_stop, hold):
    """請模型回答一次，逐字送出。hold(目前的字) 為真時先不送：那可能是「找不到」或「還要再找」，不是給人看的。
    結束時回傳 (統計, 已經送出的字)；都沒送出就是空字串。"""
    buf, shown, final = "", False, None
    for kind, val in ollama.chat_stream(s["chatModel"], system, user, s["numCtx"], history=hist, should_stop=should_stop):
        if kind == "done":
            final = val
            continue
        buf += val
        if shown:
            yield val
        elif not hold(buf):
            shown = True
            yield buf
    return final, buf if shown else ""


def answer(user, q, s, hist=None, scope=None, prev_q=None, should_stop=None, can_ask=False):
    """回答一題：先看有沒有人修正過這一題，沒有就讓模型自己查手冊。

    提問頁和測試頁都走這裡，所以兩邊的行為相同。can_ask：可不可以反問（測試頁沒有人可以回答，所以不問）。
    逐一送出 look（正在查什麼）和 token，最後送出 _end：final、groups（編號 1 起的來源）、steps、asked。
    """
    from . import agent, fixes
    t0 = time.time()
    fixed = fixes.matching(user, [q] + ([prev_q + " " + q] if prev_q else []), scope)
    if fixed:        # 修正單獨給模型看：適用就完整照修正回答；不適用（例如別的型號）它會說找不到，再自己查手冊
        run, final, shown = _one_answer(SYSTEM, build_user(q, fixed, FIXED), s, hist, should_stop, _maybe_not_found), None, ""
        while True:
            try:
                yield {"type": "token", "t": next(run)}
            except StopIteration as e:
                final, shown = e.value
                break
        if shown or final["stopped"]:
            yield {"type": "_end", "final": dict(final, answer=shown or final["answer"]), "groups": fixed, "steps": [], "asked": None, "total": round(time.time() - t0, 2)}
            return
    end = None
    for ev in agent.run(user, q, s, hist, scope, should_stop, can_ask):
        if ev["type"] == "_end":
            end = ev
        else:
            yield ev
    desk, final = end["desk"], end["final"]
    if not end["asked"] and final["answer"]:
        yield {"type": "token", "t": final["answer"]}          # 核對過號碼才送出，所以是一次整段
    yield {"type": "_end", "final": final, "groups": [desk.group(i + 1) for i in range(len(desk.seen))], "steps": end["steps"], "asked": end["asked"], "gone": end["gone"], "total": round(time.time() - t0, 2)}


def answers_which(conv_id, q, about=None):
    """這一句是不是在回答助理剛才的反問。是的話回傳原本的問題，不是就回傳 None。

    about：點了按鈕，帶著是哪一則問的。自己打字的，看上一則是不是在問型號：只打了一兩個字，或講到列出的型號而且不是另一個問句。
    """
    if about is not None:
        r = db.one("SELECT meta FROM messages WHERE id = ? AND conv_id = ? AND role = 'bot'", (about, conv_id))
    else:
        r = db.one("SELECT meta FROM messages WHERE conv_id = ? AND role = 'bot' ORDER BY id DESC LIMIT 1", (conv_id,))
    w = (json.loads(r["meta"] or "{}") or {}).get("which") if r else None
    if not w:
        return None
    n = len(q.split())
    if about is not None or n <= 2 or (n <= 6 and not re.search(r"[?？]", q) and any(_model_hit(x, q) for x in w["models"])):
        return w["q"]
    return None


def ask(user, conv_id, q, scope=None, scope_label=None, pick_cid=None, about=None):
    """處理一次提問。逐一送出事件：conv、round、token、done。"""
    s = db.settings()
    if not s["chatModel"]:
        raise ollama.OllamaError("No answer model has been chosen. Ask an administrator to choose one in Settings.")
    new = conv_id is None
    if new:
        conv_id = db.ex("INSERT INTO conversations(user_id, title, updated) VALUES(?, ?, ?)", (user["id"], q[:80], db.now()))
    hist, prev_q = history_for(conv_id, s["memN"])
    said, first_q = q, None if new or pick_cid is not None else answers_which(conv_id, q, about)
    if first_q:                       # 回答了是哪一台：把型號加回原本的問題，當成一個完整的新問題
        q, hist, prev_q = f"{first_q} ({q})", [], None
    umid = db.ex("INSERT INTO messages(conv_id, role, text, state, created, meta) VALUES(?, 'user', ?, 'done', ?, ?)", (conv_id, said, db.now(), json.dumps({"scope": scope_label})))
    yield {"type": "conv", "conv_id": conv_id, "title": q[:80] if new else None}
    with _stop_lock:
        STOP.discard(conv_id)

    t0, shown_at, end = time.time(), None, None
    for ev in answer(user, q, s, hist, scope, prev_q, lambda: _stopping(conv_id), can_ask=not first_q):
        if ev["type"] == "_end":
            end = ev
            continue
        if ev["type"] == "token" and shown_at is None:
            shown_at = time.time() - t0
        yield ev
    from . import agent
    final, groups, steps, asked = end["final"], end["groups"], end["steps"], end["asked"]

    text = split_cites(_real_cites(final["answer"], groups), len(groups))
    state = "stopped" if final["stopped"] else "askmodel" if asked else "notfound" if said_not_found(text) and len(text) < 80 else "done"
    if asked:
        text = asked["question"]
    # 只列回答裡真的標出來的來源，照出現的順序重新編號
    order = list(dict.fromkeys(int(n) for n in re.findall(r"\[(\d+)\]", text) if 1 <= int(n) <= len(groups))) if state == "done" else []
    if state == "done" and not order:          # 有回答卻沒標編號：列出寫著答案裡那些號碼的地方
        keys = [k for _, k in agent.codes_in(text)]
        order = [i + 1 for i, g in enumerate(groups) if any(k in agent.squash(g["text"]) for k in keys)][:3]
    text = re.sub(r"\[(\d+)\]", lambda m: f"[{order.index(int(m.group(1))) + 1}]" if int(m.group(1)) in order else m.group(0), text)
    sources = [dict(source_view(groups[n - 1], i + 1), cited=True) for i, n in enumerate(order)]
    stats = {"ttft": round(shown_at, 2) if shown_at is not None else None, "total": end["total"], "looks": len([x for x in steps if x["tool"] != "check"]), "steps": steps[:20],
             "prompt_tokens": final.get("prompt_tokens"), "truncated": final.get("truncated"), "memory": len(hist), "blocked": final.get("blocked"), "gone": end.get("gone") or [], "fixed": any(g.get("fix") for g in groups)}
    items, choices, links, links_ask = [], [], [], False
    if state != "stopped" and s["itemMode"] != "off":
        yield {"type": "stage", "k": "items"}
        try:
            ctx = []           # 前幾則訊息（跟記憶的則數一樣），照時間排：客戶打的字；或回答下面已經出過的圖的型號
            for r in (db.q("SELECT role, text, meta FROM messages WHERE conv_id = ? AND id < ? ORDER BY id DESC LIMIT ?", (conv_id, umid, s["memN"]))[::-1] if s["memN"] > 0 else []):
                if r["role"] == "user":
                    ctx.append(r["text"] or "")
                else:
                    ctx.append(" ".join(x["model"] for x in ((json.loads(r["meta"] or "{}") or {}).get("items") or []) if x.get("model")))
            stats["find_q"] = expand(q, s.get("synonyms"))
            last = db.one("SELECT meta FROM messages WHERE conv_id = ? AND role = 'bot' ORDER BY id DESC LIMIT 1", (conv_id,))
            pending = [x["cid"] for x in ((json.loads(last["meta"] or "{}") or {}).get("choices") or [])] if last and s["memN"] > 0 else []
            items, choices, took, img_top = related_items(user, q, text, s, scope, ctx=ctx, pick_cid=pick_cid, pending=pending)
            links, links_ask, took2, link_top = ([], False, 0.0, None) if pick_cid is not None else related_links(user, q, s, scope)
            if img_top is not None and link_top is not None and link_top > img_top:
                items, choices = [], []          # 最符合的是連結、不是圖：不出圖
            stats["items_s"] = round(took + took2, 2)
        except ollama.OllamaError:
            items, choices, links, links_ask = [], [], [], False          # 出圖失敗不影響回答
    if asked:                                   # 已經在反問了，不要同時再問另一個問題
        links_ask = False
        if len(choices) > 1:                    # 有幾張圖剛好就是他要的（紅色墨水匣有三種）：讓他直接選東西，比問哪一台印表機更接近問題
            asked, text = {"question": "", "options": [c["label"] for c in choices]}, ""
        else:
            choices = []
    ask_meta = {"q": q, "models": asked["options"]} if asked else None
    if not db.one("SELECT id FROM conversations WHERE id = ?", (conv_id,)):     # 回答途中這則對話被刪掉了：不再存回去
        yield {"type": "done", "message": {"id": None, "role": "bot", "text": text, "state": "stopped", "sources": [], "stats": stats, "items": [], "choices": [], "links": [], "links_ask": False}}
        return
    if first_q:
        stats["asked"] = q                      # 完整的問題（原本的問題＋型號），按「答案不對」時帶入
    stats["total_with_items"] = round(time.time() - t0, 2)
    if state in ("done", "askmodel") and pick_cid is None and not first_q:
        record_question(q)       # 只把答得出來的問題放進推薦；點候選送出的型號不算
    mid = db.ex("INSERT INTO messages(conv_id, role, text, state, sources, stats, created, meta) VALUES(?, 'bot', ?, ?, ?, ?, ?, ?)", (conv_id, text, state, json.dumps(sources), json.dumps(stats), db.now(), json.dumps({"items": items, "choices": choices, "links": links, "links_ask": links_ask, "which": ask_meta})))
    cids = dict.fromkeys([x["cid"] for x in sources] + [x["cid"] for x in items])     # 附上的品項圖也記下來，之後才打得開（權限檢查同一套）
    db.many("INSERT INTO msg_sources(message_id, chunk_id, user_id) VALUES(?, ?, ?)", [(mid, cid, user["id"]) for cid in cids])
    db.ex("UPDATE conversations SET updated = ? WHERE id = ?", (db.now(), conv_id))
    yield {"type": "done", "message": {"id": mid, "role": "bot", "text": text, "state": state, "sources": sources, "stats": stats, "items": items, "choices": choices, "links": links, "links_ask": links_ask, "which": ask_meta}}
