"""盲測：用 gemma4 出的題目（盲測題目.json）打分數。這批題目不拿來調整程式。

資料：手冊＋ 25 張產品圖＋ 4 張只有描述的圖＋ 6 個連結（全部用表格一次匯入）。每題開新對話，在畫面上問。
判斷：
- 圖：該出的那張有出（或在「哪一款」的候選裡）＝ 有找到；只出那一張＝ 剛好；出了別的、沒有它＝ 出錯；什麼都沒有＝ 沒出。
- 連結：該出的那個在相關連結裡＝ 有找到；只有它＝ 剛好。
- 不相干的題目：出了任何圖、候選或連結＝ 亂出。
用法：python 盲測.py [結果檔.json]
"""
import json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8124"
HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "出圖測試"
QS = json.load(open(HERE / "盲測題目.json"))
ITEMS = json.load(open(SRC / "品項.json"))
OUT = {"rows": [], "checks": []}


def log(*a):
    print(*a, flush=True)


def chk(name, cond, extra=""):
    OUT["checks"].append({"name": name, "ok": bool(cond), "extra": str(extra)[:300]})
    log(("✅ 通過  " if cond else "❌ 失敗  ") + name + ("" if cond else f"  ({extra})"))


def say(pg, text):
    before = pg.evaluate("S.msgs.length")
    pg.click("#q"); pg.keyboard.type(text, delay=2); pg.wait_for_timeout(120); pg.keyboard.press("Escape"); pg.keyboard.press("Enter")
    pg.wait_for_function(f"!S.busy && S.msgs.length>={before + 2} && !['streaming','searching'].includes(S.msgs[S.msgs.length-1].state)", timeout=180000, polling=300)
    return pg.evaluate("""(()=>{const m=S.msgs[S.msgs.length-1]; return {state:m.state, items:(m.items||[]).map(x=>x.doc), choices:(m.choices||[]).map(x=>x.doc),
        links:(m.links||[]).map(x=>x.caption), links_ask:!!m.links_ask, stats:m.stats||{}}})()""")


def go_folder(pg, name):
    pg.locator(".fx-crumbs button").first.click(); pg.wait_for_timeout(300)
    pg.locator("#fxcontent .fx-card button.fx-open", has_text=name).first.click(); pg.wait_for_timeout(400)


def do_import(pg, table, pics):
    pg.click("button:has-text('Import items')"); pg.wait_for_selector("#impTable", state="attached")
    pg.set_input_files("#impTable", str(SRC / table))
    if pics:
        pg.set_input_files("#impPics", pics)
    pg.click("[data-act=impcheck]"); pg.wait_for_selector(".impwrap", timeout=30000); pg.wait_for_timeout(600)
    pg.click("[data-act=impgo]"); pg.wait_for_selector("[data-act=impclose]", timeout=180000)
    log(f"   {table}：{pg.locator('.modal [role=status]').inner_text()}")
    pg.click("[data-act=impclose]"); pg.wait_for_timeout(500)


def grade(x, m):
    imgs = m["items"] + m["choices"]
    if x["kind"] == "不相干":
        bad = bool(imgs or m["links"])
        return {"result": "亂出" if bad else "對（沒出）", "ok": not bad}
    if x["kind"] == "連結":
        if x["target"] in m["links"]:
            return {"result": "剛好" if m["links"] == [x["target"]] else "有找到（還有別的）", "ok": True, "extra_img": bool(imgs)}
        return {"result": "出錯" if m["links"] else "沒出", "ok": False, "extra_img": bool(imgs)}
    if x["target"] in imgs:
        return {"result": "剛好" if m["items"] == [x["target"]] else ("列在候選裡" if x["target"] in m["choices"] else "有找到（還有別的）"), "ok": True, "extra_link": bool(m["links"])}
    return {"result": "出錯" if imgs else "沒出", "ok": False, "extra_link": bool(m["links"])}


with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", headless=False, slow_mo=40, args=["--window-size=1320,920", "--window-position=40,40"])
    pg = br.new_context(viewport={"width": 1300, "height": 820}).new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    log("\n▶ 設定管理員、模型，放入手冊；圖和連結全部用表格一次匯入")
    pg.goto(B); pg.wait_for_selector("[data-form=setup]")
    pg.fill("[data-form=setup] [name=username]", "admin"); pg.fill("[data-form=setup] [name=name]", "Admin"); pg.fill("[data-form=setup] [name=password]", "Passw0rd!x")
    pg.click("[data-form=setup] [data-act=submit]"); pg.wait_for_selector("nav.tabs")
    pg.evaluate("""async()=>{ const s=(await (await fetch('/api/settings')).json()).settings; s.chatModel='phi4-mini:latest'; s.embModel='nomic-embed-text:latest';
        await fetch('/api/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({settings:s})}); }""")
    pg.click("nav.tabs button:has-text('Documents')"); pg.click("button:has-text('Add file')")
    pg.set_input_files("#fileIn", str(SRC / "Printex_Office_Printing_Guide.pdf"))
    pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector("[data-act=startproc]", timeout=60000); pg.wait_for_timeout(500); pg.click("[data-act=startproc]")
    for fd in ("Inkjet", "Laser", "Network", "Guides", "Links"):
        pg.click("button:has-text('New folder')"); pg.fill("[data-form=newFolder] [name=name]", fd); pg.keyboard.press("Enter"); pg.wait_for_selector(".modal", state="detached")
    for fd, table in (("Inkjet", "匯入_Inkjet.xlsx"), ("Laser", "匯入_Laser.xlsx"), ("Network", "匯入_Network.csv")):
        go_folder(pg, fd); do_import(pg, table, [str(SRC / "圖片" / i["file"]) for i in ITEMS if i["folder"] == fd])
    go_folder(pg, "Guides"); do_import(pg, "匯入_Guides.csv", [str(SRC / "圖片" / g["file"]) for g in json.load(open(SRC / "描述圖.json"))])
    go_folder(pg, "Links"); do_import(pg, "匯入_全部連結.csv", [])
    pg.wait_for_function("""async()=>{ const d=(await (await fetch('/api/docs')).json()).docs; return d.length===36 && d.every(x=>x.status==='ready'&&x.usable); }""", timeout=600000, polling=1500)
    chk("36 份都處理完成", True)

    log(f"\n▶ 盲測 {len(QS)} 題（gemma4 出的題目，每題開新對話）")
    pg.click("nav.tabs button:has-text('Ask')"); pg.wait_for_selector("#q")
    for x in QS:
        pg.click("[data-act=newchat]"); m = say(pg, x["q"]); g = grade(x, m)
        OUT["rows"].append({"no": x["no"], "kind": x["kind"], "target": x["target"], "q": x["q"], **g, "items": m["items"], "choices": m["choices"], "links": m["links"],
                            "state": m["state"], "find_q": m["stats"].get("find_q"), "ttft": m["stats"].get("ttft"), "total": m["stats"].get("total"),
                            "extra_s": m["stats"].get("items_s"), "find_s": m["stats"].get("find_s")})
        log(f"   {x['no']:>3}. [{x['kind']}] {x['q']}\n         → {g['result']} {'✅' if g['ok'] else '❌'}  （換成：{m['stats'].get('find_q')}）")
    chk("畫面沒有程式錯誤", not errs, errs)
    pg.wait_for_timeout(1500); br.close()

rows = OUT["rows"]
for k in dict.fromkeys(r["kind"] for r in rows):
    rs = [r for r in rows if r["kind"] == k]
    log(f"{k}：{sum(r['ok'] for r in rs)}/{len(rs)} 題對")
json.dump(OUT, open(sys.argv[1] if len(sys.argv) > 1 else "/tmp/macllm_blind.json", "w"), ensure_ascii=False, indent=1)
log(f"\n盲測合計：{sum(r['ok'] for r in rows)}/{len(rows)} 題對")
