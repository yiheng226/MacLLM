"""說明書截圖：在 Mac 上用真的模型跑一份乾淨的系統，開著畫面一步一步操作、在要按的地方畫紅圈、存圖。
用法：python 截圖程式.py 截圖資料夾（系統要先用乾淨的資料在 8140 埠啟動）"""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
B = "http://127.0.0.1:8140"
SRC = Path(__file__).resolve().parent.parent / "測試資料" / "出圖測試"
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
ITEMS = json.load(open(SRC / "品項.json"))
STAGE = int(sys.argv[2]) if len(sys.argv) > 2 else 99

RING = """(boxes)=>{ for(const b of boxes){ const d=document.createElement('div'); d.className='__ring';
  const p=8; Object.assign(d.style,{position:'fixed',left:(b.x-p)+'px',top:(b.y-p)+'px',width:(b.width+2*p)+'px',height:(b.height+2*p)+'px',
  border:'3px solid #e00000',borderRadius:'14px',zIndex:2147483647,pointerEvents:'none',boxShadow:'0 0 0 2px rgba(255,255,255,.8)'});
  document.body.appendChild(d);
  if(b.n){ const n=document.createElement('div'); n.className='__ring'; n.textContent=b.n;
   Object.assign(n.style,{position:'fixed',left:Math.max(2,b.x-p-14)+'px',top:Math.max(2,b.y-p-14)+'px',width:'26px',height:'26px',borderRadius:'50%',background:'#e00000',color:'#fff',
   font:'bold 15px/26px sans-serif',textAlign:'center',zIndex:2147483647,pointerEvents:'none'}); document.body.appendChild(n);} } }"""

def shot(pg, name, rings=(), clip=None, numbered=True):
    boxes = []
    for i, r in enumerate(rings):
        loc = pg.locator(r).first if isinstance(r, str) else r
        try: b = loc.bounding_box(timeout=3000)
        except Exception: b = None
        if b: boxes.append({**b, "n": str(i + 1) if numbered and len(rings) > 1 else ""})
        else: print("   找不到要圈的：", r)
    pg.evaluate(RING, boxes)
    pg.screenshot(path=str(OUT / f"{name}.png"), clip=clip)
    pg.evaluate("()=>document.querySelectorAll('.__ring').forEach(x=>x.remove())")
    print("   截圖", name)

def center(pg, sel):
    (pg.locator(sel).first if isinstance(sel, str) else sel).evaluate("e=>e.scrollIntoView({block:'center'})"); pg.wait_for_timeout(400)

def go(pg, tab):
    pg.click(f"nav.tabs button:has-text('{tab}')"); pg.wait_for_timeout(500)

def folder(pg, name):
    pg.locator(".fx-crumbs button").first.click(); pg.wait_for_timeout(300)
    pg.locator("#fxcontent .fx-card button.fx-open", has_text=name).first.click(); pg.wait_for_timeout(400)

with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", headless=False, slow_mo=40)
    ctx = br.new_context(viewport={"width": 1280, "height": 960}, device_scale_factor=2)
    pg = ctx.new_page(); errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B); pg.wait_for_selector("[data-form=setup]"); pg.wait_for_timeout(400)
    pg.fill("[data-form=setup] [name=username]", "admin"); pg.fill("[data-form=setup] [name=name]", "Amy Lee"); pg.fill("[data-form=setup] [name=password]", "Passw0rd!x")
    shot(pg, "01_setup", ["[data-form=setup] [name=username]", "[data-form=setup] [name=name]", "[data-form=setup] [name=password]", "[data-form=setup] [data-act=submit]"])
    pg.click("[data-form=setup] [data-act=submit]"); pg.wait_for_selector("nav.tabs"); pg.wait_for_timeout(600)
    shot(pg, "02_tabs", ["nav.tabs"])
    pg.click("[data-act=signout]"); pg.wait_for_selector("[data-form=login]"); pg.wait_for_timeout(300)
    pg.fill("[data-form=login] [name=username]", "admin"); pg.fill("[data-form=login] [name=password]", "Passw0rd!x")
    shot(pg, "03_login", ["[data-form=login] [name=username]", "[data-form=login] [name=password]", "[data-form=login] [data-act=submit]"])
    pg.keyboard.press("Enter"); pg.wait_for_selector("nav.tabs"); pg.wait_for_timeout(400)
    go(pg, "Settings"); pg.wait_for_selector("#setSave")
    shot(pg, "04_models", ["[data-k=chatModel]", "[data-k=embModel]", "#setSave"])
    if STAGE < 2: sys.exit()
    go(pg, "Documents")
    for fd in ("Inkjet", "Laser", "Network", "Guides", "Links"):
        pg.click("button:has-text('New folder')"); pg.fill("[data-form=newFolder] [name=name]", fd)
        if fd == "Inkjet": shot(pg, "06_newfolder", ["[data-form=newFolder] [name=name]", "[data-form=newFolder] [data-act=submit]"])
        pg.keyboard.press("Enter"); pg.wait_for_selector(".modal", state="detached")
    pg.click("button:has-text('Add file')"); pg.wait_for_timeout(300)
    pg.set_input_files("#fileIn", str(SRC / "Printex_Office_Printing_Guide.pdf")); pg.wait_for_timeout(400)
    shot(pg, "05_addfile", ["#fileIn >> xpath=..", "[data-form=upload] [data-act=submit]"])
    pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector("[data-act=startproc]", timeout=60000); pg.wait_for_timeout(700)
    shot(pg, "05_analysis", ["[data-act=startproc]"])
    pg.click("[data-act=startproc]"); pg.wait_for_timeout(2500)
    shot(pg, "05_docs", ["#fxcontent"], numbered=False)
    if STAGE < 3: print("錯誤", errs); sys.exit()
    # ---- 一張一張加圖
    folder(pg, "Inkjet")
    it = ITEMS[0]
    pg.click("button:has-text('Add file')"); pg.set_input_files("#fileIn", str(SRC / "圖片" / it["file"])); pg.wait_for_timeout(400)
    pg.fill("[name=it_brand]", it["brand"]); pg.fill("[name=it_model]", it["model"]); pg.fill("textarea[name=cap]", it["cap"])
    pg.wait_for_timeout(300)
    shot(pg, "07_addpic", ["#fileIn >> xpath=..", "[name=it_brand]", "[name=it_model]", "textarea[name=cap]", ".itmore summary", "[data-form=upload] [data-act=submit]"])
    pg.click(".itmore summary"); pg.fill("[name=it_category]", it["category"]); pg.fill("[name=it_item_name]", it["item_name"]); pg.wait_for_timeout(300)
    pg.click("[data-form=upload] [data-act=submit]"); pg.wait_for_selector(".modal", state="detached", timeout=30000)
    # ---- 用表格一次匯入：Inkjet 其餘、Laser、Network、Guides、Links
    def imp(fd, table, pics, shoot_it=False):
        folder(pg, fd)
        pg.click("button:has-text('Import items')"); pg.wait_for_selector("#impTable", state="attached"); pg.wait_for_timeout(300)
        if shoot_it: shot(pg, "08_import1", ["a[href*='template']", "#impTable >> xpath=..", "#impPics >> xpath=.."])
        pg.set_input_files("#impTable", str(SRC / table))
        if pics: pg.set_input_files("#impPics", pics)
        pg.wait_for_timeout(300); pg.click("[data-act=impcheck]"); pg.wait_for_selector(".impwrap", timeout=30000); pg.wait_for_timeout(600)
        if shoot_it: shot(pg, "08_import2", [".impwrap", "[data-act=impgo]"])
        pg.click("[data-act=impgo]"); pg.wait_for_selector("[data-act=impclose]", timeout=180000); pg.wait_for_timeout(300)
        if shoot_it: shot(pg, "08_import3", [".modal [role=status]"])
        pg.click("[data-act=impclose]"); pg.wait_for_timeout(400)
    imp("Laser", "匯入_Laser.xlsx", [str(SRC / "圖片" / i["file"]) for i in ITEMS if i["folder"] == "Laser"], True)
    imp("Inkjet", "匯入_Inkjet.xlsx", [str(SRC / "圖片" / i["file"]) for i in ITEMS if i["folder"] == "Inkjet" and i["file"] != it["file"]])
    imp("Network", "匯入_Network.csv", [str(SRC / "圖片" / i["file"]) for i in ITEMS if i["folder"] == "Network"])
    imp("Guides", "匯入_Guides.csv", [str(SRC / "圖片" / g["file"]) for g in json.load(open(SRC / "描述圖.json"))])
    # ---- 加一個連結（其他用表格）
    folder(pg, "Links")
    pg.click("button:has-text('Add link')"); pg.fill("[data-form=addlink] [name=url]", "https://intranet.example/drivers/windows")
    pg.fill("[data-form=addlink] textarea[name=cap]", "Driver download page for Windows computers"); pg.wait_for_timeout(300)
    shot(pg, "09_addlink", ["[data-form=addlink] [name=url]", "[data-form=addlink] textarea[name=cap]", "[data-form=addlink] [data-act=submit]"])
    pg.click("[data-form=addlink] [data-act=submit]"); pg.wait_for_selector(".modal", state="detached", timeout=30000)
    imp("Links", "匯入_全部連結.csv", [])
    pg.wait_for_function("""async()=>{ const d=(await (await fetch('/api/docs')).json()).docs; return d.every(x=>x.status==='ready'); }""", timeout=120000, polling=1000)
    # ---- 改資料、搬移
    folder(pg, "Inkjet"); pg.wait_for_timeout(400)
    card = pg.locator(".fx-card", has_text="PX-3250").first
    card.locator(".fx-more").click(); pg.wait_for_timeout(300)
    shot(pg, "10_menu", [card.locator(".fx-more"), "#fxmenu [data-act=itemedit]", "#fxmenu [data-act=fxmove]"])
    pg.click("#fxmenu [data-act=itemedit]"); pg.wait_for_timeout(500)
    pg.evaluate("()=>{const m=document.querySelector('.modal'); if(m) m.scrollTop=0;}")
    shot(pg, "10_edit", ["[name=it_model]", "textarea[name=cap]", ".modal [data-act=submit]"])
    pg.click("[data-act=closemodal]"); pg.wait_for_timeout(300)
    card.locator(".fx-more").click(); pg.click("#fxmenu [data-act=fxmove]"); pg.wait_for_timeout(500)
    shot(pg, "11_move", [".modal"], numbered=False)
    pg.click("[data-act=closemodal]"); pg.wait_for_timeout(300)
    folder(pg, "Inkjet"); shot(pg, "05_folder", [".fx-crumbs", "#fxcontent"])
    if STAGE < 4: print("錯誤", errs); sys.exit()
    # ---- 使用者與權限
    go(pg, "Users"); pg.click("button:has-text('Add user')"); pg.wait_for_timeout(300)
    pg.fill("[data-form=addUser] [name=username]", "bob"); pg.fill("[data-form=addUser] [name=name]", "Bob Tan"); pg.fill("[data-form=addUser] [name=password]", "Passw0rd!b")
    shot(pg, "12_adduser", ["[data-form=addUser] [name=username]", "[data-form=addUser] [name=name]", "[data-form=addUser] [name=role]", "[data-form=addUser] [name=password]", "[data-form=addUser] [data-act=submit]"])
    pg.click("[data-form=addUser] [data-act=submit]"); pg.wait_for_selector(".modal", state="detached"); pg.wait_for_timeout(400)
    shot(pg, "12_users", ["main"], numbered=False)
    go(pg, "Access"); pg.click("[data-act=accuser][data-u=bob]"); pg.wait_for_timeout(600)
    shot(pg, "13_access_all", ["[data-act=accuser][data-u=bob]", "[data-acc=root] >> xpath=ancestor::li"])
    pg.locator(".ac-tree li.folder", has_text="Links").first.locator("input").uncheck(); pg.wait_for_timeout(600)
    center(pg, pg.locator(".ac-tree li.folder", has_text="Links").first)
    shot(pg, "13_access_some", [pg.locator(".ac-tree li.folder", has_text="Links").first])
    pg.locator(".ac-tree li.folder", has_text="Links").first.locator("input").check(); pg.wait_for_timeout(500)
    if STAGE < 5: print("錯誤", errs); sys.exit()
    # ---- 問問題
    def ask(q, wait_items=False):
        before = pg.evaluate("S.msgs.length")
        pg.click("#q"); pg.keyboard.type(q, delay=4); pg.wait_for_timeout(150); pg.keyboard.press("Escape"); pg.keyboard.press("Enter")
        pg.wait_for_function(f"!S.busy && S.msgs.length>={before + 2} && !['streaming','searching'].includes(S.msgs[S.msgs.length-1].state)", timeout=300000, polling=300)
        pg.wait_for_timeout(600)
        return pg.evaluate("(()=>{const m=S.msgs[S.msgs.length-1]; return {state:m.state, items:(m.items||[]).length, choices:(m.choices||[]).length, links:(m.links||[]).length, text:m.text}})()")
    go(pg, "Ask"); pg.wait_for_selector("#q")
    pg.click("#q"); pg.keyboard.type("How do I change the sleep timer?", delay=4); pg.keyboard.press("Escape")
    shot(pg, "14_ask_type", ["#q", "#sendbtn"])
    pg.fill("#q", "")
    m = ask("How do I change the sleep timer?"); print("   ", m)
    bot = pg.locator(".msg.bot").last
    shot(pg, "14_answer", [bot.locator(".cite").first, bot.locator(".srcs").first])
    bot.locator(".srcs li button").first.click(); pg.wait_for_timeout(2500)
    shot(pg, "15_source", [".src .hl", "[data-act=closesrc]"])
    pg.click("[data-act=closesrc]"); pg.wait_for_timeout(400)
    for q in ("How do I clean the print head of the PX-3250?", "Where is the driver download page for Windows computers?",
              "How do I replace the toner in the PX-5800?", "How do I clean the paper rollers?"):
        pg.click("[data-act=newchat]"); pg.wait_for_timeout(300); r = ask(q); print("   ", q, r)
        if "PX-3250" in q:
            bot = pg.locator(".msg.bot").last
            shot(pg, "17_items", [bot.locator(".items").first])
            bot.locator(".itcard").first.click(); pg.wait_for_timeout(700)
            shot(pg, "17_zoom", [".lightbox img"]); pg.keyboard.press("Escape"); pg.wait_for_timeout(300)
        if "red ink" in q:
            bot = pg.locator(".msg.bot").last
            shot(pg, "18_choices", [bot.locator(".chbtn").first.locator("xpath=..")])
            bot.locator(".chbtn").nth(1).click()
            pg.wait_for_function("!S.busy && !['streaming','searching'].includes(S.msgs[S.msgs.length-1].state)", timeout=300000, polling=300); pg.wait_for_timeout(600)
            center(pg, pg.locator(".msg.bot").last.locator(".items").first)
            shot(pg, "18_picked", [pg.locator(".msg.bot").last.locator(".items").first])
        if "driver" in q:
            print("   連結數", pg.evaluate("(S.msgs[S.msgs.length-1].links||[]).length"))
            shot(pg, "19_links", [pg.locator(".msg.bot").last.locator(".links").first])
    for q in ("How do I change the red ink?", "I need a new cyan cartridge.", "Which black ink cartridge do I need?", "Which toner cartridge should I order?", "I need a new yellow ink cartridge."):
        pg.click("[data-act=newchat]"); pg.wait_for_timeout(300); r = ask(q); print("   候選", q, r)
        if r["choices"] >= 2:
            bot = pg.locator(".msg.bot").last
            shot(pg, "18_choices", [bot.locator(".chbtn").first.locator("xpath=..")])
            bot.locator(".chbtn").nth(1).click()
            pg.wait_for_function("!S.busy && !['streaming','searching'].includes(S.msgs[S.msgs.length-1].state)", timeout=300000, polling=300); pg.wait_for_timeout(600)
            center(pg, pg.locator(".msg.bot").last.locator(".items").first)
            shot(pg, "18_picked", [pg.locator(".msg.bot").last.locator(".items").first])
            break
    # 推薦問題
    pg.click("[data-act=newchat]"); pg.wait_for_timeout(300)
    pg.click("#q"); pg.keyboard.type("How do I c", delay=60); pg.wait_for_timeout(900)
    shot(pg, "16_suggest", ["#q", "#sug"])
    pg.keyboard.press("Escape"); pg.fill("#q", "")
    shot(pg, "20_convs", ["[data-act=newchat]", pg.locator(".cvopen").first, pg.locator(".cvdel").first])
    if STAGE < 6: print("錯誤", errs); sys.exit()
    # ---- 先問是哪一台
    pg.click("[data-act=newchat]"); pg.fill("#q", "The red light stays on. What is wrong?"); pg.keyboard.press("Escape"); pg.keyboard.press("Enter")
    pg.wait_for_function("!S.busy&&S.msgs.length&&S.msgs.at(-1).id", timeout=300000); pg.wait_for_timeout(500); print("   型號", pg.locator("[data-act=pickmodel]").count())
    shot(pg, "27_which", [".chips", "#q"])
    # ---- 答案不對
    pg.evaluate("async()=>{await fetch('/api/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({username:'ben2',name:'Ben Tan',password:'Passw0rd!x',role:'user'})})}")
    u = br.new_context(viewport={"width": 1280, "height": 960}, device_scale_factor=2).new_page(); u.goto(B); u.fill("[name=username]", "ben2"); u.fill("[name=password]", "Passw0rd!x"); u.keyboard.press("Enter"); u.wait_for_selector("#q")
    u.fill("#q", "What does error code E-07 mean?"); u.keyboard.press("Escape"); u.keyboard.press("Enter"); u.wait_for_function("!S.busy&&S.msgs.length&&S.msgs.at(-1).id", timeout=300000); u.wait_for_timeout(500)
    shot(u, "25_wrong", ["[data-act=fixopen]"])
    u.click("[data-act=fixopen]"); u.fill("#fixa", "Switch the printer off for 30 minutes. The print head is too hot."); shot(u, "25_answer", ["#fixq", "#fixa", ".modal [data-act=fixfind]"])
    u.click("[data-act=fixfind]"); u.wait_for_selector(".fixgrid"); u.click(".fixopt[data-i='0']"); u.wait_for_timeout(900); shot(u, "25_pick", [".fixopt[data-i='0']", "#fixview", "#fixsend"])
    u.click(".fixopt[data-i='-1']"); u.locator("[data-act=fixdoc]", has_text="Printex").click(); u.wait_for_selector("#fixdraw img"); u.fill("#fixpage", "13"); u.keyboard.press("Tab"); u.wait_for_timeout(1000)
    u.evaluate("document.querySelector('.modal .box').scrollTop=9999"); u.wait_for_timeout(300)
    b = u.locator("#fixdraw").bounding_box(); u.mouse.move(b["x"] + b["width"] * .08, b["y"] + b["height"] * .08); u.mouse.down(); u.mouse.move(b["x"] + b["width"] * .93, b["y"] + b["height"] * .2, steps=8); u.mouse.up(); u.wait_for_timeout(300)
    shot(u, "25_draw", [".fixopt[data-i='-1']", "#fixpage", "#fixdraw .hl", "#fixsend"]); u.click("#fixsend"); u.wait_for_selector(".modal", state="detached")
    # ---- Test 分頁
    go(pg, "Test"); pg.wait_for_selector("[data-tq=model]"); pg.wait_for_timeout(400)
    pg.select_option("[data-tq=model]", "gemma4:e4b"); pg.fill("[data-tq=n]", "5"); pg.fill("[data-tq=none]", "2")
    shot(pg, "21_test1", ["[data-tq=doc]", "[data-tq=model]", "[data-tq=n]", "[data-tq=none]", "[data-act=tqgen]"])
    pg.click("[data-act=tqgen]"); pg.wait_for_selector("[data-act=tqrun]:not([disabled])", timeout=900000); pg.wait_for_timeout(500)
    shot(pg, "21_test2", [".tq-wrap", "[data-act=tqrun]"])
    pg.click("[data-act=tqrun]"); pg.wait_for_selector(".tq-sum", timeout=900000); pg.wait_for_timeout(800); pg.locator(".tq-sum").scroll_into_view_if_needed()
    shot(pg, "21_test3", [".tq-sum"])
    # ---- 設定
    go(pg, "Settings"); pg.wait_for_selector("#setSave"); pg.wait_for_timeout(400)
    center(pg, "[data-k=itemSim]")
    shot(pg, "22_items", ["[data-k=itemMode]", "[data-k=itemSim]", "[data-k=itemGap]"])
    center(pg, "#synin")
    shot(pg, "23_syn", ["#synin"])
    center(pg, "#sugfind")
    center(pg, "#fixcard"); shot(pg, "26_fixes", ["[data-act=fixagree]", "[data-act=fixedit]", "[data-act=fixdel]"]); center(pg, "#sugfind")
    shot(pg, "24_sugadmin", ["#sugfind", pg.locator(".sugadmin li button").first])
    pg.evaluate("window.scrollTo(0,document.body.scrollHeight)"); pg.wait_for_timeout(300)
    shot(pg, "24_save", ["#setSave"])
    # ---- 讓別的電腦連進來：只拍畫面，沒有真的打開；網址是示範用的
    pg.locator("[data-k=lanAccess]").check(); center(pg, "#lancard"); pg.wait_for_timeout(300)
    shot(pg, "25_lan_tick", ["#lancard .setck", "#lancard .sethelp b", "#setSave"])
    pg.evaluate("()=>{S.set.lan={open:true,urls:['http://192.168.0.10:8000']}; S.set.settings.lanAccess=true; S.setDraft.lanAccess=true; render();}"); center(pg, "#lancard"); pg.wait_for_timeout(300)
    shot(pg, "25_lan_on", ["#lancard .lanurls", "#lancard .lanwarn"])
    print("錯誤", errs)
    br.close()
