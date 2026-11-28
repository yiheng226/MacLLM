"""把截圖和中文說明組成 PDF 使用說明書。
用法：python3 產生說明書.py <截圖資料夾> <輸出的 PDF>
截圖由 截圖程式.py 產生（紅圈和數字已經畫在圖上，說明裡的步驟編號對應圖上的數字）。
"""
import base64, io, re, sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright

SHOTS = Path(sys.argv[1]); OUT = Path(sys.argv[2])


def img(name, cap=""):
    """截圖縮成適合列印的大小，直接放進網頁裡。"""
    im = Image.open(SHOTS / f"{name}.png").convert("RGB")
    w = 1700
    if im.width > w:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=84, optimize=True)
    src = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    return f'<figure><img src="{src}">{f"<figcaption>{cap}</figcaption>" if cap else ""}</figure>'


def steps(*xs):
    return "<ol class='steps'>" + "".join(f"<li>{x}</li>" for x in xs) + "</ol>"


def tip(x):
    return f"<div class='tip'><b>提醒</b>{x}</div>"


def term(lines):
    return "<div class='term'><div class='bar'><i></i><i></i><i></i><span>示意圖：終端機視窗</span></div><pre>" + "\n".join(lines) + "</pre></div>"


def finder(names):
    return ("<div class='finder'><div class='bar'><i></i><i></i><i></i><span>示意圖：資料夾</span></div><div class='files'>" +
            "".join(f"<div class='f {'hi' if hi else ''}'><div class='ic'>{'⚙' if n.endswith('.command') else '📁' if '.' not in n else '📄'}</div>{n}</div>" for n, hi in names) +
            "</div></div>")


FOLDER = [("app", False), ("data", False), ("Start.command", True), ("Stop.command", True), ("Autostart On.command", True), ("Autostart Off.command", True), ("README.md", False), ("requirements.txt", False), ("run.py", False)]

CH = []   # (部分, 標題, 內容)

# ---------------- 第一部分 安裝與啟動
CH.append(("安裝與啟動", "開始之前要準備的東西", f"""
<p>這套系統完全在你的 Mac 上執行，文件和問題都不會送到外面。第一次安裝前，請先準備好下面三樣：</p>
<table class='req'><tr><th>要準備的</th><th>怎麼準備</th></tr>
<tr><td>Python 3.9 以上</td><td>到 python.org 下載安裝（Mac 內建的通常太舊）。</td></tr>
<tr><td>Ollama</td><td>到 ollama.com 下載 Ollama 的 App 安裝。它負責在這台 Mac 上執行模型。</td></tr>
<tr><td>模型</td><td>打開「終端機」App，各貼一行、按 Enter，等它下載完：<br>
<code>ollama pull phi4-mini</code>（回答問題用）<br><code>ollama pull nomic-embed-text</code>（找資料用）<br>
<code>ollama pull gemma4:e4b</code>（只有 Test 分頁出題時用，可以晚點再裝）</td></tr></table>
{tip("第一次安裝需要連網路下載套件和模型；裝好之後，平常使用不需要網路。")}
"""))
CH.append(("安裝與啟動", "把系統放到 Mac 上", f"""
<p>從 GitHub 下載後，把「正式版」資料夾放到你想放的位置（例如「文件」裡），資料夾裡會有這些檔案：</p>
{finder(FOLDER)}
<p>從網路下載的檔案，macOS 會擋住不讓你點兩下執行。第一次（以及每次更新後）要做一次：</p>
{steps("打開「終端機」App。", "輸入 <code>cd </code>（cd 後面有一個空格），然後把「正式版」資料夾拖進終端機視窗，按 Enter。",
       "貼上這一行，按 Enter：<br><code>xattr -dr com.apple.quarantine . &amp;&amp; chmod +x *.command</code>",
       "沒有出現任何訊息就是成功了。")}
"""))
CH.append(("安裝與啟動", "啟動：點兩下 Start", f"""
{steps("在「正式版」資料夾裡點兩下 <b>Start</b>。", "會跳出一個終端機視窗。第一次會自動安裝，要等幾分鐘；之後每次只要幾秒。",
       "準備好後，瀏覽器會自己打開系統的網址 <code>http://127.0.0.1:8000</code>。可以把這個網址加到書籤。")}
{term(["  Manual Assistant", "  ----------------", "", "  First start: setting things up. This takes a few minutes and needs the internet once.", "", "  Setup finished.", "", "  Ollama is running.", "  Models found: 2 for answering, 1 for matching.", "", "  Starting. Keep this window open while you use the assistant.", "", "  Started: http://127.0.0.1:8000"])}
{tip("這個終端機視窗開著，系統就在執行；用的時候不要關掉它。已經在執行時再點一次 Start，不會開第二個，只會把瀏覽器打開。")}
<p>如果視窗裡出現 <i>No answer model was found</i> 或 <i>No matching model was found</i>，表示少了模型，照「開始之前要準備的東西」裝好再點 Start。</p>
"""))
CH.append(("安裝與啟動", "停止", f"""
<p>兩種方法都可以：</p>
{steps("把 Start 跳出來的那個終端機視窗關掉；或", "在「正式版」資料夾裡點兩下 <b>Stop</b>，看到 <i>Stopped.</i> 就完成了。")}
{tip("停止不會刪掉任何資料。帳號、文件、對話都存在資料夾裡的 data，下次啟動都還在。")}
"""))
CH.append(("安裝與啟動", "開機自動啟動（正式要用的電腦才需要）", f"""
<p>打開之後，這台 Mac 一登入就會在背景啟動，不會跳出視窗；萬一當掉，約 4 秒後會自己重新啟動。網址一樣是 <code>http://127.0.0.1:8000</code>。</p>
<h3>打開</h3>
{steps("先點兩下 <b>Start</b>，等它裝好、瀏覽器打開過一次（第一次要裝東西，只需要做一次）。", "關掉 Start 的終端機視窗。",
       "點兩下 <b>Autostart On</b>。", "視窗出現 <i>Autostart is on.</i> 就完成了，按 Return 關掉視窗。", "用瀏覽器打開 <code>http://127.0.0.1:8000</code> 確認可以用。")}
{term(["  Manual Assistant", "  ----------------", "", "  Autostart is on. The assistant now runs in the background at http://127.0.0.1:8000", "  and starts by itself after you log in. To turn it off, double-click Autostart Off.", "", "  Press Return to close."])}
<h3>關掉</h3>
{steps("點兩下 <b>Autostart Off</b>。", "視窗出現 <i>Autostart is off</i> 就完成了，背景那一個也會一起停止。", "之後要用，就照平常點兩下 Start。")}
{tip("打開自動啟動時，點 Stop 停不住它（停了會自己再起來），要停就點 Autostart Off。<br>把資料夾搬到別的地方之後，要先點 Autostart Off、再點 Autostart On。<br>Ollama 也要設成開機啟動（Ollama 的 App 預設就會）。")}
"""))

# ---------------- 第二部分 第一次使用
CH.append(("第一次使用", "設定管理員帳號", f"""
<p>第一次打開網址時，會要你建立第一個管理員。這個畫面只會出現一次，系統沒有預設密碼。</p>
{img("01_setup")}
{steps("帳號（登入時用，例如 admin）。", "名字（畫面右上角會顯示）。", "密碼，至少 8 個字。", "按 <b>Create administrator</b>。")}
{tip("右上角的 EN／BM 可以切換英文和馬來文。")}
"""))
CH.append(("第一次使用", "登入、登出", f"""
{img("03_login")}
{steps("帳號。", "密碼。", "按 <b>Sign in</b>。")}
<p>要登出，按畫面右上角的 <b>Sign out</b>。</p>
"""))
CH.append(("第一次使用", "畫面上的分頁", f"""
{img("02_tabs")}
<table class='req'><tr><th>分頁</th><th>做什麼</th><th>誰看得到</th></tr>
<tr><td>Ask</td><td>問問題、看回答和出處、對話記錄</td><td>所有人</td></tr>
<tr><td>Users</td><td>新增帳號、改身分、停用、重設密碼</td><td>管理員</td></tr>
<tr><td>Access</td><td>設定每個人看得到哪些文件</td><td>管理員</td></tr>
<tr><td>Documents</td><td>放入手冊、圖片、連結，管理資料夾</td><td>管理員</td></tr>
<tr><td>Test</td><td>自動出題，檢查一份文件答得準不準</td><td>管理員</td></tr>
<tr><td>Settings</td><td>選模型、調整找資料和出圖的方式</td><td>管理員</td></tr></table>
"""))
CH.append(("第一次使用", "確認用哪個模型", f"""
<p>系統會自動各選一個模型。第一次使用時，到 <b>Settings</b> 確認一下：</p>
{img("04_models")}
{steps("<b>Answer model</b>：回答問題的模型，選 phi4-mini。", "<b>Matching model</b>：找資料用的模型，選 nomic-embed-text。", "改過的話，按右下角的 <b>Save</b>。")}
{tip("換了 Matching model 再按 Save 時，系統會提醒：所有文件會重新處理一次（會自動進行）。")}
"""))

# ---------------- 第三部分 放資料
CH.append(("放資料", "建立資料夾", f"""
<p>文件、圖片、連結都可以分資料夾放。資料夾也用來設定權限（例如某些人只看得到某個資料夾）。</p>
{img("06_newfolder")}
{steps("到 <b>Documents</b>，按 <b>New folder</b>，輸入資料夾名稱。", "按 <b>Create</b>。")}
{img("05_folder")}
{steps("上方的路徑可以回到上一層；左邊是資料夾樹，點一下就打開。", "右邊是目前資料夾裡的東西。")}
{tip("要放進某個資料夾，先打開那個資料夾，再按 Add file、Add link 或 Import items。資料夾裡可以再開資料夾；也可以把東西用滑鼠拖到別的資料夾。")}
"""))
CH.append(("放資料", "放入手冊（PDF 或 Word）", f"""
{img("05_addfile")}
{steps("按 <b>Add file</b>，再按 <b>Choose file</b> 選要放的手冊（PDF 或 Word 的 .docx）。", "按 <b>Add file</b>。")}
<p>系統會先檢查檔案，建議一種切段的方式（通常選它建議的就好）：</p>
{img("05_analysis")}
{steps("按 <b>Start processing</b>。")}
<p>處理完，卡片上的狀態會變成可以用。處理的時候大家照樣可以問問題。</p>
{tip("同一份手冊有新版時，在卡片的「⋯」選 Replace 換掉，舊版會用到新版處理完為止。也可以直接把電腦上的檔案拖進右邊的窗格。")}
"""))
CH.append(("放資料", "加一張品項圖片", f"""
<p>產品照片、耗材照片、接線圖、面板示意圖都可以放。客人問到時，系統會把相關的圖放在回答下面。</p>
{img("07_addpic")}
{steps("按 <b>Add file</b>，選一張 PNG 或 JPG。", "牌子（Brand）。", "型號（Model）：客人問題裡出現這個型號，就會出這張圖。同一個型號只能用在一張圖上。",
       "描述（Description）：寫圖上是什麼、什麼時候會用到。客人沒講型號時，系統靠這段文字找圖，所以要寫得像客人會問的話。",
       "More details（可以不填）：群組、類別、品名、料號、重量、單位、顏色。", "按 <b>Add file</b>。")}
{tip("牌子、型號、描述至少要填一個。接線圖、面板示意圖這類沒有型號的圖，只寫描述就可以。")}
"""))
CH.append(("放資料", "用表格一次匯入圖片和連結", f"""
<p>圖片很多時，用表格一次放進去比較快。先打開要放的資料夾，再按 <b>Import items</b>。</p>
{img("08_import1")}
{steps("按 <b>Download a blank table</b> 下載空白表格，用 Excel 打開填寫：一列一張圖（或一個連結）。",
       "選填好的表格（.csv 或 .xlsx）。", "選這些圖片檔（可以一次選很多張），然後按 <b>Check</b>。")}
<table class='req'><tr><th>欄位</th><th>要填什麼</th></tr>
<tr><td>File</td><td>圖片的檔名，要和選的圖片檔名一模一樣（例如 PX-5800.png）。連結這欄留空。</td></tr>
<tr><td>Link</td><td>連結的網址（http 或 https 開頭）。圖片這欄留空。</td></tr>
<tr><td>Brand／Model／Description</td><td>牌子、型號、描述。圖片至少填一個；連結要填 Description。</td></tr>
<tr><td>其他欄位</td><td>Group、Category、Item name、Item code、Weight、Unit、Color，可以不填。</td></tr></table>
{img("08_import2")}
{steps("每一列都會檢查；有問題的列會標出原因（例如找不到檔名、型號重複），不會被匯入。", "確認後按 <b>Import</b>（按鈕上會寫要匯入幾個）。")}
{img("08_import3")}
{steps("完成後會顯示匯入了幾個、略過幾列。")}
"""))
CH.append(("放資料", "加一個連結", f"""
<p>公司自己的網頁（例如驅動程式下載頁、保固申請表、價目表）可以加成連結。客人問到時，連結會列在回答下面。</p>
{img("09_addlink")}
{steps("按 <b>Add link</b>，貼上網址（要 http 或 https 開頭）。", "寫描述：這個網頁是什麼、什麼時候會用到。系統靠這段文字找連結。", "按 <b>Create</b>。")}
{tip("連結只會列在回答下面讓客人點，不會拿來回答問題的內容。")}
"""))
CH.append(("放資料", "改資料、搬移、刪除", f"""
<p>每張卡片右上角都有「⋯」，按下去可以選要做什麼：</p>
{img("10_menu")}
{steps("按卡片右上角的「⋯」。", "<b>Edit details</b>：改圖片的牌子、型號、描述，或連結的網址和描述。", "<b>Move</b>：搬到別的資料夾。")}
<p>選單裡還有 Preview（預覽）、Rename（改名）、Replace（換新版）、Delete（刪除）。</p>
{img("10_edit")}
{steps("改型號。", "改描述。", "按 <b>Save</b>。改完馬上生效。")}
{img("11_move", "搬移：選要搬去的資料夾，按 Move。")}
{tip("在卡片上按滑鼠右鍵也會出現同一個選單；也可以直接把卡片拖到左邊的資料夾。資料夾要先清空才能刪除。")}
"""))

# ---------------- 第四部分 人和權限
CH.append(("帳號與權限", "新增使用者", f"""
{img("12_adduser")}
{steps("到 <b>Users</b>，按 <b>Add user</b>，填帳號。", "名字。", "身分：<b>User</b> 只能問問題；<b>Administrator</b> 什麼都能管。", "密碼，至少 8 個字。", "按 <b>Create</b>。")}
{img("12_users", "使用者清單：每個人旁邊可以重設密碼、停用。")}
{tip("新增的使用者預設看得到全部文件。不給他看的，到 Access 取消勾選（下一章）。")}
"""))
CH.append(("帳號與權限", "設定誰看得到哪些文件", f"""
{img("13_access_all")}
{steps("到 <b>Access</b>，在左邊選一個人。", "右邊勾選他看得到的資料夾或文件。新的使用者預設 <b>All manuals</b> 全部打勾。")}
<p>要讓他看不到某個資料夾，把那個資料夾的勾取消：</p>
{img("13_access_some")}
{steps("取消勾選的資料夾，裡面的東西他都看不到，問問題時也不會從那裡找答案、不會出那裡的圖和連結。")}
{tip("勾整個資料夾（旁邊有 Whole folder），之後放進去的新文件他也看得到；只勾個別文件，新文件預設看不到。管理員永遠看得到全部。改了馬上生效，不用按儲存。")}
"""))

# ---------------- 第五部分 問問題
CH.append(("問問題", "問問題、看回答", f"""
{img("14_ask_type")}
{steps("到 <b>Ask</b>，在框裡打問題。", "按箭頭（或按 Enter）送出。")}
{img("14_answer")}
{steps("回答裡的數字是出處，按下去可以看原本那一頁。", "<b>Sources</b> 列出這個回答是從哪幾份文件、哪一頁找到的。")}
{tip("手冊裡沒有寫的，系統會回答 <i>Not found in the manual.</i>，不會亂編。輸入框左下的 <b>Look in</b> 可以只查某幾個資料夾或文件，預設是全部。回答到一半想停，按停止鍵。")}
"""))
CH.append(("問問題", "看出處的原頁面", f"""
{img("15_source")}
{steps("右邊會打開原本那一頁，回答用到的段落用框標出來。", "看完按 <b>Close</b> 關掉。")}
{tip("有好幾個出處時，用上方的 Previous／Next 切換。")}
"""))
CH.append(("問問題", "打字時的推薦問題", f"""
<p>大家問過、而且答得出來的問題，會在打字時推薦給所有人，被問越多次的排越前面。</p>
{img("16_suggest")}
{steps("打兩個字以上，框上方會出現推薦。", "用滑鼠點一個，或用上下鍵選、按 Enter，問題會填進框裡（不會自己送出），確認後再送出。")}
{tip("按 Tab 直接填入第一個推薦；按 Esc 關掉推薦。不想被推薦的問題，管理員可以在 Settings 刪掉（見「管理推薦問題」）。")}
"""))
CH.append(("問問題", "回答下面的相關圖片", f"""
<p>問題裡有某張圖的型號，或問題和某張圖的描述很像時，回答下面會出現 <b>Related items</b>。</p>
{img("17_items")}
{steps("相關的圖。按一下可以放大。")}
{img("17_zoom")}
{steps("放大後下面會顯示牌子、型號和描述。按 Close 或 Esc 關掉。")}
"""))
CH.append(("問問題", "「你指的是哪一款？」", f"""
<p>客人沒講型號、好幾張圖都差不多像時，系統不會亂出，而是列出來請客人選：</p>
{img("18_choices")}
{steps("<b>Which one do you mean?</b> 下面的按鈕是候選的型號，點一個就好。也可以直接打型號回答。")}
{img("18_picked")}
{steps("選了之後，回答下面就只出那一張圖。")}
"""))
CH.append(("問問題", "回答下面的相關連結", f"""
{img("19_links")}
{steps("問題和某個連結的描述很像時，回答下面會出現 <b>Related links</b>。點一下會在新分頁打開。")}
{tip("就算手冊裡沒有答案（回答 Not found in the manual.），相關的連結還是會列出來，例如驅動程式下載頁。")}
"""))
CH.append(("問問題", "對話記錄", f"""
{img("20_convs")}
{steps("<b>New conversation</b>：開一個新的對話。換一個新話題時建議開新對話。", "左邊列出以前的對話，點一下就打開，可以接著問。", "垃圾桶：刪掉這個對話。")}
{tip("同一個對話裡，系統記得前面講過的型號。例如先問「PX-5800 怎麼換碳粉」，再問「它能印幾頁」，系統知道是在講 PX-5800。按 <b>Hide conversations</b> 可以把左邊收起來。")}
"""))

# ---------------- 第六部分 管理
CH.append(("管理與設定", "Test：檢查一份文件答得準不準", f"""
<p>放入新手冊後，可以先讓系統自己出題、自己回答，看準不準，再給大家用。</p>
{img("21_test1")}
{steps("選要檢查的文件。", "選出題的模型（選大一點的，例如 gemma4:e4b）。", "要出幾題手冊裡有答案的題目。", "另外再出幾題手冊裡沒有答案的題目（檢查會不會亂編）。", "按 <b>Write questions</b>，等它出完題。")}
{img("21_test2")}
{steps("出好的題目和每題應該在第幾頁。", "按 <b>Ask all</b>，一題一題問。")}
{img("21_test3")}
{steps("結果：找對段落的比例、答出來的比例、沒答案的題目有沒有正確說找不到、平均多快。綠色是好的，紅色是要注意的。")}
{tip("Test 問的問題不會存進對話記錄，也不會變成推薦問題。")}
"""))
CH.append(("管理與設定", "設定：圖片和連結要多像才出", f"""
{img("22_items")}
{steps("<b>By model number or description</b>：照型號或描述出圖和連結（預設）。選 Do not show pictures or links 就都不出。",
       "<b>How close the closest picture must be</b>：最像的那張要多像才出（預設 60%）。調高：比較少亂出，但也比較常不出；調低則相反。",
       "<b>Pictures this close count as a tie</b>：幾張差這麼多以內就算差不多，會列出來請客人選（預設 1%）。")}
{tip("預設值是測試過的；沒有特別原因不用改。改完要按右下角的 Save。")}
"""))
CH.append(("管理與設定", "設定：意思一樣的字（對照表）", f"""
<p>客人講的字和資料上寫的不一樣時（例如客人說 red，資料寫 magenta），把它們寫成一組，找圖和連結時就會一起找。</p>
{img("23_syn")}
{steps("一行一組，同一組的字用逗號隔開，例如：<code>red, magenta, 紅色, 洋紅色</code>。")}
{tip("只是多加字一起找，不會把沒寫到這些字的圖排除。每一組至少要兩個字。")}
"""))
CH.append(("管理與設定", "設定：管理推薦問題", f"""
{img("24_sugadmin")}
{steps("<b>Find</b>：打字找某個推薦問題。", "<b>Delete</b>：刪掉不想再被推薦的問題（例如打錯字的、不該公開的）。")}
<p>旁邊的 <i>asked 1×</i> 是被問過幾次。</p>
"""))
CH.append(("管理與設定", "儲存設定", f"""
{img("24_save")}
{steps("設定頁改了任何東西，都要按右下角的 <b>Save</b> 才會生效。<b>Reset to defaults</b> 會改回預設值。")}
"""))
CH.append(("附錄", "常見問題", """
<table class='req'><tr><th>狀況</th><th>怎麼辦</th></tr>
<tr><td>網址打不開</td><td>系統沒有在執行。點兩下 Start（或確認開機自動啟動有打開）。</td></tr>
<tr><td>一直回答不出來、或說模型沒有回應</td><td>Ollama 沒開。打開 Ollama 的 App，再問一次。</td></tr>
<tr><td>點 Start 的視窗寫 Already running</td><td>系統已經在執行了（例如開了開機自動啟動），它會直接打開瀏覽器，照常使用就好。</td></tr>
<tr><td>某個人說找不到某份文件</td><td>到 Access 看他有沒有勾那份文件或資料夾。</td></tr>
<tr><td>某個人忘記密碼</td><td>管理員到 Users，按他那一列的 Reset password。</td></tr>
<tr><td>問了卻沒出圖</td><td>問題裡加上型號試試；或到 Documents 把那張圖的描述寫得更像客人會問的話。</td></tr>
<tr><td>出了不相干的圖</td><td>把那張圖的描述寫得更明確；或到 Settings 把 How close the closest picture must be 調高一點。</td></tr>
<tr><td>想搬到另一台 Mac</td><td>把整個「正式版」資料夾（包含 data）複製過去，在新的 Mac 上照「把系統放到 Mac 上」做一次，再點 Start。</td></tr></table>
"""))

CSS = """
@page { size: A4; margin: 16mm 15mm 18mm 15mm; }
body { font-family: 'Noto Sans CJK TC', 'PingFang TC', sans-serif; color: #1d2733; font-size: 10.5pt; line-height: 1.65; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; page-break-after: always; }
.cover h1 { font-size: 30pt; margin: 0 0 6mm; } .cover .sub { font-size: 13pt; color: #4a5866; }
.cover .box { margin-top: 18mm; border: 1.5px solid #1d2733; border-radius: 6px; padding: 6mm 8mm; font-size: 10.5pt; }
.ring { display: inline-block; width: 15px; height: 15px; border: 2.5px solid #e00000; border-radius: 4px; vertical-align: -3px; }
.dot { display: inline-block; width: 18px; height: 18px; border-radius: 50%; background: #e00000; color: #fff; font: bold 11px/18px sans-serif; text-align: center; vertical-align: 1px; }
.toc { page-break-after: always; } .toc h2 { font-size: 18pt; }
.toc .part { font-weight: 700; margin-top: 4mm; } .toc ol { margin: 1mm 0 0 0; padding-left: 7mm; } .toc li { margin: .4mm 0; }
section { page-break-before: always; } section.cont { page-break-before: auto; margin-top: 10mm; }
.partname { font-size: 9pt; color: #6b7785; letter-spacing: .1em; }
h2 { font-size: 17pt; margin: 1mm 0 4mm; border-bottom: 2px solid #1d2733; padding-bottom: 2mm; }
h3 { font-size: 12pt; margin: 5mm 0 2mm; }
figure { margin: 3mm 0; page-break-inside: avoid; } figure img { display: block; max-width: 100%; max-height: 108mm; margin: 0 auto; border: 1px solid #c9d1d9; border-radius: 4px; }
.keep { page-break-inside: avoid; }
figcaption { font-size: 9pt; color: #4a5866; margin-top: 1mm; }
ol.steps { counter-reset: s; list-style: none; padding-left: 0; margin: 2mm 0 4mm; }
ol.steps li { counter-increment: s; position: relative; padding-left: 9mm; margin: 1.5mm 0; page-break-inside: avoid; }
ol.steps li::before { content: counter(s); position: absolute; left: 0; top: 1px; width: 6mm; height: 6mm; border-radius: 50%; background: #e00000; color: #fff; font: bold 9pt/6mm sans-serif; text-align: center; }
.tip { background: #f2f6fa; border-left: 4px solid #1d5c99; padding: 2.5mm 4mm; margin: 3mm 0; page-break-inside: avoid; } .tip b { display: block; color: #1d5c99; }
code { font-family: Menlo, 'DejaVu Sans Mono', monospace; background: #eef1f4; padding: 0 1.2mm; border-radius: 3px; font-size: 9.5pt; word-break: break-all; }
table.req { border-collapse: collapse; width: 100%; margin: 3mm 0; page-break-inside: avoid; } table.req th, table.req td { border: 1px solid #c9d1d9; padding: 2mm 3mm; vertical-align: top; text-align: left; }
table.req th { background: #1d2733; color: #fff; }
.term, .finder { border: 1px solid #9aa5b1; border-radius: 6px; overflow: hidden; margin: 3mm 0; page-break-inside: avoid; }
.bar { background: #e4e8ec; padding: 1.5mm 3mm; font-size: 8.5pt; color: #4a5866; } .bar i { display: inline-block; width: 9px; height: 9px; border-radius: 50%; background: #c4ccd4; margin-right: 4px; } .bar span { margin-left: 3mm; }
.term pre { margin: 0; background: #1d2026; color: #e6e6e6; padding: 3mm 4mm; font-size: 8.5pt; line-height: 1.5; white-space: pre-wrap; }
.files { display: flex; flex-wrap: wrap; gap: 3mm; padding: 4mm; background: #fff; }
.f { width: 30mm; text-align: center; font-size: 8.5pt; padding: 2mm; border-radius: 4px; word-break: break-all; } .f .ic { font-size: 20pt; } .f.hi { outline: 2.5px solid #e00000; }
"""


def build():
    parts = list(dict.fromkeys(p for p, _, _ in CH))
    toc = "".join(f"<div class='part'>{p}</div><ol start='{1 + [c[0] for c in CH].index(p)}'>" + "".join(f"<li>{t}</li>" for pp, t, _ in CH if pp == p) + "</ol>" for p in parts)
    keep = lambda c: re.sub(r"(<figure>.*?</figure>)\s*(<ol class='steps'>.*?</ol>)", r"<div class='keep'>\1\2</div>", c, flags=re.S)
    body = "".join(f"<section><div class='partname'>{p}　·　第 {i + 1} 章</div><h2>{t}</h2>{keep(c)}</section>" for i, (p, t, c) in enumerate(CH))
    cover = f"""<div class='cover'><h1>手冊問答系統<br>使用說明書</h1><div class='sub'>Manual Assistant　·　2026 年 11 月版</div>
<div class='box'><b>怎麼看這本說明書</b><br>
・畫面上的字是英文（右上角可以換成馬來文），說明是中文。<br>
・圖上的 <span class='ring'></span> 紅框是要看或要按的地方，<span class='dot'>1</span> 數字是順序，對應圖下面同樣編號的步驟。<br>
・圖裡的公司、產品、人名都是示範用的假資料。<br>
・標「示意圖」的是畫出來的樣子，不是實際截圖。</div></div>"""
    return f"<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><style>{CSS}</style></head><body>{cover}<div class='toc'><h2>目錄</h2>{toc}</div>{body}</body></html>"


html = build()
Path(OUT.with_suffix(".html")).write_text(html, encoding="utf-8")
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page()
    pg.set_content(html, wait_until="networkidle")
    pg.pdf(path=str(OUT), format="A4", print_background=True, display_header_footer=True,
           header_template="<span></span>",
           footer_template="<div style='width:100%;font-size:8px;color:#6b7785;text-align:center;font-family:sans-serif'>手冊問答系統 使用說明書　·　<span class='pageNumber'></span> / <span class='totalPages'></span></div>",
           margin={"top": "16mm", "bottom": "18mm", "left": "15mm", "right": "15mm"})
    br.close()
print("寫好", OUT, round(OUT.stat().st_size / 1e6, 1), "MB")
