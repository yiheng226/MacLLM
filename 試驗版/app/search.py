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
