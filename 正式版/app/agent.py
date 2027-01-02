"""讓模型自己查手冊：給它幾個簡單的工具，要找什麼、要不要再找、要不要反問，都由它決定。

這裡沒有任何「哪一種題目走哪一條路」的規則，也不認零件、錯誤碼、品牌。程式只負責：
- 工具照著做，結果老實回報（找到幾個就說幾個）。
- 每個人只查得到自己有權限的文件。
- 查太多次、內容太長時收住。
- 回答裡的號碼，要在它看過的內容裡真的有。
"""
import re
import time

from . import chat, docs, ollama

MAX_STEPS = 8          # 一題最多查幾次
N_LINES = 14           # 照字找一次最多列幾處
LIST_MAX = 40          # 文件不多時直接把清單寫給模型看，省一次工具

SYSTEM = (
    "You answer questions using a library of manuals. You know nothing about these products yourself: everything you say must come from what the tools return.\n"
    "How to work:\n"
    "- Look things up with the tools before answering. If the first look is not enough, look again with other words, or open the page.\n"
    "- For a code, a part number or an exact name, use find_text. For a topic or a description, use search. If one finds nothing, try the other.\n"
    "- Manuals may use other words than the reader. Try the maker's likely wording too.\n"
    "- Pay attention to which product each manual is for. If the reader names a product and no manual covers it, say that there is no manual for it. Never answer from the manual of a different product as if it were the same.\n"
    "- If several different things fit the question, list them all with what tells them apart. If the answer depends on something the reader did not say, ask with ask_reader, never in the answer itself.\n"
    "- If the reader has a problem with a product, give what to do first, as numbered steps, and the cause after that in one sentence.\n"
    "How to write the answer:\n"
    "- After each statement put the number of the result it came from, like [3]. Put every number in its own brackets.\n"
    "- Copy codes and numbers exactly as they are written.\n"
    "- When you name a part, give its part number too. When you give steps for a setting, start with how to get to that setting, such as the mode or menu and its number.\n"
    "- Answer in the same language as the question. Be concise. Do not describe how you searched.\n"
    f"- If the manuals do not have the answer, reply with exactly: {chat.NOT_FOUND}")


# 放在問題旁邊才有用：放在最前面的指示裡，模型常常只照手冊那一句回答「這是什麼意思」就停了
REMIND = ("(If something is wrong with the reader's product, they need to know what to do about it. If what you found only says what it means, look up how to fix that too, before you answer. "
          "If the steps are written separately for each model and the reader did not say which one they have, ask with ask_reader. If nothing is wrong, answer only what was asked.)")
ASK_IF = "If the reader wants to know which products something is for, answer with all of them. If the answer is different for each product, use ask_reader instead of listing everything or picking one."


def _tool(name, what, props, need):
    return {"type": "function", "function": {"name": name, "description": what, "parameters": {"type": "object", "properties": props, "required": need}}}


_S = lambda d: {"type": "string", "description": d}
_MAN = _S("Only look in this manual (its name in the list). Leave out to look in all of them.")
T_SEARCH = _tool("search", "Find passages by meaning. Good for topics, descriptions and how-to questions.", {"query": _S("What to look for, in a few words."), "manual": _MAN}, ["query"])
T_FIND = _tool("find_text", "Find every place where exactly this text is written, such as a code, a part number or a name. Reports how many places there are in each manual.", {"text": _S("The text, as short as possible."), "manual": _MAN}, ["text"])
T_OPEN = _tool("open_page", "Read one whole page of a manual, for example to see what comes before or after a result.", {"manual": _S("The manual's name in the list."), "page": _S("The page, as given in a result.")}, ["manual", "page"])
T_LIST = _tool("list_manuals", "List manuals whose name or cover contains these words.", {"words": _S("A brand, model or title.")}, ["words"])
T_ASK = _tool("ask_reader", "Ask the reader one short question when the answer depends on something they did not say, such as which product or model they have.",
              {"question": _S("The question, in the reader's language. Do not list the options in it."), "options": {"type": "array", "items": {"type": "string"}, "description": "The possible answers, as written in the results, such as the models."}}, ["question", "options"])


# ---------------------------------------------------------------- 照字找
def squash(s):
    """比對用：不分大小寫，不管空白和連字號（同一個號碼有人寫 D150-4042，有人寫 D1504042；窄欄位裡一個字會被折成兩行）。"""
    return re.sub(r"[\s\-‐-―]+", "", s).lower()


def _find_in(lines, want):
    """一頁裡哪幾行有這段字，回傳行的編號。短的字前後不能緊接同一類的字，不然找 F6-30 會找到 AF6301；C5504SP 算有寫到 C5504。"""
    buf, owner = [], []
    for i, l in enumerate(lines):
        for k, ch in enumerate(l[0]):
            low = ch.lower()
            if len(low) == 1 and squash(low):
                buf.append(low)
                owner.append((i, k))
    text, p, hits = "".join(buf), -1, []
    kind = lambda i, k: ("n" if lines[i][0][k].isdigit() else "a" if lines[i][0][k].isalpha() else "") if 0 <= k < len(lines[i][0]) else ""
    glued = lambda i, k, d: kind(i, k) != "" and kind(i, k) == kind(i, k + d)
    while (p := text.find(want, p + 1)) >= 0:
        (i, k), (j, m) = owner[p], owner[p + len(want) - 1]
        if lines[j][5] - lines[i][5] > 1:              # 跨了好幾小段才湊成的，不是真的寫在一起
            continue
        if len(want) < 7 and (i != j or (len(want) < 5 and " " in lines[i][0][k:m])):      # 短的字：不能跨行、中間不能空開，不然圖上散落的「e」「10」會湊成 E10
            continue
        if len(want) < 7 and (glued(i, k, -1) or glued(j, m, 1)):
            continue
        hits.append(i)
    return hits


def _unit(lines, i):
    """這一行要連同哪些字一起給才看得懂：表格是那一列（列裡沒寫欄名就帶上表頭），其他是同一小段。回傳 (文字, 行的編號)。"""
    blk = [j for j, l in enumerate(lines) if l[5] == lines[i][5]]
    if len(blk) == 1 and " | " in lines[i][0] and ": " not in lines[i][0]:
        j = i - 1
        while j >= 0 and " | " in lines[j][0] and lines[j][6] != 1:
            j -= 1
        if j >= 0 and lines[j][6] == 1:
            return lines[j][0] + "\n" + lines[i][0], [i]
    if len(blk) == 1 and " | " not in lines[i][0]:           # 單獨一行：下面緊接的幾行多半是它的內容
        blk, j = [i], i + 1
        size = {}
        for l in lines:
            size[l[5]] = size.get(l[5], 0) + 1
        while j < len(lines) and len(blk) < 12 and size[lines[j][5]] == 1:      # 碰到另一則好幾行的說明就停：那是別的東西
            k = j
            while k < len(lines) and " | " in lines[k][0]:
                k += 1
            if k - j > 8:                                     # 底下是一大張表：只給前幾列會被當成全部，也不是每一列都是標題說的那個東西
                return "\n".join(lines[b][0] for b in blk) + f"\n(A table of {k - j} rows follows. Open the page to read it.)", blk
            blk += range(j, max(k, j + 1))
            j = max(k, j + 1)
            if k > j - 1 and " | " in lines[j - 1][0]:        # 標題、它的表，到這裡為止；再下去是另一個標題
                break
    return "\n".join(lines[j][0] for j in blk[:12]), blk[:12]


class Desk:
    """一題用一張「桌子」：看過的東西都編號放在這裡，回答時用編號標出處。"""

    def __init__(self, user, s, scope):
        self.user, self.s, self.ix = user, s, docs.index()
        can = chat.access.allowed_docs(user)
        self.can = can if scope is None else can & set(scope)
        self.docs = {i: d for i, d in self.ix["docs"].items() if i in self.can and d["kind"] != "link"}
        self.seen, self.key = [], {}                 # seen[n-1]：編號 n 的內容
        self.did = set()
        self.said = ""                                # 客人說過的話
        self.named = False                            # 客人有沒有講到某一本手冊的產品
        self.brand = False                            # 客人有沒有講到檔名裡的牌子（Midea）：知道是哪一本，但不一定知道是哪一台
        self.spread = []                              # 這一題先前查到的東西來自哪幾本
        self.tried = []                               # 這一題用哪些字找過
        self.chap = {}

    def listen(self, said):
        """看客人的話：有沒有講到某個產品；帶數字的字（型號、代碼）有哪些是整個資料庫都沒寫的。"""
        self.said = re.sub(r"\s*[-–—]\s*", "-", said)
        ws = self._marked(said)
        self.named = any(self._is_product(w) for w in ws)
        said_words = {w.lower() for w in re.findall(r"[^\W\d_]{4,}", said)}
        self.brand = any(w.lower() in said_words for d in self.manuals() for w in re.findall(r"[^\W\d_]{4,}", re.sub(r"\.\w{2,5}$", "", d["name"]) + " " + d["item"].get("brand", "")))
        return [w for w in ws if not self._places(w, list(self.docs.values())) and not any(squash(w) in squash(d["name"] + " " + self.tags(d)) for d in self.docs.values())]

    def _is_product(self, w):
        """這個字是不是某一本手冊的產品（寫在檔名或封面上），或某一章就是在講它。"""
        return any(squash(w) in squash(d["name"] + " " + self.cover(d)) or any(squash("".join(k)) == squash(w) for k in self.chapters(i)) for i, d in ((d["id"], d) for d in self.manuals()))

    def chapters(self, i):
        """一份文件裡，標題用代號開頭的章：{(英文, 數字): 標題}。可能是機型（PX-3250 …），也可能是單元（U011 …），由模型判斷。"""
        if i not in self.chap:
            self.chap[i] = {}
            for c in self.ix["chunks"]:
                if c["doc_id"] == i and c["kind"] in ("pdf", "docx") and c["title"]:
                    t = c["title"].split(" › ")[-1].strip()
                    if m := re.match(r"([A-Za-z]{1,6})[- ]?(\d{2,5})(?![0-9])", t):
                        self.chap[i].setdefault((m[1].lower(), m[2]), t[:80])
        return self.chap[i]

    # ---- 文件
    @staticmethod
    def tags(d):
        """管理員填的牌子和型號（可以好幾個）。"""
        return " ".join(x for x in (d["item"].get("brand"), ", ".join(docs.models_of(d["item"]))) if x) if d["kind"] in ("pdf", "docx") else ""

    def cover(self, d):
        pages = self.ix["pages"].get(d["id"], {}).get("lines") or {}
        ls = [l[0] for p in (1, 2) for l in pages.get(p, [])]
        t = " ".join(ls) or " ".join(c["text"] for c in self.ix["chunks"] if c["doc_id"] == d["id"])[:400]
        tags = self.tags(d)
        return (f"{tags} — " if tags else "") + " ".join(t.split()[:22])[:170]

    def listing(self, ds):
        return "\n".join(f"- {d['name']}" + (f" ({len(d['labels'])} pages)" if d["kind"] == "pdf" else "") + (f": {c}" if (c := self.cover(d)) else "") for d in ds)

    def manuals(self):
        return [d for d in self.docs.values() if d["kind"] != "img"]

    def pick(self, name):
        """模型寫的手冊名字對到哪幾份。寫不完全也可以，對不到就回傳空的。"""
        if not (name or "").strip():
            return list(self.docs.values())
        w = squash(re.sub(r"\.(pdf|docx)$", "", name.strip(), flags=re.I))
        exact = [d for d in self.docs.values() if squash(re.sub(r"\.(pdf|docx)$", "", d["name"], flags=re.I)) == w]
        return exact or [d for d in self.docs.values() if w and (w in squash(d["name"]) or w in squash(self.cover(d)))]

    def label(self, d, p):
        return str(d["labels"][p - 1]) if 0 < p <= len(d["labels"]) and d["labels"][p - 1] is not None else str(p)

    # ---- 編號
    def put(self, c, text, page=None, rows=None):
        """把一段內容放上桌，回傳編號。c 是它屬於哪一個段落；只取其中幾行時，rows 是那幾行（用來框出位置）。"""
        k = (c["cid"], page, tuple(rows[0][1:5]) + (len(rows), len(text)) if rows else None)
        if k in self.key:
            return self.key[k]
        self.seen.append({"c": c, "text": text, "page": page, "rows": rows})
        self.key[k] = len(self.seen)
        return len(self.seen)

    def chunk_at(self, doc_id, page, line):
        """這一行屬於哪一個段落（引用、權限都跟著段落走）。"""
        on = [c for c in self.ix["chunks"] if c["doc_id"] == doc_id and page in c["pages"]]
        return next((c for c in on if line in c["text"]), None) or (on[0] if on else next((c for c in self.ix["chunks"] if c["doc_id"] == doc_id), None))

    # ---- 工具
    def search(self, query="", manual="", **_):
        ds = self.pick(manual)
        if not ds:
            return self._no_manual(manual)
        self.tried.append(str(query))
        pics = [d["id"] for d in self.docs.values() if d["kind"] == "img" and d not in ds]          # 模型不知道有哪些說明圖，所以指定某一本時也一起找
        got = chat.retrieve(self.user, str(query), self.s["topk"], [d["id"] for d in ds] + pics)
        if not got:
            return self._foreign(str(query), ds) + "Nothing found."
        out, first = [], []
        for w in self._marked(str(query)):                  # 問題裡帶數字的字（型號、代碼）：真的寫著它的地方排最前面
            if any(squash(w) in squash(d["name"] + " " + self.cover(d)) for d in ds):
                continue                                     # 就是這本手冊的名字：到處都有，列出來沒有用
            per = self._places(w, ds)
            first += [(i,) + h for i, v in per.items() for h in v][:3]
        wrote = [h[0] for h in first]                        # 有寫到那個代碼的手冊
        first = first[:5] + self._rows(str(query), ds, 6)    # 再來是最像的幾列、幾則說明：不會被埋在一大段裡
        have = set()
        for h in first:
            if h[:3] not in have:
                have.add(h[:3])
                out.append((self._show(*h), h[3]))
        exact = [squash(w) for w in self._marked(str(query)) if not self._is_product(w) and self._places(w, ds)]
        part = []
        near = [c for c in got if not exact or any(w in squash(c["text"]) for w in exact)]      # 問的號碼已經找到了：沒寫到它的段落只會混淆
        for c in near[:max(2, len(got) - 1)]:                # 最後是意思最像的幾段
            t = self._earlier_steps(c, self._best_part(c, str(query)))
            n = self.put(c, c["text"])
            mine = self._rows_in(c, t)
            out.append((f"[{n}] {self._where(c)}\n{t}", [h[3][0] for h in mine] if len(mine) * 2 >= len(t.split("\n")) else None))
            part += mine
        tables, rest, full = self._tables(first, part)
        out = [t for k, (t, rows) in enumerate(out) if k < 3 or not rows or not all(id(l) in full for l in rows)]        # 整張表都給了，就不再重複給其中幾列（最像的三列留著，才知道要看哪一列）：太長會超過模型能讀的長度
        return self._foreign(str(query), ds) + "\n\n".join(out[:3] + tables + out[3:] + rest) + self._same_column(first + part) + ("" if self.named else "".join(self._elsewhere(w, ds) for w in self._marked(str(query)))) + self._mixed(wrote or [h[0] for h in first] + [c["doc_id"] for c in got]) + self._parts()

    def _tables(self, hits, also=()):
        """找到的是表格裡的幾列：把整張表接在後面（太長就說總共幾列），並附上表格上面寫的字，不然不知道這張表在講什麼、有沒有漏。"""
        seen = {}
        for i, p, t, rows in list(hits) + list(also):
            lines = (self.ix["pages"].get(i) or {}).get("lines", {}).get(p) or []
            j = next((k for k, l in enumerate(lines) if rows and l is rows[0]), None)
            if j is None or not self._is_row(lines[j]):
                continue
            a = b = j
            while a > 0 and self._is_row(lines[a - 1]):
                a -= 1
            while b + 1 < len(lines) and self._is_row(lines[b + 1]):
                b += 1
            seen.setdefault((i, p, a, b), set()).add(j)
        mine = {(h[0], h[1], id(h[3][0])) for h in hits if h[3]}
        hit = lambda k, js: sum((k[0], k[1], id(self.ix["pages"][k[0]]["lines"][k[1]][j])) in mine for j in js)      # 一列一列找到的比整段帶到的準
        out, rest, full, room = [], [], set(), 1800
        for (i, p, a, b), got in sorted(seen.items(), key=lambda x: (-hit(*x), -len(x[1])))[:3]:
            d, lines, n = self.docs[i], self.ix["pages"][i]["lines"][p], b - a + 1
            lead = self._lead(i, p, a)
            long = size("\n".join(l[0] for l in lines[a:b + 1]))
            whole = (hit((i, p, a, b), got) >= 2 or len(got) >= 3) and len(got) < n and long <= room
            if whole:
                room -= long
                full |= {id(l) for l in lines[a:b + 1]}
            elif len(got) >= n and not lead:
                continue
            head = f"{d['name']}, page {self.label(d, p)} — the table these rows are from, {n} rows" + (", complete:" if whole else ("." if len(got) >= n else f". Only {len(got)} of them are shown here; open the page to see them all."))
            text = ("Written above this table: " + " / ".join(lead) + "\n" if lead else "") + ("\n".join(l[0] for l in lines[a:b + 1]) if whole else "")
            c = self.chunk_at(i, p, lines[a][0])
            (out if whole and hit((i, p, a, b), got) >= 2 else rest).append((f"[{self.put(c, text, p, lines[a:b + 1])}] {head}\n{text}" if c else head).strip())
        return out, rest, full

    def _rows_in(self, c, t):
        """一段文字裡有哪幾列是表格。"""
        want, pages = {x for x in t.split("\n") if " | " in x}, (self.ix["pages"].get(c["doc_id"]) or {}).get("lines") or {}
        return [(c["doc_id"], p, l[0], [l]) for p in c["pages"] for l in pages.get(p) or [] if l[0] in want and self._is_row(l)] if want else []

    @staticmethod
    def _is_row(l):
        return " | " in l[0] and l[6] != 1

    def _lead(self, i, p, a):
        """表格上面那一段字（往上到另一張表為止）。表格從上一頁接過來的，就看上一頁。"""
        pages = self.ix["pages"][i]["lines"]
        for q, k in ((p, a), (p - 1, len(pages.get(p - 1) or []))):
            lines, got = pages.get(q) or [], []
            while q != p and k > 0 and " | " not in lines[k - 1][0]:        # 上一頁最下面的頁尾
                k -= 1
            while k > 0 and " | " in lines[k - 1][0]:
                k -= 1
            while k > 0 and " | " not in lines[k - 1][0] and len(got) < 16:
                k -= 1
                got.insert(0, lines[k][0])
            if got:
                return got[:16]
        return []

    def _same_column(self, hits):
        """同一種表在這本手冊裡有好幾張，第一欄是代號：把全部的代號列出來，要整份清單時才不會只列找到的那幾個。"""
        out = ""
        for i, name in list(dict.fromkeys((i, m[1]) for i, p, t, rows in hits if rows and self._is_row(rows[0]) and (m := re.match(r"([^|:]{2,40}): \S", rows[0][0]))))[:2]:
            vals, where, other, first = {}, set(), 0, None
            for p, lines in self.ix["pages"][i]["lines"].items():
                for l in lines:
                    if self._is_row(l) and l[0].startswith(name + ": "):
                        v = l[0][len(name) + 2:].split(" | ")[0].strip()
                        w = (v.split() or [""])[0]
                        if len(w) > 14 or not (re.search(r"\d", w) and re.search(r"[^\W\d_]", w)):
                            other += 1
                        else:
                            vals.setdefault(v[:60], self.label(self.docs[i], p))
                            where.add(p)
                            first = first or (p, l)
            if len(where) >= 3 and 3 <= len(vals) <= 60 and other * 5 <= len(vals):
                text = f'Every "{name}" in the tables of this manual ({len(where)} pages): ' + ", ".join(f"{v} (page {p})" for v, p in vals.items()) + "."
                c = self.chunk_at(i, first[0], first[1][0])
                text += " The details of each one are on its page."
                n = self.put(c, text, first[0], [first[1]])
                self.seen[n - 1]["items"] = [(v.split()[0], f"{v} (page {p})") for v, p in vals.items()]
                out += f"\n\n[{n}] {self.docs[i]['name']}\n{text}"
        return out

    def _foreign(self, q, ds):
        """問的字在這本手冊裡一個都沒有，多半是用了客人的語言去找：說出來。"""
        ws = [w for w in dict.fromkeys(chat.search.tokenize(q)) if not any(self._is_product(x) and w in x.lower() for x in self._marked(q))]
        flat = [self._flat(d, p, lines) for d in ds for p, lines in (self.ix["pages"].get(d["id"], {}).get("lines") or {}).items()]
        if not ws or not flat:
            return ""
        have = [w for w in ws if any(squash(w) in f for f in flat)]
        if len(have) * 2 > len(ws):
            return ""
        heads = ""
        if len(ds) <= 2:                                     # 指定了手冊：把它自己的章節名稱給模型看，就知道它用哪些字
            path = [[t.strip()[:60] for t in (c["title"] or "").split(" › ")] for d in ds for c in self.ix["chunks"] if c["doc_id"] == d["id"]]
            for k in (0, -1):                                # 先看最大的章；章太少才看小節
                names = list({re.sub(r"\d+", "#", t): t for t in (x[k] for x in path) if re.search(r"[^\W\d_]{3}", t)}.values())        # 只差號碼的（投影片 1、投影片 2）算一個
                if len(names) >= 5:
                    break
            names = names[::-(-len(names) // 50) or 1]
            heads = " Headings in this manual: " + "; ".join(names) + "." if len(names) > 2 else ""
        return "Note: most of these words are not written anywhere here, so the results below may be off. Search again with the words the manual itself would use, in the language the manual is written in (usually English)." + heads + "\n\n"

    def _row_index(self, ds):
        idx = {}
        for d in ds:
            sheet = self.ix["pages"].get(d["id"])
            if sheet and sheet["lines"]:
                if "rows" not in sheet:
                    sheet["rows"] = chat.search.index_rows(sheet["lines"])
                idx[d["id"]] = sheet["rows"]
        return idx

    def _rows(self, q, ds, k):
        idx = self._row_index(ds)
        out, seen = [], set()
        rank = chat.search.rank_rows(idx, q, k * 4)
        rank = sorted(rank, key=lambda h: squash(q) not in squash(self.ix["pages"][h[0]]["lines"][h[1]][h[2]][0]))      # 整個名稱一字不差寫在那一列的，排最前面
        for i, p, j, _ in rank:
            lines = self.ix["pages"][i]["lines"][p]
            t, rows = _unit(lines, j)
            if (i, t) not in seen and len(out) < k:          # 同一列在好幾頁重複出現的只給一次
                seen.add((i, t))
                out.append((i, p, t, [lines[r] for r in rows]))
        return out

    @staticmethod
    def _marked(text):
        ws = (w.strip(".,!。，、") for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9._/+\-‐-―]*", text))          # 中文和號碼常常黏在一起，只取英文數字的部分
        return [w for w in dict.fromkeys(ws) if re.search(r"\d", w) and (len(squash(w)) >= 4 or re.search(r"[A-Za-z]", w) and len(squash(w)) >= 2)]

    def _elsewhere(self, text, ds):
        """只在一本裡找時：別本也有的話要說，不然會以為只有這一本有。這本完全沒有的，直接把別本那幾處給它看。"""
        if len(ds) == len(self.docs):
            return ""
        per = self._places(text, [d for d in self.docs.values() if d["id"] not in {x["id"] for x in ds}])
        if not per:
            return ""
        where = ", ".join(f"{self.docs[i]['name']} ({len(v)})" for i, v in per.items())
        if self._places(text, ds):
            return f'\n\n"{text}" is also written in: {where}.'
        return f'\n\n"{text}" is not in the manual you chose, but it is in: {where}.\n\n' + "\n\n".join(self._show(i, *h) for i, v in list(per.items())[:3] for h in v[:3])

    def _mixed(self, ids):
        """找到的東西來自不同產品的手冊，而客人沒說是哪一個產品：把這個事實講出來，要不要問由模型決定。"""
        ids = [i for i in dict.fromkeys(ids) if i in self.docs and self.docs[i]["kind"] != "img"]
        if self.named or self.brand or not ids:
            return ""
        if len(ids) < 2:                                  # 先前幾本都有，後來是模型自己挑一本來看：客人還是沒說是哪一台
            others = [i for i in self.spread if i not in ids]
            if not others:
                return ""
            return "\n\nNote: choosing " + self.docs[ids[0]]["name"] + " was your guess. The reader has not said which product they have, and earlier results also came from " + ", ".join(self.docs[i]["name"] for i in others) + ". " + ASK_IF
        self.spread = ids
        return "\n\nNote: these results come from manuals of different products (" + ", ".join(self.docs[i]["name"] for i in ids) + "), and the reader has not said which product they have. " + ASK_IF

    def _parts(self):
        """看過的東西分在好幾章，每章標題都是一個代號：把這個事實講出來。"""
        if self.named:
            return ""
        best = ([], [])
        for i in dict.fromkeys(x["c"]["doc_id"] for x in self.seen):
            chap, read = self.chapters(i), {(x["c"]["title"] or "").split(" › ")[-1].strip()[:80] for x in self.seen if x["c"]["doc_id"] == i}
            for kind in {k[0] for k, t in chap.items() if t in read}:
                every = [t for k, t in chap.items() if k[0] == kind]
                saw = [t for t in every if t in read]
                if len(saw) > max(1, len(best[1])):
                    best = (every, saw)
        if not best[1]:
            return ""
        return ("\n\nNote: this manual has separate chapters: " + "; ".join(best[0][:16]) + ". So far you have seen " + ("all of them" if len(best[0]) == len(best[1]) else "only some of them") +
                ". If these chapters are different models, the steps can differ and the reader has not said which model they have: use ask_reader with the models as the options.")

    def mixed_parts(self, answer):
        """回答引用了同一系列好幾章（好幾台）的內容，客人又沒說是哪一台：回傳 (引用的章, 這一系列全部的章)，沒有就回傳 None。"""
        if self.named:
            return None
        used = {}
        for n in {int(x) for g in re.findall(r"\[([\d,\s]+)\]", answer) for x in g.split(",") if x.strip()}:
            if 0 < n <= len(self.seen):
                c = self.seen[n - 1]["c"]
                t = (c["title"] or "").split(" › ")[-1].strip()[:80]
                for k, title in self.chapters(c["doc_id"]).items():
                    if title == t:
                        used.setdefault((c["doc_id"], k[0]), set()).add(title)
        (i, kind), some = max(used.items(), key=lambda x: len(x[1]), default=((0, ""), ()))
        return (sorted(some), [t for k, t in self.chapters(i).items() if k[0] == kind]) if len(some) > 1 else None

    def one_of(self, answer):
        """回答只用了其中幾個產品的手冊，別的產品也有寫到、客人又沒說是哪一個：回傳 (用了哪一個, 有寫到的全部)，沒有就回傳 None。"""
        if self.named or self.brand:
            return None
        used = {self.seen[n - 1]["c"]["doc_id"] for g in re.findall(r"\[([\d,\s]+)\]", answer) for x in g.split(",") if x.strip() and 0 < (n := int(x)) <= len(self.seen)}
        have = self.product_groups(used)
        mine = [name for name, ids in have.items() if ids & used]
        return (mine, list(have)) if mine and len(mine) < len(have) else None

    def left_out(self, answer):
        """回答把一張表的大部分列都寫了，卻漏了幾列：回傳漏掉的那幾列。只用到其中幾列的（問的本來就是那幾列）不算。"""
        said = squash(answer)
        for n in sorted({int(x) for g in re.findall(r"\[([\d,\s]+)\]", answer) for x in g.split(",") if x.strip()}):
            items = self.seen[n - 1].get("items") or [] if 0 < n <= len(self.seen) else []
            miss = [t for v, t in items if squash(v) not in said]
            if miss and len(miss) * 3 <= len(items):
                return miss
            rows = [l[0] for l in (self.seen[n - 1]["rows"] or []) if self._is_row(l)] if 0 < n <= len(self.seen) else []
            if len(rows) < 5:
                continue
            cells = [{squash(c.split(": ", 1)[-1]) for c in r.split(" | ")} for r in rows]
            own = [{v for v in c if len(v) >= 4 and sum(v in o for o in cells) <= max(1, len(rows) // 5)} for c in cells]      # 只有這幾列才有的字，才分得出寫的是哪一列
            code = [{v for v in c if len(v) >= 6 and re.search(r"\d{3}", v) and v.isascii()} for c in cells]
            hit = [any(w in said for w in v) for v in own]
            sure = sum(h for h, c in zip(hit, code) if not c) * 2 >= sum(not c for c in code)      # 沒有號碼的列只能看名稱；名稱翻譯過就看不出來，不能說它漏了
            miss = [r for r, h, v, c in zip(rows, hit, own, code) if not h and (not any(w in said for w in c) if c else v and sure)]
            if miss and len(miss) * 3 <= len(rows):
                return miss
        return []

    def products(self):
        return list(self.product_groups())

    def product_groups(self, also=()):
        """這一題有哪些產品可以選：剛才找的那些字，哪幾本手冊真的有寫到。同一個產品的好幾本（維修、零件）算一個。{名字: 哪幾份文件}"""
        ds, ids = {d["id"]: d for d in self.manuals()}, set()
        idx = self._row_index(ds.values())
        for text in self.tried:
            code = [set(self._places(w, ds.values())) for w in self._marked(text) if not self._is_product(w)]
            if any(code):                                    # 有錯誤碼、零件號碼：真的寫著它的那幾本才算
                ids |= set.union(*code)
                continue
            c = chat.search.cover_rows(idx, text)
            top = max(c.values(), default=0)
            ids |= {i for i, v in c.items() if v >= top * 2 / 3} if top >= 2 / 3 else set()       # 哪一本都只寫到一半以下：這些字找不準，不算
            ids |= set(self._places(text, [d for i, d in ds.items() if i not in idx]))      # Word 這類沒有存每一列的
        ids = (ids | {i for i in also if i in ds}) or {x["c"]["doc_id"] for x in self.seen}      # also：回答引用到的，就算字寫得不太一樣也要算
        stem = lambda d: re.sub(r"\.\w{2,5}$", "", d["name"])
        code = lambda t: {squash(w) for w in re.findall(r"[^\s_/,()]+", t) if len(squash(w)) >= 4 and re.search(r"\d", w) and re.search(r"[^\W\d_]", w)}
        groups = []
        for d in (d for i, d in ds.items() if i in ids):
            mine, every = code(stem(d)), code(stem(d) + " " + self.cover(d))
            g = next((g for g in groups if any(mine & e or m & every for _, m, e in g)), None)     # 檔名上的型號，另一本的檔名或封面也有
            (g.append if g else lambda x: groups.append([x]))((d, mine, every))
        out = {}
        for g in groups:
            names = [re.split(r"[_\s]+", stem(d)) for d, _, _ in g]
            same = [w for w in names[0] if all(w in n for n in names)] or names[0]
            tags = list(dict.fromkeys(t for d, _, _ in g if (t := self.tags(d))))          # 管理員有填牌子和型號，就用它當名字
            out.setdefault((" / ".join(tags) or " ".join(same))[:80], set()).update(d["id"] for d, _, _ in g)
        return out

    def choices(self, opts):
        """模型決定要問，也寫了選項，但常常列不齊、寫錯：是在問哪一個產品的話，用手冊裡真的有的換掉。其他的選項（電壓、地區）照它寫的。"""
        opts = list(dict.fromkeys(opts))
        full = self.same_kind(opts)
        if full or self.named:
            return full or opts
        hit = lambda o: any(self._is_product(w) for w in self._marked(o)) or bool(self.pick(o))
        have = self.products() if not opts or any(hit(o) for o in opts) else []
        return have if len(have) > 1 else opts

    def same_kind(self, opts):
        """它列的那幾台在手冊裡各有自己的一章時，把同一系列（PX-3250、PX-5800…）的其他章也補上。"""
        code = lambda t: re.findall(r"(?<![A-Za-z0-9])([A-Za-z]{1,6})[- ]?(\d{2,5})(?![0-9])", t)
        chap = {k: t for i in dict.fromkeys(x["c"]["doc_id"] for x in self.seen) for k, t in self.chapters(i).items()}
        mine = [k for o in opts for a, n in code(o) if (k := (a.lower(), n)) in chap]
        if len(mine) < 2:                                  # 不是在問機型
            return []
        kinds = {k[0] for k in mine}
        return [t for k, t in chap.items() if k[0] in kinds] + [o for o in opts if not any((a.lower(), n) in chap for a, n in code(o))]

    def _where(self, c):
        lab = "–".join(dict.fromkeys([c["labels"][0], c["labels"][-1]])) if c["kind"] == "pdf" and c["labels"] else ""
        return c["doc"] + (f", page {lab}" if lab else "") + (f" — {c['title']}" if c["title"] and c["kind"] in ("pdf", "docx") else "")

    def _earlier_steps(self, c, t):
        """這一截從第 3 步才開始：把前面幾步找回來放在最前面，不然不知道要先進哪個模式。中間隔著的表格跳過。"""
        step = lambda s: int(m[1]) if (m := re.match(r"\(?(?:step\s*)?(\d{1,2})\s?[).、:]\s?(?=\D)", s, re.I)) else None
        ls = [x for x in t.split("\n") if x != "…"]
        at = next((i for i, x in enumerate(ls) if step(x)), None)
        pages = (self.ix["pages"].get(c["doc_id"]) or {}).get("lines") or {}
        if at is None or step(ls[at]) < 2 and at:
            return t
        flow = [l[0] for p in range(max(1, c["pages"][0] - 1), c["pages"][-1] + 1) for l in pages.get(p) or []]
        k = next((i for i in range(len(flow) - 1, -1, -1) if flow[i] == ls[at]), None)
        got, need = [], step(ls[at]) - 1
        if k is None:
            return t
        while k and need and len(got) < 30:
            k -= 1
            if " | " in flow[k]:
                continue
            got.insert(0, flow[k])
            n = step(flow[k])
            if n is not None and n != need:
                return t                                 # 接不起來：不是同一組步驟
            need -= n is not None
        if need:
            return t
        for _ in range(18):                                  # 第 1 步上面寫著這些步驟是做什麼的（黑白的、彩色的）：也要帶上，不然會張冠李戴
            k -= 1
            if k < 0 or step(flow[k]) or " | " in flow[k]:
                break
            got.insert(0, flow[k])
        return "\n".join(x for x in got if x not in ls) + "\n" + t if got else t

    def _best_part(self, c, q, words=170):
        """長的段落只給最相關的那一截，免得幾次就把能讀的長度用完。"""
        ls = c["text"].split("\n")
        if c["words"] <= words * 1.4:
            return c["text"]
        qt = set(chat.search.tokenize(q))
        sc = [len(qt & set(chat.search.tokenize(l))) for l in ls]
        n = [len(l.split()) for l in ls]
        best = (-1, 0, 0)
        for i in range(len(ls)):
            j, w, v = i, 0, 0
            while j < len(ls) and w + n[j] <= words:
                w, v, j = w + n[j], v + sc[j], j + 1
            if v > best[0]:
                best = (v, i, max(j, i + 1))
        _, i, j = best
        return ("…\n" if i else "") + "\n".join(ls[i:j]) + ("\n…" if j < len(ls) else "")

    def find_text(self, text="", manual="", **_):
        ds, want = self.pick(manual), squash(str(text))
        if not ds:
            return self._no_manual(manual)
        if len(want) < 2:
            return "Give at least two characters."
        self.tried.append(str(text))
        per = self._places(str(text), ds)
        total = sum(len(v) for v in per.values())
        if not total:
            per, how = self._all_words(str(text), ds), "All its words are together"
            total = sum(len(v) for v in per.values())
            lead = f'"{text}" is not written anywhere word for word. '
            if not total and len(ds) < len(self.docs):       # 指定的那本沒有：整個資料庫找一遍
                return f'"{text}" is not in the manual you chose. In the whole library: ' + self.find_text(text)
            if not total:
                return lead + "Try a shorter part of it, other words, or use search."
        else:
            how, lead = f'"{text}" is written', ""
        head = lead + f'{how} in {total} place{"s" if total > 1 else ""}: ' + ", ".join(f"{self.docs[i]['name']} ({len(v)})" for i, v in per.items()) + "."
        if not lead and re.search(r"\d", str(text)):        # 同一個代碼在別處寫法不同（SIM 44-14／Sim No.: 44-14）：字都在同一列的也列出來，那裡常是在說它是什麼
            for i, v in self._all_words(str(text), ds).items():
                had = {(p, squash(t)) for p, t, _ in per.get(i, [])}
                new = sorted((h for h in v if (h[0], squash(h[1])) not in had), key=lambda h: len(h[1]))[:3]
                if new:
                    per[i] = new + per.get(i, [])
                    head += f" {len(new)} more in {self.docs[i]['name']} with the same words written another way."
        many = self._sums(str(text), per)                # 要在去掉重複之前算
        pages_of = {}                                    # 同一則在好幾頁重複出現：只列一次，後面寫還有哪幾頁
        for i, v in per.items():
            for p, t, _ in v:
                pages_of.setdefault((i, squash(t)), []).append(p)
            seen = set()
            per[i] = [h for h in v if not (squash(h[1]) in seen or seen.add(squash(h[1])))]
        shown = sum(len(v) for v in per.values())
        order, k = [], 0
        while len(order) < min(shown, N_LINES):         # 每一份輪流拿，不會被出現最多的那一份佔滿
            for i, v in per.items():
                if k < len(v) and len(order) < N_LINES:
                    order.append((i,) + v[k])
            k += 1
        more = lambda h: ("\n(also on page " + ", ".join(self.label(self.docs[h[0]], p) for p in dict.fromkeys(pages_of[h[0], squash(h[2])][1:]))[:80] + ")") if h[1] and len(pages_of[h[0], squash(h[2])]) > 1 else ""
        return head + (f" {N_LINES} of them are shown." if shown > N_LINES else "") + "\n\n" + "\n\n".join(self._show(*h) + more(h) for h in order) + many + self._elsewhere(str(text), ds) + self._mixed(per)

    def _sums(self, text, per):
        """同一個號碼在一本手冊好幾張表裡都有數量：程式先加好，模型不用自己算。"""
        out = ""
        for i, v in per.items() if re.search(r"\d", text) else ():
            got = [(p, int(m[1]), tuple(c.split(": ")[0] for c in l[0].split(" | ")[:2])) for p, t, rows in v for l in rows or [] if self._is_row(l) and squash(text) in {squash(c.split(": ", 1)[-1]) for c in l[0].split(" | ")}
                   and (m := re.search(r"(?:^|[ |])(?:q'?ty|qnty|quantity|數量|数量|員數|員数|個數|個数)\.?: (\d{1,4})(?= \||$)", l[0], re.I))]
            kinds = {}                                       # 零件表和保養清單是不同的表，會重複列同一個零件：不同種的不能加在一起
            for p, n, k in got:
                kinds.setdefault(k, []).append((p, n))
            sums = {sum(n for _, n in v) for v in kinds.values()}
            best = max(kinds.values(), key=len, default=[])
            at = lambda v: " + ".join(f"{n} (page {self.label(self.docs[i], p)})" for p, n in v)
            if len(best) > 1 and len(sums) == 1:
                out += f"\n\nNote: {self.docs[i]['name']} uses {text} in {len(best)} places: {at(best)} = {sum(n for _, n in best)} in all. If the reader asks how many, give each place and this total."
            elif len(kinds) > 1:
                out += f"\n\nNote: {self.docs[i]['name']} has {text} in different kinds of lists that repeat the same part: " + "; ".join(at(v) for v in kinds.values()) + ". Do not add these lists together."
        return out

    def _show(self, i, p, t, rows):
        c = self.chunk_at(i, p, rows[0][0]) if p else next(c for c in self.ix["chunks"] if c["doc_id"] == i and t in c["text"])
        n = self.put(c, t, p, rows)
        title = c["title"].split(" › ")[-1][:70] if c["title"] and c["kind"] in ("pdf", "docx") else ""
        return f"[{n}] {self.docs[i]['name']}" + (f", page {self.label(self.docs[i], p)}" if p else "") + (f" — {title}" if title else "") + "\n" + t[:900] + self._no_heads(i, p, rows or [])

    def _no_heads(self, i, p, lines):
        """這幾列是表格，但這一頁沒寫每一欄是什麼：講出來，模型才知道要去翻前一頁。"""
        if p and p > 1 and any(l[6] == 2 for l in lines):
            return f"\n(This page does not say what each column means. The table may continue from page {self.label(self.docs[i], p - 1)}: open that page to find out.)"
        return ""

    def _places(self, text, ds):
        """這段字寫在哪裡：{文件: [(頁, 給模型看的字, 那幾行)]}。"""
        want, per = squash(text), {}
        if len(want) < 2:
            return per
        for d in ds:
            pages = self.ix["pages"].get(d["id"], {}).get("lines") or {}
            got, seen = [], set()
            for p, lines in pages.items():
                for i in (_find_in(lines, want) if want in self._flat(d, p, lines) else ()):
                    t, rows = _unit(lines, i)
                    if (p, t) not in seen:
                        seen.add((p, t))
                        got.append((p, t, [lines[j] for j in rows]))
            if not pages:                              # Word、圖片，或還沒用新方法讀過的文件：看段落
                got = [(None, l, None) for c in self.ix["chunks"] if c["doc_id"] == d["id"] for l in c["text"].split("\n") if want in squash(l)]
            if got:                                    # 短的排前面，因為最貼近要找的字；但只剩標題，或只有號碼和頁碼的索引行放最後
                n = lambda x: len(chat.search.tokenize(x[1]))
                per[d["id"]] = sorted(got, key=lambda x: (n(x) < 5, n(x)))
        return per

    def _flat(self, d, p, lines):
        """一頁的字去掉空白和連字號，先看有沒有，沒有就不用細找。"""
        box = self.ix["pages"][d["id"]].setdefault("flat", {})
        if p not in box:
            box[p] = squash("".join(l[0] for l in lines))
        return box[p]

    def _all_words(self, text, ds):
        """一整串找不到時：哪些地方（同一列、同一小段）這幾個字都有。"""
        ws = [squash(w) for w in dict.fromkeys(re.findall(r"[^\s,/:]+", text)) if len(squash(w)) >= 2]
        per = {}
        if len(ws) < 2:
            return per
        for d in ds:
            got, seen = [], set()
            for p, lines in (self.ix["pages"].get(d["id"], {}).get("lines") or {}).items():
                if not all(w in self._flat(d, p, lines) for w in ws):
                    continue
                for i in _find_in(lines, ws[-1]):
                    t, rows = _unit(lines, i)
                    if (p, t) not in seen and all(w in squash(t) for w in ws):
                        seen.add((p, t))
                        got.append((p, t, [lines[j] for j in rows]))
            if got:
                per[d["id"]] = got
        return per

    def open_page(self, manual="", page="", **_):
        ds = [d for d in self.pick(manual) if d["kind"] == "pdf"] if manual else []
        if not ds:
            return self._no_manual(manual)
        d, want = ds[0], re.sub(r"^(page|p\.?)\s*", "", str(page).strip(), flags=re.I).split("–")[0].strip()
        pages = self.ix["pages"].get(d["id"], {}).get("lines") or {}
        p = next((i + 1 for i, l in enumerate(d["labels"]) if l is not None and str(l).lower() == want.lower()), None) or (int(want) if want.isdigit() and 1 <= int(want) <= len(d["labels"]) else None)
        paper, num = self.printed(d), re.sub(r"\s*[-–—]\s*", "-", want)
        show = [p] if p in pages else []
        if not show or re.search(r"(?<![A-Za-z0-9-])" + re.escape(num) + r"(?![A-Za-z0-9-])", self.said):     # 客人說的第幾頁是印在紙上的頁碼，和檔案的第幾頁常常不一樣；零件圖和零件表會用同一個頁碼
            show = [n for n, v in paper.items() if v == num][:2] or show
        if not show:
            return f"{d['name']} has no page {page}."
        return "\n\n".join(self._page_text(d, n, pages[n], paper.get(n)) for n in show)

    def _page_text(self, d, p, lines, paper):
        out, words = [], 0
        for l in lines:
            words += len(l[0].split())
            if words > 1300:
                out.append("… (the rest of the page is left out)")
                break
            out.append(l[0])
        c = self.chunk_at(d["id"], p, lines[0][0] if lines else "")
        if not c or not lines:
            return f"Page {self.label(d, p)} of {d['name']} has no text."
        n = self.put(c, "\n".join(out), p, lines)
        return f"[{n}] {d['name']}, page {self.label(d, p)}" + (f" of the file, printed page number {paper}" if paper and paper != self.label(d, p) else "") + "\n" + "\n".join(out) + self._no_heads(d["id"], p, lines)

    def printed(self, d):
        """印在紙上的頁碼：頁面最上面或最下面，寫著「Page. 15」「P 15」，或好幾頁都有的「章 – 頁」。{檔案的第幾頁: 頁碼}"""
        sheet = self.ix["pages"].get(d["id"]) or {}
        if "printed" not in sheet:
            got, chap, shape = {}, {}, {}
            for p, lines in (sheet.get("lines") or {}).items():
                ys = [l[2] for l in lines]
                for l in lines:
                    if min(l[2] - min(ys), max(ys) - l[2]) > 30 or " | " in l[0] or len(l[0]) > 90:
                        continue
                    if m := re.search(r"(?:^|\s)(?:page|p|頁|页|ページ)\.?\s*(\d{1,4})$", l[0], re.I):
                        got.setdefault(p, m[1])
                    elif m := re.search(r"\s(\d{1,2})\s?[-–—]\s?(\d{1,3})$", l[0]):
                        k = re.sub(r"\d+", "#", l[0])
                        shape[k] = shape.get(k, 0) + 1
                        chap.setdefault(p, (k, f"{m[1]}-{m[2]}"))
            for p, (k, v) in chap.items():
                if shape[k] >= 3:
                    got.setdefault(p, v)
            sheet["printed"] = got
        return sheet["printed"]

    def list_manuals(self, words="", **_):
        w = [squash(x) for x in str(words).split() if squash(x)]
        got = [d for d in self.manuals() if any(x in squash(d["name"] + self.cover(d)) for x in w)] if w else self.manuals()
        return (self.listing(got[:LIST_MAX]) or "No manual has these words in its name or on its cover.") + (f"\n({len(got) - LIST_MAX} more)" if len(got) > LIST_MAX else "")

    def _no_manual(self, name):
        ds = self.manuals()
        return f'There is no manual called "{name}".' + (" The manuals are:\n" + self.listing(ds) if len(ds) <= LIST_MAX else " Use list_manuals.")

    # ---- 出處
    def group(self, n):
        """第 n 個來源，給畫面顯示用。只取其中幾行的，框就只框那幾行。"""
        x = self.seen[n - 1]
        c = x["c"]
        if x["page"] and x["rows"]:
            r = x["rows"]
            box = [min(l[1] for l in r) - 3, min(l[2] for l in r) - 2, max(l[3] for l in r) + 3, max(l[4] for l in r) + 2]
            d = self.docs[c["doc_id"]]
            c = dict(c, pages=[x["page"]], labels=[self.label(d, x["page"])], rects={x["page"]: box})
        return c


# ---------------------------------------------------------------- 回答前的核對
CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-+/.,]*[A-Za-z0-9]")


def codes_in(text):
    """回答裡像號碼的字：4 個以上的字母數字，裡面至少 3 個數字。"""
    out = []
    for w in CODE.findall(re.sub(r"\[\d+\]", " ", text)):
        s = re.sub(r"[^a-z0-9]", "", w.lower())
        if len(s) >= 4 and sum(ch.isdigit() for ch in s) >= 3:
            out.append((w, s))
    return out


def made_up(answer, q, desk, said=""):
    """回答裡有哪些號碼，在看過的內容、手冊清單和客人的話裡都沒有。"""
    flat = lambda t: re.sub(r"[^a-z0-9]", "", t.lower())
    names = desk.ix["docs"]
    have = "|".join([flat(q), flat(said)] + [flat(x["text"]) + "|" + flat(" ".join(map(str, x["c"]["labels"]))) for x in desk.seen] + [flat(d["name"] + " " + desk.cover(d)) for d in names.values() if d["id"] in desk.can])
    ok = lambda w, s: s in have or all(flat(p) in have for p in re.split(r"[/,\-–+]", w))
    return list(dict.fromkeys(w for w, s in codes_in(answer) if not ok(w, s)))


# ---------------------------------------------------------------- 一題
def size(t):
    """一段字大約佔模型多少長度：數字一個算一個，中日韓文差不多一個字一個，英文約四個字母一個。"""
    num, cjk = len(re.findall(r"\d", t)), len(re.findall(r"[\u3000-\u9fff\uac00-\ud7af\uff00-\uffef]", t))
    return num + cjk * 0.9 + (len(t) - num - cjk) / 3.7


def _tokens(msgs):
    return sum(size(m.get("content") or "") + size(m.get("thinking") or "") for m in msgs)


def _shrink(msgs, limit):
    """快超過能讀的長度時，從最早的工具結果開始縮短，一次縮一點。最新的一次不動。"""
    tools = [m for m in msgs if m["role"] == "tool"][:-1]
    for keep in (4000, 2000, 400):
        for m in tools:
            if _tokens(msgs) <= limit:
                return
            if len(m["content"]) > keep + 100:
                m["content"] = m["content"][:keep] + "\n(shortened)"


def run(user, q, s, hist=None, scope=None, should_stop=None, can_ask=True):
    """讓模型查到能回答為止。逐一送出 look 事件（正在做什麼），最後送出 _end。"""
    desk, t0 = Desk(user, s, scope), time.time()
    ds = desk.manuals()
    lib = ("The manuals in the library:\n" + desk.listing(ds)) if len(ds) <= LIST_MAX else f"There are {len(ds)} manuals. Use list_manuals to find the right ones."
    tools = [T_SEARCH, T_FIND, T_OPEN] + ([T_LIST] if len(ds) > LIST_MAX else []) + ([T_ASK] if can_ask else [])
    msgs = [{"role": "system", "content": SYSTEM + "\n\n" + lib}] + list(hist or []) + [{"role": "user", "content": q}]
    said = " ".join(m["content"] for m in hist or [])
    gone = desk.listen(q + " " + " ".join(m["content"] for m in hist or [] if m["role"] == "user"))
    gone = [w for w in gone if w.lower() in q.lower()]
    msgs[-1]["content"] += "\n\n" + REMIND
    if gone:
        msgs[-1]["content"] += ("\n\n(Checked for you: " + ", ".join(f'"{w}"' for w in gone) + (" is" if len(gone) == 1 else " are") + " not written anywhere in any manual of this library. If that is a product, say first that there is no manual for it, and do not give another product's codes or steps for it.)")
    steps, final, asked, fixed, told, again, listed, first_model = [], None, None, False, False, False, False, False
    limit = s["numCtx"] * 0.75
    while True:
        last = len(steps) >= MAX_STEPS
        if last:
            msgs.append({"role": "user", "content": "Stop looking things up. Answer the question now from what you have found."})
        _shrink(msgs, limit)
        r = ollama.turn(s["chatModel"], msgs, None if last else tools, s["numCtx"], should_stop=should_stop)
        final = r
        if r["stopped"]:
            break
        calls = r["calls"][:4] if not last else []
        if not calls:
            bad = made_up(r["answer"], q, desk, said)
            if not desk.seen and not steps and not hist and not gone:
                # 什麼都沒查就想回答：直接用客人的問題替它查一次，把結果放到它面前
                code = next((w for w in desk._marked(q) if not desk._is_product(w) and desk._places(w, ds)), None)        # 有零件號碼、錯誤碼：照號碼把每一處都找出來
                tool, arg = ("find_text", {"text": code}) if code else ("search", {"query": q})
                res = desk.find_text(code) if code else desk.search(q)
                steps.append({"tool": tool, "args": {**arg, "by": "program"}, "s": r["total"], "found": len(desk.seen)})
                yield {"type": "look", "tool": tool, "what": (code or q)[:120], "manual": "", "n": len(desk.seen)}
                msgs += [{"role": "assistant", "content": "", "tool_calls": [{"function": {"name": tool, "arguments": arg}}]}, {"role": "tool", "tool_name": tool, "content": res[:int(limit * 1.6)]}]
                continue
            asks = can_ask and re.search(r"[?？]\s*(\[\d+\]|$|\n|[A-Z])", r["answer"]) is not None
            if not fixed and (bad or asks or not r["answer"].strip()):
                fixed = True                             # 退回去一次，讓它自己改
                why = "You are asking the reader something in the answer. Use ask_reader for that." if asks and not bad else ("These are not in anything you have looked up: " + ", ".join(bad) + ". Look them up, or correct your answer.") if bad else "Write the answer."
                msgs += [{"role": "assistant", "content": r["answer"]}, {"role": "user", "content": why}]
                steps.append({"tool": "check", "args": {"not_in_manuals": bad}, "s": r["total"]})
                continue
            many = (desk.mixed_parts(r["answer"]) or desk.one_of(r["answer"])) if can_ask and not told and not bad and r["answer"].strip() != chat.NOT_FOUND else None
            if many:                                     # 把好幾台的內容寫成一個回答：把事實講給它聽，要問還是照答由它決定
                told = True
                msgs += [{"role": "assistant", "content": r["answer"]}, {"role": "user", "content": "Before this is sent: it only uses what is written for " + "; ".join(many[0]) + ". The library has this for: " + "; ".join(many[1][:16]) +
                         ". The reader has not said which one they have. If the answer is not the same for every one of them, call ask_reader with all of them as the options. If the reader wanted all of them, or it is the same for every one, write the answer again."}]
                steps.append({"tool": "check", "args": {"chapters": many[0]}, "s": r["total"]})
                continue
            none = r["answer"].strip() == chat.NOT_FOUND
            if none and not again and not gone and not last and desk.docs and len(desk.tried) < 3:      # 才找一兩次就放棄：多半是用的字和手冊不一樣
                again = True
                msgs += [{"role": "assistant", "content": r["answer"]}, {"role": "user", "content": "Do not give up yet. You only searched for: " + "; ".join(desk.tried) + ". If you already found part of the answer, such as what something means, give that part. If not, think of the words the maker would print in the manual for this, in the manual's own language, and search for those, also in the other manuals of the same product. If it really is not there, reply with exactly: " + chat.NOT_FOUND + " Never work out a repair from a list of parts."}]
                steps.append({"tool": "check", "args": {"tried": list(desk.tried)}, "s": r["total"]})
                continue
            miss = desk.left_out(r["answer"]) if not listed and not last else []
            if miss:                                     # 整張清單抄漏了幾列
                listed = True                            # 只叫它補寫漏掉的，接在後面：整篇重寫又慢，還會再漏別的
                steps.append({"tool": "check", "args": {"left_out": len(miss)}, "s": r["total"]})
                more = ollama.turn(s["chatModel"], msgs + [{"role": "assistant", "content": r["answer"]}, {"role": "user", "content": "These rows of the same table are not in your answer:\n" + "\n".join(miss[:12]) +
                                   "\nIf the reader wanted the whole list, write only the lines to add for these rows, in the same language and style as above and with the source number. Do not repeat the rest. If they do not belong in the answer, reply with exactly: NONE"}], None, s["numCtx"], should_stop=should_stop)
                add = more["answer"].strip()
                if add and "NONE" not in add and add != chat.NOT_FOUND and not more["stopped"] and not made_up(add, q, desk, said):
                    final = r = dict(r, answer=r["answer"].rstrip() + "\n\n" + add)
            if bad or not r["answer"].strip():           # 改過還是有：不放行
                final = dict(r, answer=chat.NOT_FOUND, blocked=bad)
            break
        msgs.append({"role": "assistant", "content": r["answer"], "thinking": r["thought"], "tool_calls": r["raw_calls"][:4]})
        for name, args in calls:
            if name == "ask_reader" and can_ask:
                opts = desk.choices([str(x)[:80] for x in (args.get("options") or []) if str(x).strip()])
                if not opts and ("ask", "") not in desk.did:
                    desk.did.add(("ask", ""))
                    steps.append({"tool": name, "args": args, "s": r["total"], "found": 0})
                    msgs.append({"role": "tool", "tool_name": name, "content": "Give the possible answers as options, as they are written in the results. If you do not know them yet, look them up first."})
                    continue
                have = desk.products() if opts and not desk.named and not desk.brand and not first_model else []
                if len(have) > 1 and not set(opts) & set(have) and not any(desk._is_product(w) for o in opts for w in desk._marked(o)) and not desk.same_kind(opts):
                    first_model = True                   # 客人沒說是哪一台，它卻先問電壓、顏色：每一台的選項都不一樣，要先知道是哪一台
                    steps.append({"tool": name, "args": args, "s": r["total"], "found": 0})
                    msgs.append({"role": "tool", "tool_name": name, "content": "The reader has not said which product they have, and the library has this for: " + "; ".join(have[:16]) + ". The choices differ for each product, so ask that first, with all of these as the options."})
                    continue
                asked = {"question": str(args.get("question") or "").strip()[:300], "options": opts[:12]}
                break
            fn = {"search": desk.search, "find_text": desk.find_text, "open_page": desk.open_page, "list_manuals": desk.list_manuals}.get(name)
            k = (name, str(sorted(args.items())))
            before = len(desk.seen)
            if not fn:
                res = f"There is no tool called {name}."
            elif k in desk.did:
                res = "You already did this and the result is above. Do something else, or answer."
            else:
                desk.did.add(k)
                res = fn(**{a: b for a, b in args.items() if isinstance(b, (str, int, float))})
            steps.append({"tool": name, "args": args, "s": r["total"], "found": len(desk.seen) - before})
            yield {"type": "look", "tool": name, "what": str(args.get("query") or args.get("text") or args.get("words") or args.get("page") or "")[:120], "manual": str(args.get("manual") or "")[:80], "n": len(desk.seen) - before}
            msgs.append({"role": "tool", "tool_name": name, "content": res[:int(limit * 1.6)]})
        if asked and asked["question"]:
            break
        asked = None
    if not asked and (rest := final["answer"].replace(chat.NOT_FOUND, "").strip()) and len(rest) > 20:      # 有講到東西，後面又補一句「手冊沒有」：拿掉那一句
        final = dict(final, answer=rest)
    yield {"type": "_end", "final": final, "desk": desk, "steps": steps, "asked": asked, "gone": gone, "total": round(time.time() - t0, 2)}
