"""（舊的 M06 測試：丙已經拿掉、測試資料也換成多型號，這支已經不能執行，留著當紀錄。）
看得到的測試：出圖兩種方式（乙：型號或描述相近；丙：交給回答模型選）比較，加上推薦問題準不準。

在 Mac 上用乾淨的資料執行，Chrome 視窗會打開，每一步都看得到。
結果寫到 /tmp/macllm_items_result.json。
"""
import json, os, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8124"
HERE = Path(__file__).resolve().parent
APP = HERE.parent.parent / "正式版"
ITEMS = json.load(open(HERE / "品項.json"))
QS = json.load(open(HERE / "題目.json"))
OUT = {"items": ITEMS, "questions": QS, "runs": {}, "sweep": {}, "suggest": [], "checks": []}


def log(*a):
    print(*a, flush=True)


def chk(name, cond, extra=""):
    OUT["checks"].append({"name": name, "ok": bool(cond), "extra": str(extra)})
    log(("✅ 通過  " if cond else "❌ 失敗  ") + name + ("" if cond else f"  ({extra})"))


def step(t):
    log(f"\n▶ {t}")


def fname(e):
    return e if e.endswith(".png") else e + ".png"


def wait_answer(pg):
    pg.wait_for_function("!S.busy && S.msgs.length && !['streaming','searching'].includes(S.msgs[S.msgs.length-1].state)", timeout=180000, polling=300)
    return pg.evaluate("(()=>{const m=S.msgs[S.msgs.length-1]; return {state:m.state, text:m.text, items:(m.items||[]).map(x=>x.doc), stats:m.stats||{}}})()")


def ask_all(pg, label):
    rows = []
    for x in QS:
        pg.click("[data-act=newchat]")
        pg.click("#q"); pg.keyboard.type(x["q"], delay=8); pg.keyboard.press("Escape"); pg.keyboard.press("Enter")
        m = wait_answer(pg)
        exp = {fname(e) for e in x["expect"]}
        got = set(m["items"])
        rows.append({"no": x["no"], "kind": x["kind"], "q": x["q"], "state": m["state"], "answer": m["text"], "got": sorted(got), "expect": sorted(exp),
                     "tp": len(got & exp), "ttft": m["stats"].get("ttft"), "total": m["stats"].get("total"), "items_s": m["stats"].get("items_s"),
                     "total_with_items": m["stats"].get("total_with_items")})
        log(f"   [{label}] {x['no']:>2}. {x['q']}\n        出圖：{', '.join(sorted(got)) or '（無）'}   應出：{', '.join(sorted(exp)) or '（無）'}   出圖多花 {m['stats'].get('items_s')} 秒")
        pg.wait_for_timeout(700)
    OUT["runs"][label] = rows
    return rows


def score(rows):
    tp = sum(r["tp"] for r in rows); pred = sum(len(r["got"]) for r in rows); exp = sum(len(r["expect"]) for r in rows)
    return {"precision": round(tp / pred, 3) if pred else None, "recall": round(tp / exp, 3) if exp else None, "tp": tp, "pred": pred, "exp": exp,
            "false_alarm_q": sum(1 for r in rows if not r["expect"] and r["got"])}


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=False, slow_mo=120, args=["--window-size=1320,920", "--window-position=40,40"])
    pg = b.new_context(viewport={"width": 1300, "height": 820}).new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    step("打開系統，第一次設定管理員")
    pg.goto(B); pg.wait_for_selector("[data-form=setup]")
    pg.fill("[data-form=setup] [name=username]", "admin"); pg.fill("[data-form=setup] [name=name]", "Admin"); pg.fill("[data-form=setup] [name=password]", "Passw0rd!x")
    pg.click("[data-form=setup] [data-act=submit]"); pg.wait_for_selector("nav.tabs")
    r = pg.evaluate("""async()=>{ const s=(await (await fetch('/api/settings')).json()).settings; s.chatModel='phi4-mini:latest'; s.embModel='nomic-embed-text:latest'; s.itemMode='match'; s.itemSim=60;
        return (await fetch('/api/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({settings:s})})).status; }""")
    chk("模型設定存好（回答 phi4-mini、找資料 nomic-embed-text）", r == 200, r)

    step("放入測試手冊（16 頁）")
    pg.click("nav.tabs button:has-text('Documents')"); pg.click("button:has-text('Add file')")
    pg.set_input_files("#fileIn", str(HERE / "Printex_Office_Printing_Guide.pdf"))
    pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector("[data-act=startproc]", timeout=60000)
    pg.wait_for_timeout(1000); pg.click("[data-act=startproc]")

    step("一張一張放入 9 張品項圖，照片之外填牌子、型號、描述等")
    for it in ITEMS:
        pg.click("button:has-text('Add file')")
        pg.set_input_files("#fileIn", str(HERE / "圖片" / it["file"]))
        for k in ("brand", "model"):
            if it.get(k):
                pg.fill(f"[name=it_{k}]", it[k])
        pg.fill("textarea[name=cap]", it.get("cap", ""))
        more = [k for k in ("group", "category", "item_name", "item_code", "weight", "unit", "color") if it.get(k)]
        if more:
            pg.click(".itmore summary")
            for k in more:
                pg.fill(f"[name=it_{k}]", it[k])
        pg.click("[data-form=upload] [data-act=submit]")
        pg.wait_for_selector(".modal", state="detached", timeout=30000)
        log(f"   放入 {it['file']}")
    pg.wait_for_function("""async()=>{ const d=(await (await fetch('/api/docs')).json()).docs; return d.length===10 && d.every(x=>x.status==='ready'&&x.usable); }""", timeout=300000, polling=1000)
    pg.wait_for_timeout(1500)
    d = pg.evaluate("async()=>(await (await fetch('/api/docs')).json()).docs")
    chk("10 份都處理完成（1 本手冊 + 9 張圖）", len(d) == 10)
    chk("只填描述的接線圖也收得進去", any(x["name"] == "NS-8_rear_wiring.png" and not x["item"] for x in d))
    pg.wait_for_timeout(1500)

    step("檢查：牌子、型號、描述都沒填，系統要擋下")
    pg.click("button:has-text('Add file')"); pg.set_input_files("#fileIn", str(HERE / "圖片" / "PX-3250.png"))
    pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_timeout(800)
    chk("沒填任何一項會被擋下，選好的檔案還在", pg.locator(".modal .err").count() == 1 and "PX-3250.png" in pg.text_content("#fileName"))
    pg.click("[data-act=closemodal]")

    step("乙：型號或描述相近就出圖（門檻 60%），24 題")
    pg.click("nav.tabs button:has-text('Ask')"); pg.wait_for_selector("#q")
    rb = ask_all(pg, "乙")

    step("到 Settings 改成「交給回答模型選」")
    pg.click("nav.tabs button:has-text('Settings')"); pg.wait_for_selector("text=Pictures under answers")
    pg.locator("text=Pictures under answers").scroll_into_view_if_needed()
    pg.click("label.cutopt:has-text('Let the answer model choose')"); pg.wait_for_timeout(800); pg.click("#setSave"); pg.wait_for_timeout(1500)
    mode = pg.evaluate("async()=>(await (await fetch('/api/settings')).json()).settings.itemMode")
    chk("設定改成交給回答模型選", mode == "pick", mode)

    step("丙：交給回答模型選，同樣 24 題")
    pg.click("nav.tabs button:has-text('Ask')"); pg.wait_for_selector("#q")
    rc = ask_all(pg, "丙")

    step("推薦問題：一個字一個字打，看想問的那題在第幾個字出現、排第幾")
    for x in QS:
        pg.click("[data-act=newchat]"); pg.click("#q")
        hit = None
        for i, ch in enumerate(x["q"]):
            pg.keyboard.type(ch)
            if i < 1:
                continue
            pg.wait_for_timeout(320)
            sug = pg.eval_on_selector_all("#sug li", "els=>els.map(e=>e.textContent)")
            if x["q"] in sug:
                hit = {"chars": i + 1, "rank": sug.index(x["q"]) + 1, "shown": len(sug)}
                break
        filled = False
        if hit:
            for _ in range(hit["rank"]):
                pg.keyboard.press("ArrowDown")
            pg.keyboard.press("Enter"); pg.wait_for_timeout(300)
            filled = pg.input_value("#q") == x["q"]
        OUT["suggest"].append({"no": x["no"], "q": x["q"], "len": len(x["q"]), **(hit or {"chars": None, "rank": None}), "filled": filled,
                               "sent": pg.evaluate("S.msgs.length") > 0})
        log(f"   {x['no']:>2}. 打到第 {hit['chars'] if hit else '—'} 個字出現（共 {len(x['q'])} 字），排第 {hit['rank'] if hit else '—'}，選了之後填進框裡：{'是' if filled else '否'}")
        pg.fill("#q", "")
    s = OUT["suggest"]
    chk("每一題打到一半以前都會出現在推薦裡", all(x["chars"] and x["chars"] <= x["len"] / 2 for x in s), [x["no"] for x in s if not (x["chars"] and x["chars"] <= x["len"] / 2)])
    chk("選了推薦只會填進框，不會自己送出", all(x["filled"] and not x["sent"] for x in s))

    step("點相關品項，放大看")
    pg.click(".side .cvopen >> nth=0")
    pg.wait_for_timeout(1000)
    pg.click("nav.tabs button:has-text('Ask')")
    pg.click("[data-act=newchat]"); pg.fill("#q", "Show me the office inkjet printer."); pg.keyboard.press("Enter"); wait_answer(pg)
    if pg.locator(".itcard").count():
        pg.locator(".itcard").first.click(); pg.wait_for_timeout(1500)
        chk("點品項圖會放大", pg.locator(".lightbox img").count() == 1)
        pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
    chk("畫面沒有程式錯誤", not errs, errs)
    pg.wait_for_timeout(2000)
    b.close()

step("乙：不同門檻的結果（用同一批回答重算，不再問模型）")
sys.path.insert(0, str(APP))
os.chdir(APP)
from app import access, chat, db, docs, ollama, search  # noqa: E402
docs.rebuild_index()
admin = db.one("SELECT * FROM users WHERE username = 'admin'")
s = db.settings()
pool = [c for c in docs.index()["chunks"] if c["kind"] == "img"]
for th in range(40, 90, 5):
    rows = []
    for r in rb:
        v, _ = ollama.embed(s["embModel"], [r["q"]], "query")
        sims = {c["cid"]: sc for c, sc in search.rank_embedding(pool, [c["vec"] for c in pool], search.normalize(v[0]))}
        got, _ = chat.related_items(admin, r["q"], r["answer"], {**s, "itemMode": "match", "itemSim": th}, None, sims)
        got = {x["doc"] for x in got}
        rows.append({"got": sorted(got), "expect": r["expect"], "tp": len(got & set(r["expect"]))})
        if th == 40:
            r["sims"] = {c["doc"]: round(sims.get(c["cid"], 0), 3) for c in pool}
    OUT["sweep"][th] = {**score(rows), "rows": rows}
    log(f"   門檻 {th}%：精準 {OUT['sweep'][th]['precision']}  召回 {OUT['sweep'][th]['recall']}  無關題出圖 {OUT['sweep'][th]['false_alarm_q']} 題")
OUT["score"] = {"乙": score(rb), "丙": score(rc)}
for k, v in OUT["score"].items():
    log(f"\n{k}：精準 {v['precision']}  召回 {v['recall']}  無關題出圖 {v['false_alarm_q']} 題")
json.dump(OUT, open("/tmp/macllm_items_result.json", "w"), ensure_ascii=False, indent=1)
log(f"\n結束：通過 {sum(c['ok'] for c in OUT['checks'])}，失敗 {sum(not c['ok'] for c in OUT['checks'])}")
