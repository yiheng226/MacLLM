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
# ---- 問「出了什麼狀況」時：先請模型填表，由程式決定要不要補找、要不要問型號，最後才寫一次回答。
# 不讓模型在寫回答的同時自己決定這些：試過，它常選錯，改好一種問法又壞另一種。
def _form(**fields):
    return {"type": "object", "properties": fields, "required": list(fields)}


_TXT = {"type": "string"}
READ_FORM = _form(problem={"type": "boolean"}, model=_TXT, wrong=_TXT, repair=_TXT)
READ = ("You read a question about a product and excerpts from its manuals, and fill in a form. Do not answer the question.\n"
        "problem: true if the reader reports that something is wrong or unexpected (a warning light, an error code, a message, a fault, a bad result), even if they only ask what it means.\n"
        "model: the model name the reader mentions in the question or the conversation, copied exactly. Empty if they mention none. Never take it from the excerpts.\n"
        "wrong: what this problem is according to the excerpts, in a few words.\n"
        "repair: the job that puts it right, as a short title starting with a verb, the way a manual would title it. Always fill this in when problem is true, even if the excerpts do not say how to do it.")
MODELS = ("You read excerpts from product manuals and fill in a form. The problem: {wrong}. The job that puts it right: {repair}.\n"
          "excerpts: one entry for every excerpt, in order, from [1] to [{n}]. Skip none. n is its number.\n"
          "models: every model this excerpt gives the way to put this problem right for, even if the parts or the wording differ from other models. For each: model is the model name, "
          "how is what the excerpt says to do first, copied word for word, at most 12 words, never translated. Empty if this excerpt does not say it for a particular model.")


def models_form(n):
    """每一段都要填一格：讓模型自由列型號時，看到前面幾台就會停手，漏掉後面的。"""
    return _form(excerpts={"type": "array", "minItems": n, "maxItems": n, "items": _form(n={"type": "integer"}, models={"type": "array", "items": _form(model=_TXT, how=_TXT)})})


# 接在問題後面（不是放在最前面）：會思考的模型很照字面回答，問「為什麼」就只講原因，放在問題旁邊才會照做。
STEPS = ("The reader reports a problem and needs to get the product working again, even if they only ask why it happens or what it means.\n"
         "Start with what to do, as numbered steps, using every action the excerpts give for it. After the steps, add the cause in one short sentence if the excerpts state it. Never comment on a missing cause.\n"
         "{looked_up}{each}"
         "If the excerpts say what is wrong but contain no action for it, say what is wrong and that the manual does not give the steps.")
# 不說那幾段是為了什麼找來的，模型會在裡面找原本的字（例如「紅燈」），找不到就說沒寫。
LOOKED_UP = ("Excerpts [{a}] to [{b}] were looked up for: {repair}. They will not mention the light, code or symptom in the question; that is expected. "
             "If they say how to do this, those are the steps to give.\n")
EACH = "No model is named: if the steps are the same for every model, give them once; otherwise give them for each model and say which model they are for.\n"
ONE = "The product is the {model}: give only the steps for it.\n"
FIXED = ("Each excerpt marked CORRECTION holds a question and an answer that a person has checked. First decide whether one of them is about the same product and the same matter as the question.\n"
         "- If so, give that checked answer in full: keep every step, number, limit and condition in it, add nothing, and cite the excerpt.\n"
         f"- If they are about a different product, model or matter, reply with exactly: {NOT_FOUND}")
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


def retrieve(user, q, depth, scope=None, prev_q=None, sticky=(), rewritten=None, kinds=("pdf", "docx", "img")):
    """回傳排好名次的段落。

    記憶的三個做法都在這裡：
    - prev_q：把上一個問題和這一題合起來再找一次，兩份排名合併，追問才找得到。
    - sticky：上一輪引用過的段落也算一份排名。
    - rewritten：若開了「改寫追問」，直接用改寫後的問題找。
    kinds：只在哪幾種文件裡找。連結不是內容，不拿來回答，只在回答後列出來。
    """
    s = db.settings()
    ix = docs.index()
    can = access.allowed_docs(user)           # 沒權限的文件在這一步就排除，後面的回答與引用都碰不到
    pick = can if scope is None else can & set(scope)
    pool = [c for c in ix["chunks"] if c["doc_id"] in pick and c["kind"] in kinds]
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


def build_user(q, groups, tail=""):
    """groups 是 with_neighbors 的結果。每一則的編號對應「被找到的那一段」，內容則包含帶進來的前後段。"""
    def one(i, h, parts):
        labels = list(dict.fromkeys(l for c in parts for l in c["labels"]))
        head = f"[{i + 1}] ({h['doc']}" + (f", page {', '.join(labels)}" if h["kind"] == "pdf" else "") + ")" + (f" {h['title']}" if h["title"] and h["kind"] in ("pdf", "docx") else "")
        if h.get("fix"):       # 不附手冊原文：兩邊不一樣時（手冊寫錯、已經過時），模型會改信手冊。那一段只用來顯示出處
            return f"[{i + 1}] CORRECTION\nQuestion: {h['fix']['q']}\nChecked answer: {h['fix']['a']}"
        return head + "\n" + "\n".join(c["text"] for c in parts)
    ex = "\n\n".join(one(i, h, parts) for i, (h, parts) in enumerate(groups))
    return f"Excerpts:\n{ex}\n\nQuestion: {q}" + (f"\n\n{tail}" if tail else "")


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


def _words(s):
    return set(re.findall(r"[a-z\u00c0-\u024f]{3,}|[\u4e00-\u9fff]", s.lower()))


def _models_that_differ(rows, groups):
    """填表列出的型號裡，手冊真的有寫做法的那些；做法都一樣（或不到兩個型號）就回傳空的，不用問。
    回傳 (要問的型號, 手冊有寫做法的型號有幾個)。

    用程式核對，不全信模型：型號要出現在某一段裡，而且寫的做法大半的字也在提到這個型號的段落裡。
    """
    real = {}
    for x in rows or []:
        name, how = str(x.get("model") or "").strip(), _words(str(x.get("how") or ""))
        text = "\n".join(c["title"] + "\n" + c["text"] for _, parts in groups for c in parts if _model_hit(name, c["title"] + "\n" + c["text"]))
        if name and text and how and len(how & _words(text)) >= 0.7 * len(how):
            real.setdefault(name, how)
    if len(real) < 2:
        return [], len(real)
    first = next(iter(real.values()))
    same = all(len(first & h) >= 0.6 * len(first | h) for h in real.values())
    return ([] if same else sorted(real)[:20]), len(real)


def _norm_rects(c, d):
    rects = {}
    sizes = c.get("sizes") or d.get("sizes") or []          # 修正指到的段落可能是舊版本的，自己帶著頁面大小
    for p, r in c["rects"].items():
        w, h = sizes[p - 1] if p <= len(sizes) else (1, 1)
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
    return bool(model) and re.search(r"(?<![A-Za-z0-9])" + re.escape(model) + r"(?![A-Za-z0-9])", text, re.I) is not None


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
        return [], None, []
    rows = db.q("SELECT role, text, state, sources FROM messages WHERE conv_id = ? ORDER BY id DESC LIMIT ?", (conv_id, n))[::-1]
    hist = [{"role": "user" if r["role"] == "user" else "assistant", "content": (r["text"] or "")[:600]} for r in rows if r["text"]]
    prev_q = next((r["text"] for r in reversed(rows) if r["role"] == "user"), None)
    last_bot = next((r for r in reversed(rows) if r["role"] == "bot" and r["sources"]), None)
    sticky = [s["cid"] for s in json.loads(last_bot["sources"]) if s.get("cited")] if last_bot else []
    return hist, prev_q, sticky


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


def answer_rounds(q, ranked, s, t0, hist=None, should_stop=None, fixed=(), find=None, can_ask=False):
    """把排好名次的段落一輪一輪交給模型回答；這一輪答「找不到」而且後面還有段落，就換下一批再問。

    fixed：和這一題很像、已經生效的修正。先只給模型看這些：適用就完整照修正回答；不適用（例如別的型號）它會說找不到，
    再照平常的方式看手冊。分開給是因為放在一起時，模型有時會改用手冊原文，漏掉修正的內容。
    find：用幾個字再找一次。客人說的是「出了什麼狀況」時，照「要做什麼處理」補找做法，和原本那幾段一起給模型。
    例如說明書在一頁寫紅燈是墨水用完，換墨水的步驟在另一頁。
    can_ask：做法因型號而不同、客人又沒說型號時，可不可以先問是哪一台（型號放在 _end 的 which）。
    測試頁沒有人可以回答，所以不問，改成照型號列出來。

    其餘的提問頁和測試頁都共用這一段，所以兩邊的行為相同。
    逐一送出 round、more、token 事件，最後送出一個 _end 事件，帶著結果給呼叫的人整理（不是給畫面的）。
    """
    topk, rounds = s["topk"], (s["fbRounds"] if s["fbOn"] else 0)
    final, hits, groups, log, shown_at, text_shown, which = None, [], [], [], None, "", []

    def token(txt):
        nonlocal shown_at
        shown_at = shown_at if shown_at is not None else time.time() - t0
        return {"type": "token", "t": txt}

    def passed(run):
        """把一次回答的字送出去，回傳 (統計, 已經送出的字)。"""
        while True:
            try:
                txt = next(run)
            except StopIteration as e:
                return e.value
            yield token(txt)

    if fixed:
        hits, groups = list(fixed), [(h, [h]) for h in fixed]
        final, text_shown = yield from passed(_one_answer(SYSTEM, build_user(q, groups, FIXED), s, hist, should_stop, _maybe_not_found))
        if text_shown or final["stopped"]:
            log.append({"round": 1, "not_found": False, "more": None})
            yield {"type": "_end", "final": final, "hits": hits, "groups": groups, "log": log, "shown_at": shown_at, "text_shown": text_shown}
            return
        final = None

    tail, more = "", None
    for r in range(rounds + 1):
        hits = ranked[r * topk:(r + 1) * topk]
        if not hits:
            break
        last = r == rounds or not ranked[(r + 1) * topk:(r + 2) * topk]
        groups = with_neighbors(hits, s["ctxNeighbors"])
        yield {"type": "round", "round": r + 1, "from": r * topk + 1, "to": r * topk + len(hits), **_where(hits)}
        if r == 0 and find:
            f = ollama.fill(s["chatModel"], READ, build_user(q, groups), READ_FORM, s["numCtx"], hist)
            repair = str(f.get("repair") or "").strip()[:120]
            if f.get("problem") and repair:
                said = "\n".join([q] + [m["content"] for m in hist or [] if m["role"] == "user"])
                model = str(f.get("model") or "").strip()
                model = model if re.search(r"\d", model) and _model_hit(model, said) else ""       # 模型有時會從手冊裡抄一個來填：客人真的講過才算
                have, room = {c["cid"] for _, parts in groups for c in parts}, s["numCtx"] * 0.4 - sum(c["words"] for _, parts in groups for c in parts)
                extra = []                                  # 做法常常寫在別頁：照「要做什麼處理」再找一次。最多用掉「Reading length」的四成（字數），免得太長被截斷
                for h in find(f"{repair} {model}".strip(), topk * (2 if model else 4)):
                    if h["cid"] not in have and h["words"] <= room:
                        extra.append(h)
                        room -= h["words"]
                base, more = (hits, groups), repair
                hits, groups = hits + extra, groups + with_neighbors(extra, s["ctxNeighbors"])
                if extra:
                    yield {"type": "more", "q": repair, **_where(extra)}
                if can_ask and not model:
                    sheet = ollama.fill(s["chatModel"], MODELS.format(wrong=f.get("wrong") or "", repair=repair, n=len(groups)), build_user(q, groups).rsplit("\n\nQuestion:", 1)[0], models_form(len(groups)), s["numCtx"])
                    rows = [x for e in sheet.get("excerpts") or [] if isinstance(e, dict) for x in e.get("models") or [] if isinstance(x, dict)]
                    which, n_models = _models_that_differ(rows, groups)
                    if which:
                        final = {"answer": "", "stopped": False}
                        log.append({"round": 1, "not_found": False, "more": more})
                        break
                    if not n_models and len(extra) > topk:      # 做法不是照型號寫的：只留最像的幾段，不用讀那麼多
                        extra = extra[:topk]
                        hits, groups = base[0] + extra, base[1] + with_neighbors(extra, s["ctxNeighbors"])
                looked = LOOKED_UP.format(a=len(base[0]) + 1, b=len(base[0]) + len(extra), repair=repair) if extra else ""
                tail = STEPS.format(looked_up=looked, each=ONE.format(model=model) if model else EACH)
        final, text_shown = yield from passed(_one_answer(SYSTEM, build_user(q, groups, tail), s, hist, should_stop, _maybe_not_found))
        nf = said_not_found(final["answer"]) and not final["stopped"]
        log.append({"round": r + 1, "not_found": nf, "more": more})
        if final["stopped"]:
            break
        if not text_shown:
            if nf and not last:
                continue                              # 這一輪落空，往下找
            text_shown = final["answer"]
            yield token(text_shown)
        break

    yield {"type": "_end", "final": final, "hits": hits, "groups": groups, "log": log, "shown_at": shown_at, "text_shown": text_shown, "which": which}


def extras(user, q, s, scope=None, prev_q=None, rewritten=None):
    """answer_rounds 除了排好名次的段落之外還要的兩樣：可能適用的修正、「再找一次」要怎麼找。"""
    from . import fixes
    return {"fixed": fixes.matching(user, [rewritten] if rewritten else [q] + ([prev_q + " " + q] if prev_q else []), scope),
            "find": lambda want, n: retrieve(user, want, n, scope, q, kinds=("pdf", "docx"))}      # 找步驟：只看手冊文字，不讓產品圖片佔掉名額


ASK_MODEL = "The steps depend on the model. Which model is it?"      # 存進對話紀錄的字；畫面上照介面語言顯示


def answers_which(conv_id, q, about=None):
    """這一句是不是在回答「是哪一台」。是的話回傳原本的問題，不是就回傳 None。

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
    hist, prev_q, sticky = history_for(conv_id, s["memN"])
    said, first_q = q, None if new or pick_cid is not None else answers_which(conv_id, q, about)
    if first_q:                       # 回答了是哪一台：把型號加回原本的問題，當成一個完整的新問題
        q, hist, prev_q, sticky = f"{first_q} ({q})", [], None, []
    umid = db.ex("INSERT INTO messages(conv_id, role, text, state, created, meta) VALUES(?, 'user', ?, 'done', ?, ?)", (conv_id, said, db.now(), json.dumps({"scope": scope_label})))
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

    end, which = None, []
    for ev in answer_rounds(q, ranked, s, t0, hist, lambda: _stopping(conv_id), can_ask=not first_q, **extras(user, q, s, scope, prev_q, rewritten)):
        if ev["type"] == "_end":
            end = ev
        else:
            yield ev
    final, hits, groups, log, shown_at, text_shown = (end[k] for k in ("final", "hits", "groups", "log", "shown_at", "text_shown"))
    which = end.get("which") or []

    if final is None:       # 完全沒有可用的段落
        answer, state, sources, stats = NOT_FOUND, "notfound", [], {"rounds_used": 0, "ttft": None}
        yield {"type": "token", "t": answer}
    else:
        answer = split_cites(final["answer"] if not final["stopped"] else text_shown, len(hits))
        nf = said_not_found(answer)
        state = "stopped" if final["stopped"] else ("askmodel" if which else "notfound" if nf else "done")
        if which:
            answer = ASK_MODEL
        cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
        sources = [] if state in ("notfound", "askmodel") else [dict(source_view(c, i + 1, parts), cited=(i + 1) in cited) for i, (c, parts) in enumerate(groups)]
        if sources and not any(x["cited"] for x in sources) and state == "done":
            for x in sources:      # 模型作答了卻沒有標出處：把交給它的段落都列出來
                x["cited"] = True
        stats = {"rounds_used": len(log), "ttft": round(shown_at, 2) if shown_at is not None else None, "total": round(time.time() - t0, 2),
                 "words_per_s": final.get("words_per_s"), "prompt_tokens": final.get("prompt_tokens"), "truncated": final.get("truncated"), "rewritten": rewritten,
                 "memory": len(hist), "neighbors": s["ctxNeighbors"], "more": next((x["more"] for x in log if x["more"]), None),
                 "fixed": any(h.get("fix") for h, _ in groups)}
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
            items, choices, took, img_top = related_items(user, q, answer, s, scope, ctx=ctx, pick_cid=pick_cid, pending=pending)
            links, links_ask, took2, link_top = ([], False, 0.0, None) if pick_cid is not None else related_links(user, q, s, scope)
            if img_top is not None and link_top is not None and link_top > img_top:
                items, choices = [], []          # 最符合的是連結、不是圖：不出圖
            stats["items_s"] = round(took + took2, 2)
        except ollama.OllamaError:
            items, choices, links, links_ask = [], [], [], False          # 出圖失敗不影響回答
    if which:
        choices, links_ask = [], False          # 已經在問型號了，不要同時再問另一個問題
    ask_meta = {"q": q, "models": which} if which else None
    if not db.one("SELECT id FROM conversations WHERE id = ?", (conv_id,)):     # 回答途中這則對話被刪掉了：不再存回去
        yield {"type": "done", "message": {"id": None, "role": "bot", "text": answer, "state": "stopped", "sources": [], "stats": stats, "items": [], "choices": [], "links": [], "links_ask": False}}
        return
    if first_q:
        stats["asked"] = q                      # 完整的問題（原本的問題＋型號），按「答案不對」時帶入
    stats["total_with_items"] = round(time.time() - t0, 2)
    if state in ("done", "askmodel") and pick_cid is None and not first_q:
        record_question(q)       # 只把答得出來的問題放進推薦；點候選送出的型號不算
    mid = db.ex("INSERT INTO messages(conv_id, role, text, state, sources, stats, created, meta) VALUES(?, 'bot', ?, ?, ?, ?, ?, ?)", (conv_id, answer, state, json.dumps(sources), json.dumps(stats), db.now(), json.dumps({"items": items, "choices": choices, "links": links, "links_ask": links_ask, "which": ask_meta})))
    cids = dict.fromkeys([x["cid"] for x in sources] + [x["cid"] for x in items])     # 附上的品項圖也記下來，之後才打得開（權限檢查同一套）
    db.many("INSERT INTO msg_sources(message_id, chunk_id, user_id) VALUES(?, ?, ?)", [(mid, cid, user["id"]) for cid in cids])
    db.ex("UPDATE conversations SET updated = ? WHERE id = ?", (db.now(), conv_id))
    yield {"type": "done", "message": {"id": mid, "role": "bot", "text": answer, "state": state, "sources": sources, "stats": stats, "items": items, "choices": choices, "links": links, "links_ask": links_ask, "which": ask_meta}}
