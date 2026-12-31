"""開著畫面測：讓 AI 自己查手冊。用五本影印機手冊＋一本洗衣機手冊（確認換別種手冊也不會壞）。
用法：python 自己查測試.py 手冊資料夾 結果檔.json 截圖資料夾 模型1 [模型2 …]；系統要先用乾淨的資料在 8124 埠啟動。
題目.json 裡 new 是 true 的，沒有拿來調整過做法。
"""
import json, os, re, sys, statistics
from pathlib import Path
from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8124"
M, RES, SHOT, MODELS = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), sys.argv[4:]
SHOT.mkdir(parents=True, exist_ok=True)
QS = json.load(open(Path(__file__).with_name("題目.json")))
OUT = {"runs": {}, "checks": []}
def log(*a): print(*a, flush=True)
def save(): json.dump(OUT, open(RES, "w"), ensure_ascii=False, indent=1)
def chk(name, ok, extra=""):
    OUT["checks"].append({"name": name, "ok": bool(ok), "extra": str(extra)[:600]}); log(("✅ " if ok else "❌ ") + name + ("" if ok else f"（{str(extra)[:300]}）")); save()
def last(pg): return pg.evaluate("(()=>{const m=S.msgs.at(-1);return {state:m.state,text:m.text,stats:m.stats||{},which:m.which,src:(m.sources||[]).map(x=>x.doc+' p'+x.labels.join(','))}})()")
def ask(pg, text, new=True):
    pg.wait_for_selector("#q")
    if new: pg.click("[data-act=newchat]")
    n = pg.evaluate("S.msgs.length"); pg.fill("#q", text); pg.keyboard.press("Escape"); pg.keyboard.press("Enter")
    pg.wait_for_function(f"!S.busy && S.msgs.length>={n + 2} && !['streaming','searching'].includes(S.msgs.at(-1).state)", timeout=300000, polling=300)
    return last(pg)
def full(m): return m["text"] + (" " + " / ".join(m["which"]["models"]) if m["which"] else "") + ("｜畫面另外寫：No manual here mentions " + ", ".join(m["stats"]["gone"]) if m["state"] == "notfound" and m["stats"].get("gone") else "")
def right(x, m):
    """有 ask 的題目：要反問，按鈕剛好是那幾台（不能少、不能有不是機器的東西）。沒有 ask 的：不能反問，要直接回答。"""
    if x.get("ask") or m["state"] == "askmodel":
        got = [re.sub(r"[^a-z0-9]", "", o.lower()) for o in (m["which"] or {}).get("models", [])]; want = [w.lower() for w in x.get("ask", [])]
        return m["state"] == "askmodel" and len(want) > 0 and len(got) == len(want) and all(sum(w in o for o in got) == 1 for w in want)
    t = full(m).lower().replace(",", "")
    return all(any(w.lower() in t for w in (g if isinstance(g, list) else [g])) for g in x["has"]) and not any(w.lower() in t for w in x.get("not", []))
def model(pg, name): pg.evaluate("""async m=>{const s=(await (await fetch('/api/settings')).json()).settings; s.chatModel=m; s.embModel='nomic-embed-text:latest'; await fetch('/api/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({settings:s})})}""", name)

with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", headless=False, slow_mo=60, args=["--window-size=1320,920", "--window-position=40,40"])
    pg = br.new_context(viewport={"width": 1300, "height": 820}).new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B); pg.wait_for_selector("[data-form=setup]")
    for k, v in (("username", "admin"), ("name", "Admin"), ("password", "Passw0rd!x")): pg.fill(f"[data-form=setup] [name={k}]", v)
    pg.click("[data-form=setup] [data-act=submit]"); pg.wait_for_selector("nav.tabs")
    chk("第一次設定自動選到會用工具、會思考、最準的模型（e4b）", pg.evaluate("async()=>(await (await fetch('/api/settings')).json()).settings.chatModel") == "gemma4:e4b")
    model(pg, MODELS[0]); pg.click("nav.tabs button:has-text('Documents')")
    files = sorted(M.glob("*.pdf"), key=lambda f: f.stat().st_size)
    for f in files:
        pg.click("button:has-text('Add file')"); pg.set_input_files("#fileIn", str(f)); pg.click("[data-form=upload] [data-act=submit]")
        pg.wait_for_selector("[data-act=startproc]", timeout=240000); pg.wait_for_timeout(400); pg.click("[data-act=startproc]"); pg.wait_for_selector(".modal", state="detached", timeout=60000); log("放進", f.name)
    pg.wait_for_function(f"async()=>{{const d=(await (await fetch('/api/docs')).json()).docs;return d.length==={len(files)}&&d.every(x=>x.usable&&x.status==='ready')}}", timeout=600000, polling=2000)
    chk(f"{len(files)} 本手冊都處理完成（包含以前會被當成掃描檔拒收的三本）", True); pg.wait_for_timeout(500); pg.screenshot(path=str(SHOT / "手冊.png"))
    pg.click("nav.tabs button:has-text('Ask')")
    for md in MODELS:
        model(pg, md); rows = OUT["runs"][md] = []; log(f"\n===== {md} =====")
        for i, x in enumerate([y for y in QS if not os.environ.get("ONLY") or y["t"] in os.environ["ONLY"].split(",")]):     # ONLY=要問哪一台,用號碼查機器：只測這幾類
            m = ask(pg, x["q"]); ok = right(x, m)
            rows.append({**x, "ok": ok, "text": full(m), "state": m["state"], "src": m["src"], "s": m["stats"].get("total"), "looks": m["stats"].get("looks"), "steps": m["stats"].get("steps"), "blocked": m["stats"].get("blocked")})
            log(f"{'✅' if ok else '❌'} {x['q']}（{m['stats'].get('total')} 秒，查 {m['stats'].get('looks')} 次，{m['state']}）\n     {full(m)[:420]!r}\n     出處 {m['src'][:4]}"); save()
            pg.screenshot(path=str(SHOT / f"{md.replace(':', '-')}_{i + 1:02d}.png"))
        for tag, sel in (("調整時看過的題目", False), ("沒拿來調整過的題目", True)):
            r = [y for y in rows if y["new"] == sel]; log(f"{md} {tag}：{sum(y['ok'] for y in r)}／{len(r)}")
        log(f"{md} 整題秒數中間值 {statistics.median(y['s'] for y in rows)}，最久 {max(y['s'] for y in rows)}")

    for md in MODELS:
        TAG = md + "｜"; model(pg, md); log(f"\n===== 其他動作 {md} =====")
        pg.evaluate("""async()=>{for(const f of (await (await fetch('/api/fixes')).json()).fixes||[]) await fetch('/api/fixes/'+f.id,{method:'DELETE'})}""")
        assert pg.evaluate("async()=>((await (await fetch('/api/fixes')).json()).fixes||[]).length") == 0, "上一個模型送出的修正沒清掉"
        m = ask(pg, "transfer belt unit part number"); chk(TAG + "沒說哪一台：會反問，按鈕剛好是有這個零件的四台", right({"ask": ["C361i", "308e", "BP30C25", "C6004"]}, m), full(m)); pg.screenshot(path=str(SHOT / "反問.png"))
        b = pg.locator("[data-act=pickmodel]", has_text="308e")
        if b.count():
            b.first.click(); pg.wait_for_function("!S.busy && S.msgs.length>=4 && S.msgs.at(-1).id", timeout=300000, polling=300); m = last(pg); pg.screenshot(path=str(SHOT / "反問後.png"))
            chk(TAG + "按 308e：給 308e 的號碼，不是別台的", "AA6VR70111" in m["text"] and "AA2JR73700" not in m["text"], full(m))
        else: chk(TAG + "按 308e：給 308e 的號碼，不是別台的", False, "沒有 308e 的按鈕")
        ask(pg, "What is the part number of the fusing unit 230V for the bizhub C361i?"); m = ask(pg, "And for the 308e?", new=False); chk(TAG + "接著問「那 308e 呢」", "AA6UR70500" in m["text"], m["text"]); pg.screenshot(path=str(SHOT / "追問.png"))
        m = ask(pg, "How to fix error code F6-30?")
        if pg.locator(".srcs [data-act=open]").count():
            pg.locator(".srcs [data-act=open]").first.click(); pg.wait_for_selector("aside.src .hl"); pg.wait_for_timeout(1500); pg.screenshot(path=str(SHOT / "出處.png"))
            h = pg.evaluate("document.querySelector('aside.src .hl').getBoundingClientRect().height/document.querySelector('.pagesheet').getBoundingClientRect().height"); chk(TAG + "點出處：框的是那一小段，不是整頁", h < .5, h)
        else: chk(TAG + "回答有出處可以點", False, m)
        Q = "Which tool do I need to remove the fusing unit of the BP-30C25?"; ask(pg, Q); pg.locator("[data-act=fixopen]").last.click(); pg.wait_for_timeout(600)
        pg.fill("#fixa", "Use the long PH2 screwdriver, tool number 7781."); pg.click("[data-act=fixfind]"); pg.wait_for_selector(".fixgrid", timeout=60000); pg.click(".fixopt[data-i='0']"); pg.wait_for_timeout(800); pg.click("#fixsend"); pg.wait_for_selector(".modal", state="detached")
        m = ask(pg, Q); chk(TAG + "答錯修正後，同一題用修正的答案", "7781" in m["text"], m["text"])
        m = ask(pg, "Which tool do I need to remove the drum of the washing machine?"); chk(TAG + "修正不會被套到別的產品", "7781" not in m["text"], m["text"])
    pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector(".setcard"); pg.wait_for_timeout(600); pg.screenshot(path=str(SHOT / "設定.png")); chk("設定頁沒有錯誤訊息", not pg.locator("p.err").count(), pg.locator("p.err").all_inner_texts())
    chk("整個過程網頁沒有出錯", not errs, errs); save(); log("ALLDONE"); br.close()
