"""Word（.docx）：不轉成 PDF，直接讀裡面的文字。

.docx 其實是一個壓縮檔，內文在 word/document.xml，用 Python 內建的工具就讀得出來，不必另外安裝套件。
Word 沒有固定的「頁」（換台電腦、換字型，分頁就不同），所以 Word 的段落沒有頁碼，出處只顯示段落文字。

切法只有兩種，自動決定：
- 文件裡用 Word 的「標題」樣式設了至少 3 個標題 → 照標題切（太短的節併到下一節，太長的節再切小）。
- 否則 → 照固定長度切（長度與重疊照設定頁）。
"""
import io
import re
import zipfile
from xml.etree import ElementTree as ET

from .chunking import Doc, wc

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MIN_HEADINGS = 3


class Para:
    """Word 裡的一個段落，或表格裡的一列。level 是標題層級，0 表示不是標題。"""
    __slots__ = ("text", "level")

    def __init__(self, text, level=0):
        self.text, self.level = text, level


def is_docx(data):
    """看檔案內容判斷，不只看副檔名：要是壓縮檔，而且裡面有 Word 的內文。"""
    if data[:4] != b"PK\x03\x04":
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return "word/document.xml" in z.namelist()
    except zipfile.BadZipFile:
        return False


def _heading_styles(z):
    """樣式編號 → 標題層級。中文版 Word 的樣式編號可能是「1」「2」，所以看樣式名稱和大綱層級，不看編號。"""
    try:
        root = ET.fromstring(z.read("word/styles.xml"))
    except KeyError:
        return {}
    out = {}
    for st in root.iter(W + "style"):
        sid = st.get(W + "styleId")
        name_el = st.find(W + "name")
        name = (name_el.get(W + "val") if name_el is not None else "") or ""
        m = re.fullmatch(r"heading\s*(\d)", name.strip(), re.I)
        lvl = None
        if m:
            lvl = int(m.group(1))
        elif name.strip().lower() == "title":
            lvl = 1
        else:
            ol = st.find(f"{W}pPr/{W}outlineLvl")
            if ol is not None and (ol.get(W + "val") or "").isdigit() and int(ol.get(W + "val")) < 9:
                lvl = int(ol.get(W + "val")) + 1
        if sid and lvl:
            out[sid] = lvl
    return out


def _text(el):
    parts = []
    for x in el.iter():
        if x.tag == W + "t" and x.text:
            parts.append(x.text)
        elif x.tag == W + "tab":
            parts.append("\t")
        elif x.tag in (W + "br", W + "cr"):
            parts.append("\n")
    return " ".join(s.strip() for s in "".join(parts).split("\n") if s.strip())


def _level(p, styles):
    ppr = p.find(W + "pPr")
    if ppr is None:
        return 0
    ol = ppr.find(W + "outlineLvl")
    if ol is not None and (ol.get(W + "val") or "").isdigit() and int(ol.get(W + "val")) < 9:
        return int(ol.get(W + "val")) + 1
    ps = ppr.find(W + "pStyle")
    return styles.get(ps.get(W + "val"), 0) if ps is not None else 0


def _walk(parent, styles, out):
    for el in parent:
        if el.tag == W + "p":
            t = _text(el)
            if t:
                lvl = _level(el, styles)
                out.append(Para(t, lvl if len(t) <= 200 else 0))
        elif el.tag == W + "tbl":          # 表格：一列一行，格子之間用 | 隔開
            for tr in el.iter(W + "tr"):
                cells = [" ".join(_text(p) for p in tc.iter(W + "p") if _text(p)) for tc in tr.findall(W + "tc")]
                if any(cells):
                    out.append(Para(" | ".join(cells)))
        elif el.tag in (W + "sdt", W + "sdtContent", W + "customXml", W + "smartTag"):   # 內容控制項包著的段落
            _walk(el, styles, out)


def read(data):
    """讀出 Word 的段落（含表格），照原文順序。"""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        styles = _heading_styles(z)
        body = ET.fromstring(z.read("word/document.xml")).find(W + "body")
    out = []
    if body is not None:
        _walk(body, styles, out)
    return out


def _mk(title, paras):
    text = "\n".join(p.text for p in paras)
    return {"title": title or "", "text": text, "words": wc(text), "pages": [], "rects": {}}


def _split_fixed(title, paras, size, over):
    """和 PDF 的定長度切法一樣，只是單位是 Word 的段落。"""
    out, i = [], 0
    while i < len(paras):
        n, j = 0, i
        while j < len(paras) and (n < size or j == i):
            n += wc(paras[j].text)
            j += 1
        out.append(_mk(title, paras[i:j]))
        if j >= len(paras):
            break
        back, k = 0, j
        while k > i + 1 and back < over:
            k -= 1
            back += wc(paras[k].text)
        i = max(k, i + 1) if over > 0 else j
    return out


def cut(paras, fx_size, fx_over, max_words):
    """回傳 (段落清單, 切法)。切法是 heading 或 fixed。"""
    if sum(1 for p in paras if p.level) >= MIN_HEADINGS:
        secs, cur = [], {"title": "", "lines": []}
        for p in paras:
            if p.level:
                if cur["lines"]:
                    secs.append(cur)
                cur = {"title": p.text, "lines": [p]}
            else:
                cur["lines"].append(p)
        if cur["lines"]:
            secs.append(cur)
        out = []
        for s in Doc.merge_short(secs, 20, "count"):
            c = _mk(s["title"], s["lines"])
            out.extend(_split_fixed(s["title"], s["lines"], round(max_words * 0.6), round(max_words * 0.08)) if c["words"] > max_words else [c])
        method = "heading"
    else:
        out, method = _split_fixed("", paras, fx_size, fx_over), "fixed"
    for i, c in enumerate(out):
        c["idx"] = i
    return out, method
