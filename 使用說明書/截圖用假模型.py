# 說明書截圖用的假模型：回答照抄第一段的第一句、出題照頁面寫一題。只在容器裡用。
import json, hashlib, math, re, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
STOP = set("the a an of to and or in on for is are do does how what which i my it this that can with be you your me we new".split())
def stem(w): return re.sub(r"(ing|es|s)$", "", w) if len(w) > 4 else w
SYN = {"red": "magenta", "blue": "cyan", "toner": "toner", "ink": "ink", "cartridge": "cartridge"}
def vec(t):
    v = [0.0] * 512
    t = t.lower().replace("search_query: ", "").replace("search_document: ", "")
    ws = [stem(w) for w in re.findall(r"[a-z0-9-]+", t) if w not in STOP]
    for w in ws:
        v[int(hashlib.md5(SYN.get(w, w).encode()).hexdigest(), 16) % 512] += 1
    v[0] += 1.2                                    # 共同的底，讓分數落在 0.5～0.9
    n = math.sqrt(sum(x * x for x in v)) or 1; return [x / n for x in v]
def first_sentence(ex):
    m = re.search(r"\[1\][^\n]*\n(.*?)(?:\n\[2\]|\Z)", ex, re.S)
    raw = (m.group(1) if m else ex).splitlines()
    raw = [l for l in raw if not re.match(r"^(Brand|Model|Group|Category|Item name|Item code|Weight|Unit|Color|Link|URL):", l.strip())] or raw
    body = " ".join(" ".join(raw).split())
    s = re.split(r"(?<=[.!?])\s", body)
    return (s[0] if s else body)[:220]
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def j(self, o):
        b = json.dumps(o).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path == "/api/version": self.j({"version": "0.12.0"})
        else: self.j({"models": [{"name": "gemma4:e2b", "size": 4600000000}, {"name": "gemma4:e4b", "size": 6600000000}, {"name": "nomic-embed-text:latest", "size": 274302450}]})
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show": return self.j({"capabilities": ["completion", "thinking"]})
        if self.path == "/api/embed": return self.j({"embeddings": [vec(t) for t in b["input"]]})
        sysm = b["messages"][0]["content"]; u = b["messages"][-1]["content"]
        if b.get("format"):            # 填表：只有「red light」那一題當成狀況題，用來拍「先問是哪一台」
            how = {"PX-3250": "open the front cover and wait until the carriage stops", "PX-3400": "open the front cover and wait until the carriage stops", "PX-3600": "open the front cover and wait until the carriage stops",
                   "PX-5800": "Open the front door, pull the toner cartridge out by its handle", "PX-6200": "Open the front door, pull the toner cartridge out by its handle", "PX-7100": "Open the front door, pull the toner cartridge out by its handle"}
            red = "red light" in u.lower().split("question:")[-1]
            o = {"excerpts": [{"n": 1, "models": [{"model": k, "how": v} for k, v in how.items()]}]} if "excerpts" in b["format"]["properties"] else {"problem": red, "model": "", "wrong": "ink or toner is empty", "repair": "Replace ink or toner cartridge"}
            return self.j({"message": {"content": json.dumps(o)}})
        if "Write ONE question" in u:
            page = u.split("Page:")[-1]
            QS = [("Sleep Timer", "How do I change how long the printer waits before it goes to sleep?"), ("Firmware", "How do I update the printer firmware?"),
                  ("E-01", "What does error code E-03 mean?"), ("operating temperature", "What room temperature can the printers work in?"),
                  ("PX-3250 is", "How many pages per minute does the PX-3250 print?"), ("PX-3400 is", "What kind of paper does the PX-3400 photo printer take?"),
                  ("PX-3600 is", "Can the PX-3600 print A3 posters?"), ("PX-5800 is", "Which toner does the PX-5800 use?"), ("PX-6200 is", "How fast is the PX-6200?"),
                  ("PX-7100 is", "How many pages per minute does the PX-7100 print?"), ("NS-8 is", "How many ports does the NS-8 switch have?"),
                  ("NS-16 is", "How do I connect a printer to the NS-16 switch?"), ("two year warranty", "Are ink cartridges covered by the warranty?")]
            ans = next((q for k, q in QS if k in page), "What does the manual say about setting up the printer?")
        elif "would NOT answer" in u:
            n = int(re.search(r"Write (\d+)", u).group(1))
            ans = "\n".join(["How much does this printer cost?", "How long is the warranty?", "Where can I buy it?", "When will the next model come out?"][:n])
        elif "Excerpts:" in u:
            ex = u.split("Excerpts:")[1].split("Question:")[0]; q = u.split("Question:")[-1].lower()
            if any(w in q for w in ("unicorn", "opening hours", "office open", "warranty", "driver", "cost", "price", "buy", "next model")) and "covered" not in q:
                ans = "Not found in the manual."
            else:
                ans = first_sentence(ex).rstrip(".") + ". [1]"
        else:
            ans = "ok"
        self.send_response(200); self.send_header("Content-Type", "application/x-ndjson"); self.end_headers()
        time.sleep(0.6 if "Excerpts:" in u else 0)
        for w in ans.split(" "):
            time.sleep(0.03 if "Excerpts:" in u else 0)
            self.wfile.write((json.dumps({"message": {"content": w + " "}}) + "\n").encode())
        self.wfile.write((json.dumps({"done": True, "eval_count": 40, "eval_duration": 1e9, "prompt_eval_count": 900}) + "\n").encode())
ThreadingHTTPServer(("127.0.0.1", 11998), H).serve_forever()
