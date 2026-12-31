"""不開畫面的快速試驗：放進幾本手冊，一題一題問，印出模型查了什麼、答了什麼。
用法：python 試查.py 模型 題目.json 手冊1.pdf 手冊2.pdf …（資料放在環境變數 MACLLM_DATA 指的地方）"""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "正式版"))
from app import agent, chat, db, docs
model, qs, files = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3:]
db.save_settings({"chatModel": model, "embModel": "nomic-embed-text:latest"})
have = {d["name"] for d in db.q("SELECT name FROM docs")}
for f in files:
    n = Path(f).name
    if n not in have:
        t = time.time(); a = docs.analyse(Path(f).read_bytes(), n); docs.commit_pdf(a["token"], a["preselect"], background=False); print("放進", n, round(time.time() - t), "秒", flush=True)
docs.rebuild_index()
user = db.one("SELECT * FROM users WHERE id = 1") or {"id": db.ex("INSERT INTO users(username, name, role) VALUES('t', 't', 'admin')"), "role": "admin"}
s, out = db.settings(), []
for x in qs:
    for ev in agent.run(user, x["q"], s):
        if ev["type"] == "look":
            print("   ·", ev["tool"], repr(ev["what"]), ev["manual"], ev["n"], flush=True)
        else:
            end = ev
    a = end["asked"]["question"] + " " + str(end["asked"]["options"]) if end["asked"] else end["final"]["answer"]
    ok = all(any(w.lower() in a.lower().replace(",", "") for w in (g if isinstance(g, list) else [g])) for g in x.get("has", [])) and not any(w.lower() in a.lower() for w in x.get("not", []))
    out.append({**x, "a": a, "ok": ok, "s": end["total"], "steps": end["steps"], "blocked": end["final"].get("blocked"), "tok": end["final"].get("prompt_tokens")})
    print("✅" if ok else "❌", x["q"], f"（{end['total']} 秒，查 {len(end['steps'])} 次）\n     ", a.replace("\n", "\n      "), flush=True)
json.dump(out, open(sys.argv[2].replace(".json", f"_{model.replace(':', '-')}.json"), "w"), ensure_ascii=False, indent=1)
print("對", sum(x["ok"] for x in out), "/", len(out), "中間值", sorted(x["s"] for x in out)[len(out) // 2], "秒")
