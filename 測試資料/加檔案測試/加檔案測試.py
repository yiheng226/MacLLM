"""加檔案、加連結、視窗怎麼關：在畫面上實際操作。不問 AI，用假模型就能跑。
用法：python 加檔案測試.py 放截圖的資料夾（系統先用空的資料夾在 8141 埠啟動）"""
import json, sys
from pathlib import Path
import fitz
from docx import Document
from PIL import Image
from playwright.sync_api import sync_playwright
B, OUT = "http://127.0.0.1:8141", Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
F = OUT / "檔案"; F.mkdir(exist_ok=True); bad = 0; ROWS = []


def chk(name, ok, extra=""):
    global bad
    bad += not ok; ROWS.append({"name": name, "ok": bool(ok), "extra": str(extra)[:300]})
    print("✅" if ok else "❌", name, "" if ok else extra)


for n in range(1, 6):
    d = fitz.open(); pg = d.new_page(); pg.insert_text((60, 80), f"Service guide {n}", fontsize=18)
    for k in range(12):
        pg.insert_text((60, 120 + k * 20), f"Step {k + 1}. Open cover number {n} and clean roller {k}.")
    d.save(F / f"guide{n}.pdf")
d = fitz.open(); d.new_page(); d.save(F / "scan.pdf")
w = Document(); w.add_heading("Word guide", 1); w.add_paragraph("Clean the glass with a soft cloth."); w.save(F / "word.docx")
for n in (1, 2):
    Image.new("RGB", (200, 120), (200, 60 * n, 90)).save(F / f"pic{n}.png")
(F / "note.txt").write_text("x")
P = lambda *ns: [str(F / n) for n in ns]
DROP = """([sel,files])=>{ const dt=new DataTransfer(); for(const [n,b] of files){ const u=Uint8Array.from(atob(b),c=>c.charCodeAt(0)); dt.items.add(new File([u],n)); }
 const el=document.querySelector(sel); for(const t of ["dragover","drop"]) el.dispatchEvent(new DragEvent(t,{bubbles:true,cancelable:true,dataTransfer:dt})); }"""

with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={"width": 1280, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    api = lambda m, u, b=None: pg.evaluate("([m,u,b])=>fetch(u,{method:m,headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined}).then(r=>r.json())", [m, u, b])
    docs = lambda: {x["name"]: x for x in api("GET", "/api/docs")["docs"]}
    modal = lambda: pg.locator(".modal").count() > 0

    def settle():
        pg.wait_for_function("()=>fetch('/api/docs').then(r=>r.json()).then(r=>r.docs.every(d=>d.status!=='processing'))", timeout=60000)
        pg.wait_for_timeout(1500)

    def drop(sel, names):
        import base64
        pg.evaluate(DROP, [sel, [[n, base64.b64encode((F / n).read_bytes()).decode()] for n in names]]); pg.wait_for_timeout(300)

    def menu(name, item):
        pg.locator("[data-item]", has_text=name).first.click(button="right"); pg.locator("#fxmenu button", has_text=item).click(); pg.wait_for_timeout(300)

    pg.goto(B); pg.wait_for_selector("[data-form=setup]")
    pg.fill("[name=username]", "admin"); pg.fill("[name=name]", "Amy"); pg.fill("[name=password]", "Passw0rd!x"); pg.click("[data-act=submit]"); pg.wait_for_selector("nav.tabs")
    ms = api("GET", "/api/settings")["settings"]; ms.update(chatModel="gemma4:e4b", embModel="nomic-embed-text"); print("設定模型", str(api("PUT", "/api/settings", ms))[:80])
    pg.click("nav.tabs button:has-text('Documents')"); pg.wait_for_timeout(500)
    chk("「從表格匯入」按鈕不見了", pg.locator("button:has-text('Import items')").count() == 0)

    for label, name in (("New folder", "新增資料夾"), ("Add link", "加連結"), ("Add file", "加檔案")):
        pg.click(f"button:has-text('{label}')"); pg.wait_for_timeout(200)
        pg.mouse.click(5, 5); pg.wait_for_timeout(200); chk(f"{name}：點外面不會關", modal())
        pg.keyboard.press("Escape"); pg.wait_for_timeout(200); chk(f"{name}：按 Esc 不會關", modal())
        pg.click(".modal button:has-text('Cancel')"); pg.wait_for_timeout(200); chk(f"{name}：按 Cancel 會關", not modal())

    links = (("D:\\Manuals\\abc 1.pdf", "D drive manual"), ("\\\\server\\manuals\\C361i", "Shared folder"), ('"D:\\A B\\x.pdf"', "Quoted path"), ("https://example.com/a", "Web page"), ("hkokok", "Anything"))
    for u, c in links:
        pg.click("button:has-text('Add link')"); pg.fill("[name=url]", u); pg.fill("[name=cap]", c)
        if u[0] == "D": pg.screenshot(path=OUT / "1_加連結.png")
        pg.click(".modal [data-act=submit]"); pg.wait_for_timeout(700)
        x = docs().get(c); chk(f"加連結：{u}", not modal() and x and x["item"]["url"] == u.strip('"'), str(x))
    settle()
    pg.context.grant_permissions(["clipboard-read", "clipboard-write"])
    menu("D drive manual", "Preview"); pg.wait_for_selector("[data-act=lncopy]"); pg.click("[data-act=lncopy]"); pg.wait_for_timeout(300)
    chk("D 槽路徑可以複製", pg.evaluate("navigator.clipboard.readText()") == links[0][0]); pg.screenshot(path=OUT / "2_複製路徑.png")
    pg.evaluate("Object.defineProperty(navigator,'clipboard',{value:undefined})"); pg.click("[data-act=lncopy]"); pg.wait_for_timeout(300)
    chk("用區網網址打開時也能複製", "Path copied" in pg.locator("body").inner_text()); pg.click("[data-act=pvclose]"); pg.wait_for_timeout(500)
    menu("Web page", "Preview"); chk("網頁連結照樣點得開", pg.locator("a[href='https://example.com/a']").count() == 1 and pg.locator("[data-act=lncopy]").count() == 0); pg.click("[data-act=pvclose]"); pg.wait_for_timeout(500)

    pg.click("button:has-text('New folder')"); pg.fill(".modal [name=name]", "Batch"); pg.click(".modal [data-act=submit]"); pg.wait_for_timeout(600)
    pg.locator("#fxcontent .fx-card button.fx-open", has_text="Batch").first.click(); pg.wait_for_timeout(400)
    pg.click("button:has-text('Add file')"); pg.set_input_files("#afIn", P("guide1.pdf", "guide2.pdf", "word.docx")); pg.wait_for_timeout(300)
    chk("一次選 3 個，都列出來", pg.locator(".aflist li").count() == 3)
    pg.fill("[name=it_brand]", "bizhub"); pg.fill("[name=it_model]", "C361i, 308e")
    drop("#afdrop", ["guide3.pdf", "guide4.pdf", "scan.pdf", "note.txt"])
    chk("再拖 4 個進視窗，共 7 個", pg.locator(".aflist li").count() == 7)
    chk("加檔案時填好的牌子和型號還在", pg.input_value("[name=it_brand]") == "bizhub" and pg.input_value("[name=it_model]") == "C361i, 308e")
    pg.screenshot(path=OUT / "3_加很多檔案.png")
    pg.locator(".aflist li", has_text="guide4.pdf").locator("[data-act=afdel]").click(); pg.wait_for_timeout(200)
    chk("可以單獨拿掉一個", pg.locator(".aflist li").count() == 6 and "guide4" not in pg.locator(".aflist").inner_text())
    pg.click(".modal [data-act=submit]"); pg.wait_for_selector(".modal [data-act=closemodal]:has-text('Close')", timeout=60000); pg.screenshot(path=OUT / "4_有失敗的.png")
    t = pg.locator(".modal").inner_text(); chk("有失敗的不擋其他的，最後列出哪幾個", "4 added, 2 not added" in t and "scan.pdf" in t and "note.txt" in t, t)
    pg.click(".modal button:has-text('Close')"); settle(); d = docs(); fid = api("GET", "/api/docs")["folders"][0]["id"]
    got = {n for n in d if d[n]["folder_id"] == fid}; chk("4 個檔案都進了打開的那個資料夾，處理完成", got == {"guide1.pdf", "guide2.pdf", "guide3.pdf", "word.docx"} and all(d[n]["status"] == "ready" and d[n]["usable"] for n in got), str({n: (d[n]["status"], d[n]["error"]) for n in got}))
    chk("整批都套用同一個牌子和型號", all(d[n]["item"] == {"brand": "bizhub", "model": "C361i, 308e"} for n in got), str([d[n]["item"] for n in got]))

    drop("#fxright", ["guide4.pdf", "guide5.pdf"]); chk("直接拖到資料夾裡，也是同一個視窗", pg.locator(".aflist li").count() == 2)
    pg.click(".modal [data-act=submit]"); pg.wait_for_selector(".modal", state="detached", timeout=60000); chk("全部成功就自動關，不用一個一個確認", True); settle()
    chk("不填牌子和型號也能加", docs()["guide5.pdf"]["item"] == {})

    pg.click("button:has-text('Add file')"); pg.set_input_files("#afIn", P("pic1.png", "pic2.png")); pg.wait_for_timeout(300); pg.click(".modal [data-act=submit]"); pg.wait_for_timeout(300)
    chk("圖片什麼都沒填：說要填，不會關", "at least one" in pg.locator(".modal .err").inner_text() and pg.locator(".aflist li").count() == 2)
    pg.fill("[name=it_model]", "C361i"); pg.click(".modal [data-act=submit]"); pg.wait_for_selector(".modal", state="detached", timeout=30000); settle(); d = docs()
    chk("兩張圖可以用同一個型號", d["pic1.png"]["item"]["model"] == d["pic2.png"]["item"]["model"] == "C361i")

    menu("guide1.pdf", "Edit details"); pg.screenshot(path=OUT / "5_事後修改.png"); chk("PDF 事後修改：帶出原本填的", pg.input_value("[name=it_model]") == "C361i, 308e")
    pg.fill("[name=it_model]", "C301i"); pg.click(".modal [data-act=submit]"); pg.wait_for_timeout(700); chk("PDF 事後修改：有存起來", docs()["guide1.pdf"]["item"]["model"] == "C301i" and docs()["guide1.pdf"]["status"] == "ready")
    menu("guide1.pdf", "Replace"); pg.set_input_files("#fileIn", P("guide2.pdf")); pg.click(".modal [data-act=submit]"); pg.wait_for_selector("[data-act=startproc]"); pg.click("[data-act=startproc]"); pg.wait_for_timeout(600); settle()
    chk("換新檔案後，牌子和型號還在", docs()["guide1.pdf"]["item"] == {"brand": "bizhub", "model": "C301i"} and docs()["guide1.pdf"]["version"] == 2, str(docs()["guide1.pdf"]))

    pg.click("button:has-text('BM')"); pg.wait_for_timeout(400); pg.click("button:has-text('Tambah fail')"); pg.wait_for_timeout(200); pg.screenshot(path=OUT / "6_馬來文.png"); pg.click(".modal [data-act=closemodal]")
    chk("畫面沒有程式錯誤", not errs, str(errs)); br.close()
print("沒通過", bad)
json.dump({"checks": ROWS}, open(OUT / "結果.json", "w"), ensure_ascii=False, indent=1)
