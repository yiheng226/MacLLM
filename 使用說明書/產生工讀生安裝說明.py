"""給工讀生的安裝說明（中文 PDF）：裝 Ollama、Amphetamine、把系統拿下來、點 Start、打開開機自動啟動。
用法：python3 產生工讀生安裝說明.py <截圖資料夾> <輸出的 PDF>
截圖資料夾要有：s_ollama.png、s_amph.png（已畫好紅框）、01_setup_crop.png（英文說明書的 01_setup 裁成只剩中間的表單）。終端機的畫面是照實際跑出來的字畫的示意圖。
"""
import base64, io, re, sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

SHOTS = Path(sys.argv[1]); OUT = Path(sys.argv[2])


def img(name, cap=""):
    im = Image.open(SHOTS / f"{name}.png").convert("RGB")
    if im.width > 1700:
        im = im.resize((1700, round(im.height * 1700 / im.width)), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=84, optimize=True)
    return f'<figure><img src="data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode()}">{f"<figcaption>{cap}</figcaption>" if cap else ""}</figure>'


def steps(*xs):
    return "<ol class='steps'>" + "".join(f"<li>{x}</li>" for x in xs) + "</ol>"


def tip(x, head="提醒"):
    return f"<div class='tip'><span class='th'>{head}</span>{x}</div>"


def term(lines, title="示意圖：終端機視窗（字是實際跑出來的）"):
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f"<div class='term'><div class='bar'><i></i><i></i><i></i><span>{title}</span></div><pre>" + "\n".join(esc(l) for l in lines) + "</pre></div>"


def cmd(lines):
    """要貼的指令：每一行一個框，旁邊寫第幾行。"""
    esc = lambda s: s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "<table class='cmd'>" + "".join(f"<tr><td class='n'>{i + 1}</td><td><code>{esc(l)}</code></td></tr>" for i, l in enumerate(lines)) + "</table>"


def finder(names, title):
    return (f"<div class='finder'><div class='bar'><i></i><i></i><i></i><span>{title}</span></div><div class='files'>" +
            "".join(f"<div class='f {'hi' if hi else ''}'><div class='ic'>{ic}</div>{n}</div>" for ic, n, hi in names) + "</div></div>")


CLONE = ["cd ~", "git clone https://github.com/yiheng226/MacLLM.git", "cd MacLLM", "git config core.sparseCheckout true",
         "printf '/正式版/\\n/使用說明書/Manual_Assistant_User_Guide.pdf\\n' > .git/info/sparse-checkout",
         "git read-tree -mu HEAD", "cd 正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command"]

CH = []
CH.append(("開始之前", f"""
<p>這份說明教你把「手冊問答系統」裝到一台 Mac 上，照順序做完就好，全部大約 30～60 分鐘（大部分時間在等下載）。</p>
<table class='req'><tr><th>要準備的</th><th>說明</th></tr>
<tr><td>一台 Mac</td><td>Apple 晶片（M1 以後）比較快；硬碟至少留 10 GB 空間。</td></tr>
<tr><td>網路</td><td>安裝時要下載程式和模型；裝好之後平常使用不需要網路。</td></tr>
<tr><td>Apple ID</td><td>從 App Store 下載 Amphetamine 時要用（免費）。</td></tr>
<tr><td>這台 Mac 的登入密碼</td><td>安裝時 Mac 可能會要你輸入。</td></tr></table>
<h3>怎麼打開「終端機」</h3>
{steps("按鍵盤 <b>Command ⌘ + 空白鍵</b>，畫面中間會出現搜尋框。", "打 <code>終端機</code>（英文系統打 <code>Terminal</code>），按 Return。", "跳出一個白色或黑色的視窗，就是終端機。後面說「貼指令」都是貼在這裡：貼上後按一次 Return。")}
{tip("貼指令時一次貼一行，等它跑完、出現新的一行可以打字，再貼下一行。")}
"""))
CH.append(("1. 安裝 Ollama（讓 AI 模型在這台 Mac 上跑）", f"""
{img("s_ollama")}
{steps("用 Safari 打開 <code>https://ollama.com/download/mac</code>，確認上面選的是 <b>macOS</b>。",
       "按 <b>Download manually</b>，會下載一個 <b>Ollama.dmg</b>。")}
<h3>下載好之後</h3>
<ul class='plain'><li>到「下載項目」資料夾，點兩下 <b>Ollama.dmg</b>。</li><li>跳出的視窗裡，把 Ollama 的圖示拖到「應用程式」資料夾。</li><li>到「應用程式」點兩下 <b>Ollama</b> 打開。如果 Mac 問「確定要打開嗎？」，按 <b>打開</b>。</li><li>畫面最上面的選單列出現一個小羊駝圖示，就是 Ollama 在跑了。</li></ul>
{tip("Ollama 裝好後預設會開機自己啟動，不用另外設定。")}
"""))
CH.append(("2. 下載兩個模型", f"""
<p>打開終端機，一行一行貼：</p>
{cmd(["ollama pull phi4-mini", "ollama pull nomic-embed-text", "ollama list"])}
<ul><li>第 1 行：回答問題用的模型，約 2.5 GB，要等幾分鐘。</li><li>第 2 行：找資料用的模型，約 274 MB。</li><li>第 3 行：列出已經裝好的模型，要看得到這兩個。</li></ul>
{term(["$ ollama pull nomic-embed-text", "pulling c71d239df917: 100% ▕██████████████████▏  11 KB", "pulling ce4a164fc046: 100% ▕██████████████████▏   17 B", "pulling 31df23ea7daa: 100% ▕██████████████████▏  420 B", "verifying sha256 digest", "writing manifest", "success", "", "$ ollama list", "NAME                       ID              SIZE      MODIFIED", "nomic-embed-text:latest    0a109f422b47    274 MB    Less than a second ago", "phi4-mini:latest           78fad5d182a7    2.5 GB    8 weeks ago"])}
{tip("看到 <b>success</b> 就是下載完成。系統裡的 Test 分頁還會用到 <code>gemma4:e4b</code>（約 6.6 GB），要用的話再貼 <code>ollama pull gemma4:e4b</code>，可以晚點裝。")}
"""))
CH.append(("3. 安裝 Amphetamine（讓 Mac 不會睡覺）", f"""
<p>Mac 睡著時系統就不能用，所以要裝這個免費的小工具讓 Mac 一直醒著。</p>
{img("s_amph")}
{steps("打開 <b>App Store</b>，搜尋 <b>Amphetamine</b>（開發者是 William Gustafson，免費），按 <b>取得</b> 再按 <b>安裝</b>。")}
<h3>安裝好之後</h3>
<ul class='plain'><li>打開 Amphetamine，畫面最上面的選單列會出現一顆藥丸圖示。</li>
<li>按藥丸圖示，開始一段「不限時間」的工作階段（Indefinitely），讓 Mac 一直醒著。</li>
<li>打開 Amphetamine 的設定，在 <b>General</b> 勾選 <b>Launch Amphetamine at Login</b>（開機登入後自己打開）。</li></ul>
{tip("Mac mini 這種桌上型的，螢幕可以照常關掉，只要 Mac 本身不睡就好。")}
"""))
CH.append(("4. 把系統拿下來", f"""
<p>打開終端機，<b>一行一行</b>貼下面七行，每貼一行按一次 Return：</p>
{cmd(CLONE)}
<ul><li>第 1～3 行：下載系統，並進到它的資料夾。</li><li>第 4～6 行：只留下「正式版」和英文說明書，其他測試用的東西收掉。</li><li>第 7 行：讓 Mac 允許打開這些檔案。</li></ul>
{tip("第一次在這台 Mac 打 <code>git</code> 時，Mac 可能會跳出視窗說要安裝「開發者工具」（command line developer tools）。按 <b>安裝</b>，等它裝完（幾分鐘），再從第 2 行重新貼一次。", "第一次可能會遇到")}
{term(["$ cd ~", "$ git clone https://github.com/yiheng226/MacLLM.git", "Cloning into 'MacLLM'...", "$ cd MacLLM", "$ git config core.sparseCheckout true", "$ printf '/正式版/\\n/使用說明書/Manual_Assistant_User_Guide.pdf\\n' > .git/info/sparse-checkout", "$ git read-tree -mu HEAD", "$ cd 正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command", "", "$ cd ~/MacLLM && ls", "使用說明書", "正式版"])}
<p>做完後，打開 Finder，點側邊欄有<b>小房子</b>的那個（就是你的使用者名稱），裡面的 <b>MacLLM</b> 只會有兩個資料夾：</p>
{finder([("📁", "正式版", True), ("📁", "使用說明書", False)], "示意圖：Finder 裡的 MacLLM")}
"""))
CH.append(("如果已經整份下載過", f"""
<p>如果 MacLLM 裡看到「測試報告」「測試資料」「試驗版」這些資料夾，代表之前是整份下載的。不用重新下載，在終端機一行一行貼：</p>
{cmd(["cd ~/MacLLM", "git config core.sparseCheckout true", "printf '/正式版/\\n/使用說明書/Manual_Assistant_User_Guide.pdf\\n' > .git/info/sparse-checkout", "git read-tree -mu HEAD", "cd 正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command"])}
{tip("正式版裡的 data 資料夾（帳號、文件、對話）不會被刪掉。")}
"""))
CH.append(("5. 點兩下 Start", f"""
<p>打開 Finder → 小房子 → MacLLM → <b>正式版</b>，裡面有這些可以點兩下的檔案：</p>
{finder([("⚙", "Start.command", True), ("⚙", "Stop.command", False), ("⚙", "Autostart On.command", True), ("⚙", "Autostart Off.command", False), ("⚙", "Reset Password.command", False)], "示意圖：正式版資料夾")}
{steps("點兩下 <b>Start</b>。會跳出一個終端機視窗。", "<b>第一次要等幾分鐘</b>（它在安裝需要的東西），之後每次只要幾秒。", "準備好後，瀏覽器會自己打開 <code>http://127.0.0.1:8000</code>。")}
{term(["  Manual Assistant", "  ----------------", "", "  First start: setting things up. This takes a few minutes and needs the internet once.", "", "  Setup finished.", "", "  Ollama is running.", "  Models found: 2 for answering, 1 for matching.", "", "  Starting. Keep this window open while you use the assistant.", "", "  Started: http://127.0.0.1:8000"], "示意圖：Start 的終端機視窗")}
{tip("如果 Mac 說「無法打開」或「無法確認是否有惡意軟體」，代表第 4 步的第 7 行沒有跑到。回到終端機貼：<br><code>cd ~/MacLLM/正式版 && xattr -dr com.apple.quarantine . && chmod +x *.command</code><br>再點一次 Start。", "Mac 擋住不讓打開")}
"""))
CH.append(("6. 建立第一個管理員帳號", f"""
<p>瀏覽器第一次打開時會要你建立管理員。這個畫面只會出現一次。</p>
{img("01_setup_crop")}
{steps("帳號，例如 <code>admin</code>。", "名字。", "密碼，至少 8 個字。<b>請記下來交給負責人</b>。", "按 <b>Create administrator</b>。")}
{tip("之後怎麼使用系統，請看 MacLLM → 使用說明書 裡的英文說明書（Manual_Assistant_User_Guide.pdf）。")}
"""))
CH.append(("7. 打開開機自動啟動", f"""
<p>打開之後，這台 Mac 一登入就會在背景啟動系統，不會跳出視窗；當掉也會自己重新啟動。</p>
{steps("關掉 Start 跳出來的那個終端機視窗（系統會先停掉，沒關係）。", "在 <b>正式版</b> 資料夾點兩下 <b>Autostart On</b>。", "看到 <i>Autostart is on.</i> 就完成了，按 Return 關掉視窗。", "用瀏覽器打開 <code>http://127.0.0.1:8000</code>，確認還打得開。")}
{term(["  Manual Assistant", "  ----------------", "", "  Autostart is on. The assistant now runs in the background at http://127.0.0.1:8000", "  and starts by itself after you log in. To turn it off, double-click Autostart Off.", "", "  Press Return to close."], "示意圖：Autostart On 的終端機視窗")}
{tip("打開自動啟動後，點 Stop 停不住它（停了會自己再起來）；要停就點 <b>Autostart Off</b>。")}
"""))
CH.append(("8. 最後檢查清單", """
<p>每一項做完打勾，全部打勾才算裝好。</p>
<table class='req check'><tr><th style='width:12mm'>✓</th><th>項目</th><th>怎麼確認</th></tr>
<tr><td>☐</td><td>Ollama 裝好、有在跑</td><td>畫面最上面選單列有小羊駝圖示</td></tr>
<tr><td>☐</td><td>兩個模型下載好</td><td>終端機打 <code>ollama list</code>，看得到 phi4-mini 和 nomic-embed-text</td></tr>
<tr><td>☐</td><td>Amphetamine 裝好、一直醒著</td><td>選單列有藥丸圖示，工作階段是不限時間</td></tr>
<tr><td>☐</td><td>Amphetamine 開機會自己打開</td><td>設定 General 裡的 Launch Amphetamine at Login 有勾</td></tr>
<tr><td>☐</td><td>系統拿下來了，只有兩個資料夾</td><td>Finder → 小房子 → MacLLM 裡只有「正式版」「使用說明書」</td></tr>
<tr><td>☐</td><td>Start 跑得起來</td><td>瀏覽器打得開 http://127.0.0.1:8000</td></tr>
<tr><td>☐</td><td>管理員帳號建好、密碼交給負責人</td><td>用這個帳號登入得進去</td></tr>
<tr><td>☐</td><td>開機自動啟動打開了</td><td>點過 Autostart On，看到 Autostart is on.</td></tr>
<tr><td>☐</td><td>重新開機後也能用</td><td>重新開機、登入後，瀏覽器打開 http://127.0.0.1:8000 還打得開</td></tr></table>
"""))

CSS = open(Path(__file__).with_name("工讀生說明樣式.css"), encoding="utf-8").read()
CSS += """
table.cmd { border-collapse: collapse; width: 100%; margin: 3mm 0; page-break-inside: avoid; }
table.cmd td { border: 1px solid #c9d1d9; padding: 2mm 3mm; } table.cmd td.n { width: 8mm; text-align: center; background: #e00000; color: #fff; font-weight: 700; }
table.cmd code { background: none; font-size: 9.5pt; }
table.check td:first-child { font-size: 14pt; text-align: center; }
.tip b { display: inline; color: inherit; } .tip .th { display: block; color: #1d5c99; font-weight: 700; }
.f { width: 40mm; word-break: normal; } ul.plain li { margin: 1.5mm 0; }
"""


def build():
    keep = lambda c: re.sub(r"(<figure>.*?</figure>)\s*(<ol class='steps'>.*?</ol>)", r"<div class='keep'>\1\2</div>", c, flags=re.S)
    toc = "<ol>" + "".join(f"<li>{t}</li>" for t, _ in CH) + "</ol>"
    body = "".join(f"<section><h2>{t}</h2>{keep(c)}</section>" for t, c in CH)
    cover = """<div class='cover'><h1>手冊問答系統<br>安裝說明</h1><div class='sub'>給負責安裝的工讀生　·　2026 年 11 月版</div>
<div class='box'><b>怎麼看這份說明</b><br>
・照章節順序做，每一章做完再往下。<br>
・圖上的 <span class='ring'></span> 紅框是要按的地方，<span class='dot'>1</span> 數字是順序，對應圖下面同樣編號的步驟。<br>
・灰色框裡的指令要貼到「終端機」，一次貼一行，每行按一次 Return。<br>
・標「示意圖」的是畫出來的樣子，裡面的字是實際跑出來的。<br>
・最後一章是檢查清單，全部打勾才算裝好。</div></div>"""
    return f"<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><style>{CSS}</style></head><body>{cover}<div class='toc'><h2>目錄</h2>{toc}</div>{body}</body></html>"


html = build()
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page()
    pg.set_content(html, wait_until="networkidle")
    pg.pdf(path=str(OUT), format="A4", print_background=True, display_header_footer=True, header_template="<span></span>",
           footer_template="<div style='width:100%;font-size:8px;color:#6b7785;text-align:center;font-family:sans-serif'>手冊問答系統 安裝說明　·　<span class='pageNumber'></span> / <span class='totalPages'></span></div>",
           margin={"top": "16mm", "bottom": "18mm", "left": "15mm", "right": "15mm"})
    br.close()
print("寫好", OUT, round(OUT.stat().st_size / 1e6, 1), "MB")
