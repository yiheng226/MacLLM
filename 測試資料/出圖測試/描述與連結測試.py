"""看得到的測試：只有描述的圖能不能被叫出來、連結（網址＋描述）能不能被叫出來。

資料：手冊＋ 25 張產品圖（用表格一次匯入）＋ 4 張只有描述的圖（一張一張放）＋ 6 個連結（3 個在畫面新增、3 個用表格匯入）。
用法：python 描述與連結測試.py [結果檔.json]
"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8124"
HERE = Path(__file__).resolve().parent
GUIDES = json.load(open(HERE / "描述圖.json"))
LINKS = json.load(open(HERE / "連結.json"))
QS = json.load(open(HERE / "描述與連結題目.json"))
EXP = json.load(open(HERE / "匯入_預期.json"))
OUT = {"rows": [], "perm": [], "misc": [], "imports": [], "checks": []}


def log(*a):
    print(*a, flush=True)


def chk(name, cond, extra=""):
    OUT["checks"].append({"name": name, "ok": bool(cond), "extra": str(extra)[:300]})
    log(("✅ 通過  " if cond else "❌ 失敗  ") + name + ("" if cond else f"  ({extra})"))
    return bool(cond)


def step(t):
    log(f"\n▶ {t}")


def say(pg, text):
    before = pg.evaluate("S.msgs.length")
    pg.click("#q"); pg.keyboard.type(text, delay=4); pg.wait_for_timeout(150); pg.keyboard.press("Escape"); pg.keyboard.press("Enter")
    pg.wait_for_function(f"!S.busy && S.msgs.length>={before + 2} && !['streaming','searching'].includes(S.msgs[S.msgs.length-1].state)", timeout=180000, polling=300)
    return pg.evaluate("""(()=>{const m=S.msgs[S.msgs.length-1]; return {state:m.state, items:(m.items||[]).map(x=>x.doc), choices:(m.choices||[]).map(x=>x.doc),
        links:(m.links||[]).map(x=>x.caption), links_ask:!!m.links_ask, stats:m.stats||{}}})()""")


def img_dec(m):
    return "show" if m["items"] else "ask" if m["choices"] else "none"


def link_dec(m):
    return "none" if not m["links"] else "ask" if m["links_ask"] else "show"


def judge(dec, got, expect, targets):
    if dec != expect:
        return False
    if dec == "show":
        return set(got) == set(targets)
    if dec == "ask":
        return len(got) >= 2 and set(got) <= set(targets)
    return True


def go_folder(pg, name):
    pg.locator(".fx-crumbs button").first.click(); pg.wait_for_timeout(300)
    pg.locator("#fxcontent .fx-card button.fx-open", has_text=name).first.click(); pg.wait_for_timeout(400)


def do_import(pg, table, pics):
    pg.click("button:has-text('Import items')"); pg.wait_for_selector("#impTable", state="attached")
    pg.set_input_files("#impTable", str(HERE / table))
    if pics:
        pg.set_input_files("#impPics", pics)
    pg.click("[data-act=impcheck]"); pg.wait_for_selector(".impwrap", timeout=30000); pg.wait_for_timeout(1200)
    bad = [int(r.locator("td").first.inner_text()) for r in pg.locator(".impwrap tr.bad").all()]
    btn = pg.locator("[data-act=impgo]").inner_text(); e = EXP[table]
    chk(f"{table}：有問題的列標出來（{e['bad_rows'] or '沒有'}）", bad == e["bad_rows"], bad)
    pg.click("[data-act=impgo]"); pg.wait_for_selector("[data-act=impclose]", timeout=180000)
    done = pg.locator(".modal [role=status]").inner_text()
    OUT["imports"].append({"table": table, "bad_rows": bad, "button": btn, "done": done})
    chk(f"{table}：匯入 {e['ready']} 個、略過 {len(e['bad_rows'])} 列", done.startswith(f"{e['ready']} imported, {len(e['bad_rows'])} skipped"), done)
    pg.wait_for_timeout(800); pg.click("[data-act=impclose]"); pg.wait_for_timeout(600)


with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", headless=False, slow_mo=60, args=["--window-size=1320,920", "--window-position=40,40"])
    pg = br.new_context(viewport={"width": 1300, "height": 820}).new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))

    step("第一次設定管理員、設定模型")
    pg.goto(B); pg.wait_for_selector("[data-form=setup]")
    pg.fill("[data-form=setup] [name=username]", "admin"); pg.fill("[data-form=setup] [name=name]", "Admin"); pg.fill("[data-form=setup] [name=password]", "Passw0rd!x")
    pg.click("[data-form=setup] [data-act=submit]"); pg.wait_for_selector("nav.tabs")
    r = pg.evaluate("""async()=>{ const s=(await (await fetch('/api/settings')).json()).settings; s.chatModel='phi4-mini:latest'; s.embModel='nomic-embed-text:latest';
        return (await fetch('/api/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({settings:s})})).status; }""")
    chk("模型設定存好", r == 200, r)

    step("放入手冊；產品圖用表格一次匯入（Inkjet、Laser、Network）")
    pg.click("nav.tabs button:has-text('Documents')"); pg.click("button:has-text('Add file')")
    pg.set_input_files("#fileIn", str(HERE / "Printex_Office_Printing_Guide.pdf"))
    pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector("[data-act=startproc]", timeout=60000); pg.wait_for_timeout(800); pg.click("[data-act=startproc]")
    items = json.load(open(HERE / "品項.json"))
    for fd in ("Inkjet", "Laser", "Network", "Guides", "Links"):
        pg.click("button:has-text('New folder')"); pg.fill("[data-form=newFolder] [name=name]", fd); pg.keyboard.press("Enter"); pg.wait_for_selector(".modal", state="detached")
    for fd, table in (("Inkjet", "匯入_Inkjet.xlsx"), ("Laser", "匯入_Laser.xlsx"), ("Network", "匯入_Network.csv")):
        go_folder(pg, fd); do_import(pg, table, [str(HERE / "圖片" / i["file"]) for i in items if i["folder"] == fd])

    step("Guides：4 張只有描述的圖，一張一張放（牌子、型號都不填）")
    go_folder(pg, "Guides")
    for g in GUIDES:
        pg.click("button:has-text('Add file')"); pg.set_input_files("#fileIn", str(HERE / "圖片" / g["file"]))
        pg.fill("textarea[name=cap]", g["cap"]); pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector(".modal", state="detached", timeout=30000)
        log(f"   Guides／{g['file']}")

    step("Links：3 個在畫面新增，3 個用表格匯入")
    go_folder(pg, "Links")
    pg.click("button:has-text('Add link')"); pg.fill("[data-form=addlink] [name=url]", "javascript:alert(1)"); pg.fill("[data-form=addlink] textarea[name=cap]", "Bad link")
    pg.click("[data-form=addlink] [data-act=submit]"); pg.wait_for_timeout(800)
    e = pg.locator(".modal .err").inner_text() if pg.locator(".modal .err").count() else ""
    chk("不是 http、https 開頭的網址會被擋下", "must start with http" in e, e)
    pg.click("[data-act=closemodal]")
    pg.click("button:has-text('Add link')"); pg.fill("[data-form=addlink] [name=url]", "https://intranet.example/x")
    pg.click("[data-form=addlink] [data-act=submit]"); pg.wait_for_timeout(800)
    e = pg.locator(".modal .err").inner_text() if pg.locator(".modal .err").count() else ""
    chk("沒寫描述會被擋下", "need a description" in e, e)
    pg.click("[data-act=closemodal]")
    for ln in [x for x in LINKS if x["how"] == "ui"]:
        pg.click("button:has-text('Add link')"); pg.fill("[data-form=addlink] [name=url]", ln["url"]); pg.fill("[data-form=addlink] textarea[name=cap]", ln["cap"])
        pg.click("[data-form=addlink] [data-act=submit]"); pg.wait_for_selector(".modal", state="detached", timeout=30000); log(f"   Links／{ln['url']}")
    do_import(pg, "匯入_Links.csv", [])
    total = 1 + len(items) + len(GUIDES) + len(LINKS)
    pg.wait_for_function(f"""async()=>{{ const d=(await (await fetch('/api/docs')).json()).docs; return d.length==={total} && d.every(x=>x.status==='ready'&&x.usable); }}""", timeout=600000, polling=1500)
    chk(f"{total} 份都處理完成（手冊、{len(items)} 張產品圖、{len(GUIDES)} 張描述圖、{len(LINKS)} 個連結）", True)
    pg.locator(".fx-card", has_text="Driver download page for Windows").first.locator(".fx-open").click(); pg.wait_for_timeout(1000)
    chk("連結的預覽看得到網址和描述", pg.locator("#pvdoc a[href='https://intranet.example/drivers/windows']").count() == 1)
    pg.click("[data-act=pvclose]"); pg.wait_for_timeout(500)

    step("20 題：每題開新對話，看出的圖和連結")
    pg.click("nav.tabs button:has-text('Ask')"); pg.wait_for_selector("#q")
    for x in QS:
        pg.click("[data-act=newchat]"); m = say(pg, x["q"])
        di, dl = img_dec(m), link_dec(m)
        oki = judge(di, m["items"] or m["choices"], x["img"], x["img_targets"]); okl = judge(dl, m["links"], x["link"], x["link_targets"])
        OUT["rows"].append({"no": x["no"], "img": di, "img_got": [g[:-4] for g in (m["items"] or m["choices"])], "img_ok": oki, "link": dl, "link_got": m["links"], "link_ok": okl,
                            "state": m["state"], "ttft": m["stats"].get("ttft"), "total": m["stats"].get("total"), "extra_s": m["stats"].get("items_s")})
        log(f"   {x['no']:>2}. {x['q']}\n        圖：應 {x['img']} {', '.join(t[:-4] for t in x['img_targets'])}｜實際 {di} {', '.join(g[:-4] for g in (m['items'] or m['choices']))} {'✅' if oki else '❌'}"
            f"\n        連結：應 {x['link']} {len(x['link_targets'])} 個｜實際 {dl} {len(m['links'])} 個 {'✅' if okl else '❌'}")
        pg.wait_for_timeout(300)
    pg.locator(".msg.bot").last.scroll_into_view_if_needed()

    step("點相關連結：在新分頁打開（網址是假的，只看有沒有開新分頁）")
    pg.click("[data-act=newchat]"); m = say(pg, "How do I file a warranty claim?")
    a = pg.locator(".links a").first
    if a.count():
        chk("連結會在新分頁打開", a.get_attribute("target") == "_blank" and "noopener" in (a.get_attribute("rel") or ""), a.get_attribute("rel"))
    pg.click(f".cvopen >> nth=0"); pg.wait_for_timeout(1000)
    chk("舊對話打開還看得到相關連結", pg.locator(".links a").count() >= 1, pg.locator(".links a").count())

    step("改連結的描述（不重新新增），再問")
    pg.click("nav.tabs button:has-text('Documents')"); go_folder(pg, "Links")
    pg.locator(".fx-card", has_text="Order form").first.locator(".fx-more").click(); pg.click("#fxmenu [data-act=itemedit]")
    pg.fill("[data-form=itemedit] textarea[name=cap]", "Order form for new consumables, spare parts and replacement trays")
    pg.click(".modal [data-act=submit]"); pg.wait_for_selector(".modal", state="detached")
    pg.wait_for_function("""async()=>(await (await fetch('/api/docs')).json()).docs.every(x=>x.status==='ready')""", timeout=60000, polling=800)
    chk("卡片名稱跟著描述改", pg.locator(".fx-card", has_text="Order form for new consumables, spare").count() == 1)
    pg.click("nav.tabs button:has-text('Ask')"); pg.click("[data-act=newchat]"); m = say(pg, "Where can I order a replacement tray?")
    OUT["misc"].append({"name": "改描述後問 replacement tray", "links": m["links"], "ask": m["links_ask"]})
    chk("改描述後，問新加的字（replacement tray）會出那個連結", any("replacement trays" in c for c in m["links"]), m["links"])

    step("權限：bob 只看得到手冊和 Guides")
    pg.click("nav.tabs button:has-text('Users')"); pg.click("button:has-text('Add user')")
    pg.fill("[data-form=addUser] [name=username]", "bob"); pg.fill("[data-form=addUser] [name=name]", "Bob"); pg.fill("[data-form=addUser] [name=password]", "Passw0rd!b")
    pg.click("[data-form=addUser] [data-act=submit]"); pg.wait_for_selector(".modal", state="detached")
    pg.click("nav.tabs button:has-text('Access')"); pg.click("[data-act=accuser][data-u=bob]"); pg.wait_for_timeout(600)
    chk("新的使用者預設全部打勾", pg.locator("[data-acc=root]").is_checked())
    pg.locator("[data-acc=root]").uncheck(); pg.wait_for_timeout(600)           # 先全部取消，再只給兩樣
    chk("取消「All manuals」後全部都沒勾", not any(pg.locator(".ac-tree input").nth(i).is_checked() for i in range(pg.locator(".ac-tree input").count())))
    pg.locator(".ac-tree li", has_text="Printex_Office_Printing_Guide").locator("input").check(); pg.wait_for_timeout(600)
    pg.locator(".ac-tree li.folder", has_text="Guides").first.locator("input").check(); pg.wait_for_timeout(800)
    ctx2 = br.new_context(viewport={"width": 1100, "height": 760}); pb = ctx2.new_page(); pb.on("pageerror", lambda e: errs.append("bob:" + str(e)))
    pb.goto(B); pb.wait_for_selector("[data-form=login]"); pb.fill("[data-form=login] [name=username]", "bob"); pb.fill("[data-form=login] [name=password]", "Passw0rd!b"); pb.keyboard.press("Enter"); pb.wait_for_selector("#q")
    for q, ei, el in (("How do I file a warranty claim?", "none", "none"), ("Where can I download the printer driver?", "none", "none"), ("Which way up does the paper go in the tray?", "show", "none")):
        pb.click("[data-act=newchat]"); m = say(pb, q)
        OUT["perm"].append({"q": q, "img": img_dec(m), "img_got": m["items"] or m["choices"], "link": link_dec(m), "links": m["links"]})
        chk(f"bob 問「{q}」→ 圖 {ei}、連結 {el}", img_dec(m) == ei and link_dec(m) == el, f"{img_dec(m)} {m['items']} / {link_dec(m)} {m['links']}")
    pb.wait_for_timeout(1500); ctx2.close()
    chk("畫面沒有程式錯誤", not errs, errs)
    pg.wait_for_timeout(1500); br.close()

rows = OUT["rows"]
log(f"\n圖片：{sum(r['img_ok'] for r in rows)}/{len(rows)} 題對；連結：{sum(r['link_ok'] for r in rows)}/{len(rows)} 題對")
json.dump(OUT, open(sys.argv[1] if len(sys.argv) > 1 else "/tmp/macllm_desc_links.json", "w"), ensure_ascii=False, indent=1)
log(f"\n結束：通過 {sum(c['ok'] for c in OUT['checks'])}，失敗 {sum(not c['ok'] for c in OUT['checks'])}")
