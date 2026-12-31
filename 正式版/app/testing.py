"""測試頁（管理員）：請較大的模型依一份文件出題，再把題目整批拿去問，統計有幾題讀到對的那一頁、答得出幾題。

提問走的是和提問頁同一條路（chat.answer，範圍只選這一份文件）。
差別只有四點：每一題各自獨立（不帶記憶）、不反問、不存進對話紀錄、不顯示回答的文字。
"""
import random
import re
import statistics
from pathlib import Path

from . import chat, db, docs, ollama
from .chunking import Doc

MAX_Q, MAX_NONE = 200, 50
MIN_PAGE_WORDS = 60        # 字太少的頁不抽（封面、空白頁、只有一張圖的頁）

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
    for line in (txt or "").splitlines():
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)]|Q\d*[:.]|Question[:.])\s*", "", line.strip(), flags=re.I).strip().strip('"“”\'').strip()
        if 8 <= len(line) <= 240 and re.search(r"[A-Za-z一-鿿]", line):
            cands.append(line)
    for line in cands:
        if line.endswith(("?", "？")):
            return line
    for line in cands:
        if not line.endswith((":", "：")):
            return line.rstrip(".") + "?"
    return None


def testable_docs():
    """可以拿來測的文件：已處理完成、而且有段落可找的 PDF。"""
    ix = docs.index()
    has = {c["doc_id"] for c in ix["chunks"]}
    return sorted(({"id": d["id"], "name": d["name"]} for d in ix["docs"].values() if d["kind"] == "pdf" and d["id"] in has), key=lambda d: d["name"].lower())


def writer_models(st):
    """出題用的模型，由大到小。"""
    return [{"name": m, "size": st["sizes"].get(m) or 0} for m in sorted(st["models"], key=lambda m: -(st["sizes"].get(m) or 0))]


def check_doc(doc_id):
    d = docs.index()["docs"].get(doc_id)
    if not d or d["kind"] != "pdf" or not any(c["doc_id"] == doc_id for c in docs.index()["chunks"]):
        raise ValueError("Choose a PDF that has finished processing.")
    return d


def page_label(d, p):
    labels = d["labels"]
    return labels[p - 1] if 0 < p <= len(labels) and labels[p - 1] is not None else str(p)


def generate(doc_id, model, n, n_none):
    """出題。逐一送出 start、progress，最後送出 done（帶著題目）。

    有答案的題目：隨機抽頁，一頁出一題，正確頁碼就是那一頁。
    文件沒有的題目：只給模型看檔名和章節標題，請它出這類手冊通常不會寫的問題。
    """
    d = check_doc(doc_id)
    s = db.settings()
    doc = Doc(Path(d["path"]).read_bytes(), d["name"], s["fxSize"], s["fxOver"], s["maxWords"])
    by = {}
    for l in doc.body_lines():
        by.setdefault(l.p, []).append(l.text)
    pages = [p for p, ls in by.items() if sum(len(t.split()) for t in ls) >= MIN_PAGE_WORDS]
    asked, n = n, min(n, len(pages))
    picked = sorted(random.sample(pages, n))
    steps = n + (1 if n_none else 0)
    yield {"type": "start", "n": steps, "asked": asked, "eligible": len(pages)}
    out, seen = [], set()
    for i, p in enumerate(picked):
        text = " ".join(" ".join(by[p]).split()[:600])
        q = clean_question(ollama.chat(model, GEN_SYSTEM, GEN_PAGE + text, s["numCtx"]))
        if q and q.lower() not in seen:
            seen.add(q.lower())
            out.append({"q": q, "page": p, "label": page_label(d, p)})
        yield {"type": "progress", "done": i + 1, "n": steps}
    made_none = 0
    if n_none:
        heads = [e["title"] for e in doc.toc["entries"] if e["level"] <= 2][:40] if doc.toc else [l.text for l in doc.body_lines() if l.heading][:40]
        info = f"File name: {d['name']}\nSection headings:\n" + "\n".join("- " + h for h in heads)
        for line in (ollama.chat(model, GEN_SYSTEM, GEN_NONE.format(n=n_none) + info, s["numCtx"]) or "").splitlines():
            q = clean_question(line)
            if q and q.lower() not in seen and made_none < n_none:
                seen.add(q.lower())
                out.append({"q": q, "page": None, "label": None})
                made_none += 1
        yield {"type": "progress", "done": steps, "n": steps}
    if not out:
        raise ollama.OllamaError("The model did not write any usable question. Try again or choose another model.")
    yield {"type": "done", "questions": out, "made": len(out) - made_none, "made_none": made_none, "asked": asked, "asked_none": n_none, "eligible": len(pages)}


def run(user, doc_id, questions):
    """把題目一題一題拿去問。逐一送出 start、row，最後送出 summary。"""
    check_doc(doc_id)
    s = db.settings()
    if not s["chatModel"]:
        raise ollama.OllamaError("No answer model has been chosen. Choose one in Settings.")
    yield {"type": "start", "n": len(questions)}
    rows = []
    for i, x in enumerate(questions):
        end = None
        for ev in chat.answer(user, x["q"], s, scope=[doc_id]):
            if ev["type"] == "_end":
                end = ev
        not_found, expect_nf = chat.said_not_found(end["final"]["answer"]), x["page"] is None
        read = None if expect_nf else any(x["page"] in c["pages"] for c in end["groups"])          # 它查到的東西裡有沒有對的那一頁
        row = {"type": "row", "i": i, "read": read, "not_found": not_found, "ok": not_found == expect_nf, "looks": len([k for k in end["steps"] if k["tool"] != "check"]), "total": round(end["total"], 1)}
        rows.append((x, row))
        yield row
    has = [r for x, r in rows if x["page"] is not None]
    non = [r for x, r in rows if x["page"] is None]
    mid = lambda k: round(statistics.median([r[k] for _, r in rows] or [0]), 1)
    yield {"type": "summary", "n": len(rows), "n_answerable": len(has), "n_none": len(non), "read": sum(1 for r in has if r["read"]),
           "answered": sum(1 for r in has if r["ok"]), "refused": sum(1 for r in non if r["ok"]), "looks": mid("looks"), "total": mid("total")}
