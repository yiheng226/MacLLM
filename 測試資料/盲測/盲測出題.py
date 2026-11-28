"""盲測出題：請另一個模型（gemma4）照每張圖、每個連結的描述，用客人的口吻出題。
這批題目只拿來打分數，不拿來調整程式，才知道換一批沒看過的問題時準不準（避免 overfit）。
出一次就存檔（盲測題目.json），之後每次測試都用同一批，分數才能比較。
用法：python 盲測出題.py   （在裝了 Ollama 和 gemma4:e4b 的 Mac 上跑）
"""
import json, re, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "出圖測試"
MODEL = "gemma4:e4b"
ITEMS = json.load(open(SRC / "品項.json"))
GUIDES = json.load(open(SRC / "描述圖.json"))
LINKS = json.load(open(SRC / "連結.json"))


def chat(system, user):
    body = {"model": MODEL, "stream": False, "options": {"temperature": 0.8, "seed": 7},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    r = urllib.request.urlopen(urllib.request.Request("http://localhost:11434/api/chat", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}), timeout=600)
    return json.load(r)["message"]["content"]


def lines(text, n):
    out = [re.sub(r"^\s*(\d+[.)]|[-*•])\s*", "", l).strip().strip('"') for l in text.splitlines()]
    return [l for l in out if len(l) > 8 and l.endswith("?")][:n]


SYS = ("You write realistic questions that office staff or customers type into a help chat. Write in English, short and casual, the way real people type. "
       "Output one question per line, nothing else.")
out = []
for it in ITEMS:
    desc = "; ".join(f"{k}: {it[k]}" for k in ("brand", "model", "category", "item_name", "color") if it.get(k)) + "; description: " + it["cap"]
    if it.get("model"):
        a = lines(chat(SYS, f"A product picture shows this item: {desc}\nWrite 2 different questions where seeing this picture would help. "
                            f"Each question must mention the model number {it['model']} exactly."), 2)
        b = lines(chat(SYS, f"A product picture shows this item: {desc}\nWrite 2 different questions where seeing this picture would help. "
                            "Do NOT mention any model number or code. Describe the item in your own everyday words instead."), 2)
        out += [{"kind": "產品（有講型號）", "target": it["file"], "q": q} for q in a] + [{"kind": "產品（沒講型號）", "target": it["file"], "q": q} for q in b]
    else:
        b = lines(chat(SYS, f"A picture shows: {it['cap']}\nWrite 2 different questions where seeing this picture would help. Use your own everyday words, not the same wording."), 2)
        out += [{"kind": "只有描述的圖", "target": it["file"], "q": q} for q in b]
    print(it["file"], flush=True)
for g in GUIDES:
    b = lines(chat(SYS, f"A picture shows: {g['cap']}\nWrite 2 different questions where seeing this picture would help. Use your own everyday words, not the same wording."), 2)
    out += [{"kind": "只有描述的圖", "target": g["file"], "q": q} for q in b]
    print(g["file"], flush=True)
for ln in LINKS:
    b = lines(chat(SYS, f"A web page in the company database: {ln['cap']}\nWrite 2 different questions where someone would need this page. Use your own everyday words, not the same wording."), 2)
    out += [{"kind": "連結", "target": ln["cap"], "q": q} for q in b]
    print(ln["url"], flush=True)
u = lines(chat(SYS, "Write 15 different questions office staff might ask a help chat that have nothing to do with printers, ink, toner, network switches, drivers, "
                    "warranty, prices, orders or service contacts. For example about holidays, the coffee machine, meeting rooms or email passwords."), 15)
out += [{"kind": "不相干", "target": None, "q": q} for q in u]
for i, x in enumerate(out, start=1):
    x["no"] = i
json.dump(out, open(HERE / "盲測題目.json", "w"), ensure_ascii=False, indent=1)
print(len(out), "questions")
