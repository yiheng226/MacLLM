"""看得到的回歸測試：在 Mac 上開一個乾淨的 Chrome 視窗，把正式版的主要流程從頭走一次，確認舊功能沒被改壞。

用法：python 完整流程測試.py [結果檔.json]
系統要先用乾淨的資料在 8124 埠啟動（跑全部測試.sh 會處理）。
"""
import json, os, re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

B = "http://127.0.0.1:8124"; ok = [0, 0]
HERE = Path(__file__).resolve().parent
OUT = {"checks": [], "answers": [], "stats": {}}
def log(*a): print(*a, flush=True)
def chk(name, cond, extra=""):
    ok[0 if cond else 1] += 1; OUT["checks"].append({"name": name, "ok": bool(cond), "extra": str(extra)[:300]})
    log(("✅ 通過  " if cond else "❌ 失敗  ") + name + ("" if cond else f"  ({extra})"))
def step(t): log(f"\n▶ {t}")
QS = ["How far can I offset a narrow document from the center line?",
      "What feed mode should I use if I'm scanning embossed plastic cards?",
      "How can I get the scanned papers to eject in a straight pile?"]
NONE = "What is the warranty coverage for this product?"
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=False, slow_mo=500, args=["--window-size=1320,920", "--window-position=40,40"])
    pg = b.new_context(viewport={"width": 1300, "height": 820}).new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    step("打開系統，第一次設定管理員")
    pg.goto(B); pg.wait_for_selector("[data-form=setup]")
    pg.fill("[data-form=setup] [name=username]", "admin"); pg.fill("[data-form=setup] [name=name]", "Admin"); pg.fill("[data-form=setup] [name=password]", "Passw0rd!x")
    pg.click("[data-form=setup] [data-act=submit]"); pg.wait_for_selector("nav.tabs")
    chk("設好管理員並登入", pg.locator("nav.tabs").count() == 1)
    step("設定模型：回答用 phi4-mini，找資料用 nomic-embed-text")
    r = pg.evaluate("""async()=>{ const s=(await (await fetch('/api/settings')).json()).settings; s.chatModel='phi4-mini:latest'; s.embModel='nomic-embed-text:latest';
        return (await fetch('/api/settings',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({settings:s})})).status; }""")
    chk("模型設定存好", r == 200, r)
    step("到 Documents 放入測試手冊 PDF")
    pg.click("nav.tabs button:has-text('Documents')"); pg.click("button:has-text('Add file')")
    pg.set_input_files("#fileIn", str(HERE.parent / "Operating_Instructions.pdf"))
    pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector("[data-act=startproc]", timeout=60000)
    log("   系統建議的切法已選好，按 Start processing"); pg.wait_for_timeout(1500)
    pg.click("[data-act=startproc]")
    pg.wait_for_function("""async()=>{ const d=(await (await fetch('/api/docs')).json()).docs; return d.length && d[0].status==='ready' && d[0].usable; }""", timeout=120000, polling=1000)
    pg.wait_for_timeout(1500)
    chk("手冊處理完成", pg.locator(".fx-card", has_text="Operating_Instructions").count() == 1)
    step("到 Ask 問手冊裡有的問題，看答案和出處")
    pg.click("nav.tabs button:has-text('Ask')")
    for q in QS + [NONE]:
        pg.fill("#q", q); pg.keyboard.press("Escape"); pg.keyboard.press("Enter")
        pg.wait_for_function("!S.busy && S.msgs.length && S.msgs[S.msgs.length-1].state && !['streaming','searching'].includes(S.msgs[S.msgs.length-1].state)", timeout=120000, polling=300)
        m = pg.evaluate("(()=>{const m=S.msgs[S.msgs.length-1]; return {state:m.state, text:m.text, n:(m.sources||[]).length, stats:m.stats||{}}})()")
        log(f"   問：{q}\n   答：{m['text'][:160]}")
        OUT["answers"].append({"q": q, "state": m["state"], "text": m["text"][:300], "ttft": m["stats"].get("ttft"), "total": m["stats"].get("total")})
        if q == NONE:
            chk("說找不到，沒有亂編", m["state"] == "notfound", m["state"]); continue
        chk("有回答、有出處", m["state"] == "done" and m["n"] > 0, m["state"])
        chk("引用沒有寫成 [2, 3] 這種", not re.search(r"\[\s*\d+\s*[,，\-–]\s*\d+", m["text"]))
        btn = pg.locator(".msg.bot").last.locator(".srcs li button").first
        if btn.count():
            btn.click(); pg.wait_for_timeout(2500)
            chk("點出處，右邊打開原頁面並框出段落", pg.locator(".src .hl").count() >= 1)
    pg.wait_for_timeout(2000)
    step("到 Test 分頁：用 gemma4:e4b 出題，再整批提問")
    pg.click("nav.tabs button:has-text('Test')"); pg.wait_for_selector("[data-tq=model]")
    pg.select_option("[data-tq=model]", "gemma4:e4b"); pg.fill("[data-tq=n]", "3"); pg.fill("[data-tq=none]", "2")
    pg.click("[data-act=tqgen]"); log("   出題中，約 1 分鐘…")
    pg.wait_for_selector("[data-act=tqrun]:not([disabled])", timeout=300000)
    nq = pg.locator(".tq-wrap tbody tr").count(); chk(f"出了 {nq} 題", nq >= 3, nq)
    pg.click("[data-act=tqrun]"); log("   整批提問中…")
    pg.wait_for_selector(".tq-sum", timeout=300000); pg.locator(".tq-sum").scroll_into_view_if_needed()
    stats = {s.locator("span").inner_text(): s.locator("b").inner_text().replace("\n", " ") for s in pg.locator(".tq-stat").all()}
    OUT["stats"] = stats
    for k, v in stats.items(): log(f"   {k}：{v}")
    chk("有答案的題目全部答出", stats.get("Answerable questions answered", "").split(" of ")[0] == stats.get("Answerable questions answered", "x of y").split(" of ")[-1])
    chk("沒有亂編", stats.get("Made up an answer after looking further") == "0")
    chk("畫面沒有程式錯誤", not errs, errs[:2])
    log(f"\n全部完成：{ok[0]} 項通過，{ok[1]} 項失敗。視窗 10 秒後關閉。")
    pg.wait_for_timeout(10000); b.close()
if len(sys.argv) > 1:
    json.dump(OUT, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
