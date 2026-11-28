"""品項一次匯入：讀一張表格（.csv 或 .xlsx），每一列一張圖或一個連結。

只負責「讀表格、檢查每一列」。真正放圖片還是走一張一張上傳的同一條路（docs.commit_image），不另外做一套。
"""
import csv
import io
import re
import zipfile
import xml.etree.ElementTree as ET

from . import docs

# 表頭的各種寫法 → 欄位
HEADERS = {
    "file": ("file", "file name", "filename", "picture", "image", "photo", "檔名", "圖片", "照片", "檔案"),
    "brand": ("brand", "牌子", "品牌"),
    "model": ("model", "model number", "型號"),
    "caption": ("description", "caption", "描述", "說明"),
    "group": ("group", "群組", "組別"),
    "category": ("category", "類別", "分類"),
    "item_name": ("item name", "name", "品名", "名稱"),
    "item_code": ("item code", "code", "料號", "編號"),
    "weight": ("weight", "item weight", "重量"),
    "unit": ("unit", "item unit", "單位"),
    "color": ("color", "colour", "item color", "顏色"),
    "url": ("link", "url", "網址", "連結"),
}
COLUMNS = ["File", "Link", "Brand", "Model", "Description", "Group", "Category", "Item name", "Item code", "Weight", "Unit", "Color"]
_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def template_csv():
    """空白範本：Excel 打得開（開頭加 BOM，中文才不會亂碼）。"""
    return ("﻿" + ",".join(COLUMNS) + "\r\n").encode("utf-8")


def _csv_rows(data):
    for enc in ("utf-8-sig", "cp950", "mac_roman"):
        try:
            text = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    head = text.lstrip().split("\n", 1)[0]          # 用表頭那一列決定分隔符號（逗號、分號或 Tab，哪個最多用哪個）；不用猜的，猜錯會整張讀不了
    delim = max((",", ";", "\t"), key=head.count)
    return [r for r in csv.reader(io.StringIO(text), delimiter=delim)]


def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _xlsx_rows(data):
    """只讀第一張工作表的文字和數字（公式讀存好的結果）。"""
    z = zipfile.ZipFile(io.BytesIO(data))
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", _NS):
            shared.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    first = wb.find("m:sheets/m:sheet", _NS)
    rid = first.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = next(r.get("Target") for r in rels if r.get("Id") == rid)
    path = "xl/" + target.lstrip("/").replace("xl/", "", 1) if not target.startswith("/xl/") else target.lstrip("/")
    rows = []
    for row in ET.fromstring(z.read(path)).iter(f"{{{_NS['m']}}}row"):
        vals = {}
        for c in row.findall("m:c", _NS):
            t, v = c.get("t"), c.find("m:v", _NS)
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(f"{{{_NS['m']}}}t"))
            else:
                val = v.text if v is not None else ""
                if val and re.fullmatch(r"-?\d+\.0", val):
                    val = val[:-2]
            vals[_col(c.get("r"))] = val
        if vals:
            rows.append([vals.get(i, "") for i in range(max(vals) + 1)])
    return rows


def read_table(data, name):
    """回傳 (每一列的資料, 認不得的表頭)。第一列是表頭。"""
    if name.lower().endswith(".xlsx"):
        try:
            rows = _xlsx_rows(data)
        except (zipfile.BadZipFile, KeyError, ET.ParseError, StopIteration):
            raise ValueError("This Excel file could not be read. Save it again as .xlsx or .csv.")
    elif name.lower().endswith(".csv"):
        rows = _csv_rows(data)
    else:
        raise ValueError("Use a .csv or .xlsx table.")
    rows = [r for r in rows if any(str(x).strip() for x in r)]
    if not rows:
        raise ValueError("The table is empty.")
    keys, unknown = [], []
    for h in rows[0]:
        h2 = re.sub(r"\s+", " ", str(h)).strip().lower()
        k = next((k for k, names in HEADERS.items() if h2 in names), None)
        keys.append(k)
        if k is None and h2:
            unknown.append(str(h).strip())
    if "file" not in keys and "url" not in keys:
        raise ValueError("The table needs a File column (picture file name) or a Link column.")
    out = []
    for i, r in enumerate(rows[1:], start=2):
        d = {k: str(r[j]).strip() for j, k in enumerate(keys) if k and j < len(r) and str(r[j]).strip()}
        out.append({"row": i, **d})
    return out, unknown


def check(data, name):
    """每一列檢查。圖片：有沒有檔名、牌子型號描述至少一個、型號有沒有重複（表格內或系統裡已經有）。
    連結（有 Link、沒有 File）：網址要是 http 或 https 開頭，要有描述。"""
    rows, unknown = read_table(data, name)
    seen = {}
    out = []
    for r in rows:
        item = docs.clean_item({k: v for k, v in r.items() if k in docs.ITEM_FIELDS})
        cap = r.get("caption", "")
        problems = []
        if r.get("url") and not r.get("file"):
            try:
                docs.check_link(r["url"], cap)
            except ValueError as ex:
                problems.append(str(ex))
            out.append({"row": r["row"], "kind": "link", "file": "", "url": r["url"], "item": {}, "caption": cap, "problems": problems})
            continue
        if r.get("url"):
            problems.append("Use either File or Link on a row, not both.")
        if not r.get("file"):
            problems.append("No file name.")
        if not (item.get("brand") or item.get("model") or cap):
            problems.append("Fill in at least one of Brand, Model or Description.")
        m = (item.get("model") or "").lower()
        if m:
            if m in seen:
                problems.append(f"Model {item['model']} is also on row {seen[m]}.")
            else:
                seen[m] = r["row"]
            owner = docs.model_owner(item["model"])
            if owner:
                problems.append(f"Model {item['model']} is already used by {owner}.")
        out.append({"row": r["row"], "kind": "img", "file": r.get("file", ""), "url": "", "item": item, "caption": cap, "problems": problems})
    return {"rows": out, "unknown": unknown}
