"""找資料：關鍵字、比對、兩種一起。"""
import math
import re

TOKEN = re.compile(r"[^\W_]+", re.UNICODE)


def tokenize(s):
    return TOKEN.findall(s.lower())


def prepare(chunks):
    """替每一段先備好關鍵字搜尋要用的字。"""
    for c in chunks:
        if "tokens" not in c:
            c["tokens"] = tokenize(c["title"] + " " + c["text"])


def rank_keyword(chunks, q):
    """關鍵字搜尋（BM25）。"""
    prepare(chunks)
    qt = list(dict.fromkeys(tokenize(q)))
    n = len(chunks)
    avg = sum(len(c["tokens"]) for c in chunks) / max(1, n)
    df = {t: sum(1 for c in chunks if t in c["tokens"]) for t in qt}
    out = []
    for c in chunks:
        s = 0.0
        for t in qt:
            f = c["tokens"].count(t)
            if not f:
                continue
            idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * f * 2.5 / (f + 1.5 * (0.25 + 0.75 * len(c["tokens"]) / avg))
        if s > 0:
            out.append((c, s))
    out.sort(key=lambda x: -x[1])
    return out


def _stem(t):
    return t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t


def _row_tokens(s):
    """一列裡用來比對的字。數字帶單位的（220V），數字本身也算一個字，「220V」才對得到「220/240V」。"""
    out = []
    for t in tokenize(s):
        out.append(_stem(t))
        if m := re.fullmatch(r"(\d{2,})[a-z]{1,2}", t):
            out.append(m[1])
    return out


def index_rows(pages):
    """把一份文件拆成最小的單位（表格的一列、圖旁邊的一則說明、一行字），每一個都能單獨找到。
    pages：{頁: 每一行}。同一頁開頭的兩行（通常是這一頁的標題）也算進每一個單位，「Fusing」頁上的「Gear」才找得到。"""
    rows, inv, total = [], {}, 0
    for p, lines in pages.items():
        head = [t for l in lines[:2] if " | " not in l[0] for t in _row_tokens(l[0])]
        by = {}
        for i, l in enumerate(lines):
            if l[6] != 1:
                by.setdefault(l[5], []).append(i)
        for idx in by.values():
            toks = [t for i in idx for t in _row_tokens(lines[i][0])]
            if len(toks) < 2:
                continue
            u = len(rows)
            rows.append((p, idx[0], len(toks)))
            total += len(toks)
            n = {}
            for t in toks:
                n[t] = n.get(t, 0) + 1
            for t in head:
                n[t] = n.get(t, 0) + 0.3
            for t, k in n.items():
                inv.setdefault(t, []).append((u, k))
    return {"rows": rows, "inv": inv, "total": total}


def rank_rows(indexes, q, k):
    """在幾份文件的最小單位裡找（BM25）。indexes：{文件: index_rows 的結果}。回傳 [(文件, 頁, 第幾行, 分數)]。"""
    qt = list(dict.fromkeys(_row_tokens(q)))
    N = sum(len(x["rows"]) for x in indexes.values()) or 1
    avg = max(1, sum(x["total"] for x in indexes.values()) / N)
    score = {}
    for t in qt:
        df = sum(len(x["inv"].get(t, ())) for x in indexes.values())
        if not df:
            continue
        idf = math.log(1 + (N - df + 0.5) / (df + 0.5))
        for d, x in indexes.items():
            for u, f in x["inv"].get(t, ()):
                score[d, u] = score.get((d, u), 0) + idf * f * 2.5 / (f + 1.5 * (0.25 + 0.75 * x["rows"][u][2] / avg))
    best = sorted(score, key=lambda i: -score[i])
    top, lead = [], set()
    for i in best:                       # 每一份文件先各拿最像的一個（分數要有第一名的一半），不會被其中一份佔滿
        if i[0] not in lead and score[i] >= score[best[0]] * 0.5:
            lead.add(i[0])
            top.append(i)
    best = (top + [i for i in best if i not in set(top)])[:k]
    return [(d, *indexes[d]["rows"][u][:2], score[d, u]) for d, u in best]


def rank_embedding(chunks, vecs, qv):
    """比對：向量都已正規化，內積就是相近程度。"""
    out = [(c, sum(a * b for a, b in zip(v, qv))) for c, v in zip(chunks, vecs)]
    out.sort(key=lambda x: -x[1])
    return out


def rank(chunks, q, mode="kw", vecs=None, qv=None):
    """mode: kw 關鍵字、emb 比對、both 兩種排名合併。"""
    if mode == "kw":
        return rank_keyword(chunks, q)
    e = rank_embedding(chunks, vecs, qv)
    if mode == "emb":
        return e
    k = rank_keyword(chunks, q)
    score = {}
    for arr in (k, e):
        for i, (c, _) in enumerate(arr):
            score[c["idx"]] = score.get(c["idx"], 0) + 1 / (60 + i + 1)
    by = {c["idx"]: c for c in chunks}
    return sorted(((by[i], s) for i, s in score.items()), key=lambda x: -x[1])


def normalize(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def cover_rows(indexes, q):
    """每份文件裡最接近的那一列，寫到了問題的幾成（少見的字算比較重）。回傳 {文件: 0 到 1}。"""
    N = sum(len(x["rows"]) for x in indexes.values())
    w = {}
    for t in dict.fromkeys(_stem(t) for t in tokenize(q)):
        df = sum(len(x["inv"].get(t, ())) for x in indexes.values())
        if df:
            w[t] = math.log(1 + (N - df + 0.5) / (df + 0.5))
    out = {}
    for d, x in indexes.items():
        got = {}
        for t, v in w.items():
            for u, f in x["inv"].get(t, ()):
                if f >= 1:                       # 只出現在頁首的不算
                    got[u] = got.get(u, 0) + v
        out[d] = max(got.values(), default=0) / (sum(w.values()) or 1)
    return out
