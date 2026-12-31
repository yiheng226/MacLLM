"""看得到的測試：（一）問「出了什麼狀況」時有沒有先講怎麼解決；（二）「答案不對」從送出、同意、到之後真的用上。

資料：兩份手冊＋ 4 張只有描述的圖。紅燈、橘燈那 5 題看過結果後改過做法，其餘沒拿來調整。回答模型 gemma4:e4b（會思考）、找資料 nomic-embed-text。
用法：python 修正與解法測試.py [結果檔.json]；系統要先用乾淨的資料在 8124 埠啟動（跑全部測試.sh 會處理）。
"""
import json, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8124"
SRC = Path(__file__).resolve().parent.parent
OUT = {"checks": [], "solve": [], "fix": []}
MODEL = "gemma4:e4b"
# 種類, 問題, 一定要講到的做法（正規表示式，全部都要有）
ALL6 = ["PX-3250", "PX-3400", "PX-3600", "PX-5800", "PX-6200", "PX-7100"]      # 手冊裡每一台都有自己的做法，一台都不能漏
SOLVE = [
    ("狀況", "E-05 came up on the screen. What does that mean?", [r"remove|take .*out", r"insert|put .*back"]),
    ("狀況", "What is the meaning of E-07 on my printer?", [r"off", r"30"]),
    ("狀況", "Why is my PX-6200 jammed?", [r"front door", r"rear door"]),
    ("狀況", "PX-7100 says Toner Low, what is going on?", [r"TN-710", r"slide|pull"]),
    ("狀況", "There are lines on the photos from my PX-3400. Why?", [r"head cleaning"]),
    ("沒說型號，要先問", "Why does the orange light keep flashing?", ALL6),
    ("沒說型號，要先問", "Why is the light on my printer red all the time?", ALL6),
    ("沒說型號，要先問", "There is a solid red light on the printer. What now?", ALL6),
    ("沒說型號，要先問", "My printer is blinking orange", ALL6),
    ("狀況", "The ADF does not beep when I put the paper in. Why?", [r"push|press|straighten"]),
    ("狀況", "Why do the corners of my originals get folded in the ADF?", [r"straighten"]),
    ("狀況", "Why are the scanned pages not coming out in a straight stack?", [r"adjust"]),
    ("沒說型號，要先問", "Lampu merah pada pencetak saya sentiasa menyala. Kenapa?", ALL6),
    ("狀況（馬來文）", "Kenapa pencetak PX-5800 saya tunjuk Toner Low?", [r"TN-580", r"kartrij|cartridge|toner"]),
    ("手冊沒寫做法", "E-09 shows on the display. What is wrong?", [r"memory"]),
    ("一般問題", "How many pages per minute does the PX-3250 print?", [r"\b20\b"]),
    ("一般問題", "Which toner does the PX-6200 use?", [r"TN-620"]),
    ("一般問題", "How long is the printer warranty?", [r"two|2"]),
    ("一般問題", "How do I change the sleep timer?", [r"settings", r"power"]),
    ("手冊沒有", "How much does the PX-3600 cost?", None),
]


def log(*a): print(*a, flush=True)
def chk(name, cond, extra=""):
    OUT["checks"].append({"name": name, "ok": bool(cond), "extra": str(extra)[:400]}); log(("✅ 通過  " if cond else "❌ 失敗  ") + name + ("" if cond else f"  ({extra})"))
def step(t): log(f"\n▶ {t}")
def ask(pg, text, new=True):
    pg.click("nav.tabs button:has-text('Ask')") if pg.locator("nav.tabs button").count() else None
    pg.wait_for_selector("#q")
    if new: pg.click("[data-act=newchat]")
    n = pg.evaluate("S.msgs.length")
    pg.fill("#q", text); pg.keyboard.press("Escape"); pg.keyboard.press("Enter")
    pg.wait_for_function(f"!S.busy && S.msgs.length>={n + 2} && !['streaming','searching'].includes(S.msgs.at(-1).state)", timeout=240000, polling=300)
    return last(pg)
def last(pg): return pg.evaluate("(()=>{const m=S.msgs.at(-1);return {state:m.state,text:m.text,stats:m.stats||{},which:m.which,cited:(m.sources||[]).filter(x=>x.cited).map(x=>x.doc+' p'+x.labels.join(','))}})()")
def login(pg, u):
    pg.goto(B); pg.wait_for_selector("[data-form=login]"); pg.fill("[name=username]", u); pg.fill("[name=password]", "Passw0rd!x"); pg.click("[data-act=submit]"); pg.wait_for_selector("#q")
def rec(name, q, m, ok, want):
    OUT["fix"].append({"name": name, "q": q, "want": want, "text": m["text"][:500], "used": bool(m["stats"].get("fixed")), "ok": bool(ok), "total": m["stats"].get("total")})
    log(f"   問：{q}\n   答：{m['text'][:200]!r}"); chk(name, ok, m["text"][:200])


with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", headless=False, slow_mo=120, args=["--window-size=1320,920", "--window-position=40,40"])
    pg = br.new_context(viewport={"width": 1300, "height": 820}).new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    step("設定管理員、模型，放入兩份手冊和 4 張說明圖")
    pg.goto(B); pg.wait_for_selector("[data-form=setup]")
    for k, v in (("username", "admin"), ("name", "Admin"), ("password", "Passw0rd!x")): pg.fill(f"[data-form=setup] [name={k}]", v)
    pg.click("[data-form=setup] [data-act=submit]"); pg.wait_for_selector("nav.tabs")
    s = pg.evaluate("async()=>(await (await fetch('/api/settings')).json()).settings")
    chk("第一次設定時自動選會思考的模型", s["chatModel"] == MODEL, s["chatModel"])
    pg.evaluate("""async m=>{ const s=(await (await fetch('/api/settings')).json()).settings; s.chatModel=m; s.embModel='nomic-embed-text:latest';
        await fetch('/api/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({settings:s})}); }""", MODEL)
    pg.click("nav.tabs button:has-text('Documents')")
    for f in ("Operating_Instructions.pdf", "出圖測試/Printex_Office_Printing_Guide.pdf"):
        pg.click("button:has-text('Add file')"); pg.set_input_files("#fileIn", str(SRC / f)); pg.click("[data-form=upload] [data-act=submit]")
        pg.wait_for_selector("[data-act=startproc]", timeout=60000); pg.wait_for_timeout(600); pg.click("[data-act=startproc]"); pg.wait_for_selector(".modal", state="detached")
    for g in json.load(open(SRC / "出圖測試" / "描述圖.json")):
        pg.click("button:has-text('Add file')"); pg.set_input_files("#fileIn", str(SRC / "出圖測試" / "圖片" / g["file"])); pg.fill("[data-form=upload] [name=cap]", g["cap"])
        pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector(".modal", state="detached")
    pg.wait_for_function("async()=>{const d=(await (await fetch('/api/docs')).json()).docs;return d.length===6&&d.every(x=>x.usable&&x.status==='ready')}", timeout=180000, polling=1000)
    pg.evaluate("async()=>{await fetch('/api/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:'bob',name:'Bob',password:'Passw0rd!x',role:'user'})})}")
    chk("6 份都處理完成", True)

    step(f"（一）先講怎麼解決：{len(SOLVE)} 題")
    for kind, q, need in SOLVE:
        m = ask(pg, q); t = m["text"]; low = t.lower()
        if need is None: ok = m["state"] == "notfound"
        elif kind.startswith("沒說型號"):
            got = sorted(re.sub(r"^(PX-\d+).*", r"\1", x) for x in (m["which"] or {}).get("models", [])); ok = m["state"] == "askmodel" and got == need
            t = "問是哪一台：" + "、".join(got) + ("" if ok else f"｜漏了：{sorted(set(need) - set(got))}｜{t}")
        else:
            ok = m["state"] == "done" and all(re.search(x, low, re.I) for x in need)
            if kind.startswith("狀況"):                                                                      # 有條列的步驟，而且步驟之前沒有先講原因（可以有「請照下面步驟」「PX-5800：」這種引言）
                pre = re.split(r"(?m)^\s*(?:\[\d+\]\s*)*(?:1\.|[*\-•])\s", t, maxsplit=1)
                ok = ok and len(pre) == 2 and not re.search(r"\b(means|cause|because|empty|overheat\w*|not recognised|habis|kosong)\b", pre[0], re.I)
        if kind == "一般問題" and "How do I" not in q: ok = ok and not re.match(r"\s*1\.", t)
        OUT["solve"].append({"kind": kind, "q": q, "ok": bool(ok), "text": t[:600], "state": m["state"], "more": m["stats"].get("more"), "ttft": m["stats"].get("ttft"), "total": m["stats"].get("total"), "cited": m["cited"]})
        log(f"   [{kind}] {q}\n      → {t[:260]!r}\n      {'✅' if ok else '❌'} {m['stats'].get('total')} 秒" + (f"，再找一次：{m['stats'].get('more')}" if m["stats"].get("more") else ""))

    step("點了型號之後，只給那一台的做法")
    HOW = {**{x: r"front cover" for x in ALL6[:3]}, "PX-5800": "TN-580", "PX-6200": "TN-620", "PX-7100": "TN-710"}
    JAM = {**{x: r"rear access cover" for x in ALL6[:3]}, **{x: r"front door" for x in ALL6[3:]}}
    def after(name, want, m, only):
        others = [x for x in ALL6 if x != only and x in m["text"]]
        ok = m["state"] == "done" and re.search(want, m["text"], re.I) and not others
        OUT.setdefault("pick", []).append({"name": name, "want": want, "text": m["text"][:900], "ok": bool(ok), "total": m["stats"].get("total")}); log(f"   → {m['text'][:200]!r}  {m['stats'].get('total')} 秒"); chk(name, ok, f"{m['state']} 提到別台：{others}｜{m['text'][:200]}")
    for light, q, how in (("紅燈", "Why is the light on my printer red all the time?", HOW), ("橘燈", "Why does the orange light keep flashing?", JAM)):
        ask(pg, q)
        for x in (ALL6 if light == "紅燈" else ["PX-3250", "PX-7100"]):
            n = pg.evaluate("S.msgs.length"); btn = pg.locator(f"[data-act=pickmodel][data-label^='{x}']")
            if not btn.count(): chk(f"{light}：有 {x} 可以點", False); continue
            btn.first.click(); pg.wait_for_function(f"!S.busy && S.msgs.length>={n + 2} && S.msgs.at(-1).id", timeout=240000, polling=300)
            after(f"{light} → 點 {x}", how[x], last(pg), x)
    pg.locator("[data-act=fixopen]").last.click(); chk("這時按「答案不對」，帶入的是完整問題加型號", pg.input_value("#fixq").startswith("Why does the orange light keep flashing? (PX-7100"), pg.input_value("#fixq")); pg.click(".modal [data-act=closemodal]")
    ask(pg, "The red light stays on. What is wrong?"); after("紅燈 → 自己打字「It is the PX-6200」", "TN-620", ask(pg, "It is the PX-6200", new=False), "PX-6200")
    ask(pg, "How fast does the PX-5800 print?"); m = ask(pg, "The red light on it stays on. Why?", new=False); after("前面已經講過 PX-5800，就不再問是哪一台", "TN-580", m, "PX-5800")

    step("（二）一般使用者按「答案不對」")
    c2 = br.new_context(viewport={"width": 1300, "height": 820}); u = c2.new_page(); u.on("pageerror", lambda e: errs.append("bob: " + str(e))); login(u, "bob")
    Q = "How long should I wait before I touch the fuser of the PX-5800?"
    m = ask(u, Q); rec("修正前：照手冊回答 10 分鐘", Q, m, re.search(r"\bten\b|\b10\b", m["text"], re.I), "10 分鐘")
    u.locator("[data-act=fixopen]").last.click(); u.wait_for_timeout(700)
    chk("問題自動帶入", u.input_value("#fixq") == Q)
    u.fill("#fixa", "Wait 25 minutes, then touch the fuser only with gloves."); u.click("[data-act=fixfind]"); u.wait_for_selector(".fixgrid", timeout=60000)
    opts = u.evaluate("S.modal.opts.map(o=>[o.doc,o.labels.join(',')])"); i = next((k for k, o in enumerate(opts) if "Printex" in o[0] and "6" in o[1].split(",")), None)
    chk("列出的幾段裡有正確的那一段（第 6 頁）", i is not None, opts); OUT["options"] = opts
    chk("還沒選之前不能送", u.locator("#fixsend").is_disabled())
    u.click(f".fixopt[data-i='{i or 0}']"); u.wait_for_timeout(1500); chk("右邊顯示那一頁，那一段框起來", u.locator("#fixview .hl").count() == 1)
    u.click("#fixsend"); u.wait_for_selector(".modal", state="detached"); chk("送出後說要等管理員同意", "administrator" in u.locator(".fx-toast").inner_text())
    m = ask(u, Q); rec("還沒同意：不會用到", Q, m, not re.search(r"\b25\b", m["text"]), "不能出現 25")
    chk("一般使用者看不到、也不能同意修正", u.evaluate("async()=>[(await fetch('/api/fixes')).status,(await fetch('/api/fixes/1/approve',{method:'POST'})).status]") == [403, 403])

    step("管理員在設定頁看過、同意")
    pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector("#fixcard li"); pg.locator("#fixcard").scroll_into_view_if_needed(); pg.wait_for_timeout(800)
    chk("清單顯示 1 筆等待中", "1 waiting" in pg.locator("#fixcard h2").inner_text())
    pg.click("[data-act=fixedit]"); pg.wait_for_timeout(1200); chk("可以打開看是哪一頁哪一段", pg.locator("#fixview .hl").count() == 1); pg.click(".modal [data-act=closemodal]")
    pg.click("[data-act=fixagree]"); pg.wait_for_timeout(800); chk("同意後變成使用中", pg.locator("#fixcard .badge.ok").count() == 1)
    for k in range(5):
        m = ask(u, Q); rec(f"同意後：同一題用修正的答案（第 {k + 1} 次）", Q, m, re.search(r"\b25\b", m["text"]) and m["cited"], "25 分鐘、有出處")
    for q in ("When is it safe to touch the fuser on the PX-5800?", "PX-5800 fuser is hot, how many minutes until I can touch it?"):
        m = ask(u, q); rec("換句話問也用得到", q, m, re.search(r"\b25\b", m["text"]), "25 分鐘")
    for q in ("How long should I wait before I touch the fuser of the PX-6200?", "How long should I wait before I touch the fuser of the PX-7100?"):
        m = ask(u, q); rec("別的型號不能套用", q, m, not re.search(r"\b25\b", m["text"]) and re.search(r"\bten\b|\b10\b", m["text"], re.I), "10 分鐘")
    q = "How many pages does the TN-580 print?"; m = ask(u, q); rec("不相干的題目不受影響", q, m, "12000" in m["text"].replace(",", "") and "25 min" not in m["text"], "12000 頁")

    step("選項都不對：自己選文件、填頁數、在頁面上框出那一段（管理員，直接生效）")
    Q2 = "What should I do with thin originals in the output tray?"; m = ask(pg, Q2); pg.locator("[data-act=fixopen]").last.click()
    pg.fill("#fixa", "Set the original output tray to horizontal, and load at most 5 thin originals."); pg.click("[data-act=fixfind]"); pg.wait_for_selector(".fixgrid", timeout=60000)
    pg.click(".fixopt[data-i='-1']"); pg.fill("#fixdocfind", "operating"); pg.click("[data-act=fixdoc]"); pg.wait_for_selector("#fixdraw img")
    pg.fill("#fixpage", "14"); pg.keyboard.press("Tab"); pg.wait_for_timeout(1500); chk("填印在頁面上的頁碼 14，跳到第 3 頁", pg.evaluate("S.modal.man.page") == 3, pg.evaluate("S.modal.man.page"))
    pg.evaluate("document.getElementById('fixview').scrollTop=0"); bx = pg.locator("#fixdraw").bounding_box()
    x, y, w, h = bx["x"], bx["y"], bx["width"], bx["height"]; vis = pg.evaluate("(()=>{const r=document.getElementById('fixview').getBoundingClientRect(),f=document.querySelector('.fixfoot').getBoundingClientRect();return Math.min(r.bottom,f.top)})()")
    pg.mouse.move(x + w * .05, y + h * .05); pg.mouse.down(); pg.mouse.move(x + w * .95, min(y + h * .3, vis - 10), steps=15); pg.mouse.up(); pg.wait_for_timeout(1000)
    chk("框得出來", pg.locator("#fixdraw .hl").count() == 1); pg.click("#fixsend"); pg.wait_for_selector(".modal", state="detached"); chk("管理員的修正直接生效", "Saved" in pg.locator(".fx-toast").inner_text())
    m = ask(pg, Q2); rec("用自己框的那一段回答", Q2, m, re.search(r"\b5\b|five", m["text"]) and any("p14" in c for c in m["cited"]), "最多 5 張、出處第 14 頁")
    pg.locator(".msg.bot").last.locator(".srcs li button").first.click(); pg.wait_for_timeout(2000); chk("點出處，右邊顯示自己框的位置", pg.locator(".src .hl").count() >= 1)

    step("改、刪、權限、文件被刪")
    pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector("#fixcard li"); row = pg.locator("#fixcard li", has_text="PX-5800"); row.locator("[data-act=fixedit]").click()
    pg.fill("#fixa", "Wait 40 minutes, then touch the fuser only with gloves."); pg.click("#fixsend"); pg.wait_for_selector(".modal", state="detached")
    m = ask(u, Q); rec("管理員改過之後用新的內容", Q, m, re.search(r"\b40\b", m["text"]) and not re.search(r"\b25\b", m["text"]), "40 分鐘")
    ids = {d["name"]: d["id"] for d in pg.evaluate("async()=>(await (await fetch('/api/docs')).json()).docs")}; gid = ids["Printex_Office_Printing_Guide.pdf"]
    pg.evaluate("""async d=>{ for(const n of ['root','d:'+d]) await fetch('/api/access/bob/toggle',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({node:n})}); }""", ids["Operating_Instructions.pdf"])
    u.reload(); u.wait_for_selector("#q"); st = u.evaluate(f"async()=>[(await fetch('/api/fix/doc/{gid}')).status,(await fetch('/api/fix/doc/{gid}/page/6.png',{{cache:'no-store'}})).status]"); chk("沒有權限的文件，整頁和頁數都打不開", st == [404, 404], st)
    m = ask(u, Q); rec("沒有權限的人拿不到那份文件的修正", Q, m, not re.search(r"\b40\b", m["text"]), "不能出現 40")
    pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector("#fixcard li"); pg.locator("#fixcard li", has_text="PX-5800").locator("[data-act=fixdel]").click(); pg.click("[data-act=fixdelok]"); pg.wait_for_selector(".modal", state="detached")
    m = ask(pg, Q); rec("刪掉修正後，回到照手冊回答", Q, m, not re.search(r"\b40\b", m["text"]) and re.search(r"\bten\b|\b10\b", m["text"], re.I), "10 分鐘")
    pg.evaluate(f"async()=>fetch('/api/docs/{ids['Operating_Instructions.pdf']}',{{method:'DELETE'}})"); pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector("#fixcard li"); chk("文件刪除後，清單說明已不再使用", "has been removed" in pg.locator("#fixcard").inner_text())
    m = ask(pg, Q2); chk("文件刪除後問同一題不會出錯，也不會用到", m["state"] in ("done", "notfound", "askmodel") and not re.search(r"\b5\b|five", m["text"]), m["text"])
    pg.click(".lang [data-l=ms]"); pg.wait_for_timeout(800); chk("按鈕有馬來文", pg.locator("[data-act=fixopen]").first.inner_text() == "Jawapan salah")
    chk("畫面沒有程式錯誤", not errs, errs[:3]); pg.wait_for_timeout(2500); br.close()

n = [r for r in OUT["solve"]]; log(f"\n先講解決方法：{sum(r['ok'] for r in n)}/{len(n)}；修正：{sum(r['ok'] for r in OUT['fix'])}/{len(OUT['fix'])}；檢查：{sum(c['ok'] for c in OUT['checks'])}/{len(OUT['checks'])}")
json.dump(OUT, open(sys.argv[1] if len(sys.argv) > 1 else "/tmp/macllm_fix.json", "w"), ensure_ascii=False, indent=1)
