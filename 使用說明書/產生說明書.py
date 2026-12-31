"""把截圖和英文說明組成 PDF 使用說明書（給客戶看，所以說明文字是英文）。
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
    return f"<div class='tip'><b>Tip</b>{x}</div>"


def term(lines):
    return "<div class='term'><div class='bar'><i></i><i></i><i></i><span>Illustration: Terminal window</span></div><pre>" + "\n".join(lines) + "</pre></div>"


def finder(names):
    return ("<div class='finder'><div class='bar'><i></i><i></i><i></i><span>Illustration: the assistant's folder</span></div><div class='files'>" +
            "".join(f"<div class='f {'hi' if hi else ''}'><div class='ic'>{'⚙' if n.endswith('.command') else '📁' if '.' not in n else '📄'}</div>{n}</div>" for n, hi in names) +
            "</div></div>")


FOLDER = [("app", False), ("data", False), ("Start.command", True), ("Stop.command", True), ("Autostart On.command", True), ("Autostart Off.command", True), ("Reset Password.command", True), ("README.md", False), ("requirements.txt", False), ("run.py", False)]

CH = []   # (part, title, content)

# ---------------- Part 1: Install and start
CH.append(("Install and start", "What you need first", f"""
<p>The assistant runs entirely on your Mac. Your documents and questions never leave it. Before the first install, get these three things ready:</p>
<table class='req'><tr><th>What</th><th>How to get it</th></tr>
<tr><td>Python 3.9 or newer</td><td>Download and install it from python.org (the version that comes with the Mac is usually too old).</td></tr>
<tr><td>Ollama</td><td>Download the Ollama app from ollama.com and install it. It runs the AI models on this Mac.</td></tr>
<tr><td>The models</td><td>Open the <b>Terminal</b> app, paste each line below, press Return and wait for the download to finish:<br>
<code>ollama pull gemma4:e4b</code> (looks things up in the manuals and writes the answers, about 7 to 10 GB)<br><code>ollama pull nomic-embed-text</code> (finds the right passages)</td></tr></table>
{tip("The first install needs the internet to download the packages and models. After that, everyday use works without the internet.")}
"""))
CH.append(("Install and start", "Put the assistant on your Mac", f"""
<p>After downloading, put the assistant's folder where you want to keep it (for example in Documents). The folder contains these files:</p>
{finder(FOLDER)}
<p>The five files marked in red are the ones you double-click: <b>Start</b>, <b>Stop</b>, <b>Autostart On</b>, <b>Autostart Off</b> and <b>Reset Password</b>.</p>
{tip("Keep the whole folder together. The <i>data</i> folder inside it holds all accounts, documents and conversations.")}
"""))
CH.append(("Install and start", "If the Mac blocks Start", f"""
<p>macOS protects you from files downloaded from the internet. The first time you double-click <b>Start</b> (or Stop, Autostart On, Autostart Off, Reset Password), the Mac may refuse to open it and say it cannot check the file for malicious software. This is expected for files that are not from the App Store. Use one of the two ways below. <b>Way 1 is recommended</b>, because it unblocks all five files at once.</p>
<h3>Way 1: unblock the whole folder in Terminal (recommended)</h3>
{steps("Open the <b>Terminal</b> app (in Applications &gt; Utilities, or search for it with Spotlight).",
       "Type <code>cd</code> followed by a space. Do not press Return yet.",
       "Drag the assistant's folder from Finder into the Terminal window. Its location appears after <code>cd</code>. Now press Return.",
       "Paste this line and press Return:<br><code>xattr -dr com.apple.quarantine . &amp;&amp; chmod +x *.command</code>",
       "If nothing is printed, it worked. Double-click <b>Start</b> again.")}
{term(["$ cd /Users/amy/Documents/Manual\\ Assistant", "$ xattr -dr com.apple.quarantine . && chmod +x *.command", "$"])}
<h3>Way 2: allow one file in System Settings</h3>
<p>Use this right after the Mac has blocked a file. It allows only that one file, so you may need to repeat it for Stop, Autostart On, Autostart Off and Reset Password.</p>
{steps("Double-click <b>Start</b> once and close the warning (click <b>Done</b> or <b>OK</b>; do not move it to the Bin).",
       "Choose Apple menu &gt; <b>System Settings</b>, then click <b>Privacy &amp; Security</b> in the sidebar. Scroll down to the <b>Security</b> section.",
       "You will see a message that Start.command was blocked. Click <b>Open Anyway</b>. This button only appears for about an hour after the file was blocked.",
       "Enter your Mac login password and click OK. From now on, Start opens with a normal double-click.")}
<p>On older macOS versions (macOS 14 Sonoma and earlier) you can instead hold the Control key, click <b>Start</b>, choose <b>Open</b>, then click <b>Open</b> again.</p>
{tip("Do this again every time you update the assistant by copying new files into the folder, because new downloaded files are blocked again. Your data is not affected.")}
"""))
CH.append(("Install and start", "Start: double-click Start", f"""
{steps("In the assistant's folder, double-click <b>Start</b>.",
       "A Terminal window opens. The first time, it sets itself up, which takes a few minutes. After that it takes only seconds.",
       "When it is ready, your browser opens the assistant at <code>http://127.0.0.1:8000</code>. You can bookmark this address.")}
{term(["  Manual Assistant", "  ----------------", "", "  First start: setting things up. This takes a few minutes and needs the internet once.", "", "  Setup finished.", "", "  Ollama is running.", "  Models found: 1 for answering, 1 for matching.", "", "  Starting. Keep this window open while you use the assistant.", "", "  Started: http://127.0.0.1:8000"])}
{tip("While this Terminal window is open, the assistant is running. Do not close it while people are using the assistant. Double-clicking Start again while it is already running does not start a second copy; it only opens the browser.")}
<p>If the window says <i>No answer model was found</i> or <i>No matching model was found</i>, a model is missing. Install it as described in “What you need first”, then double-click Start again.</p>
<p>If the Mac refuses to open Start, see “If the Mac blocks Start”.</p>
"""))
CH.append(("Install and start", "Stop", f"""
<p>Either way works:</p>
{steps("Close the Terminal window that Start opened, or", "double-click <b>Stop</b> in the assistant's folder. When it says <i>Stopped.</i>, you are done.")}
{tip("Stopping never deletes anything. Accounts, documents and conversations are kept in the data folder and are all there the next time you start.")}
"""))
CH.append(("Install and start", "Start automatically when the Mac starts (for the Mac you use every day)", f"""
<p>When this is on, the assistant starts in the background every time someone logs in to this Mac, without opening any window. If it ever crashes, it restarts by itself within a few seconds. The address stays <code>http://127.0.0.1:8000</code>. A computer you only use for trying things out does not need this.</p>
<h3>Turn it on</h3>
{steps("Double-click <b>Start</b> once and wait until the browser opens (this sets things up and is needed only once).", "Close the Terminal window that Start opened.",
       "Double-click <b>Autostart On</b>.", "When the window says <i>Autostart is on.</i>, press Return to close it.", "Open <code>http://127.0.0.1:8000</code> in the browser to check that it works.")}
{term(["  Manual Assistant", "  ----------------", "", "  Autostart is on. The assistant now runs in the background at http://127.0.0.1:8000", "  and starts by itself after you log in. To turn it off, double-click Autostart Off.", "", "  Press Return to close."])}
<h3>Turn it off</h3>
{steps("Double-click <b>Autostart Off</b>.", "When the window says <i>Autostart is off</i>, you are done. The assistant running in the background stops too.", "To use the assistant again, double-click Start as usual.")}
{tip("While Autostart is on, Stop cannot stop the assistant (it starts again by itself). Use Autostart Off instead.<br>If you move the folder somewhere else, double-click Autostart Off and then Autostart On again.<br>Ollama must also start when the Mac starts (the Ollama app does this by default).")}
"""))

# ---------------- Part 2: First use
CH.append(("First use", "Create the administrator account", f"""
<p>The first time you open the address, the assistant asks you to create the first administrator. This screen appears only once. There is no default password.</p>
{img("01_setup")}
{steps("Username (used to sign in, for example admin).", "Name (shown at the top right).", "Password, at least 8 characters.", "Click <b>Create administrator</b>.")}
{tip("EN / BM at the top right switches the screens between English and Malay.")}
"""))
CH.append(("First use", "Sign in and sign out", f"""
{img("03_login")}
{steps("Username.", "Password.", "Click <b>Sign in</b>.")}
<p>To sign out, click <b>Sign out</b> at the top right.</p>
"""))
CH.append(("First use", "The pages", f"""
{img("02_tabs")}
<table class='req'><tr><th>Page</th><th>What it is for</th><th>Who sees it</th></tr>
<tr><td>Ask</td><td>Ask questions, read answers and sources, past conversations</td><td>Everyone</td></tr>
<tr><td>Users</td><td>Add accounts, change roles, disable accounts, reset passwords</td><td>Administrators</td></tr>
<tr><td>Access</td><td>Choose which documents each person can use</td><td>Administrators</td></tr>
<tr><td>Documents</td><td>Add manuals, pictures and links; organise folders</td><td>Administrators</td></tr>
<tr><td>Test</td><td>Let the assistant write and answer test questions to check a document</td><td>Administrators</td></tr>
<tr><td>Settings</td><td>Choose models; adjust how passages, pictures and links are found</td><td>Administrators</td></tr></table>
"""))
CH.append(("First use", "Check which models are used", f"""
<p>The assistant picks a model for each job by itself. On first use, check them on the <b>Settings</b> page:</p>
{img("04_models")}
{steps("<b>Answer model</b>: writes the answers. Choose gemma4:e4b. A smaller model such as gemma4:e2b answers a few seconds faster, but makes more mistakes.", "<b>Matching model</b>: finds the right passages. Choose nomic-embed-text.", "If you changed anything, click <b>Save</b> at the bottom right.")}
{tip("If you change the Matching model and click Save, the assistant warns you that all files will be processed again. This happens by itself.")}
"""))

# ---------------- Part 3: Adding content
CH.append(("Adding content", "Create folders", f"""
<p>Manuals, pictures and links can be kept in folders. Folders are also used for access (for example, some people may only see one folder).</p>
{img("06_newfolder")}
{steps("On the <b>Documents</b> page, click <b>New folder</b> and type a name.", "Click <b>Create</b>.")}
{img("05_folder")}
{steps("The path at the top takes you back up; the folder tree on the left opens a folder with one click.", "The right side shows what is in the current folder.")}
{tip("To add something to a folder, open that folder first, then click Add file, Add link or Import items. Folders can contain folders. You can also drag items onto another folder.")}
"""))
CH.append(("Adding content", "Add a manual (PDF or Word)", f"""
{img("05_addfile")}
{steps("Click <b>Add file</b>, then <b>Choose file</b>, and pick the manual (PDF or Word .docx).", "Click <b>Add file</b>.")}
<p>The assistant checks the file first and shows what it found. There is nothing to choose:</p>
{img("05_analysis")}
{steps("Click <b>Start processing</b>.")}
<p>If <b>Text can be read</b> says no, the file is a scan (pictures of pages). It cannot be used. Ask for a version with real text.</p>
<p>When processing has finished, the file can be used in answers. People can keep asking questions while a file is being processed.</p>
{tip("When there is a new edition of a manual, choose Replace in the card's “⋯” menu. People keep using the old one until the new one has finished processing. You can also drag files from your Mac straight onto the right side of the page.")}
"""))
CH.append(("Adding content", "Add a product picture", f"""
<p>Product photos, consumables, wiring diagrams and panel drawings can all be added. When a question is about them, the assistant shows the picture under the answer.</p>
{img("07_addpic")}
{steps("Click <b>Add file</b> and choose a PNG or JPG picture.", "Brand.", "Model: when a question contains this model number, this picture is shown. A model number can be used on one picture only.",
       "Description: what the picture shows and when it is needed. When a question has no model number, the assistant finds pictures by these words, so write them the way customers would ask.",
       "More details (optional): group, category, item name, item code, weight, unit, colour.", "Click <b>Add file</b>.")}
{tip("Fill in at least one of Brand, Model or Description. For pictures without a model number, such as wiring diagrams or panel drawings, a description is enough.")}
"""))
CH.append(("Adding content", "Import many pictures and links from a table", f"""
<p>When you have many pictures, adding them from a table is faster. Open the folder they should go into, then click <b>Import items</b>.</p>
{img("08_import1")}
{steps("Click <b>Download a blank table</b> and fill it in with Excel: one row per picture (or per link).",
       "Choose the filled-in table (.csv or .xlsx).", "Choose the pictures (you can select many at once), then click <b>Check</b>.")}
<table class='req'><tr><th>Column</th><th>What to fill in</th></tr>
<tr><td>File</td><td>The picture's file name, exactly as on your Mac (for example PX-5800.png). Leave empty for a link.</td></tr>
<tr><td>Link</td><td>The web address of a link (starting with http or https). Leave empty for a picture.</td></tr>
<tr><td>Brand / Model / Description</td><td>For a picture, fill in at least one. For a link, fill in Description.</td></tr>
<tr><td>Other columns</td><td>Group, Category, Item name, Item code, Weight, Unit, Color: optional.</td></tr></table>
{img("08_import2")}
{steps("Every row is checked. Rows with a problem show the reason (for example, no picture with that file name, or a model number already used) and are skipped.", "Click <b>Import</b> (the button shows how many will be imported).")}
{img("08_import3")}
{steps("When it has finished, it shows how many were imported and how many rows were skipped.")}
"""))
CH.append(("Adding content", "Add a link", f"""
<p>Your own web pages, such as a driver download page, a warranty claim form or a price list, can be added as links. When a question is about them, the link is listed under the answer.</p>
{img("09_addlink")}
{steps("Click <b>Add link</b> and paste the address (starting with http or https).", "Write a description: what the page is and when it is needed. The assistant finds links by these words.", "Click <b>Create</b>.")}
{tip("Links are only listed under answers for people to open. They are not used to write the answer itself.")}
"""))
CH.append(("Adding content", "Edit, move or delete", f"""
<p>Every card has a “⋯” button at its top right:</p>
{img("10_menu")}
{steps("Click “⋯” on the card.", "<b>Edit details</b>: change a picture's brand, model and description, or a link's address and description.", "<b>Move</b>: move it to another folder.")}
<p>The menu also has Preview, Rename, Replace (new edition) and Delete.</p>
{img("10_edit")}
{steps("Change the model.", "Change the description.", "Click <b>Save</b>. The change takes effect at once.")}
{img("11_move", "Move: choose the folder and click Move.")}
{tip("Right-clicking a card opens the same menu. You can also drag a card onto a folder on the left. A folder must be empty before it can be deleted.")}
"""))

# ---------------- Part 4: People and access
CH.append(("People and access", "Add a user", f"""
{img("12_adduser")}
{steps("On the <b>Users</b> page, click <b>Add user</b> and enter a username.", "Name.", "Role: a <b>User</b> can only ask questions; an <b>Administrator</b> can manage everything.", "Password, at least 8 characters.", "Click <b>Create</b>.")}
{img("12_users", "The list of users: each row has Reset password and Disable.")}
{tip("A new user can see every document. To hide some, untick them on the Access page (next chapter).")}
"""))
CH.append(("People and access", "If someone forgets their password", f"""
<h3>A user, or an administrator when there is another administrator</h3>
{steps("Another administrator opens the <b>Users</b> page.", "On that person's row, click <b>Reset password</b>, type a new password and tell it to the person.")}
<h3>The only administrator</h3>
<p>Use <b>Reset Password</b> in the assistant's folder. It only works on the Mac where the assistant is installed; there is no way to do this from the web page, so only someone who can use that Mac can reset a password.</p>
{steps("In the assistant's folder, double-click <b>Reset Password</b>. A Terminal window opens.",
       "Type the username to reset and press Return. If you mistype it, the window lists the administrator accounts.",
       "Type the new password (at least 8 characters) and press Return. Nothing appears on the screen while you type; this is normal.",
       "Type the same password again and press Return.",
       "When it says <i>Done.</i>, press Return to close the window and sign in with the new password.")}
{term(["  Manual Assistant: reset a password", "  ----------------------------------", "  Use this when someone (for example the only administrator) has forgotten their password.", "",
       "  Username to reset: admin", "  New password for admin (at least 8 characters, not shown while typing):", "  Type the new password again:", "",
       "  Done. admin can now sign in with the new password.", "  Anyone signed in as this account elsewhere has been signed out.", "", "  Press Return to close."])}
{tip("Only that person's password changes. Other accounts, documents and conversations are not touched. Anyone signed in with that account on another computer is signed out. The assistant can keep running while you do this.")}
"""))
CH.append(("People and access", "Choose who can see which documents", f"""
{img("13_access_all")}
{steps("On the <b>Access</b> page, choose a person on the left.", "On the right, tick the folders or files they may use. A new user starts with <b>All manuals</b> ticked.")}
<p>To hide a folder from this person, untick it:</p>
{img("13_access_some")}
{steps("Nothing in an unticked folder is used for this person: no answers from it, and none of its pictures or links.")}
{tip("Ticking a whole folder (marked Whole folder) also includes files added to it later. Ticking single files does not include new files. Administrators always see everything. Changes take effect at once; there is no Save button.")}
"""))

# ---------------- Part 5: Asking
CH.append(("Asking questions", "Ask a question and read the answer", f"""
{img("14_ask_type")}
{steps("On the <b>Ask</b> page, type your question.", "Click the arrow (or press Return).")}
<p>The assistant looks through the manuals by itself. While you wait, it shows what it is looking for. This usually takes 10 to 20 seconds.</p>
{img("14_answer")}
{steps("The numbers in the answer are sources. Click one to see the original page.", "<b>Sources</b> lists the documents and pages the answer came from.")}
{tip("When the manuals do not say, the assistant answers <i>Not found in the manual.</i> instead of making something up. If no manual mentions the model or part number you typed, it says which one is missing. <b>Look in</b> at the bottom left of the box limits the search to some folders or files; by default it searches everything. To stop an answer halfway, click the stop button.")}
"""))
CH.append(("Asking questions", "See the original page", f"""
{img("15_source")}
{steps("The original page opens on the right, with the passage that was used marked by a box.", "Click <b>Close</b> when you are done.")}
{tip("When an answer has several sources, use Previous and Next at the top.")}
"""))
CH.append(("Asking questions", "When the assistant asks which model you have", f"""
<p>When the answer is different for each machine and you did not say which one you have, the assistant asks. It lists the machines your manuals cover.</p>
{img("27_which")}
{steps("Click your machine. You then get the answer for that machine only.", "If it is not in the list, type the model name in the box and send it.")}
{tip("To skip this question, name the model when you ask, for example: The red light on my PX-5800 stays on.")}
"""))
CH.append(("Asking questions", "If an answer is wrong", f"""
{img("25_wrong")}
{steps("Under the answer, click <b>Wrong answer</b>.")}
{img("25_answer")}
{steps("Check the question. It should make sense on its own, for example with the model number.", "Type the correct answer.", "Click <b>Find it in the manual</b>.")}
{img("25_pick")}
{steps("The assistant lists the parts of the manual that are closest to your answer. Click the right one.", "The page opens beside it, with that part marked.", "Click <b>Send</b>. (An administrator sees <b>Save and use</b>.)")}
"""))
CH.append(("Asking questions", "If none of the listed parts is right", f"""
{img("25_draw")}
{steps("Click <b>None of these. I will choose it myself</b>, then choose the file.", "Type the page number, or use the arrows.", "Drag a box around the right part of the page.", "Click <b>Send</b>.")}
{tip("A correction from a user is used only after an administrator agrees to it. A correction from an administrator is used at once. It is then used for the same or a very similar question about the same product.")}
"""))
CH.append(("Asking questions", "Suggested questions while you type", f"""
<p>Questions that people have asked and that were answered are suggested to everyone while they type. The most asked come first.</p>
{img("16_suggest")}
{steps("After two or more letters, suggestions appear above the box.", "Click one, or choose it with the arrow keys and press Return. The question is put into the box (it is not sent yet); send it when you are ready.")}
{tip("Tab puts in the first suggestion; Esc closes the list. Administrators can delete suggestions they do not want (see “Manage suggested questions”).")}
"""))
CH.append(("Asking questions", "Pictures under the answer", f"""
<p>When the question contains a picture's model number, or is very close to a picture's description, <b>Related items</b> appears under the answer.</p>
{img("17_items")}
{steps("The related picture. Click it to enlarge it.")}
{img("17_zoom")}
{steps("The enlarged picture shows the brand, model and description underneath. Click Close or press Esc to close it.")}
"""))
CH.append(("Asking questions", "“Which one do you mean?”", f"""
<p>When the question has no model number and several pictures fit equally well, the assistant does not guess. It lists them and asks:</p>
{img("18_choices")}
{steps("The buttons under <b>Which one do you mean?</b> are the possible models. Click one. You can also just type the model number.")}
{img("18_picked")}
{steps("After you choose, only that picture is shown under the answer.")}
"""))
CH.append(("Asking questions", "Links under the answer", f"""
{img("19_links")}
{steps("When the question is close to a link's description, <b>Related links</b> appears under the answer. Click a link to open it in a new tab.")}
{tip("Related links are shown even when the manuals have no answer (Not found in the manual.), for example a driver download page.")}
"""))
CH.append(("Asking questions", "Conversations", f"""
{img("20_convs")}
{steps("<b>New conversation</b>: start a new conversation. Start a new one when you change topic.", "Earlier conversations are listed on the left. Click one to open it and continue.", "The bin icon deletes that conversation.")}
{tip("Within one conversation, the assistant remembers the model you talked about. For example, after “How do I replace the toner in the PX-5800?”, the question “How many pages does it print?” is understood to be about the PX-5800. If it is unclear whether you mean the printer or its toner, it lists both for you to choose. <b>Hide conversations</b> folds the list away.")}
"""))

# ---------------- Part 6: Administration
CH.append(("Administration and settings", "Test: check how well a document is answered", f"""
<p>After adding a new manual, you can let the assistant write test questions about it and answer them, to check it before people rely on it.</p>
{img("21_test1")}
{steps("The document to check.", "The model that writes the questions.", "How many questions the document can answer.", "How many extra questions the document cannot answer (to check that nothing is made up).", "Click <b>Write questions</b> and wait.")}
{img("21_test2")}
{steps("The questions and the page each one was written from.", "Click <b>Ask all</b> to ask them one by one.")}
{img("21_test3")}
{steps("Results: how often the right passage was found, how many were answered, whether questions without an answer were correctly refused, and how fast. Green is good; red needs attention.")}
{tip("Test questions are not saved as conversations and do not become suggested questions.")}
"""))
CH.append(("Administration and settings", "Settings: how close a picture or link must be", f"""
{img("22_items")}
{steps("<b>By model number or description</b>: show pictures and links by model number or description (default). Choose Do not show pictures or links to turn them off.",
       "<b>How close the closest picture must be</b> (default 60%). Higher: fewer wrong pictures, but more often none at all. Lower: the opposite.",
       "<b>Pictures this close count as a tie</b> (default 1%). Pictures within this much of the closest one are listed for the person to choose.")}
{tip("The defaults have been tested; change them only for a good reason. Click Save at the bottom right after changing anything.")}
"""))
CH.append(("Administration and settings", "Settings: words that mean the same", f"""
<p>When customers use a different word from the one in your data (for example, they say red and the data says magenta), put the words in one group. Pictures and links are then searched with all words of the group.</p>
{img("23_syn")}
{steps("One group per line, words separated by commas, for example <code>red, magenta</code>.")}
{tip("This only adds words to the search; it never hides pictures that do not contain them. Each group needs at least two words.")}
"""))
CH.append(("Administration and settings", "Settings: manage suggested questions", f"""
{img("24_sugadmin")}
{steps("<b>Find</b>: type to find a suggested question.", "<b>Delete</b>: remove a question that should not be suggested any more (for example one with a typo, or one that should stay private).")}
<p><i>asked 1×</i> shows how many times it was asked.</p>
"""))
CH.append(("Administration and settings", "Settings: corrections", f"""
<p>Answers that people marked as wrong are listed under <b>Corrections</b> on the Settings page. The ones waiting for you come first.</p>
{img("26_fixes")}
{steps("Click <b>Agree and use</b> to use a correction from now on.", "Click <b>View or change</b> to see the marked page, or to change the question, the answer or the part of the manual.", "Click <b>Delete</b> to stop using it.")}
"""))
CH.append(("Administration and settings", "Let other computers connect", f"""
<p>By default, only the Mac the assistant is installed on can open it. To let other computers and phones in the same office use it, turn on <b>Let computers on the same network connect</b>. Computers outside your office network are always refused, even when this is on.</p>
{img("25_lan_tick")}
{steps("On the <b>Settings</b> page, in <b>Other computers</b>, tick <b>Let computers on the same network connect</b>.", "This line reminds you that nothing changes until you click Save. The notes under it are explained on the next page.", "Click <b>Save</b>.")}
<p>The assistant restarts by itself, which takes a few seconds. You stay signed in, and the page returns to Settings.</p>
{img("25_lan_on")}
{steps("This is the address to open on the other computers and phones (the numbers are different on every Mac). Open it in their browser and sign in.", "Before people start using it:")}
<table class='req'><tr><th>Note</th><th>What to do</th></tr>
<tr><td>Everyone signs in with their own account</td><td>Add an account for each person on the Users page, and check the Access page so each person only sees what they should.</td></tr>
<tr><td>The address starts with http, not https</td><td>Use this on your office network only, never on public Wi-Fi such as a café or hotel.</td></tr>
<tr><td>The Mac's address can change</td><td>For example after the router restarts. Ask whoever looks after your network to give this Mac a fixed address. If the address changes, the new one is shown here.</td></tr>
<tr><td>The Mac may ask about incoming connections</td><td>If the Mac's firewall is on, the first time it may ask whether Python may accept incoming network connections. Click <b>Allow</b>.</td></tr></table>
{tip("To stop other computers from connecting, untick the box and click Save. The assistant restarts by itself and only this Mac can use it again. Accounts, documents and conversations are not affected either way. This setting stays on when the Mac restarts, including with Autostart on.")}
"""))
CH.append(("Administration and settings", "Save settings", f"""
{img("24_save")}
{steps("After changing anything on the Settings page, click <b>Save</b> at the bottom right; nothing changes until you do. <b>Reset to defaults</b> goes back to the default values.")}
"""))
CH.append(("Appendix", "Common questions", """
<table class='req'><tr><th>What happens</th><th>What to do</th></tr>
<tr><td>The Mac says Start cannot be opened</td><td>See “If the Mac blocks Start”.</td></tr>
<tr><td>The address does not open</td><td>The assistant is not running. Double-click Start (or check that Autostart is on).</td></tr>
<tr><td>It never answers, or says the model did not respond</td><td>Ollama is not running. Open the Ollama app and ask again.</td></tr>
<tr><td>Start's window says Already running</td><td>The assistant is already running (for example because Autostart is on). It opens the browser; just use it.</td></tr>
<tr><td>Someone cannot find a document</td><td>On the Access page, check that the document or its folder is ticked for them.</td></tr>
<tr><td>Another computer cannot open the address</td><td>Check that “Let computers on the same network connect” is on, that the other computer is on the same office network, and that you typed the address shown in Settings (it can change). If the Mac asked about incoming connections, it must be allowed.</td></tr>
<tr><td>Someone forgot their password</td><td>Another administrator clicks Reset password on that person's row on the Users page. If the only administrator forgot it, see “If someone forgets their password”.</td></tr>
<tr><td>No picture is shown</td><td>Add the model number to the question, or rewrite the picture's description the way customers ask.</td></tr>
<tr><td>A wrong picture is shown</td><td>Make the picture's description more specific, or raise “How close the closest picture must be” a little.</td></tr>
<tr><td>Moving to another Mac</td><td>Copy the whole folder (including data) to the new Mac, unblock it as in “If the Mac blocks Start”, then double-click Start.</td></tr></table>
"""))

CSS = """
@page { size: A4; margin: 16mm 15mm 18mm 15mm; }
body { font-family: 'Helvetica Neue', Arial, 'Noto Sans', sans-serif; color: #1d2733; font-size: 10.5pt; line-height: 1.65; }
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
.tip { background: #f2f6fa; border-left: 4px solid #1d5c99; padding: 2.5mm 4mm; margin: 3mm 0; page-break-inside: avoid; } .tip > b:first-child { display: block; color: #1d5c99; }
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
    body = "".join(f"<section><div class='partname'>{p.upper()}  ·  CHAPTER {i + 1}</div><h2>{t}</h2>{keep(c)}</section>" for i, (p, t, c) in enumerate(CH))
    cover = f"""<div class='cover'><h1>Manual Assistant<br>User Guide</h1><div class='sub'>Version of December 2026</div>
<div class='box'><b>How to read this guide</b><br>
• A <span class='ring'></span> red box marks what to look at or click. A <span class='dot'>1</span> number gives the order and matches the step with the same number under the picture.<br>
• The screens can also be shown in Malay (EN / BM at the top right); this guide shows them in English.<br>
• The company, products and people in the pictures are made-up examples.<br>
• Pictures marked “Illustration” are drawings of what you will see, not screenshots.</div></div>"""
    return f"<!doctype html><html lang='en'><head><meta charset='utf-8'><style>{CSS}</style></head><body>{cover}<div class='toc'><h2>Contents</h2>{toc}</div>{body}</body></html>"


html = build()
Path(OUT.with_suffix(".html")).write_text(html, encoding="utf-8")
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page()
    pg.set_content(html, wait_until="networkidle")
    pg.pdf(path=str(OUT), format="A4", print_background=True, display_header_footer=True,
           header_template="<span></span>",
           footer_template="<div style='width:100%;font-size:8px;color:#6b7785;text-align:center;font-family:sans-serif'>Manual Assistant User Guide  ·  <span class='pageNumber'></span> / <span class='totalPages'></span></div>",
           margin={"top": "16mm", "bottom": "18mm", "left": "15mm", "right": "15mm"})
    br.close()
print("寫好", OUT, round(OUT.stat().st_size / 1e6, 1), "MB")
