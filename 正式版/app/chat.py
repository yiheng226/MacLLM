"""問答：找資料（含記憶與上一輪的段落）、交給模型回答（找不到時往下找）、存進對話紀錄。"""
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
REWRITE = ("Rewrite the user's latest question as one standalone question that can be understood without the earlier conversation. "
           "Keep its meaning; do not answer it. Output only the rewritten question on one line.")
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


def retrieve(user, q, depth, scope=None, prev_q=None, sticky=(), rewritten=None):
    """回傳排好名次的段落。

    記憶的三個做法都在這裡：
    - prev_q：把上一個問題和這一題合起來再找一次，兩份排名合併，追問才找得到。
    - sticky：上一輪引用過的段落也算一份排名。
    - rewritten：若開了「改寫追問」，直接用改寫後的問題找。
    """
    s = db.settings()
    ix = docs.index()
    can = access.allowed_docs(user)           # 沒權限的文件在這一步就排除，後面的回答與引用都碰不到
    pick = can if scope is None else can & set(scope)
    pool = [c for c in ix["chunks"] if c["doc_id"] in pick and c["kind"] != "link"]     # 連結不是內容，不拿來回答，只在回答後列出來
    if not pool:
        return []
    if rewritten:
        return _rank_one(pool, rewritten, s["mode"], s["embModel"])[:depth]
    lists = [_rank_one(pool, q, s["mode"], s["embModel"])]
    if prev_q:
        lists.append(_rank_one(pool, prev_q + " " + q, s["mode"], s["embModel"]))
        keep = [ix["by_id"][cid] for cid in sticky if cid in ix["by_id"] and ix["by_id"][cid] in pool]
        if keep:
            lists.append(keep)
    return (lists[0] if len(lists) == 1 else _fuse(lists))[:depth]


def with_neighbors(hits, k, allowed_docs=None):
    """替每個找到的段落帶上同一份文件裡緊鄰的前後各 k 段，回傳 [(找到的那一段, [要交給模型的段落，照原文順序])]。

    - k 是 0 時就是原本的行為。
    - 同一段不會出現兩次：已經是別則的內容（不管是被找到的，還是被帶進來的）就不再帶。
    - 被停用的段落不在索引裡，所以不會被帶進來。
    """
    if k <= 0:
        return [(h, [h]) for h in hits]
    chunks = docs.index()["chunks"]          # 同一份文件的段落在這份清單裡是連續的，而且照原文順序
    used = {h["cid"] for h in hits}
    out = []
    for h in hits:
        parts = []
        for j in range(h["idx"] - k, h["idx"] + k + 1):
            if j == h["idx"]:
                parts.append(h)
            elif 0 <= j < len(chunks) and chunks[j]["doc_id"] == h["doc_id"] and chunks[j]["cid"] not in used:
                used.add(chunks[j]["cid"])
                parts.append(chunks[j])
        out.append((h, parts))
    return out


def build_user(q, groups):
    """groups 是 with_neighbors 的結果。每一則的編號對應「被找到的那一段」，內容則包含帶進來的前後段。"""
    def one(i, h, parts):
        labels = list(dict.fromkeys(l for c in parts for l in c["labels"]))
        head = f"[{i + 1}] ({h['doc']}" + (f", page {', '.join(labels)}" if h["kind"] == "pdf" else "") + ")" + (f" {h['title']}" if h["title"] and h["kind"] in ("pdf", "docx") else "")
        return head + "\n" + "\n".join(c["text"] for c in parts)
    ex = "\n\n".join(one(i, h, parts) for i, (h, parts) in enumerate(groups))
    return f"Excerpts:\n{ex}\n\nQuestion: {q}"


def _where(hits):
    """這幾段分別在哪幾頁（給等待時的進度顯示用）。圖片檔沒有頁碼，另外算張數。"""
    pages = []
    for c in hits:
        if c["kind"] == "pdf":
            lab = "–".join(dict.fromkeys([c["labels"][0], c["labels"][-1]])) if c["labels"] else ""
            if lab and lab not in pages:
                pages.append(lab)
    return {"n": len(hits), "pages": pages, "images": sum(1 for c in hits if c["kind"] == "img")}


def _maybe_not_found(buf):
    t = re.sub(r"^[\s\"'“”*_`]+", "", buf).lower()
    nf = NOT_FOUND.lower()
    return nf.startswith(t) or t.startswith(nf.rstrip("."))


def _norm_rects(c, d):
    rects = {}
    for p, r in c["rects"].items():
        w, h = d["sizes"][p - 1] if d.get("sizes") and p <= len(d["sizes"]) else (1, 1)
        rects[str(p)] = [r[0] / w, r[1] / h, (r[2] - r[0]) / w, (min(r[3], h) - r[1]) / h]
    return rects


def source_view(c, n, parts=()):
    """parts 是這一則實際交給模型的段落（含帶進來的前後段）。除了被找到的那一段，其餘的位置記在 near。"""
    ix = docs.index()
    d = ix["docs"].get(c["doc_id"], {})
    rects = _norm_rects(c, d)
    near = [_norm_rects(x, d) for x in parts if x["cid"] != c["cid"]]
    return {"n": n, "cid": c["cid"], "doc_id": c["doc_id"], "doc": c["doc"], "kind": c["kind"], "title": c["title"], "pages": c["pages"], "labels": c["labels"], "rects": rects, "near": near, "near_cids": [x["cid"] for x in parts if x["cid"] != c["cid"]],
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
FIND_PROMPT = ("You turn a customer's message into a short search phrase for finding product pictures and links in a catalogue. "
               "Use the standard words a catalogue would use. Common mistakes to fix: customers often call magenta ink 'red' or 'pink', and cyan ink 'blue'. "
               "Only change colour words when the customer is talking about ink or toner, not about lights or other things. "
               "Keep model numbers exactly as written. Do not add products, model numbers or details the customer did not say. "
               "Output only the search phrase on one line.")


def find_phrase(q, s):
    """挑圖、挑連結之前，請回答模型把客戶的話換成目錄上的標準說法（常見錯誤寫在提示裡）。失敗就用原句。"""
    try:
        out = (ollama.chat(s["chatModel"], FIND_PROMPT, q, s["numCtx"], 0, max_tokens=60, stop=["\n"]) or "").strip().splitlines()   # 只要一行；限制長度，免得模型一直寫下去佔住模型
        return (out[0].strip().strip('"') or q)[:300] if out else q
    except ollama.OllamaError:
        return q


def _model_hit(model, text):
    return bool(model) and re.search(r"(?<![A-Za-z0-9])" + re.escape(model) + r"(?![A-Za-z0-9])", text, re.I) is not None


def _item_view(c, d, how):
    it = d.get("item") or {}
    return {"cid": c["cid"], "doc_id": c["doc_id"], "doc": c["doc"], "brand": it.get("brand", ""), "model": it.get("model", ""), "item_name": it.get("item_name", ""),
            "caption": d.get("caption") or "", "how": how}


def _label(it, d, c):
    return it.get("model") or it.get("item_name") or (d.get("caption") or "")[:60] or c["doc"]


def related_items(user, q, answer, s, scope=None, sims=None, ctx=(), pick_cid=None, pending=(), q_find=None):
    """回答之後找要附上的品項圖。沒有權限的圖片在這裡就排除。回傳 (要出的圖, 要客戶選的候選, 花了幾秒)。

    1. 客戶點了候選（pick_cid）→ 出那一張。
    2. 上一則列了候選、客戶打型號回答（pending）→ 對到候選本身的型號，或描述寫到這個型號的那一張。
    3. 客戶這一句有某張圖的型號（整個詞）→ 出那幾張。回答裡順口提到的型號不算。
    4. 這一句沒講型號：接「最後講的那個型號」（ctx 是前幾則訊息照時間排，客戶打的字、或已經出過的圖的型號），
       只在那個型號和描述寫到它的圖裡找。中途換了型號，就接新的。
    5. 用 q_find（AI 換成標準說法的句子，沒有就用原句）比相似度：最像的那張要夠像（itemSim）；
       只有它明顯最像 → 出它；好幾張差不多（差 itemGap 以內）→ 列候選請客戶選；都不夠像 → 不出也不問。
    sims 是測試時傳進來的「這一句和每張圖有多像」，避免重複計算。
    """
    t0 = time.time()
    took = lambda: round(time.time() - t0, 2)
    if s["itemMode"] == "off":
        return [], [], 0.0
    ix = docs.index()
    can = access.allowed_docs(user)
    pick = can if scope is None else can & set(scope)
    pool = [c for c in ix["chunks"] if c["kind"] == "img" and c["doc_id"] in pick]
    if not pool:
        return [], [], 0.0
    docs_ = ix["docs"]
    item = lambda c: docs_[c["doc_id"]].get("item") or {}
    view = lambda c, how: dict(_item_view(c, docs_[c["doc_id"]], how), label=_label(item(c), docs_[c["doc_id"]], c))
    if pick_cid is not None:
        return [view(c, "chosen") for c in pool if c["cid"] == pick_cid], [], took()
    by_model = [c for c in pool if _model_hit(item(c).get("model"), q)]
    if pending and by_model:
        waiting = [c for c in pool if c["cid"] in set(pending)]
        own = [c for c in waiting if _model_hit(item(c).get("model"), q)]
        said = own or [c for c in waiting if any(_model_hit(item(m).get("model"), c["text"]) for m in by_model)]
        if len(said) == 1:
            return [view(said[0], "answered")], [], took()
    if by_model:
        return [view(c, "model") for c in by_model][:ITEM_MAX], [], took()

    cand = pool
    ctx_models = []
    for said in reversed(list(ctx)):        # 從最新的一則往回找，找到有型號的那一則就停
        ctx_models = [item(c)["model"] for c in pool if _model_hit(item(c).get("model"), said)]
        if ctx_models:
            break
    if ctx_models:
        near = [c for c in pool if any(_model_hit(m, c["text"]) for m in ctx_models)]
        cand = near or pool
    if sims is None:
        sims = {}
        with_vec = [c for c in cand if c["vec"] is not None]
        if with_vec and s["embModel"]:
            v, _ = ollama.embed(s["embModel"], [q_find or q], "query")
            qv = search.normalize(v[0])
            sims = {c["cid"]: sc for c, sc in search.rank_embedding(with_vec, [c["vec"] for c in with_vec], qv)}
    ranked = sorted(cand, key=lambda c: -sims.get(c["cid"], 0))
    if not ranked or sims.get(ranked[0]["cid"], 0) < s["itemSim"] / 100:
        return [], [], took()
    top = sims[ranked[0]["cid"]]
    close = [c for c in ranked if sims.get(c["cid"], 0) >= top - s["itemGap"] / 100]
    if len(close) == 1:
        return [view(close[0], "similar")], [], took()
    return [], [view(c, "choice") for c in close[:5]], took()


def related_links(user, q, s, scope=None, sims=None, q_find=None):
    """回答之後找要附上的連結（客戶自己放的資料庫網址）。只看描述，規則和出圖一樣：
    最像的那個要夠像（itemSim）；只有它明顯最像 → 出它；好幾個差不多（差 itemGap 以內）→ 全部列出來請客戶選；都不像 → 不出。
    回傳 (連結清單, 是不是「好幾個差不多、請客戶選」, 花了幾秒)。
    """
    t0 = time.time()
    if s["itemMode"] == "off":
        return [], False, 0.0
    ix = docs.index()
    can = access.allowed_docs(user)
    pick = can if scope is None else can & set(scope)
    pool = [c for c in ix["chunks"] if c["kind"] == "link" and c["doc_id"] in pick]
    if not pool:
        return [], False, 0.0
    if sims is None:
        sims = {}
        with_vec = [c for c in pool if c["vec"] is not None]
        if with_vec and s["embModel"]:
            v, _ = ollama.embed(s["embModel"], [q_find or q], "query")
            sims = {c["cid"]: sc for c, sc in search.rank_embedding(with_vec, [c["vec"] for c in with_vec], search.normalize(v[0]))}
    ranked = sorted(pool, key=lambda c: -sims.get(c["cid"], 0))
    if sims.get(ranked[0]["cid"], 0) < s["itemSim"] / 100:
        return [], False, round(time.time() - t0, 2)
    top = sims[ranked[0]["cid"]]
    close = [c for c in ranked if sims.get(c["cid"], 0) >= top - s["itemGap"] / 100][:5]
    view = lambda c: {"cid": c["cid"], "doc_id": c["doc_id"], "url": (ix["docs"][c["doc_id"]].get("item") or {}).get("url", ""), "caption": ix["docs"][c["doc_id"]].get("caption") or c["text"]}
    return [view(c) for c in close], len(close) > 1, round(time.time() - t0, 2)


# ---------------------------------------------------------------- 一次提問
def history_for(conv_id, n):
    """最近 n 則訊息（只帶問題和回答的文字，不帶先前找到的手冊段落）。"""
    if n <= 0:
        return [], None, []
    rows = db.q("SELECT role, text, state, sources FROM messages WHERE conv_id = ? ORDER BY id DESC LIMIT ?", (conv_id, n))[::-1]
    hist = [{"role": "user" if r["role"] == "user" else "assistant", "content": (r["text"] or "")[:600]} for r in rows if r["text"]]
    prev_q = next((r["text"] for r in reversed(rows) if r["role"] == "user"), None)
    last_bot = next((r for r in reversed(rows) if r["role"] == "bot" and r["sources"]), None)
    sticky = [s["cid"] for s in json.loads(last_bot["sources"]) if s.get("cited")] if last_bot else []
    return hist, prev_q, sticky


def answer_rounds(q, ranked, s, t0, hist=None, should_stop=None):
    """把排好名次的段落一輪一輪交給模型回答；這一輪答「找不到」而且後面還有段落，就換下一批再問。

    提問頁和測試頁共用這一段，所以兩邊的行為一定相同。
    逐一送出 round、token 事件，最後送出一個 _end 事件，帶著結果給呼叫的人整理（不是給畫面的）。
    """
    topk, rounds = s["topk"], (s["fbRounds"] if s["fbOn"] else 0)
    final, hits, groups, log, shown_at, text_shown = None, [], [], [], None, ""
    for r in range(rounds + 1):
        hits = ranked[r * topk:(r + 1) * topk]
        if not hits:
            break
        last = r == rounds or not ranked[(r + 1) * topk:(r + 2) * topk]
        groups = with_neighbors(hits, s["ctxNeighbors"])
        yield {"type": "round", "round": r + 1, "from": r * topk + 1, "to": r * topk + len(hits), **_where(hits)}
        buf, shown = "", False
        for kind, val in ollama.chat_stream(s["chatModel"], SYSTEM, build_user(q, groups), s["numCtx"], history=hist, should_stop=should_stop):
            if kind == "token":
                if shown:
                    text_shown += val
                    yield {"type": "token", "t": val}
                    continue
                buf += val
                if not _maybe_not_found(buf):       # 確定不是「找不到」，才開始顯示
                    shown, text_shown = True, buf
                    shown_at = shown_at if shown_at is not None else time.time() - t0
                    yield {"type": "token", "t": buf}
            else:
                final = val
        nf = said_not_found(final["answer"]) and not final["stopped"]
        log.append({"round": r + 1, "not_found": nf})
        if final["stopped"]:
            break
        if not shown:
            if nf and not last:
                continue                              # 這一輪落空，往下找
            shown_at = shown_at if shown_at is not None else time.time() - t0
            text_shown = final["answer"]
            yield {"type": "token", "t": final["answer"]}
        break

    yield {"type": "_end", "final": final, "hits": hits, "groups": groups, "log": log, "shown_at": shown_at, "text_shown": text_shown}


def ask(user, conv_id, q, scope=None, scope_label=None, pick_cid=None):
    """處理一次提問。逐一送出事件：conv、round、token、done。"""
    s = db.settings()
    if not s["chatModel"]:
        raise ollama.OllamaError("No answer model has been chosen. Ask an administrator to choose one in Settings.")
    new = conv_id is None
    if new:
        conv_id = db.ex("INSERT INTO conversations(user_id, title, updated) VALUES(?, ?, ?)", (user["id"], q[:80], db.now()))
    hist, prev_q, sticky = history_for(conv_id, s["memN"])
    umid = db.ex("INSERT INTO messages(conv_id, role, text, state, created, meta) VALUES(?, 'user', ?, 'done', ?, ?)", (conv_id, q, db.now(), json.dumps({"scope": scope_label})))
    found = {}
    finder = None
    if s["itemMode"] != "off" and pick_cid is None and any(c["kind"] in ("img", "link") for c in docs.index()["chunks"]):
        def _find():          # 和回答同時跑：請 AI 把問題換成標準說法，給挑圖、挑連結用
            t = time.time()
            found["q"] = find_phrase(q, s)
            found["s"] = round(time.time() - t, 2)
        finder = threading.Thread(target=_find, daemon=True)
        finder.start()
    db.ex("UPDATE conversations SET updated = ?, scope = ? WHERE id = ?", (db.now(), json.dumps(scope), conv_id))
    yield {"type": "conv", "conv_id": conv_id, "title": q[:80] if new else None}
    with _stop_lock:
        STOP.discard(conv_id)

    t0 = time.time()
    topk, rounds = s["topk"], (s["fbRounds"] if s["fbOn"] else 0)
    rewritten = None
    if s["memRewrite"] and hist:      # 先請模型把追問改寫成完整的問題（多問一次模型）
        yield {"type": "stage", "k": "rewrite"}
        rewritten = (ollama.chat(s["chatModel"], REWRITE, "\n".join(f"{m['role']}: {m['content']}" for m in hist[-4:]) + f"\nuser: {q}", s["numCtx"], 0) or "").strip().splitlines()[0:1]
        rewritten = rewritten[0][:300] if rewritten else None
    yield {"type": "stage", "k": "search"}
    ranked = retrieve(user, q, topk * (1 + rounds), scope, prev_q, sticky, rewritten)
    yield {"type": "found", **_where(ranked[:topk])}

    end = None
    for ev in answer_rounds(q, ranked, s, t0, hist, lambda: _stopping(conv_id)):
        if ev["type"] == "_end":
            end = ev
        else:
            yield ev
    final, hits, groups, log, shown_at, text_shown = (end[k] for k in ("final", "hits", "groups", "log", "shown_at", "text_shown"))

    if final is None:       # 完全沒有可用的段落
        answer, state, sources, stats = NOT_FOUND, "notfound", [], {"rounds_used": 0, "ttft": None}
        yield {"type": "token", "t": answer}
    else:
        answer = split_cites(final["answer"] if not final["stopped"] else text_shown, len(hits))
        nf = said_not_found(answer)
        state = "stopped" if final["stopped"] else ("notfound" if nf else "done")
        cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
        sources = [] if state == "notfound" else [dict(source_view(c, i + 1, parts), cited=(i + 1) in cited) for i, (c, parts) in enumerate(groups)]
        if sources and not any(x["cited"] for x in sources) and state == "done":
            for x in sources:      # 模型作答了卻沒有標出處：把交給它的段落都列出來
                x["cited"] = True
        stats = {"rounds_used": len(log), "ttft": round(shown_at, 2) if shown_at is not None else None, "total": round(time.time() - t0, 2),
                 "words_per_s": final.get("words_per_s"), "prompt_tokens": final.get("prompt_tokens"), "truncated": final.get("truncated"), "rewritten": rewritten,
                 "memory": len(hist), "neighbors": s["ctxNeighbors"]}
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
            t_wait = time.time()
            if finder:
                finder.join(timeout=30)
            q_find = found.get("q")
            stats["find_q"], stats["find_s"], stats["find_wait_s"] = q_find, found.get("s"), round(time.time() - t_wait, 2)
            last = db.one("SELECT meta FROM messages WHERE conv_id = ? AND role = 'bot' ORDER BY id DESC LIMIT 1", (conv_id,))
            pending = [x["cid"] for x in ((json.loads(last["meta"] or "{}") or {}).get("choices") or [])] if last and s["memN"] > 0 else []
            items, choices, took = related_items(user, q, answer, s, scope, ctx=ctx, pick_cid=pick_cid, pending=pending, q_find=q_find)
            links, links_ask, took2 = ([], False, 0.0) if pick_cid is not None else related_links(user, q, s, scope, q_find=q_find)
            stats["items_s"] = round(took + took2 + stats["find_wait_s"], 2)
        except ollama.OllamaError:
            items, choices, links, links_ask = [], [], [], False          # 出圖失敗不影響回答
    if not db.one("SELECT id FROM conversations WHERE id = ?", (conv_id,)):     # 回答途中這則對話被刪掉了：不再存回去
        yield {"type": "done", "message": {"id": None, "role": "bot", "text": answer, "state": "stopped", "sources": [], "stats": stats, "items": [], "choices": [], "links": [], "links_ask": False}}
        return
    stats["total_with_items"] = round(time.time() - t0, 2)
    if state == "done" and pick_cid is None:
        record_question(q)       # 只把答得出來的問題放進推薦；點候選送出的型號不算
    mid = db.ex("INSERT INTO messages(conv_id, role, text, state, sources, stats, created, meta) VALUES(?, 'bot', ?, ?, ?, ?, ?, ?)", (conv_id, answer, state, json.dumps(sources), json.dumps(stats), db.now(), json.dumps({"items": items, "choices": choices, "links": links, "links_ask": links_ask})))
    cids = dict.fromkeys([x["cid"] for x in sources] + [x["cid"] for x in items])     # 附上的品項圖也記下來，之後才打得開（權限檢查同一套）
    db.many("INSERT INTO msg_sources(message_id, chunk_id, user_id) VALUES(?, ?, ?)", [(mid, cid, user["id"]) for cid in cids])
    db.ex("UPDATE conversations SET updated = ? WHERE id = ?", (db.now(), conv_id))
    yield {"type": "done", "message": {"id": mid, "role": "bot", "text": answer, "state": state, "sources": sources, "stats": stats, "items": items, "choices": choices, "links": links, "links_ask": links_ask}}
