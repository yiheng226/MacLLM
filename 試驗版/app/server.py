"""試驗版的後端：放入 PDF → 分析與切段 → 用 Ollama 比對與回答 → 記錄結果。"""
import csv
import hashlib
import random
import re
import json
import os
import statistics
import time
from pathlib import Path
from urllib.parse import unquote

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse

from . import ollama, search
from .chunking import NAME, ORDER, Doc

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
(DATA / "cache").mkdir(parents=True, exist_ok=True)
(DATA / "results").mkdir(parents=True, exist_ok=True)
(DATA / "questions").mkdir(parents=True, exist_ok=True)

NOT_FOUND = "Not found in the manual."
SYSTEM = ("You answer questions about a product manual. Use only the excerpts provided. "
          "After each statement, cite the excerpt it came from as [1], [2]. "
          f"If the excerpts do not contain the answer, reply with exactly this sentence and nothing else: {NOT_FOUND} "
          "Answer in the same language as the question. Be concise.")
TTFT_LIMIT, WPS_LIMIT = 6.0, 6.0   # 需求書：6 秒內出第一個字、每秒至少 6 個字

app = FastAPI()
S = {"doc": None, "sha": None, "vecs": {}}   # 目前的文件、它的指紋、各切法的比對資料


def err(msg, code=400):
    return JSONResponse({"error": msg}, status_code=code)


def ndjson(gen):
    def run():
        try:
            for obj in gen:
                yield json.dumps(obj, ensure_ascii=False) + "\n"
        except ollama.OllamaError as e:
            yield json.dumps({"type": "error", "message": str(e)}, ensure_ascii=False) + "\n"
        except Exception as e:  # 讓畫面看得到錯誤，而不是靜靜卡住
            yield json.dumps({"type": "error", "message": f"程式發生錯誤：{type(e).__name__}: {e}"}, ensure_ascii=False) + "\n"
    return StreamingResponse(run(), media_type="application/x-ndjson")


def chunk_view(c, doc, use_label=True, score=None, full=False):
    d = {"idx": c["idx"], "method": c["method"], "title": c["title"], "words": c["words"], "pdf_pages": c["pages"],
         "pages": [doc.page_name(p, use_label) for p in c["pages"]], "preview": c["text"][:160]}
    if score is not None:
        d["score"] = round(score, 3)
    if full:
        d["text"] = c["text"]
        d["rects"] = {str(p): r for p, r in c["rects"].items()}
    return d


# ---------------------------------------------------------------- 畫面與狀態
@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/status")
def status():
    st = ollama.status()
    st["doc"] = S["doc"].summary() if S["doc"] else None
    st["vecs"] = {m: v["model"] for m, v in S["vecs"].items()}
    st["limits"] = {"ttft": TTFT_LIMIT, "wps": WPS_LIMIT}
    return st


# ---------------------------------------------------------------- 文件
@app.post("/api/pdf")
async def upload(request: Request):
    data = await request.body()
    if not data[:5].startswith(b"%PDF"):
        return err("這個檔案不是 PDF。")
    name = unquote(request.headers.get("x-filename", "document.pdf"))
    try:
        doc = Doc(data, name)
    except Exception as e:
        return err(f"讀取失敗：{type(e).__name__}: {e}")
    S.update(doc=doc, sha=hashlib.sha1(data).hexdigest()[:12], vecs={})
    return doc.summary()


@app.post("/api/recut")
async def recut(request: Request):
    if not S["doc"]:
        return err("請先放入 PDF。")
    b = await request.json()
    for k, lo in (("fx_size", 40), ("fx_over", 0), ("max_words", 100)):
        if b.get(k) is not None:
            S["doc"].params[k] = max(lo, int(b[k]))
    S["doc"].cut_all()
    S["vecs"] = {}
    return S["doc"].summary()


@app.get("/api/chunks")
def chunks(method: str, use_label: int = 1):
    doc = S["doc"]
    if not doc or method not in doc.chunks:
        return err("沒有這種切法的結果。")
    return {"chunks": [chunk_view(c, doc, bool(use_label)) for c in doc.chunks[method]],
            "page_size": {str(i + 1): [pg["w"], pg["h"]] for i, pg in enumerate(doc.pages)}}


@app.get("/api/chunk")
def chunk(method: str, idx: int, use_label: int = 1):
    doc = S["doc"]
    if not doc or method not in doc.chunks or not (0 <= idx < len(doc.chunks[method])):
        return err("找不到這一段。")
    return chunk_view(doc.chunks[method][idx], doc, bool(use_label), full=True)


@app.get("/api/page/{p}.png")
def page_png(p: int):
    doc = S["doc"]
    if not doc or not (1 <= p <= len(doc.pages)):
        return err("沒有這一頁。", 404)
    return Response(doc.pdf[p - 1].get_pixmap(dpi=110).tobytes("png"), media_type="image/png")


@app.get("/api/toc")
def toc(use_label: int = 1):
    doc = S["doc"]
    if not doc or not doc.toc:
        return {"entries": []}
    word = {"ok": "對上", "next": "標題在下一頁", "top": "只對到頁", "miss": "對不上"}
    return {"source": doc.toc["source"], "entries": [{"level": e["level"], "title": e["title"], "label": e.get("label"),
            "page": e["loc"].get("page"), "status": e["loc"]["status"], "word": word[e["loc"]["status"]]} for e in doc.toc["entries"]]}


# ---------------------------------------------------------------- 比對資料
def cache_path(method, model):
    p = S["doc"].params
    key = f'{S["sha"]}_{method}_{p["fx_size"]}_{p["fx_over"]}_{p["max_words"]}_{model}'.replace("/", "-").replace(":", "-")
    return DATA / "cache" / (key + ".json")


def texts_of(chunks_):
    return [((c["title"] + "\n") if c["title"] else "") + c["text"] for c in chunks_]


@app.post("/api/embed")
async def build_embeddings(request: Request):
    b = await request.json()
    doc, model = S["doc"], (b.get("model") or "").strip()
    if not doc:
        return err("請先放入 PDF。")
    if not model:
        return err("請先選比對用的模型。")
    methods = [m for m in (b.get("methods") or list(doc.chunks)) if m in doc.chunks]

    def gen():
        for m in methods:
            lst = doc.chunks[m]
            texts = texts_of(lst)
            sig = hashlib.sha1("\x00".join(texts).encode()).hexdigest()
            cp = cache_path(m, model)
            if cp.exists():
                try:
                    c = json.loads(cp.read_text())
                    if c.get("sig") == sig:
                        S["vecs"][m] = {"model": model, "vecs": c["vecs"]}
                        yield {"type": "method", "method": m, "name": NAME[m], "n": len(lst), "cached": True}
                        continue
                except Exception:
                    pass
            t0, out, last = time.time(), [], 0
            for i in range(0, len(texts), 16):   # 一批一批做，畫面才看得到進度
                v, _ = ollama.embed(model, texts[i:i + 16], "doc")
                out.extend(search.normalize(x) for x in v)
                yield {"type": "progress", "method": m, "name": NAME[m], "done": len(out), "n": len(texts)}
            S["vecs"][m] = {"model": model, "vecs": out}
            cp.write_text(json.dumps({"sig": sig, "vecs": out}))
            yield {"type": "method", "method": m, "name": NAME[m], "n": len(lst), "cached": False, "seconds": round(time.time() - t0, 1)}
        yield {"type": "done", "vecs": {m: v["model"] for m, v in S["vecs"].items()}}
    return ndjson(gen())


# ---------------------------------------------------------------- 找資料與回答
def usable_methods(mode, emb_model):
    doc = S["doc"]
    return [m for m in ORDER if m in doc.chunks and (mode == "kw" or (m in S["vecs"] and S["vecs"][m]["model"] == emb_model))]


def retrieve(q, mode, depth, emb_model, methods):
    """每種切法各取回前 depth 名。depth = 每次取幾段 ×（1 + 最多往下找幾輪）。"""
    doc = S["doc"]
    qv = None
    if mode != "kw":
        v, _ = ollama.embed(emb_model, [q], "query")
        qv = search.normalize(v[0])
    return {m: search.rank(doc.chunks[m], q, mode, S["vecs"][m]["vecs"] if mode != "kw" else None, qv)[:depth] for m in methods}


def with_neighbors(hits, all_chunks, k):
    """替每個找到的段落帶上緊鄰的前後各 k 段（同一種切法裡）。同一段不會出現兩次。回傳 [(找到的那一段, [要交給模型的段落])]。"""
    if k <= 0:
        return [(c, [c]) for c, _ in hits]
    used = {c["idx"] for c, _ in hits}
    out = []
    for c, _ in hits:
        parts = []
        for j in range(c["idx"] - k, c["idx"] + k + 1):
            if j == c["idx"]:
                parts.append(c)
            elif 0 <= j < len(all_chunks) and j not in used:
                used.add(j)
                parts.append(all_chunks[j])
        out.append((c, parts))
    return out


def build_user(q, hits, doc, use_label, all_chunks=None, neighbors=0):
    def one(i, c, parts):
        pages = list(dict.fromkeys(p for x in parts for p in x["pages"]))
        return f"[{i + 1}] (page {', '.join(doc.page_name(p, use_label) for p in pages)})" + (f" {c['title']}" if c["title"] else "") + "\n" + "\n".join(x["text"] for x in parts)
    ex = "\n\n".join(one(i, c, parts) for i, (c, parts) in enumerate(with_neighbors(hits, all_chunks or [], neighbors)))
    return f"Excerpts:\n{ex}\n\nQuestion: {q}"


def said_not_found(ans):
    return "not found in the manual" in ans.lower()


def _maybe_not_found(buf):
    """目前收到的開頭，還有沒有可能是「找不到」那句話。"""
    t = re.sub(r"^[\s\"'“”*_`]+", "", buf).lower()
    nf = NOT_FOUND.lower()
    return nf.startswith(t) or t.startswith(nf.rstrip("."))


def answer_stream(q, ranked, chat_model, num_ctx, use_label, topk, rounds=0, all_chunks=None, neighbors=0):
    """把找到的段落交給模型回答。模型回答「找不到」時，改拿下一批（第 topk+1 名起）再問，最多往下找 rounds 輪。

    前面落空的「找不到」不會送出去；確定有答案、或全部找完，才開始送字。
    送出 ('round', 資訊)、('token', 文字)、('done', 統計)。
    """
    t0 = time.time()
    first_shown, log, final = None, [], None
    for r in range(rounds + 1):
        hits = ranked[r * topk:(r + 1) * topk]
        if not hits:
            break
        last = r == rounds or not ranked[(r + 1) * topk:(r + 2) * topk]
        yield "round", {"round": r + 1, "from": r * topk + 1, "to": r * topk + len(hits)}
        buf, shown = "", False
        for kind, val in ollama.chat_stream(chat_model, SYSTEM, build_user(q, hits, S["doc"], use_label, all_chunks, neighbors), num_ctx):
            if kind == "token":
                if shown:
                    yield "token", val
                    continue
                buf += val
                if not _maybe_not_found(buf):      # 確定不是「找不到」，才開始顯示
                    shown = True
                    first_shown = first_shown if first_shown is not None else time.time() - t0
                    yield "token", buf
            else:
                final = val
        nf = said_not_found(final["answer"])
        log.append({"round": r + 1, "from": r * topk + 1, "to": r * topk + len(hits), "not_found": nf})
        if not shown:
            if nf and not last:
                continue                            # 這一輪落空，往下找
            first_shown = first_shown if first_shown is not None else time.time() - t0
            yield "token", final["answer"]          # 找完了仍是找不到（或回答極短），這時才顯示
        break
    val = final
    val.update(neighbors=neighbors, not_found=said_not_found(val["answer"]), rounds_used=len(log), rounds=log, first_nf=log[0]["not_found"],
               used_from=log[-1]["from"], used_to=log[-1]["to"], ttft_model=val.get("ttft"),
               ttft=round(first_shown, 2) if first_shown is not None else None, total=round(time.time() - t0, 2))
    val["ttft_ok"] = val["ttft"] is not None and val["ttft"] <= TTFT_LIMIT
    val["wps_ok"] = val["words_per_s"] >= WPS_LIMIT or val["words"] < 12   # 回答太短時速度不具參考性
    yield "done", val


@app.post("/api/ask")
async def ask(request: Request):
    b = await request.json()
    doc = S["doc"]
    if not doc or not doc.chunks:
        return err("請先放入可以取出文字的 PDF。")
    q, mode, topk = (b.get("q") or "").strip(), b.get("mode", "kw"), int(b.get("topk") or 3)
    use_label, emb_model = bool(b.get("use_label", True)), (b.get("emb_model") or "").strip()
    if not q:
        return err("請輸入問題。")
    methods = usable_methods(mode, emb_model)
    if not methods:
        return err("這種找資料的方式需要比對資料。請先按「建立比對資料」。")
    adopt = b.get("adopt") if b.get("adopt") in methods else methods[0]
    rounds = max(0, min(5, int(b.get("fallback") or 0))) if b.get("answer") else 0

    def gen():
        by = retrieve(q, mode, topk * (1 + rounds), emb_model, methods)
        yield {"type": "hits", "adopt": adopt, "topk": topk, "rounds": rounds, "by": {m: [chunk_view(c, doc, use_label, s) for c, s in by[m]] for m in methods}}
        if b.get("answer"):
            if not (b.get("chat_model") or "").strip():
                yield {"type": "error", "message": "請先選回答用的模型。"}
                return
            if not by[adopt]:
                yield {"type": "done", "stats": {"answer": NOT_FOUND, "not_found": True, "skipped": True}}
                return
            for kind, val in answer_stream(q, by[adopt], b["chat_model"].strip(), int(b.get("num_ctx") or 8192), use_label, topk, rounds, doc.chunks[adopt], max(0, min(2, int(b.get("neighbors") or 0)))):
                yield {"type": "token", "t": val} if kind == "token" else {"type": kind, **({"stats": val} if kind == "done" else val)}
    return ndjson(gen())


# ---------------------------------------------------------------- 自動出題
GEN_SYSTEM = "You write test questions for a question-answering system about a product manual."
GEN_PAGE = ("Below is one page from a product manual. Write ONE question that a user of the product might ask, "
            "whose answer is clearly stated on this page.\n"
            "Rules:\n- Use natural everyday wording, the way a user would ask.\n- Do not copy phrases from the page; rephrase.\n"
            "- The question must make sense on its own, without seeing the page (do not say 'this page' or 'the above').\n"
            "- Output only the question, on one line, with nothing before or after it.\n\nPage:\n")
GEN_NONE = ("Below is information about a product manual: its file name and some of its section headings.\n"
            "Write {n} questions that a user might plausibly ask about this product, but that a user manual like this one would NOT answer "
            "(for example: price, warranty length, where to buy it, the company's history, comparison with competitors, future models, delivery time).\n"
            "Rules:\n- Each question must be about a different topic.\n- Output exactly {n} lines, one question per line, with no numbering and nothing else.\n\n")


def clean_question(txt):
    """從模型的輸出裡取出一行問題。模型常會多講一句開場白，所以優先挑以問號結尾的那一行。"""
    cands = []
    for line in txt.splitlines():
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)]|Q\d*[:.]|Question[:.])\s*", "", line.strip(), flags=re.I).strip().strip('"“”\'').strip()
        line = line.replace("|", "/")
        if 8 <= len(line) <= 240 and re.search(r"[A-Za-z\u4e00-\u9fff]", line):
            cands.append(line)
    for line in cands:
        if line.endswith(("?", "？")):
            return line
    for line in cands:
        if not line.endswith((":", "：")):
            return line.rstrip(".") + "?"
    return None


@app.post("/api/genq")
async def generate_questions(request: Request):
    b = await request.json()
    doc, model = S["doc"], (b.get("model") or "").strip()
    if not doc or not doc.chunks:
        return err("請先放入可以取出文字的 PDF。")
    if not model:
        return err("請先選出題用的模型。")
    n, n_none = max(0, int(b.get("n") or 0)), max(0, int(b.get("n_none") or 0))
    if n + n_none <= 0:
        return err("題數至少要 1。")
    use_label, num_ctx = bool(b.get("use_label", True)), int(b.get("num_ctx") or 8192)
    by = {}
    for l in doc.body_lines():      # 抽「頁」而不是抽某一種切法的段落，對每種切法才公平
        by.setdefault(l.p, []).append(l.text)
    pages = [p for p, ls in by.items() if sum(len(t.split()) for t in ls) >= 60]
    asked = n
    n = min(n, len(pages))
    picked = sorted(random.sample(pages, n))

    def gen():
        yield {"type": "start", "n": n, "n_none": n_none, "asked": asked, "eligible": len(pages)}
        lines, seen = [], set()
        for i, p in enumerate(picked):
            text = " ".join(" ".join(by[p]).split()[:600])
            q = clean_question(ollama.chat(model, GEN_SYSTEM, GEN_PAGE + text, num_ctx))
            if q and q.lower() not in seen:
                seen.add(q.lower())
                lines.append(f"{q} | {doc.page_name(p, use_label)}")
            yield {"type": "progress", "done": i + 1, "n": n + (1 if n_none else 0), "ok": bool(q)}
        made_none = 0
        if n_none:
            heads = [e["title"] for e in doc.toc["entries"] if e["level"] <= 2][:40] if doc.toc else [l.text for l in doc.body_lines() if l.heading][:40]
            info = f"File name: {doc.name}\nSection headings:\n" + "\n".join("- " + h for h in heads)
            raw = ollama.chat(model, GEN_SYSTEM, GEN_NONE.format(n=n_none) + info, num_ctx)
            for line in raw.splitlines():
                q = clean_question(line)
                if q and q.lower() not in seen and made_none < n_none:
                    seen.add(q.lower())
                    lines.append(f"{q} | 無")
                    made_none += 1
            yield {"type": "progress", "done": n + 1, "n": n + 1, "ok": made_none > 0}
        text = "\n".join(lines)
        name = time.strftime("questions_%Y%m%d_%H%M%S.txt")
        (DATA / "questions" / name).write_text(text + "\n", encoding="utf-8")
        yield {"type": "done", "text": text, "made": len(lines) - made_none, "made_none": made_none, "file": f"data/questions/{name}", "model": model}
    return ndjson(gen())


NO_ANSWER = {"無", "无", "none", "no", "-", "x", "沒有", "没有"}


@app.post("/api/batch")
async def batch(request: Request):
    b = await request.json()
    doc = S["doc"]
    if not doc or not doc.chunks:
        return err("請先放入可以取出文字的 PDF。")
    mode, topk, use_label = b.get("mode", "kw"), int(b.get("topk") or 3), bool(b.get("use_label", True))
    emb_model, chat_model, want_answer = (b.get("emb_model") or "").strip(), (b.get("chat_model") or "").strip(), bool(b.get("answer"))
    methods = usable_methods(mode, emb_model)
    if not methods:
        return err("這種找資料的方式需要比對資料。請先按「建立比對資料」。")
    if want_answer and not chat_model:
        return err("請先選回答用的模型。")
    adopt = b.get("adopt") if b.get("adopt") in methods else methods[0]
    rounds = max(0, min(5, int(b.get("fallback") or 0))) if want_answer else 0
    depth = topk * (1 + rounds)
    nb = max(0, min(2, int(b.get("neighbors") or 0))) if want_answer else 0
    rows, bad = [], []
    for line in (b.get("text") or "").splitlines():
        line = line.strip()
        if not line:
            continue
        i = max(line.rfind("|"), line.rfind("\t"))
        q, tail = (line[:i].strip(), line[i + 1:].strip()) if i >= 0 else (line, "")
        if q and tail.lower() in NO_ANSWER:
            rows.append({"q": q, "pages": None})
            continue
        pages = doc.pages_from_text(tail, use_label) if tail else set()
        if not q or not pages:
            bad.append(line)
        else:
            rows.append({"q": q, "pages": pages})
    if bad or not rows:
        return err(f"有 {len(bad)} 行看不懂（缺問題，或頁碼在這份文件裡找不到），例如：「{bad[0][:60]}」。" if bad else "請先貼上題目。")

    def gen():
        tot = {m: [0, 0, 0] for m in methods}   # 第 1 名、前 topk 名、往下找的範圍內
        n_ans = sum(1 for r in rows if r["pages"] is not None)
        answers, out_rows = [], []
        yield {"type": "start", "n": len(rows), "methods": [{"m": m, "name": NAME[m]} for m in methods], "adopt": adopt, "topk": topk, "rounds": rounds, "depth": depth}
        for i, r in enumerate(rows):
            by = retrieve(r["q"], mode, depth, emb_model, methods)
            ranks = {}
            if r["pages"] is not None:
                for m in methods:
                    pos = next((k for k, (c, _) in enumerate(by[m]) if set(c["pages"]) & r["pages"]), None)
                    ranks[m] = pos + 1 if pos is not None else None
                    if pos == 0:
                        tot[m][0] += 1
                    if pos is not None and pos < topk:
                        tot[m][1] += 1
                    if pos is not None:
                        tot[m][2] += 1
            ans = None
            if want_answer:
                if by[adopt]:
                    for kind, val in answer_stream(r["q"], by[adopt], chat_model, int(b.get("num_ctx") or 8192), use_label, topk, rounds, doc.chunks[adopt], nb):
                        if kind == "done":
                            ans = val
                else:
                    ans = {"answer": NOT_FOUND, "not_found": True, "skipped": True, "ttft": None, "words_per_s": 0, "words": 0, "rounds_used": 0, "first_nf": True}
                ans["expect_nf"] = r["pages"] is None
                ans["ok"] = ans["not_found"] == ans["expect_nf"]
                later = ans["first_nf"] and not ans["not_found"]          # 第一輪說找不到，往下找之後卻作答了
                ans["rescued"] = later and not ans["expect_nf"]           # 有答案的題目被救回
                ans["made_up_later"] = later and ans["expect_nf"]         # 沒答案的題目因為往下找而多編
                answers.append(ans)
            row = {"type": "row", "i": i, "q": r["q"], "pages": [doc.page_name(p, use_label) for p in sorted(r["pages"])] if r["pages"] is not None else None,
                   "ranks": ranks, "ans": ans}
            out_rows.append(row)
            yield row
        summ = {"type": "summary", "n": len(rows), "n_answerable": n_ans, "topk": topk, "rounds": rounds, "depth": depth,
                "methods": {m: {"name": NAME[m], "top1": tot[m][0], "topk": tot[m][1], "deep": tot[m][2]} for m in methods}, "answer": None}
        if answers:
            timed = [a for a in answers if a.get("ttft") is not None]
            long_ = [a for a in timed if a["words"] >= 12]
            nf_rows = [a for a in answers if a["expect_nf"]]
            summ["answer"] = {
                "n": len(answers), "nf_expected": len(nf_rows), "nf_correct": sum(1 for a in nf_rows if a["not_found"]),
                "false_nf": sum(1 for a in answers if not a["expect_nf"] and a["not_found"]), "n_answerable": len(answers) - len(nf_rows),
                "ttft_median": round(statistics.median(a["ttft"] for a in timed), 2) if timed else None,
                "ttft_max": max((a["ttft"] for a in timed), default=None), "ttft_over": sum(1 for a in timed if a["ttft"] > TTFT_LIMIT),
                "wps_median": round(statistics.median(a["words_per_s"] for a in long_), 1) if long_ else None,
                "wps_under": sum(1 for a in long_ if a["words_per_s"] < WPS_LIMIT), "n_timed": len(timed), "n_long": len(long_),
                "truncated": sum(1 for a in answers if a.get("truncated")), "limits": {"ttft": TTFT_LIMIT, "wps": WPS_LIMIT},
                "fallback_rounds": rounds, "n_fallback": sum(1 for a in answers if a.get("rounds_used", 1) > 1),
                "rescued": sum(1 for a in answers if a["rescued"]), "made_up_later": sum(1 for a in answers if a["made_up_later"])}
        name = time.strftime("batch_%Y%m%d_%H%M%S.csv")
        with open(DATA / "results" / name, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["文件", doc.name, "找資料方式", mode, "回答用的切法", NAME[adopt], "回答模型", chat_model, "比對模型", emb_model, "每次取幾段", topk, "找不到時最多往下找幾輪", rounds, "前後各帶幾段", nb])
            w.writerow(["問題", "正確頁"] + [f"{NAME[m]}（名次）" for m in methods] + ["應答找不到", "模型答找不到", "判定", "用了幾輪", "第一個字（秒）", "每秒字數", "讀入 token", "回答"])
            for r in out_rows:
                a = r["ans"] or {}
                w.writerow([r["q"], "、".join(r["pages"]) if r["pages"] is not None else "手冊沒有"] + [r["ranks"].get(m) or ("" if r["pages"] is None else "沒找到") for m in methods]
                           + ([("是" if a["expect_nf"] else "否"), ("是" if a["not_found"] else "否"), ("正確" if a["ok"] else "錯誤"), a.get("rounds_used"), a.get("ttft"), a.get("words_per_s"), a.get("prompt_tokens"), a.get("answer", "")] if a else [""] * 8))
        summ["csv"] = f"data/results/{name}"
        yield summ
    return ndjson(gen())
