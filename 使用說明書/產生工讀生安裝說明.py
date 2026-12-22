"""Install guide for the person setting up the Mac (English, very short, a picture for every step).
Usage: python3 產生工讀生安裝說明.py <shots folder> <output PDF>
Shots folder: s_ollama.png, s_amph.png (red boxes already drawn), 01_setup_crop.png.
macOS windows (Spotlight, Terminal, Finder, menu bar, alerts) are drawn illustrations; the text in them is what really appears.
"""
import base64, io, sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

SHOTS = Path(sys.argv[1]); OUT = Path(sys.argv[2])
E = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def shot(name):
    im = Image.open(SHOTS / f"{name}.png").convert("RGB")
    if im.width > 1600:
        im = im.resize((1600, round(im.height * 1600 / im.width)), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=84, optimize=True)
    return f"<img class='shot' src='data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}'>"


def win(title, body, kind="plain"):
    return f"<div class='win {kind}'><div class='bar'><i></i><i></i><i></i><span>{E(title)}</span></div>{body}</div>"


def terminal(lines, ring_last=False):
    out = []
    for i, l in enumerate(lines):
        cls = " class='rg'" if ring_last and i == len(lines) - 1 else ""
        out.append(f"<div{cls}>{E(l) or '&nbsp;'}</div>")
    return win("Terminal", "<div class='term'>" + "".join(out) + "</div>", "dark")


def finder(title, items, ring=()):
    side = "".join(f"<div class='{'sel' if s == 'home' and title != 'Downloads' else ''}'>{x}</div>" for s, x in (("", "Applications"), ("", "Desktop"), ("", "Documents"), ("dl", "Downloads"), ("home", "🏠 your name")))
    files = "".join(f"<div class='f{' rg' if n in ring else ''}'><div class='ic'>{ic}</div>{E(n)}</div>" for ic, n in items)
    return win(title, f"<div class='finder'><div class='side'>{side}</div><div class='files'>{files}</div></div>")


def dialog(text, buttons, ring):
    b = "".join(f"<span class='btn{' rg' if x == ring else ''}{' blue' if x == buttons[-1] else ''}'>{E(x)}</span>" for x in buttons)
    return f"<div class='dlg'><div class='dicon'>⚠️</div><div class='dtext'>{text}</div><div class='dbtns'>{b}</div></div>"


def menubar(icons, ring, menu=None):
    ic = "".join(f"<span class='{'rg' if x == ring else ''}'>{x}</span>" for x in icons)
    m = ("<div class='menu'>" + "".join(f"<div class='{'rg' if r else ''}'>{E(t)}</div>" for t, r in menu) + "</div>") if menu else ""
    return f"<div class='mbar'><span class='apple'></span><b>Finder</b><span class='sp'></span>{ic}<span>Mon 10:00</span></div>{m}"


def browser(url, body):
    return win("Safari", f"<div class='url'>{E(url)}</div><div class='page'>{body}</div>")


def keys(*k):
    return "<div class='keys'>" + " <span class='plus'>+</span> ".join(f"<span class='key'>{x}</span>" for x in k) + "</div>"


def copybox(line, n=None):
    return f"<div class='copy'>{f'<span class=cn>{n}</span>' if n else ''}<code>{E(line)}</code></div>"


def step(n, text, pic=""):
    return f"<div class='step'><div class='st'><span class='num'>{n}</span><span class='stx'>{text}</span></div>{pic}</div>"


CMDS = ["cd ~", "git clone https://github.com/yiheng226/MacLLM.git", "cd MacLLM", "git config core.sparseCheckout true",
        "echo /正式版/ > .git/info/sparse-checkout", "echo /使用說明書/Manual_Assistant_User_Guide.pdf >> .git/info/sparse-checkout",
        "git read-tree -mu HEAD", "cd 正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command"]
PROMPT = "yourname@Mac ~ %"

P = []   # (title, html)
P.append(("A. How to open Terminal", f"""
<p class='lead'>Terminal is where you paste commands. You will use it several times.</p>
{step(1, "Press <b>Command</b> and <b>Space</b> together.", keys("⌘ Command", "Space"))}
{step(2, "Type <b>Terminal</b>, then press <b>Return</b>.", "<div class='spot'><div class='sbar'>🔍 Terminal</div><div class='sres rg'>⬛ Terminal</div></div>")}
{step(3, "This window opens. It is ready when you see <b>%</b>.", terminal(["Last login: Mon on ttys000", PROMPT], ring_last=True))}
"""))
P.append(("B. How to paste a command", f"""
{step(1, "In this guide, select one grey line and press <b>Command + C</b>.", copybox("ollama pull gemma4:e2b") + keys("⌘ Command", "C"))}
{step(2, "Click inside Terminal, press <b>Command + V</b>, then <b>Return</b>.", terminal([PROMPT + " ollama pull gemma4:e2b"], ring_last=True) + keys("⌘ Command", "V"))}
{step(3, "Wait until <b>%</b> appears again. Then paste the next line.", terminal([PROMPT + " ollama pull gemma4:e2b", "pulling manifest", "success", PROMPT], ring_last=True))}
"""))
P.append(("1. Install Python", f"""
{step(1, "In Safari, open <b>python.org/downloads</b>. Click the yellow <b>Download Python</b> button.", browser("python.org/downloads", "<div class='pyh'>Download the latest version for macOS</div><span class='ybtn rg'>Download Python 3.15.2</span>"))}
{step(2, "Open <b>Downloads</b> and double-click the <b>python-…-macos11.pkg</b> file.", finder("Downloads", [("📦", "python-3.15.2-macos11.pkg")], ("python-3.15.2-macos11.pkg",)))}
"""))
P.append(("1. Install Python (continued)", f"""
{step(3, "Click <b>Continue</b> on every page, <b>Agree</b>, then <b>Install</b>. Type the Mac password if asked.", dialog("Install Python — Standard Install on “Macintosh HD”", ["Go Back", "Install"], "Install"))}
{step(4, "When it says <b>The installation was successful</b>, click <b>Close</b>. Quit Terminal if it is open, then open it again.", dialog("The installation was successful.", ["Close"], "Close"))}
{step(5, "In Terminal, paste this line. It must show <b>Python 3.1…</b>, not 3.9.", copybox("python3 --version") + terminal([PROMPT + " python3 --version", "Python 3.15.2"], ring_last=True))}
"""))
P.append(("2. Install Ollama", f"""
{step(1, "In Safari, open <b>ollama.com/download/mac</b>. Click <b>Download manually</b>.", shot("s_ollama"))}
{step(2, "Open <b>Downloads</b> and double-click <b>Ollama.dmg</b>.", finder("Downloads", [("💿", "Ollama.dmg")], ("Ollama.dmg",)))}
"""))
P.append(("2. Install Ollama (continued)", f"""
{step(3, "If a window like this appears, drag <b>Ollama</b> onto <b>Applications</b>.", "<div class='dmg'><div class='f'><div class='ic'>🦙</div>Ollama</div><div class='arrow'>➜</div><div class='f rg'><div class='ic'>📁</div>Applications</div></div>")}
{step(4, "Open <b>Applications</b> and double-click <b>Ollama</b>. If asked, click <b>Open</b>.", dialog("“Ollama” is an app downloaded from the Internet. Are you sure you want to open it?", ["Cancel", "Open"], "Open"))}
{step(5, "Done when the llama icon appears at the top of the screen.", menubar(["🦙", "📶", "🔋"], "🦙"))}
"""))
P.append(("3. Download the AI models", f"""
{step(1, "Open Terminal. Paste these 4 lines, one at a time.", copybox("ollama pull gemma4:e2b", 1) + copybox("ollama pull nomic-embed-text", 2) + copybox("ollama pull gemma4:e4b", 3) + copybox("ollama list", 4))}
{step(2, "Lines 1 and 3 take a few minutes. Wait for <b>success</b> each time.", terminal([PROMPT + " ollama pull nomic-embed-text", "pulling c71d239df917: 100% ▕██████████████████▏  11 KB", "verifying sha256 digest", "writing manifest", "success"], ring_last=True))}
{step(3, "After line 4 you must see all three names. The sizes may differ.", terminal([PROMPT + " ollama list", "NAME                       SIZE", "gemma4:e4b                 6.6 GB", "nomic-embed-text:latest    274 MB", "gemma4:e2b                 4.6 GB"]))}
"""))
P.append(("4. Install Amphetamine (keeps the Mac awake)", f"""
{step(1, "Open <b>App Store</b>, search <b>Amphetamine</b> (free), click <b>Get</b>.", shot("s_amph"))}
{step(2, "Open Amphetamine. Click the pill icon, start a session <b>Indefinitely</b>.", menubar(["💊", "🦙", "📶"], "💊", [("Start New Session", False), ("Indefinitely", True), ("Minutes", False), ("Hours", False)]))}
{step(3, "In its Settings → <b>General</b>, tick <b>Launch Amphetamine at Login</b>.", win("Amphetamine Settings — General", "<div class='form'><div class='rg'>☑ Launch Amphetamine at Login</div></div>"))}
"""))
P.append(("5. Download the assistant", f"""
{step(1, "Open Terminal. Paste these 8 lines, one at a time.", "".join(copybox(c, i + 1) for i, c in enumerate(CMDS)))}
{step(2, "If this appears after line 2, click <b>Install</b>. When it finishes, paste line 2 again.", dialog("The “git” command requires the command line developer tools. Would you like to install the tools now?", ["Get Xcode", "Not Now", "Install"], "Install"))}
"""))
P.append(("5. Download the assistant (continued)", f"""
{step(3, "Open Finder, click <b>🏠 your name</b>, open <b>MacLLM</b>. You should see 2 folders.", finder("MacLLM", [("📁", "正式版"), ("📁", "使用說明書")], ("正式版",)))}
"""))
P.append(("6. Start the assistant", f"""
{step(1, "Open the <b>正式版</b> folder. Double-click <b>Start</b>.", finder("正式版", [("⚙️", "Start.command"), ("⚙️", "Stop.command"), ("⚙️", "Autostart On.command"), ("⚙️", "Autostart Off.command"), ("⚙️", "Reset Password.command")], ("Start.command",)))}
{step(2, "The first time takes a few minutes. Wait for <b>Started</b>.", terminal(["  Manual Assistant", "  ----------------", "  First start: setting things up. This takes a few minutes...", "  Setup finished.", "  Ollama is running.", "  Started: http://127.0.0.1:8000"], ring_last=True))}
"""))
P.append(("6. Start the assistant (continued)", f"""
{step(3, "If the Mac blocks Start, click <b>Done</b>. Paste this line in Terminal, then try again.", dialog("“Start.command” Not Opened. Apple could not verify it is free of malware.", ["Move to Trash", "Done"], "Done") + copybox("cd ~/MacLLM/正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command"))}
{step(4, "The browser opens. Fill in 3 boxes and click <b>Create administrator</b>. Write the password down.", shot("01_setup_crop"))}
"""))
P.append(("7. Start automatically", f"""
{step(1, "Close the Start window. Double-click <b>Autostart On</b>.", finder("正式版", [("⚙️", "Start.command"), ("⚙️", "Stop.command"), ("⚙️", "Autostart On.command"), ("⚙️", "Autostart Off.command"), ("⚙️", "Reset Password.command")], ("Autostart On.command",)))}
{step(2, "Wait for <b>Autostart is on.</b> Press Return.", terminal(["  Manual Assistant", "  ----------------", "  Autostart is on. The assistant now runs in the background", "  at http://127.0.0.1:8000 and starts by itself after you log in.", "  Press Return to close."], ring_last=False))}
"""))
P.append(("8. Final check", """
<table class='check'><tr><th></th><th>Check</th></tr>
<tr><td>☐</td><td><code>python3 --version</code> shows Python 3.1… (not 3.9)</td></tr>
<tr><td>☐</td><td>Llama icon at the top of the screen</td></tr>
<tr><td>☐</td><td><code>ollama list</code> shows gemma4:e2b, nomic-embed-text and gemma4:e4b</td></tr>
<tr><td>☐</td><td>Pill icon at the top; Launch at Login is ticked</td></tr>
<tr><td>☐</td><td>MacLLM has only 2 folders</td></tr>
<tr><td>☐</td><td>Browser opens <code>http://127.0.0.1:8000</code></td></tr>
<tr><td>☐</td><td>Administrator password written down and handed over</td></tr>
<tr><td>☐</td><td>Restart the Mac: <code>http://127.0.0.1:8000</code> still opens</td></tr></table>
"""))

CSS = """
@page { size: A4; margin: 14mm 14mm 16mm 14mm; }
body { font-family: 'Helvetica Neue', Arial, 'Noto Sans CJK TC', sans-serif; color: #1d2733; font-size: 12pt; line-height: 1.5; }
.cover { height: 255mm; display: flex; flex-direction: column; justify-content: center; page-break-after: always; }
.cover h1 { font-size: 32pt; margin: 0 0 5mm; } .cover .sub { font-size: 14pt; color: #4a5866; }
.cover .box { margin-top: 15mm; border: 1.5px solid #1d2733; border-radius: 6px; padding: 5mm 7mm; font-size: 12pt; }
section { page-break-before: always; }
h2 { font-size: 20pt; margin: 0 0 5mm; border-bottom: 2.5px solid #1d2733; padding-bottom: 2mm; }
.lead { margin: 0 0 4mm; }
.step { margin: 0 0 7mm; page-break-inside: avoid; }
.st { font-size: 13pt; margin-bottom: 3mm; display: flex; gap: 3mm; align-items: flex-start; }
.num { flex: none; width: 9mm; height: 9mm; border-radius: 50%; background: #e00000; color: #fff; font: bold 13pt/9mm Arial; text-align: center; }
.shot { display: block; max-width: 100%; max-height: 95mm; margin: 0 auto; border: 1px solid #c9d1d9; border-radius: 4px; }
.rg { outline: 3px solid #e00000; outline-offset: 3px; border-radius: 6px; }
.win { border: 1px solid #9aa5b1; border-radius: 8px; overflow: hidden; max-width: 150mm; margin: 0 auto; box-shadow: 0 2px 8px rgba(0,0,0,.12); }
.bar { background: #e4e8ec; padding: 1.5mm 3mm; font-size: 9pt; color: #4a5866; }
.bar i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: #c4ccd4; margin-right: 4px; } .bar span { margin-left: 3mm; }
.dark .bar { background: #3a3d44; color: #cfd3d8; }
.term { background: #1d2026; color: #e6e6e6; padding: 3mm 4mm; font: 9.5pt/1.55 Menlo, 'DejaVu Sans Mono', 'Noto Sans Mono CJK TC', monospace; white-space: pre; }
.term .rg { outline-color: #ff4040; display: inline-block; }
.finder { display: flex; background: #fff; min-height: 30mm; }
.side { width: 36mm; background: #f2f4f6; padding: 3mm; font-size: 9.5pt; color: #4a5866; } .side div { padding: 1mm 2mm; border-radius: 4px; } .side .sel { background: #d6dbe1; color: #1d2733; }
.files { display: flex; flex-wrap: wrap; gap: 4mm; padding: 4mm; align-content: flex-start; }
.f { width: 30mm; text-align: center; font-size: 9pt; padding: 2mm; word-break: break-word; } .f .ic { font-size: 22pt; }
.dmg { display: flex; align-items: center; justify-content: center; gap: 10mm; border: 1px solid #9aa5b1; border-radius: 8px; padding: 6mm; max-width: 120mm; margin: 0 auto; background: #fff; }
.arrow { font-size: 28pt; color: #4a5866; }
.dlg { max-width: 105mm; margin: 0 auto; border: 1px solid #9aa5b1; border-radius: 12px; padding: 5mm; text-align: center; background: #f7f8f9; box-shadow: 0 2px 10px rgba(0,0,0,.15); }
.dicon { font-size: 22pt; } .dtext { font-size: 10.5pt; margin: 2mm 0 4mm; }
.dbtns { display: flex; gap: 3mm; justify-content: center; } .btn { padding: 1.5mm 5mm; border-radius: 6px; background: #e4e8ec; font-size: 10pt; } .btn.blue { background: #0a64d8; color: #fff; }
.mbar { display: flex; align-items: center; gap: 4mm; background: #eceff2; border: 1px solid #c9d1d9; border-radius: 6px; padding: 1.5mm 4mm; font-size: 11pt; max-width: 150mm; margin: 0 auto; }
.mbar .sp { flex: 1; } .apple::before { content: '●'; color: #444; }
.menu { width: 55mm; margin: 1mm 0 0 auto; margin-right: calc(50% - 75mm + 20mm); border: 1px solid #c9d1d9; border-radius: 8px; padding: 2mm; background: #fff; font-size: 10pt; box-shadow: 0 2px 8px rgba(0,0,0,.12); }
.menu div { padding: 1mm 2mm; }
.keys { text-align: center; margin: 2mm 0; } .key { display: inline-block; border: 1.5px solid #9aa5b1; border-bottom-width: 4px; border-radius: 6px; padding: 2mm 5mm; font: bold 12pt Arial; background: #fff; } .plus { font-size: 16pt; color: #4a5866; }
.spot { max-width: 120mm; margin: 0 auto; border-radius: 12px; background: #f2f4f6; border: 1px solid #c9d1d9; padding: 3mm; box-shadow: 0 2px 10px rgba(0,0,0,.15); }
.sbar { font-size: 15pt; padding: 1mm 2mm 3mm; border-bottom: 1px solid #d6dbe1; } .sres { margin-top: 3mm; padding: 2mm 3mm; background: #0a64d8; color: #fff; border-radius: 6px; font-size: 11pt; }
.copy { display: flex; align-items: center; gap: 3mm; border: 1.5px solid #9aa5b1; background: #f2f4f6; border-radius: 6px; padding: 2mm 3mm; margin: 1.5mm 0; }
.copy code { font: 9.5pt Menlo, 'DejaVu Sans Mono', 'Noto Sans Mono CJK TC', monospace; white-space: nowrap; }
.cn { flex: none; width: 6mm; height: 6mm; border-radius: 50%; background: #1d2733; color: #fff; font: bold 9pt/6mm Arial; text-align: center; }
.form { padding: 5mm; background: #fff; font-size: 11pt; } .form div { display: inline-block; padding: 1mm 2mm; }
table.check { border-collapse: collapse; width: 100%; font-size: 13pt; } table.check td, table.check th { border: 1px solid #c9d1d9; padding: 3mm; text-align: left; }
table.check th { background: #1d2733; color: #fff; } table.check td:first-child { width: 12mm; text-align: center; font-size: 18pt; }
code { font-family: Menlo, 'DejaVu Sans Mono', monospace; }
.url { background: #fff; border: 1px solid #c9d1d9; border-radius: 6px; margin: 2mm 4mm; padding: 1mm 3mm; font-size: 9.5pt; color: #4a5866; }
.page { background: #fff; padding: 6mm; text-align: center; } .pyh { font-size: 13pt; margin-bottom: 4mm; }
.ybtn { display: inline-block; background: #ffd343; border: 1px solid #d1a800; border-radius: 6px; padding: 2.5mm 6mm; font: bold 12pt Arial; color: #1d2733; }
.toc ol { font-size: 13pt; line-height: 2; }
"""


def build():
    cover = """<div class='cover'><h1>Manual Assistant<br>Installation Guide</h1><div class='sub'>For the person setting up the Mac</div>
<div class='box'>• Do the steps in order.<br>• <span style='outline:3px solid #e00000;border-radius:4px;padding:0 2mm'>Red box</span> = click here.<br>
• Grey line = copy it and paste it into Terminal (pages A and B show how).<br>• Pictures marked with a window frame are drawings of what you will see.</div></div>"""
    toc = "<div class='toc' style='page-break-after:always'><h2>Steps</h2><ol style='list-style:none;padding:0'>" + "".join(f"<li>{t}</li>" for t, _ in P if "continued" not in t) + "</ol></div>"
    body = "".join(f"<section><h2>{t}</h2>{c}</section>" for t, c in P)
    return f"<!doctype html><html lang='en'><head><meta charset='utf-8'><style>{CSS}</style></head><body>{cover}{toc}{body}</body></html>"


html = build()
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page()
    pg.set_content(html, wait_until="networkidle")
    pg.pdf(path=str(OUT), format="A4", print_background=True, display_header_footer=True, header_template="<span></span>",
           footer_template="<div style='width:100%;font-size:8px;color:#6b7785;text-align:center;font-family:sans-serif'>Manual Assistant — Installation Guide · <span class='pageNumber'></span> / <span class='totalPages'></span></div>",
           margin={"top": "14mm", "bottom": "16mm", "left": "14mm", "right": "14mm"})
    br.close()
print("written", OUT, round(OUT.stat().st_size / 1e6, 1), "MB")
