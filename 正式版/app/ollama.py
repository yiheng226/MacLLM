"""和 Ollama 溝通的唯一入口。位址可用環境變數 OLLAMA_URL 改。"""
import json
import os
import time
import urllib.error
import urllib.request

BASE = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")


class OllamaError(Exception):
    pass


def _open(path, body=None, timeout=600):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
    try:
        return urllib.request.urlopen(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", "replace")
        try:
            txt = json.loads(txt).get("error", txt)
        except Exception:
            pass
        err = OllamaError(f"The model service reported an error ({e.code}): {txt}")
        err.code = e.code
        raise err
    except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
        raise OllamaError(f"Cannot reach the model service at {BASE}. Check that Ollama is running. ({getattr(e, 'reason', e)})")


def status():
    """Ollama 有沒有開、裝了哪些模型。"""
    try:
        ver = json.load(_open("/api/version", timeout=5)).get("version", "")
        tags = json.load(_open("/api/tags", timeout=10)).get("models", [])
    except OllamaError as e:
        return {"ok": False, "error": str(e), "models": [], "embed_models": [], "sizes": {}, "base": BASE}
    models = [m["name"] for m in tags]
    emb = [m for m in models if any(k in m.lower() for k in ("embed", "bge", "minilm", "arctic", "e5", "gte"))]
    return {"ok": True, "version": ver, "models": [m for m in models if m not in emb], "embed_models": emb,
            "sizes": {m["name"]: m.get("size") or 0 for m in tags}, "base": BASE}


def can_think(model):
    """這個模型回答前會不會先思考（Ollama 會列出每個模型的能力）。"""
    try:
        return "thinking" in (json.load(_open("/api/show", {"model": model}, timeout=10)).get("capabilities") or [])
    except OllamaError:
        return False


def pick_answer_model(st):
    """第一次設定時選哪個回答模型：會思考的優先，好幾個就選最小的（記憶體最不會不夠）；都不會思考就選第一個。"""
    think = [m for m in st["models"] if can_think(m)]
    return min(think, key=lambda m: st["sizes"].get(m) or 0) if think else (st["models"][0] if st["models"] else "")


def _prefix(model, kind):
    """有些比對模型要求在文字前面加固定的開頭，效果才會好。"""
    m = model.lower()
    if "nomic" in m:
        return "search_query: " if kind == "query" else "search_document: "
    if "mxbai" in m and kind == "query":
        return "Represent this sentence for searching relevant passages: "
    return ""


def embed(model, texts, kind="doc", progress=None):
    """把文字轉成一串數字。回傳 (向量清單, 用掉的 token 數)。"""
    pre = _prefix(model, kind)
    out, used = [], 0
    for i in range(0, len(texts), 16):
        batch = [pre + t[:6000] for t in texts[i:i + 16]]
        try:
            d = json.load(_open("/api/embed", {"model": model, "input": batch, "truncate": True}))
            vecs = d["embeddings"]
            used += d.get("prompt_eval_count", 0) or 0
        except OllamaError as e:
            if getattr(e, "code", None) != 404 or "model" in str(e).lower():
                raise
            vecs = [json.load(_open("/api/embeddings", {"model": model, "prompt": t}))["embedding"] for t in batch]  # 舊版 Ollama
        out.extend(vecs)
        if progress:
            progress(min(len(texts), i + 16), len(texts))
    return out, used


def chat(model, system, user, num_ctx=8192, temperature=0.7, keep_alive="30m", max_tokens=None, stop=None):
    """不串流，直接取回整段回答（改寫追問、出題用）。max_tokens、stop 用來限制長度：小模型偶爾會一直重複寫下去，佔住模型讓別人都等。"""
    out = ""
    for kind, val in chat_stream(model, system, user, num_ctx, temperature, keep_alive, max_tokens=max_tokens, stop=stop):
        if kind == "done":
            out = val["answer"]
    return out


def fill(model, system, user, schema, num_ctx=8192, history=None, keep_alive="30m"):
    """請模型填一張固定格式的表（schema），不先思考，所以只要一兩秒。填出來的不合格式就回傳空的。"""
    d = json.load(_open("/api/chat", {"model": model, "stream": False, "think": False, "format": schema, "keep_alive": keep_alive,
                                      "messages": [{"role": "system", "content": system}] + list(history or []) + [{"role": "user", "content": user}],
                                      "options": {"temperature": 0, "num_ctx": num_ctx, "num_predict": 1500}}))
    try:
        out = json.loads((d.get("message") or {}).get("content") or "")
    except ValueError:
        return {}
    return out if isinstance(out, dict) else {}


def turn(model, messages, tools=None, num_ctx=8192, keep_alive="30m", should_stop=None):
    """帶著工具請模型說一次話。回傳它寫的字、想用哪些工具、花了多久。"""
    t0 = time.time()
    resp = _open("/api/chat", {"model": model, "stream": True, "keep_alive": keep_alive, "messages": messages, **({"tools": tools} if tools else {}),
                               "options": {"temperature": 0, "num_ctx": num_ctx, "num_predict": 3000}})
    text, thought, calls, end, stopped = [], [], [], {}, False
    for raw in resp:
        if should_stop and should_stop():
            stopped = True
            resp.close()
            break
        if not raw.strip():
            continue
        d = json.loads(raw)
        if d.get("error"):
            raise OllamaError("The model service reported an error: " + str(d["error"]))
        m = d.get("message") or {}
        text.append(m.get("content") or "")
        thought.append(m.get("thinking") or "")
        calls += m.get("tool_calls") or []
        if d.get("done"):
            end = d
    pairs = []
    for c in calls:
        f = c.get("function") or {}
        a = f.get("arguments")
        if isinstance(a, str):
            try:
                a = json.loads(a)
            except ValueError:
                a = {}
        pairs.append((str(f.get("name") or ""), a if isinstance(a, dict) else {}))
    used = end.get("prompt_eval_count") or 0
    return {"answer": "".join(text).strip(), "thought": "".join(thought), "calls": pairs, "raw_calls": calls, "stopped": stopped, "total": round(time.time() - t0, 2),
            "prompt_tokens": used, "answer_tokens": end.get("eval_count"), "truncated": bool(used and used >= num_ctx - 8)}


def chat_stream(model, system, user, num_ctx=8192, temperature=0, keep_alive="30m", history=None, should_stop=None, max_tokens=None, stop=None):
    """串流回答。逐一送出 ('token', 文字)，最後送出 ('done', 統計)。

    統計包含：第一個字花幾秒、每秒幾個字、讀了多少 token、有沒有被截斷的風險。
    """
    t0 = time.time()
    resp = _open("/api/chat", {"model": model, "stream": True, "keep_alive": keep_alive,
                               "messages": [{"role": "system", "content": system}] + list(history or []) + [{"role": "user", "content": user}],
                               "options": {"temperature": temperature, "num_ctx": num_ctx, **({"num_predict": max_tokens} if max_tokens else {}), **({"stop": stop} if stop else {})}})
    first, text, think, final, stopped = None, [], 0, {}, False
    for raw in resp:
        if should_stop and should_stop():      # 使用者按了停止：關掉連線，Ollama 就會停止產生
            stopped = True
            resp.close()
            break
        raw = raw.strip()
        if not raw:
            continue
        d = json.loads(raw)
        if d.get("error"):
            raise OllamaError("The model service reported an error: " + str(d["error"]))
        msg = d.get("message") or {}
        if msg.get("thinking"):
            think += len(msg["thinking"])
        piece = msg.get("content") or ""
        if piece:
            if first is None:
                first = time.time() - t0
            text.append(piece)
            yield ("token", piece)
        if d.get("done"):
            final = d
    total = time.time() - t0
    answer = "".join(text)
    words = len(answer.split())
    gen = max(1e-6, total - (first if first is not None else total))
    ns = 1e9
    yield ("done", {
        "answer": answer, "ttft": round(first, 2) if first is not None else None, "total": round(total, 2),
        "words": words, "words_per_s": round(words / gen, 1) if words else 0,
        "tokens_per_s": round(final.get("eval_count", 0) / (final.get("eval_duration", 0) / ns), 1) if final.get("eval_duration") else None,
        "prompt_tokens": final.get("prompt_eval_count"), "answer_tokens": final.get("eval_count"),
        "load_s": round(final.get("load_duration", 0) / ns, 2), "read_s": round(final.get("prompt_eval_duration", 0) / ns, 2),
        "thinking": think > 0, "num_ctx": num_ctx, "stopped": stopped,
        "truncated": bool(final.get("prompt_eval_count") and final["prompt_eval_count"] >= num_ctx - 8),
    })
