"""產生出圖測試用的假資料：品項圖片、手冊 PDF、品項資料、單句題目、一來一回的對話。執行一次就會覆蓋舊的。"""
import json
from pathlib import Path
import pymupdf
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
IMG = HERE / "圖片"; IMG.mkdir(exist_ok=True)
try:
    F = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28); f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 18)
except OSError:
    F = f = ImageFont.load_default()
W, H = 640, 440
INKJET = [("PX-3250", "INK-003", "Office inkjet printer", "A4 office inkjet printer for small offices", 20, "A4, A5, B5, Letter and envelopes", 150),
          ("PX-3400", "INK-004", "Photo inkjet printer", "photo inkjet printer for glossy photo paper up to A4", 12, "A4, A5, 10x15 cm photo, 13x18 cm photo and Letter", 100),
          ("PX-3600", "INK-005", "A3 business inkjet printer", "A3 business inkjet printer for posters and large drawings", 25, "A3, A4, A5, B4, Letter and Legal", 250)]
LASER = [("PX-5800", "TN-580", "Monochrome laser printer", "monochrome laser printer for medium volume printing", 45, 12000),
         ("PX-6200", "TN-620", "Compact laser printer", "compact monochrome laser printer for a single desk", 30, 3000),
         ("PX-7100", "TN-710", "High-volume A3 laser printer", "high-volume A3 monochrome laser printer for print rooms", 60, 25000)]
SWITCH = [("NS-8", 8, "8-port network switch"), ("NS-16", 16, "16-port network switch")]
COLORS = [("BK", "Black", (35, 35, 35)), ("C", "Cyan", (0, 160, 220)), ("Y", "Yellow", (240, 210, 0)), ("M", "Magenta", (220, 0, 130))]


def base(label):
    im = Image.new("RGB", (W, H), (246, 245, 241)); d = ImageDraw.Draw(im); d.text((24, 400), label, fill=(60, 60, 60), font=f); return im, d


items = []
for model, ink, name, desc, *_ in INKJET:
    im, d = base(name); d.rounded_rectangle((110, 90, 530, 330), 18, fill=(220, 222, 226), outline=(40, 40, 40), width=4)
    d.rectangle((150, 120, 490, 160), fill=(60, 60, 70)); d.rectangle((170, 270, 470, 310), fill=(255, 255, 255), outline=(40, 40, 40), width=3); d.text((140, 190), model, fill=(20, 20, 20), font=F)
    im.save(IMG / f"{model}.png")
    items.append({"file": f"{model}.png", "folder": "Inkjet", "brand": "Printex", "model": model, "category": "Printer", "item_name": name, "cap": f"Front view of the {model} {desc}."})
    for code, cname, rgb in COLORS:
        m = f"{ink}-{code}"; im, d = base(f"{cname} ink cartridge")
        d.rounded_rectangle((240, 70, 400, 350), 14, fill=rgb, outline=(30, 30, 30), width=4); d.rectangle((260, 110, 380, 200), fill=(255, 255, 255)); d.text((272, 140), code, fill=(20, 20, 20), font=F); d.text((200, 25), m, fill=(20, 20, 20), font=F)
        im.save(IMG / f"{m}.png")
        items.append({"file": f"{m}.png", "folder": "Inkjet", "brand": "Printex", "model": m, "group": "Consumables", "category": "Ink", "item_name": f"{cname} ink cartridge", "color": cname,
                      "cap": f"{cname} ink cartridge for the {model} {name.lower()}."})
for model, toner, name, desc, *_ in LASER:
    im, d = base(name); d.rounded_rectangle((70, 60, 570, 350), 18, fill=(225, 225, 228), outline=(40, 40, 40), width=4); d.rectangle((120, 90, 520, 130), fill=(60, 60, 70)); d.text((110, 200), model, fill=(20, 20, 20), font=F)
    im.save(IMG / f"{model}.png")
    items.append({"file": f"{model}.png", "folder": "Laser", "brand": "Printex", "model": model, "category": "Printer", "item_name": name, "cap": f"Front view of the {model} {desc}."})
    im, d = base("Toner cartridge"); d.rounded_rectangle((90, 160, 550, 280), 40, fill=(40, 40, 45), outline=(10, 10, 10), width=4); d.text((250, 200), toner, fill=(255, 255, 255), font=F)
    im.save(IMG / f"{toner}.png")
    items.append({"file": f"{toner}.png", "folder": "Laser", "brand": "Printex", "model": toner, "group": "Consumables", "category": "Toner", "item_name": "Toner cartridge", "color": "Black",
                  "cap": f"Toner cartridge for the {model} {name.lower()}."})
for model, ports, name in SWITCH:
    im, d = base(name); d.rounded_rectangle((40, 150, 600, 270), 10, fill=(70, 90, 120), outline=(20, 20, 20), width=4)
    for i in range(ports): d.rectangle((60 + i * (520 // ports), 195, 60 + i * (520 // ports) + max(14, 400 // ports), 235), fill=(20, 20, 20))
    d.text((50, 110), model, fill=(20, 20, 20), font=F); im.save(IMG / f"{model}.png")
    items.append({"file": f"{model}.png", "folder": "Network", "brand": "NetLink", "model": model, "category": "Network", "item_name": name, "cap": f"NetLink {model} {name} that connects the printers to the office network."})
    fn = f"{model}_rear_wiring.png"; im, d = base("Rear panel wiring")
    d.rectangle((60, 60, 580, 180), outline=(20, 20, 20), width=4)
    for i in range(4): d.rectangle((90 + i * 70, 100, 140 + i * 70, 140), fill=(20, 20, 20))
    d.rectangle((420, 95, 480, 145), fill=(200, 60, 60)); d.line((115, 140, 115, 300, 320, 300), fill=(30, 90, 200), width=6); d.rectangle((280, 300, 380, 350), outline=(20, 20, 20), width=4); d.text((290, 315), "PC", fill=(20, 20, 20), font=f)
    d.line((450, 145, 450, 300, 520, 300), fill=(200, 60, 60), width=6); d.text((500, 310), "Power", fill=(20, 20, 20), font=f); d.text((70, 20), model, fill=(20, 20, 20), font=F); im.save(IMG / fn)
    items.append({"file": fn, "folder": "Network", "cap": f"Wiring diagram of the {model} rear panel: which cable goes into which port, the uplink port, and where the power cable goes."})
json.dump(items, open(HERE / "品項.json", "w"), ensure_ascii=False, indent=1)

# ---- 一次匯入用的表格：Laser 用 .xlsx、Network 用 .csv，各故意放幾列有問題的
COLS = ["File", "Brand", "Model", "Description", "Group", "Category", "Item name", "Item code", "Weight", "Unit", "Color"]
KEYS = ["file", "brand", "model", "cap", "group", "category", "item_name", "item_code", "weight", "unit", "color"]
row = lambda it: [it.get(k, "") for k in KEYS]
laser = [row(i) for i in items if i["folder"] == "Laser"] + [["PX-9999.png", "Printex", "PX-9999", "A printer whose picture was not chosen", "", "Printer", "", "", "", "", ""]]
network = [row(i) for i in items if i["folder"] == "Network"] + [["NS-8.png", "NetLink", "NS-8", "Same model again", "", "Network", "", "", "", "", ""], ["NS-16.png", "", "", "", "", "", "", "", "", "", ""]]
from openpyxl import Workbook
wb = Workbook(); ws = wb.active; ws.title = "Items"; ws.append(COLS)
for r in laser: ws.append(r)
wb.save(HERE / "匯入_Laser.xlsx")
import csv
with open(HERE / "匯入_Network.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh); w.writerow(COLS); w.writerows(network)
IMPORT_EXPECT = {"匯入_Laser.xlsx": {"ready": 6, "bad_rows": [8]}, "匯入_Network.csv": {"ready": 4, "bad_rows": [6, 7]}}
json.dump(IMPORT_EXPECT, open(HERE / "匯入_預期.json", "w"), ensure_ascii=False, indent=1)

# ---- 手冊
P = [("1 Safety and operating conditions", "Place the printers on a flat, stable surface away from direct sunlight. The operating temperature range for all printers is 10 to 32 degrees Celsius with 20 to 80 percent relative humidity. Do not block the ventilation openings. Keep ink and toner cartridges out of reach of children.")]
for model, ink, name, desc, ppm, sizes, sheets in INKJET:
    P.append((f"{model} {name}", f"The {model} is a {desc}. It prints {ppm} pages per minute in black and supports {sizes}. The paper tray holds {sheets} sheets. "
              f"The {model} uses four ink cartridges: {ink}-BK (black), {ink}-C (cyan), {ink}-Y (yellow) and {ink}-M (magenta). A black cartridge prints about 600 pages and each colour cartridge about 450 pages. "
              f"To replace an ink cartridge, open the front cover and wait until the carriage stops. Push the empty cartridge down and pull it out. Shake the new cartridge four times, remove the seal and insert it into the slot with the same colour label until it clicks. "
              f"To clean the print head of the {model}, choose Maintenance, then Head Cleaning on the control panel. Cleaning takes about two minutes. If lines remain, wait six hours and clean again. "
              f"To clear a paper jam in the {model}, open the rear access cover and pull the paper out gently."))
for model, toner, name, desc, ppm, yld in LASER:
    P.append((f"{model} {name}", f"The {model} is a {desc}. It prints {ppm} pages per minute. It uses the {toner} toner cartridge, which prints about {yld} pages. "
              f"When the display shows Toner Low, prepare a new {toner}. Open the front door, pull the toner cartridge out by its handle, shake the new {toner} side to side five times, remove the protective cover and slide it in until it locks. "
              f"To clear a paper jam in the {model}, open the front door and the rear door and pull the paper out slowly in the direction it travels. The fuser can be hot; wait ten minutes before touching it. "
              f"The {toner} fits only the {model}."))
for model, ports, name in SWITCH:
    P.append((f"{model} network switch", f"The NetLink {model} is an {name}. Plug an Ethernet cable into the LAN port on the back of the printer and into any free port on the {model}. "
              f"Ports 1 to {ports - 1} are for printers and computers; port {ports} is the uplink to the office router. The power cable goes into the round socket on the right side of the rear panel. A green light above each port shows an active connection."))
P += [("Power saving and sleep mode", "All printers enter sleep mode after 5 minutes without use. To change the sleep timer, choose Settings, then Power, then Sleep Timer on the control panel and select 1 to 60 minutes."),
      ("Firmware updates", "To update the firmware, print a network status page, open the printer address in a browser and choose Firmware, then Check for Update. Do not switch the printer off during the update."),
      ("Error codes", "E-01: paper jam. E-03: cover open. E-05: cartridge not recognised; remove it and insert it again. E-07: print head overheated; switch the printer off for 30 minutes. E-09: memory full."),
      ("Warranty and service", "All printers have a two year warranty from the date of purchase. Ink and toner cartridges are not covered. For service, contact the Printex service centre with the model and serial number.")]
doc = pymupdf.open()
pg = doc.new_page(width=595, height=842); pg.insert_textbox(pymupdf.Rect(60, 60, 535, 110), "Printex Office Printing Guide", fontsize=22, fontname="hebo")
pg.insert_textbox(pymupdf.Rect(60, 120, 535, 780), "Contents\n" + "\n".join(f"{h} ... {i + 2}" for i, (h, _) in enumerate(P)), fontsize=12, fontname="helv", lineheight=1.5)
for i, (h, b) in enumerate(P):
    pg = doc.new_page(width=595, height=842)
    pg.insert_textbox(pymupdf.Rect(60, 60, 535, 110), h, fontsize=18, fontname="hebo"); pg.insert_textbox(pymupdf.Rect(60, 120, 535, 780), b, fontsize=12, fontname="helv", lineheight=1.5)
    pg.insert_text((290, 810), str(i + 2), fontsize=10)
doc.set_toc([[1, h, i + 2] for i, (h, _) in enumerate(P)])
doc.save(HERE / "Printex_Office_Printing_Guide.pdf")

# ---- 單句題目：expect 是 show（出這些圖）、ask（應該問，候選要在 targets 裡）、none（不出也不問）
INKS = lambda c: [f"INK-00{n}-{c}.png" for n in (3, 4, 5)]
S = [
 ("有型號", "How do I replace the INK-004-C cartridge?", "show", ["INK-004-C.png"]),
 ("有型號", "How many pages does the TN-710 print?", "show", ["TN-710.png"]),
 ("有型號", "What paper sizes does the PX-3600 support?", "show", ["PX-3600.png"]),
 ("有型號", "How many ports does the NS-16 have?", "show", ["NS-16.png"]),
 ("有型號", "How do I clean the print head of the PX-3400?", "show", ["PX-3400.png"]),
 ("有型號", "What is the print speed of the PX-6200?", "show", ["PX-6200.png"]),
 ("有型號", "Where do I insert the INK-005-Y cartridge?", "show", ["INK-005-Y.png"]),
 ("有型號", "Does the TN-580 fit the PX-7100?", "show", ["TN-580.png", "PX-7100.png"]),
 ("有型號", "how do i clear a paper jam in the px-5800?", "show", ["PX-5800.png"]),
 ("有型號", "Which uplink port does the NS-8 use?", "show", ["NS-8.png"]),
 ("沒型號但明確", "Show me the photo printer.", "show", ["PX-3400.png"]),
 ("沒型號但明確", "What does the 16-port switch look like?", "show", ["NS-16.png"]),
 ("沒型號但明確", "Show me the high-volume A3 laser printer.", "show", ["PX-7100.png"]),
 ("沒型號但明確", "Show me the compact laser printer for a single desk.", "show", ["PX-6200.png"]),
 ("沒型號但明確", "I need the A3 business inkjet printer.", "show", ["PX-3600.png"]),
 ("沒型號但明確", "What does the 8-port switch look like?", "show", ["NS-8.png"]),
 ("該問哪一款", "How do I change the red ink?", "ask", INKS("M")),
 ("該問哪一款", "How do I change the magenta ink cartridge?", "ask", INKS("M")),
 ("該問哪一款", "The black ink is running low. What should I order?", "ask", INKS("BK")),
 ("該問哪一款", "Which toner cartridge should I order?", "ask", ["TN-580.png", "TN-620.png", "TN-710.png"]),
 ("該問哪一款", "How do I clear a paper jam in the laser printer?", "ask", ["PX-5800.png", "PX-6200.png", "PX-7100.png"]),
 ("該問哪一款", "Show me the network switch.", "ask", ["NS-8.png", "NS-16.png"]),
 ("該問哪一款", "Which cable goes into which port on the back of the switch?", "ask", ["NS-8_rear_wiring.png", "NS-16_rear_wiring.png"]),
 ("該問哪一款", "I need a new cyan cartridge.", "ask", INKS("C")),
 ("無關", "What is the warranty period?", "none", []),
 ("無關", "How do I reset the administrator password of the web panel?", "none", []),
 ("無關", "What are the office opening hours?", "none", []),
 ("無關", "How do I update the firmware?", "none", []),
 ("無關", "What is the operating temperature range?", "none", []),
 ("無關", "How do I change the sleep timer?", "none", []),
 ("無關", "What does error code E-07 mean?", "none", []),
 ("無關", "Can I return a product I bought last week?", "none", []),
 ("中文", "紅色墨水怎麼換？", "ask", INKS("M")),
 ("中文", "PX-7100 一分鐘印幾張？", "show", ["PX-7100.png"]),
]
json.dump([{"no": i + 1, "kind": k, "q": q, "expect": e, "targets": t} for i, (k, q, e, t) in enumerate(S)], open(HERE / "題目.json", "w"), ensure_ascii=False, indent=1)

# ---- 一來一回的對話：每一句 say（打字）或 click（點候選，寫要點哪一張）
D = [
 ("問紅色墨水 → 點候選", [("say", "How do I change the red ink?", "ask", INKS("M")), ("click", "INK-004-M.png", "show", ["INK-004-M.png"])]),
 ("雷射卡紙 → 打型號回答", [("say", "How do I clear a paper jam in the laser printer?", "ask", ["PX-5800.png", "PX-6200.png", "PX-7100.png"]), ("say", "It is the PX-7100.", "show", ["PX-7100.png"])]),
 ("先講型號 → 再問紅色墨水", [("say", "How do I clean the print head of the PX-3250?", "show", ["PX-3250.png"]), ("say", "Which red ink does it use?", "show", ["INK-003-M.png"])]),
 ("換碳粉 → 用「它」追問", [("say", "How do I replace the toner in the PX-5800?", "show", ["PX-5800.png"]), ("say", "How many pages does the new cartridge print?", "show", ["TN-580.png"])]),
 ("問碳粉 → 回答印表機型號", [("say", "Which toner cartridge should I order?", "ask", ["TN-580.png", "TN-620.png", "TN-710.png"]), ("say", "I have the PX-6200.", "show", ["TN-620.png"])]),
 ("交換器 → 點候選 → 問背面接線", [("say", "Show me the network switch.", "ask", ["NS-8.png", "NS-16.png"]), ("click", "NS-16.png", "show", ["NS-16.png"]),
                              ("say", "Which cable goes into which port on the back?", "show", ["NS-16_rear_wiring.png"])]),
 ("無關 → 再補型號", [("say", "What is the warranty period?", "none", []), ("say", "And what is the print speed of the PX-6200?", "show", ["PX-6200.png"])]),
 ("講機種不講型號 → 問黑色墨水", [("say", "Show me the photo printer.", "show", ["PX-3400.png"]), ("say", "Which black ink does it use?", "show", ["INK-004-BK.png"])]),
 ("問青色墨水 → 打型號回答", [("say", "I need a new cyan cartridge.", "ask", INKS("C")), ("say", "For the PX-3600.", "show", ["INK-005-C.png"])]),
 ("講型號 → 問無關的事", [("say", "What paper sizes does the PX-3400 support?", "show", ["PX-3400.png"]), ("say", "How do I update the firmware?", "none", [])]),
 ("中途換型號 → 用「它」問", [("say", "How do I clean the print head of the PX-3250?", "show", ["PX-3250.png"]), ("say", "And how do I replace the toner in the PX-5800?", "show", ["PX-5800.png"]),
                          ("say", "How many pages does it print?", "ask", ["PX-5800.png", "TN-580.png"])]),
 ("出過的圖 → 換型號 → 用「它」問", [("say", "Show me the photo printer.", "show", ["PX-3400.png"]), ("say", "What paper sizes does the PX-3600 support?", "show", ["PX-3600.png"]),
                              ("say", "Which black ink does it use?", "show", ["INK-005-BK.png"])]),
]
json.dump([{"no": i + 1, "name": n, "turns": [{"act": a, "text": x, "expect": e, "targets": t} for a, x, e, t in turns]} for i, (n, turns) in enumerate(D)],
          open(HERE / "對話.json", "w"), ensure_ascii=False, indent=1)
# ---- 只有描述的圖（不是產品，沒有牌子型號）和連結：測「只靠描述能不能叫出來」
GUIDES = [
 ("control_panel.png", "Control panel buttons on the inkjet printers: the power button on the left, the cancel button with an X to stop a print job, the Wi-Fi button with the wave symbol, and the ink drop light."),
 ("paper_tray.png", "How to load paper into the tray: put the paper in with the print side facing down and the short edge first, then slide the paper guides against the stack."),
 ("status_lights.png", "What the status lights mean: green steady means ready, orange blinking means a paper jam, red steady means the ink or toner is empty."),
 ("box_contents.png", "What is in the box: the printer, a power cable, a USB cable, a setup guide and starter cartridges."),
]
for fn, cap in GUIDES:
    im, d = base("")
    if fn == "control_panel.png":
        for i, (lab, col) in enumerate((("Power", (60, 60, 60)), ("X", (200, 60, 60)), ("WiFi", (30, 90, 200)), ("Ink", (220, 0, 130)))):
            d.ellipse((90 + i * 130, 150, 170 + i * 130, 230), fill=col); d.text((100 + i * 130, 250), lab, fill=(20, 20, 20), font=f)
    elif fn == "paper_tray.png":
        d.rectangle((150, 120, 490, 330), outline=(40, 40, 40), width=4); d.rectangle((200, 150, 440, 300), fill=(255, 255, 255), outline=(120, 120, 120), width=2); d.line((320, 90, 320, 140), fill=(30, 90, 200), width=6); d.polygon([(305, 135), (335, 135), (320, 155)], fill=(30, 90, 200))
    elif fn == "status_lights.png":
        for i, col in enumerate(((40, 170, 80), (240, 150, 20), (210, 40, 40))):
            d.ellipse((150 + i * 130, 160, 230 + i * 130, 240), fill=col)
    else:
        d.rectangle((140, 110, 500, 340), outline=(120, 90, 50), width=6); d.text((170, 200), "Printer / cables / guide", fill=(20, 20, 20), font=f)
    im.save(IMG / fn)
json.dump([{"file": fn, "folder": "Guides", "cap": cap} for fn, cap in GUIDES], open(HERE / "描述圖.json", "w"), ensure_ascii=False, indent=1)
LINKS = [
 ("ui", "https://intranet.example/drivers/windows", "Driver download page for Windows computers"),
 ("ui", "https://intranet.example/drivers/mac", "Driver download page for Mac computers"),
 ("ui", "https://intranet.example/warranty", "Warranty claim form: send a claim for a broken printer that is still under warranty"),
 ("table", "https://intranet.example/prices", "Price list for ink and toner cartridges"),
 ("table", "https://intranet.example/service", "Service centre contacts: phone numbers, email addresses and opening hours"),
 ("table", "https://intranet.example/order", "Order form for new consumables and spare parts"),
]
json.dump([{"how": h, "url": u, "cap": c} for h, u, c in LINKS], open(HERE / "連結.json", "w"), ensure_ascii=False, indent=1)
with open(HERE / "匯入_Links.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh); w.writerow(["File", "Link", "Description"])
    w.writerows([["", u, c] for h, u, c in LINKS if h == "table"] + [["", "ftp://intranet.example/old", "Old file server"]])
inkjet = [row(i) for i in items if i["folder"] == "Inkjet"]
wb2 = Workbook(); ws2 = wb2.active; ws2.append(COLS)
for r in inkjet: ws2.append(r)
wb2.save(HERE / "匯入_Inkjet.xlsx")
with open(HERE / "匯入_Guides.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh); w.writerow(["File", "Description"]); w.writerows([[fn, cap] for fn, cap in GUIDES])
with open(HERE / "匯入_全部連結.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh); w.writerow(["File", "Link", "Description"]); w.writerows([["", u, c] for h, u, c in LINKS])
IMPORT_EXPECT["匯入_Guides.csv"] = {"ready": 4, "bad_rows": []}
IMPORT_EXPECT["匯入_全部連結.csv"] = {"ready": 6, "bad_rows": []}
IMPORT_EXPECT["匯入_Links.csv"] = {"ready": 3, "bad_rows": [5]}
IMPORT_EXPECT["匯入_Inkjet.xlsx"] = {"ready": 15, "bad_rows": []}
json.dump(IMPORT_EXPECT, open(HERE / "匯入_預期.json", "w"), ensure_ascii=False, indent=1)
G = lambda n: n + ".png"
WIN, MAC = "Driver download page for Windows computers", "Driver download page for Mac computers"
WAR, PRICE = "Warranty claim form: send a claim for a broken printer that is still under warranty", "Price list for ink and toner cartridges"
SERV, ORDER = "Service centre contacts: phone numbers, email addresses and opening hours", "Order form for new consumables and spare parts"
DQ = [  # 問題, 圖片應該怎樣, 應出的圖, 連結應該怎樣, 應出的連結（寫描述）
 ("只有描述的圖", "Which way up does the paper go in the tray?", "show", [G("paper_tray")], "none", []),
 ("只有描述的圖", "How should I put paper in?", "show", [G("paper_tray")], "none", []),
 ("只有描述的圖", "What does a blinking orange light mean?", "show", [G("status_lights")], "none", []),
 ("只有描述的圖", "The red light stays on. What is wrong?", "show", [G("status_lights")], "none", []),
 ("只有描述的圖", "Which button cancels a print job?", "show", [G("control_panel")], "none", []),
 ("只有描述的圖", "Where is the Wi-Fi button?", "show", [G("control_panel")], "none", []),
 ("只有描述的圖", "What comes in the box?", "show", [G("box_contents")], "none", []),
 ("只有描述的圖", "Is a USB cable included?", "show", [G("box_contents")], "none", []),
 ("連結", "Where can I download the driver for Windows?", "none", [], "show", [WIN]),
 ("連結", "I need the Mac driver.", "none", [], "show", [MAC]),
 ("連結", "Where can I download the printer driver?", "none", [], "ask", [WIN, MAC]),
 ("連結", "How do I file a warranty claim?", "none", [], "show", [WAR]),
 ("連結", "How much does a toner cartridge cost?", "none", [], "show", [PRICE]),
 ("連結", "What are the service centre's opening hours?", "none", [], "show", [SERV]),
 ("連結", "Who do I contact for service?", "none", [], "show", [SERV]),
 ("連結", "How do I order spare parts?", "none", [], "show", [ORDER]),
 ("都不該出", "What does error code E-07 mean?", "none", [], "none", []),
 ("都不該出", "How do I change the sleep timer?", "none", [], "none", []),
 ("都不該出", "How do I update the firmware?", "none", [], "none", []),
 ("都不該出", "What is the operating temperature range?", "none", [], "none", []),
]
json.dump([{"no": i + 1, "kind": k, "q": q, "img": a, "img_targets": b, "link": c, "link_targets": d} for i, (k, q, a, b, c, d) in enumerate(DQ)], open(HERE / "描述與連結題目.json", "w"), ensure_ascii=False, indent=1)
print(len(items), "items", len(S), "questions", len(D), "dialogues", doc.page_count, "pages")
