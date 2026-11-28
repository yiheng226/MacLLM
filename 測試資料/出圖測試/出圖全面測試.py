"""看得到的全面測試：多型號資料下的出圖（明確才出、不明確就問）、一來一回的對話、一次匯入、型號重複、權限、改資料、舊對話、關閉出圖、推薦問題（含管理）。

用法：python 出圖全面測試.py [結果檔.json]

在 Mac 上用乾淨的資料執行，Chrome 視窗會打開，每一步都看得到。
結果寫到參數給的檔案（跑全部測試.sh 會放在 測試報告/結果/ 裡）。
"""
import json, os, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8124"
HERE = Path(__file__).resolve().parent
APP = HERE.parent.parent / "正式版"
ITEMS = json.load(open(HERE / "品項.json"))
QS = json.load(open(HERE / "題目.json"))
DIA = json.load(open(HERE / "對話.json"))
OUT = {"single": {}, "dialogues": [], "perm": [], "misc": [], "suggest": [], "sweep": [], "imports": [], "checks": []}
IMPORT_EXPECT = json.load(open(HERE / "匯入_預期.json"))


def log(*a):
    print(*a, flush=True)


def chk(name, cond, extra=""):
    OUT["checks"].append({"name": name, "ok": bool(cond), "extra": str(extra)[:300]})
    log(("✅ 通過  " if cond else "❌ 失敗  ") + name + ("" if cond else f"  ({extra})"))
    return bool(cond)


def step(t):
    log(f"\n▶ {t}")


def wait_answer(pg, before):
    pg.wait_for_function(f"!S.busy && S.msgs.length>={before + 2} && !['streaming','searching'].includes(S.msgs[S.msgs.length-1].state)", timeout=180000, polling=300)
    return pg.evaluate("""(()=>{const m=S.msgs[S.msgs.length-1]; return {state:m.state, text:(m.text||'').slice(0,200), items:(m.items||[]).map(x=>x.doc), choices:(m.choices||[]).map(x=>x.doc), stats:m.stats||{}}})()""")


def say(pg, text):
    before = pg.evaluate("S.msgs.length")
    pg.click("#q"); pg.keyboard.type(text, delay=4); pg.wait_for_timeout(150); pg.keyboard.press("Escape"); pg.keyboard.press("Enter")
    return wait_answer(pg, before)


def click_choice(pg, doc):
    before = pg.evaluate("S.msgs.length")
    cid = pg.evaluate(f"(()=>{{const m=S.msgs[S.msgs.length-1]; const c=(m.choices||[]).find(x=>x.doc==={json.dumps(doc)}); return c?c.cid:null}})()")
    if cid is None:
        return None
    pg.locator(f".msg.bot >> nth=-1").locator(f".chbtn[data-cid='{cid}']").click()
    return wait_answer(pg, before)


def decision(m):
    return "show" if m["items"] else "ask" if m["choices"] else "none"


def judge(m, expect, targets):
    d = decision(m); T = set(targets)
    if d != expect:
        return False
    if d == "show":
        return set(m["items"]) == T
    if d == "ask":
        return len(m["choices"]) >= 2 and set(m["choices"]) <= T
    return True


def short(m):
    return {"state": m["state"], "items": [x[:-4] for x in m["items"]], "choices": [x[:-4] for x in m["choices"]], "ttft": m["stats"].get("ttft"),
            "total": m["stats"].get("total"), "items_s": m["stats"].get("items_s"), "answer": m["text"][:120]}


def single_run(pg, label):
    rows = []
    for x in QS:
        pg.click("[data-act=newchat]")
        m = say(pg, x["q"]); ok = judge(m, x["expect"], x["targets"])
        rows.append({"no": x["no"], "kind": x["kind"], "q": x["q"], "expect": x["expect"], "targets": [t[:-4] for t in x["targets"]], "got": decision(m), "ok": ok, **short(m)})
        log(f"   [{label}] {x['no']:>2}. {x['q']}\n        應：{x['expect']} {', '.join(t[:-4] for t in x['targets']) or ''}｜實際：{decision(m)} "
            f"{', '.join(i[:-4] for i in (m['items'] or m['choices'])) or ''}  {'✅' if ok else '❌'}")
        pg.wait_for_timeout(400)
    OUT["single"][label] = rows
    return rows


def set_mode(pg, label_text):
    pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector("text=under answers")
    pg.locator("text=under answers").scroll_into_view_if_needed()
    pg.click(f"label.cutopt:has-text('{label_text}')"); pg.wait_for_timeout(600)
    if not pg.locator("#setSave").is_disabled():
        pg.click("#setSave"); pg.wait_for_timeout(1200)
    pg.click("nav.tabs button:has-text('Ask')"); pg.wait_for_selector("#q")


with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", headless=False, slow_mo=60, args=["--window-size=1320,920", "--window-position=40,40"])
    ctx = br.new_context(viewport={"width": 1300, "height": 820}); pg = ctx.new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))

    step("第一次設定管理員、設定模型")
    pg.goto(B); pg.wait_for_selector("[data-form=setup]")
    pg.fill("[data-form=setup] [name=username]", "admin"); pg.fill("[data-form=setup] [name=name]", "Admin"); pg.fill("[data-form=setup] [name=password]", "Passw0rd!x")
    pg.click("[data-form=setup] [data-act=submit]"); pg.wait_for_selector("nav.tabs")
    r = pg.evaluate("""async()=>{ const s=(await (await fetch('/api/settings')).json()).settings; s.chatModel='phi4-mini:latest'; s.embModel='nomic-embed-text:latest';
        return (await fetch('/api/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({settings:s})})).status; }""")
    chk("模型設定存好（回答 phi4-mini、找資料 nomic-embed-text）", r == 200, r)
    st = pg.evaluate("async()=>(await (await fetch('/api/settings')).json()).settings")
    chk("出圖預設：照型號或描述、最像要 60%、差 1% 內算差不多", st["itemMode"] == "match" and st["itemSim"] == 60 and st["itemGap"] == 1, st)

    step("放入手冊，建三個資料夾；Inkjet 一張一張放，Laser、Network 用表格一次匯入")
    pg.click("nav.tabs button:has-text('Documents')"); pg.click("button:has-text('Add file')")
    pg.set_input_files("#fileIn", str(HERE / "Printex_Office_Printing_Guide.pdf"))
    pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector("[data-act=startproc]", timeout=60000); pg.wait_for_timeout(800); pg.click("[data-act=startproc]")
    for fd in ("Inkjet", "Laser", "Network"):
        pg.click("button:has-text('New folder')"); pg.fill("[data-form=newFolder] [name=name]", fd); pg.keyboard.press("Enter"); pg.wait_for_selector(".modal", state="detached")
    for fd in ("Inkjet",):
        pg.locator(".fx-crumbs button").first.click(); pg.wait_for_timeout(300)
        pg.locator("#fxcontent .fx-card button.fx-open", has_text=fd).first.click(); pg.wait_for_timeout(400)
        for it in [i for i in ITEMS if i["folder"] == fd]:
            pg.click("button:has-text('Add file')"); pg.set_input_files("#fileIn", str(HERE / "圖片" / it["file"]))
            for k in ("brand", "model"):
                if it.get(k):
                    pg.fill(f"[name=it_{k}]", it[k])
            pg.fill("textarea[name=cap]", it.get("cap", ""))
            more = [k for k in ("group", "category", "item_name", "item_code", "weight", "unit", "color") if it.get(k)]
            if more:
                pg.click(".itmore summary")
                for k in more:
                    pg.fill(f"[name=it_{k}]", it[k])
            pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector(".modal", state="detached", timeout=30000)
            log(f"   {fd}／{it['file']}")
        step("型號重複：再放一張圖，型號也填 INK-003-M")
        pg.click("button:has-text('Add file')"); pg.set_input_files("#fileIn", str(HERE / "圖片" / "INK-004-M.png"))
        pg.fill("[name=it_model]", "INK-003-M"); pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_timeout(1500)
        e = pg.locator(".modal .err").inner_text() if pg.locator(".modal .err").count() else ""
        chk("型號重複會被擋下，說明是哪一張已經用了", "already used by INK-003-M.png" in e, e)
        pg.click("[data-act=closemodal]")
    for fd, table in (("Laser", "匯入_Laser.xlsx"), ("Network", "匯入_Network.csv")):
        step(f"一次匯入：{fd} 用 {table}")
        pg.locator(".fx-crumbs button").first.click(); pg.wait_for_timeout(300)
        pg.locator("#fxcontent .fx-card button.fx-open", has_text=fd).first.click(); pg.wait_for_timeout(400)
        pg.click("button:has-text('Import items')"); pg.wait_for_selector("#impTable", state="attached")
        pg.set_input_files("#impTable", str(HERE / table))
        pg.set_input_files("#impPics", [str(HERE / "圖片" / i["file"]) for i in ITEMS if i["folder"] == fd])
        pg.click("[data-act=impcheck]"); pg.wait_for_selector(".impwrap", timeout=30000); pg.wait_for_timeout(1500)
        bad = [int(r.locator("td").first.inner_text()) for r in pg.locator(".impwrap tr.bad").all()]
        btn = pg.locator("[data-act=impgo]").inner_text()
        exp = IMPORT_EXPECT[table]
        chk(f"{table}：有問題的列標出來（第 {exp['bad_rows']} 列）", bad == exp["bad_rows"], bad)
        chk(f"{table}：可以匯入 {exp['ready']} 張", f"Import {exp['ready']} items" == btn, btn)
        pg.wait_for_timeout(1500); pg.click("[data-act=impgo]"); pg.wait_for_selector("[data-act=impclose]", timeout=120000)
        done = pg.locator(".modal [role=status]").inner_text()
        OUT["imports"].append({"table": table, "bad_rows": bad, "button": btn, "done": done})
        chk(f"{table}：匯入完成 {exp['ready']} 張、略過 {len(exp['bad_rows'])} 列", done.startswith(f"{exp['ready']} imported, {len(exp['bad_rows'])} skipped"), done)
        pg.wait_for_timeout(1500); pg.click("[data-act=impclose]"); pg.wait_for_timeout(800)
    n = len(ITEMS) + 1
    pg.wait_for_function(f"""async()=>{{ const d=(await (await fetch('/api/docs')).json()).docs; return d.length==={n} && d.every(x=>x.status==='ready'&&x.usable); }}""", timeout=600000, polling=1500)
    chk(f"{n} 份都處理完成（1 本手冊＋{len(ITEMS)} 張圖）", True)
    pg.locator(".fx-crumbs button").first.click(); pg.wait_for_timeout(1500)

    step("乙：34 題單句（每題開新對話）")
    pg.click("nav.tabs button:has-text('Ask')"); pg.wait_for_selector("#q")
    rb = single_run(pg, "乙")

    step("一來一回的對話：10 組")
    conv_ids = []
    for d in DIA:
        pg.click("[data-act=newchat]"); log(f"   ── 第 {d['no']} 組：{d['name']}")
        turns = []
        for tn in d["turns"]:
            m = click_choice(pg, tn["text"]) if tn["act"] == "click" else say(pg, tn["text"])
            if m is None:
                turns.append({**tn, "got": "沒有這個候選可點", "ok": False}); log(f"      點 {tn['text']}：沒有這個候選可點 ❌"); break
            ok = judge(m, tn["expect"], tn["targets"])
            turns.append({"act": tn["act"], "text": tn["text"][:-4] if tn["act"] == "click" else tn["text"], "expect": tn["expect"], "targets": [t[:-4] for t in tn["targets"]], "got": decision(m), "ok": ok, **short(m)})
            log(f"      {'點' if tn['act'] == 'click' else '說'}：{tn['text']}\n        應：{tn['expect']} {', '.join(t[:-4] for t in tn['targets'])}｜實際：{decision(m)} "
                f"{', '.join(i[:-4] for i in (m['items'] or m['choices']))}  {'✅' if ok else '❌'}")
        conv_ids.append(pg.evaluate("S.conv"))
        OUT["dialogues"].append({"no": d["no"], "name": d["name"], "turns": turns, "ok": all(t["ok"] for t in turns)})
        pg.wait_for_timeout(500)

    step("打開舊對話（第 1 組），候選按鈕和圖都還在")
    pg.locator(f".cvopen[data-id='{conv_ids[0]}']").click(); pg.wait_for_timeout(1200)
    chk("舊對話裡看得到候選按鈕", pg.locator(".chbtn").count() >= 2, pg.locator(".chbtn").count())
    chk("舊對話裡看得到點選後出的圖", pg.locator(".itcard").count() >= 1, pg.locator(".itcard").count())
    if pg.locator(".itcard").count():
        pg.locator(".itcard").first.click(); pg.wait_for_timeout(800)
        chk("點圖會放大", pg.locator(".lightbox img").count() == 1); pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        chk("Esc 關掉放大視窗", pg.locator(".lightbox").count() == 0)

    step("改品項資料（不重傳）：NS-16 的型號改成 NS-16P，再問")
    pg.click("nav.tabs button:has-text('Documents')"); pg.locator(".fx-crumbs button").first.click(); pg.wait_for_timeout(300); pg.locator("#fxcontent .fx-card button.fx-open", has_text="Network").first.click(); pg.wait_for_timeout(500)
    pg.locator(".fx-card", has_text="NS-16.png").locator(".fx-more").click(); pg.click("#fxmenu [data-act=itemedit]")
    pg.fill("[name=it_model]", "NS-16P"); pg.click(".modal [data-act=submit]"); pg.wait_for_selector(".modal", state="detached")
    pg.wait_for_function("""async()=>(await (await fetch('/api/docs')).json()).docs.every(x=>x.status==='ready')""", timeout=60000, polling=800)
    pg.click("nav.tabs button:has-text('Ask')"); pg.click("[data-act=newchat]")
    m = say(pg, "How many ports does the NS-16P have?"); OUT["misc"].append({"name": "改型號後用新型號問", **short(m)})
    chk("改成 NS-16P 後，問 NS-16P 會出那張圖", m["items"] == ["NS-16.png"], m)
    pg.click("[data-act=newchat]"); m = say(pg, "How many ports does the NS-16 have?"); OUT["misc"].append({"name": "改型號後用舊型號問", **short(m)})
    log(f"   用舊型號 NS-16 問（只記錄）：{decision(m)} {m['items'] or m['choices']}")
    pg.click("nav.tabs button:has-text('Documents')"); pg.locator(".fx-crumbs button").first.click(); pg.wait_for_timeout(300); pg.locator("#fxcontent .fx-card button.fx-open", has_text="Network").first.click(); pg.wait_for_timeout(500)
    pg.locator(".fx-card", has_text="NS-16.png").locator(".fx-more").click(); pg.click("#fxmenu [data-act=itemedit]")
    pg.fill("[name=it_model]", "NS-16"); pg.click(".modal [data-act=submit]"); pg.wait_for_selector(".modal", state="detached")
    pg.wait_for_function("""async()=>(await (await fetch('/api/docs')).json()).docs.every(x=>x.status==='ready')""", timeout=60000, polling=800)
    chk("改回 NS-16", pg.evaluate("async()=>(await (await fetch('/api/docs')).json()).docs.some(x=>x.name==='NS-16.png'&&x.item.model==='NS-16')"))
    pg.locator(".fx-crumbs button").first.click()

    step("權限：新增 bob，只給手冊和 Inkjet 資料夾")
    pg.click("nav.tabs button:has-text('Users')"); pg.click("button:has-text('Add user')")
    pg.fill("[data-form=addUser] [name=username]", "bob"); pg.fill("[data-form=addUser] [name=name]", "Bob"); pg.fill("[data-form=addUser] [name=password]", "Passw0rd!b")
    pg.click("[data-form=addUser] [data-act=submit]"); pg.wait_for_selector(".modal", state="detached")
    pg.click("nav.tabs button:has-text('Access')"); pg.click("[data-act=accuser][data-u=bob]"); pg.wait_for_timeout(600)
    chk("新的使用者預設全部打勾", pg.locator("[data-acc=root]").is_checked())
    pg.locator("[data-acc=root]").uncheck(); pg.wait_for_timeout(600)           # 先全部取消，再只給兩樣
    chk("取消「All manuals」後全部都沒勾", not any(pg.locator(".ac-tree input").nth(i).is_checked() for i in range(pg.locator(".ac-tree input").count())))
    pg.locator(".ac-tree li", has_text="Printex_Office_Printing_Guide").locator("input").check(); pg.wait_for_timeout(600)
    pg.locator(".ac-tree li.folder", has_text="Inkjet").first.locator("input").check(); pg.wait_for_timeout(800)
    ctx2 = br.new_context(viewport={"width": 1100, "height": 760}); pb = ctx2.new_page(); pb.on("pageerror", lambda e: errs.append("bob:" + str(e)))
    pb.goto(B); pb.wait_for_selector("[data-form=login]"); pb.fill("[data-form=login] [name=username]", "bob"); pb.fill("[data-form=login] [name=password]", "Passw0rd!b"); pb.keyboard.press("Enter"); pb.wait_for_selector("#q")
    PERM = [("Which toner cartridge should I order?", "none", []), ("Show me the network switch.", "none", []), ("How many pages does the TN-710 print?", "none", []),
            ("How do I change the red ink?", "ask", ["INK-003-M.png", "INK-004-M.png", "INK-005-M.png"]), ("How do I replace the INK-004-C cartridge?", "show", ["INK-004-C.png"])]
    for q, e, t in PERM:
        pb.click("[data-act=newchat]"); m = say(pb, q); ok = judge(m, e, t)
        OUT["perm"].append({"q": q, "expect": e, "targets": [x[:-4] for x in t], "got": decision(m), "ok": ok, **short(m)})
        chk(f"bob 問「{q}」→ {e}", ok, f"{decision(m)} {m['items'] or m['choices']}")
    admin_cids = pg.evaluate("""async()=>{ const d=(await (await fetch('/api/docs')).json()).docs; const out={}; for(const x of d){ if(['TN-710.png','NS-8.png'].includes(x.name)){ const p=await (await fetch('/api/docs/'+x.id+'/preview')).json(); out[x.name]=p.chunks[0].cid; } } return out; }""")
    codes = pb.evaluate(f"""async()=>{{ const o={{}}; for(const [k,v] of Object.entries({json.dumps(admin_cids)})) o[k]=(await fetch('/api/chunk/'+v+'/page.png')).status; return o; }}""")
    chk("bob 直接開沒權限的圖片網址會被擋（404）", all(v == 404 for v in codes.values()), codes)
    pb.wait_for_timeout(1500); ctx2.close()

    step("關閉出圖：問有型號的題目，不出圖也不問")
    set_mode(pg, "Do not show pictures")
    for q in ("How do I clean the print head of the PX-3400?", "How do I change the red ink?"):
        pg.click("[data-act=newchat]"); m = say(pg, q); OUT["misc"].append({"name": "關閉出圖：" + q, **short(m)})
        chk(f"關閉時「{q}」不出圖、不問", decision(m) == "none", m)

    pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector("text=under answers")
    chk("設定頁沒有「交給回答模型選」了", pg.locator("label.cutopt:has-text('Let the answer model choose')").count() == 0)
    set_mode(pg, "By model number or description")

    step("推薦問題")
    pg.click("[data-act=newchat]")
    nf_q = {r["q"] for r in OUT["single"]["乙"] if r["state"] == "notfound"}
    for x in QS:
        if x["q"] in nf_q:      # 答找不到的不會進推薦，後面另外檢查
            OUT["suggest"].append({"no": x["no"], "q": x["q"], "len": len(x["q"]), "chars": None, "rank": None, "filled": None, "sent": None, "skip": "answered not found"})
            log(f"   {x['no']:>2}. 答找不到，不放進推薦（略過）"); continue
        pg.click("#q"); hit = None
        for i, ch in enumerate(x["q"]):
            pg.keyboard.type(ch)
            if i < 1:
                continue
            pg.wait_for_timeout(300)
            sug = pg.eval_on_selector_all("#sug li", "els=>els.map(e=>e.textContent)")
            if x["q"] in sug:
                hit = {"chars": i + 1, "rank": sug.index(x["q"]) + 1}
                break
        filled = False
        if hit:
            for _ in range(hit["rank"]):
                pg.keyboard.press("ArrowDown")
            pg.keyboard.press("Enter"); pg.wait_for_timeout(250); filled = pg.input_value("#q") == x["q"]
        OUT["suggest"].append({"no": x["no"], "q": x["q"], "len": len(x["q"]), **(hit or {"chars": None, "rank": None}), "filled": filled, "sent": pg.evaluate("S.msgs.length") > 0})
        log(f"   {x['no']:>2}. 第 {hit['chars'] if hit else '—'} 個字出現（共 {len(x['q'])} 字），排第 {hit['rank'] if hit else '—'}")
        pg.fill("#q", ""); pg.keyboard.press("Escape")
    s = [x for x in OUT["suggest"] if not x.get("skip")]
    chk("每一題答得出來的都會出現在推薦裡", all(x["chars"] for x in s), [x["no"] for x in s if not x["chars"]])
    chk("選了推薦只會填進框，不會自己送出", all(x["filled"] and not x["sent"] for x in s))
    pg.click("#q"); pg.keyboard.type("H"); pg.wait_for_timeout(500)
    chk("只打 1 個字不出推薦", pg.locator("#sug li").count() == 0)
    pg.keyboard.type("OW DO I C"); pg.wait_for_timeout(600)
    lst = pg.eval_on_selector_all("#sug li", "els=>els.map(e=>e.textContent)")
    chk("打大寫 HOW DO I C 也找得到", len(lst) > 0, lst)
    api = pg.evaluate("async()=>(await (await fetch('/api/suggest?q='+encodeURIComponent('how do i c'))).json()).items")
    chk("推薦照被問過的次數排（多的在前）", all(api[i]["n"] >= api[i + 1]["n"] for i in range(len(api) - 1)), api)
    OUT["misc"].append({"name": "how do i c 的推薦與次數", "list": api})
    pg.keyboard.press("Tab"); pg.wait_for_timeout(300)
    chk("Tab 填入第一個推薦", pg.input_value("#q") == lst[0] if lst else False, pg.input_value("#q"))
    pg.fill("#q", ""); pg.keyboard.type("紅色"); pg.wait_for_timeout(600)
    zh = pg.eval_on_selector_all("#sug li", "els=>els.map(e=>e.textContent)")
    if "紅色墨水怎麼換？" in nf_q:     # 答找不到的不放進推薦，這時候本來就不該出現
        chk("中文開頭「紅色」：那題答找不到，所以不推薦", "紅色墨水怎麼換？" not in zh, zh)
    else:
        chk("中文開頭「紅色」也推薦得到", "紅色墨水怎麼換？" in zh, zh)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
    chk("Esc 關掉推薦", pg.locator("#sug li").count() == 0)
    pg.fill("#q", ""); pg.keyboard.type("What is the w"); pg.wait_for_timeout(600)
    if pg.locator("#sug li").count():
        pg.locator("#sug li").first.click(); pg.wait_for_timeout(300)
        chk("用滑鼠點推薦會填進框", pg.input_value("#q").startswith("What is the w") and len(pg.input_value("#q")) > 13, pg.input_value("#q"))
    pg.fill("#q", "")
    step("答「找不到」的問題不會被推薦")
    nf = [r for r in OUT["single"]["乙"] if r["state"] == "notfound"]
    for r in nf:
        lst = pg.evaluate(f"async()=>(await (await fetch('/api/suggest?q='+encodeURIComponent({json.dumps(r['q'][:12])}))).json()).items.map(x=>x.text)")
        chk(f"「{r['q']}」答找不到，不在推薦裡", r["q"] not in lst, lst)
    if not nf:
        log("   這次沒有答找不到的題目（只記錄）")
    step("管理員在設定頁刪掉一句推薦問題")
    pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector("#sugfind")
    pg.locator("#sugfind").scroll_into_view_if_needed(); pg.fill("#sugfind", "warranty"); pg.wait_for_timeout(800)
    rows = pg.locator(".sugadmin li").count()
    chk("搜尋 warranty 找得到推薦問題", rows >= 1, rows)
    if rows:
        txt = pg.locator(".sugadmin li span").first.inner_text(); pg.wait_for_timeout(800)
        pg.locator(".sugadmin li button").first.click(); pg.wait_for_timeout(1000)
        left = pg.evaluate(f"async()=>(await (await fetch('/api/suggest?q='+encodeURIComponent('What is the w'))).json()).items.map(x=>x.text)")
        chk(f"刪掉「{txt}」之後，打字不再推薦它", txt not in left, left)
    step("對照表（意思一樣的字）：在設定頁加一組、存檔、重新整理還在")
    syn = pg.locator("#synin"); syn.scroll_into_view_if_needed()
    chk("對照表預設有紅＝洋紅、藍＝青", "red, magenta" in syn.input_value() and "blue, cyan" in syn.input_value(), syn.input_value())
    syn.fill(syn.input_value() + "\npower cord, power cable"); pg.wait_for_timeout(500); pg.click("#setSave"); pg.wait_for_timeout(1500)
    pg.reload(); pg.wait_for_selector("nav.tabs"); pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector("#synin"); pg.locator("#synin").scroll_into_view_if_needed()
    chk("加的一組存好了，重新整理還在", "power cord, power cable" in pg.input_value("#synin"), pg.input_value("#synin"))
    pg.fill("#synin", pg.input_value("#synin") + "\nonlyoneword"); pg.wait_for_timeout(400); pg.click("#setSave"); pg.wait_for_timeout(800)
    chk("只有一個字的那行會被擋下", pg.locator("#synbad").is_visible(), pg.locator("#synbad").is_visible())
    pg.reload(); pg.wait_for_selector("nav.tabs")
    pg.click("nav.tabs button:has-text('Ask')")
    chk("畫面沒有程式錯誤", not errs, errs)
    pg.wait_for_timeout(2000)
    br.close()

step("乙的兩個數字試算（同一批題目，只改「最像要幾 %」和「差幾 % 算差不多」重算）")
sys.path.insert(0, str(APP)); os.chdir(APP)
from app import chat, db, docs, ollama, search  # noqa: E402
docs.rebuild_index()
admin = db.one("SELECT * FROM users WHERE username = 'admin'")
s = db.settings()
pool = [c for c in docs.index()["chunks"] if c["kind"] == "img"]
SIMS = {}
for x in QS:
    v, _ = ollama.embed(s["embModel"], [x["q"]], "query")
    SIMS[x["no"]] = {c["cid"]: sc for c, sc in search.rank_embedding(pool, [c["vec"] for c in pool], search.normalize(v[0]))}
for th in (50, 55, 60, 65, 70):
    for gap in (1, 2, 3, 4, 5, 7):
        good = 0
        for x in QS:
            it, ch, *_ = chat.related_items(admin, x["q"], "", {**s, "itemMode": "match", "itemSim": th, "itemGap": gap}, None, SIMS[x["no"]])
            m = {"items": [i["doc"] for i in it], "choices": [i["doc"] for i in ch]}
            good += judge(m, x["expect"], x["targets"])
        OUT["sweep"].append({"sim": th, "gap": gap, "ok": good, "n": len(QS)})
    log("   最像要 " + str(th) + "%：" + "  ".join(f"差{r['gap']}%→{r['ok']}/{r['n']}" for r in OUT["sweep"] if r["sim"] == th))
top = {x["no"]: sorted(((c["doc"], round(SIMS[x["no"]][c["cid"]], 3)) for c in pool), key=lambda t: -t[1])[:4] for x in QS}
OUT["top_sims"] = top
rows = OUT["single"]["乙"]
log(f"\n單句：{sum(r['ok'] for r in rows)}/{len(rows)} 題判斷正確")
log(f"對話：{sum(d['ok'] for d in OUT['dialogues'])}/{len(OUT['dialogues'])} 組每一句都對；{sum(t['ok'] for d in OUT['dialogues'] for t in d['turns'])}/{sum(len(d['turns']) for d in OUT['dialogues'])} 句對")
json.dump(OUT, open(sys.argv[1] if len(sys.argv) > 1 else "/tmp/macllm_items3.json", "w"), ensure_ascii=False, indent=1)
log(f"\n結束：通過 {sum(c['ok'] for c in OUT['checks'])}，失敗 {sum(not c['ok'] for c in OUT['checks'])}")
