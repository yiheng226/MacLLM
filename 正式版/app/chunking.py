"""拆 PDF、認頁碼、認目錄、認標題、五種切法、分析與建議。

規則與「切法驗證工具」（瀏覽器版）相同，這裡用 PyMuPDF 重寫。
之後做成品時，這個檔案可以直接沿用。
"""
import re
import pymupdf

PGRE = re.compile(r"^(?:[-–—]\s*)?(\d{1,4}|[ivxlcdm]{1,6}|\d{1,2}[-–.]\d{1,3})(?:\s*[-–—])?$", re.I)  # 像頁碼的字：12、iv、2-15
ITEM_RE = re.compile(r"^(?:[•‣▪■◦●○▶►*]|[-–—])\s+\S|^\(?\d{1,2}[.)]\s+\S")                             # 項目或步驟的開頭
TOC_RE = re.compile(r"^(.*?\S)\s*(?:[.·…]\s*){3,}(\d{1,4}|[ivxlc]{1,6}|\d{1,2}[-–]\d{1,3})$", re.I)   # 「標題……頁碼」
BOLD_RE = re.compile(r"bold|black|heavy|semibold|demi", re.I)
NAME = {"toc": "以目錄切分", "heading": "照標題", "item": "照項目", "page": "一頁一段", "fixed": "定長度"}
ORDER = ["toc", "heading", "item", "page", "fixed"]


def wc(s):
    return len(s.split())


def norm(s):
    return re.sub(r"[\W_]+", "", s.lower())


def is_item_start(t):
    return bool(ITEM_RE.match(t))


class Line:
    __slots__ = ("p", "text", "x0", "x1", "top", "bottom", "size", "bold", "margin", "last_num", "heading", "h_by")

    def __init__(self, **kw):
        self.heading = False
        self.h_by = None
        for k, v in kw.items():
            setattr(self, k, v)


class Doc:
    """一份已拆解的文件。"""

    def __init__(self, data, name="document.pdf", fx_size=220, fx_over=40, max_words=600):
        self.name = name
        self.pdf = pymupdf.open(stream=data, filetype="pdf")
        self.params = {"fx_size": fx_size, "fx_over": fx_over, "max_words": max_words}
        self.pages, self.lines = [], []
        self.toc, self.toc_pages = None, []
        self._parse()
        self._mark_headings()
        self._build_toc()
        self._analyse()
        self.rec = self._recommend()
        self.chunks = {}
        self.cut_all()

    # ------------------------------------------------------------------ 拆解
    def _parse(self):
        raw = []
        for page in self.pdf:  # 第一遍：收集文字片段和「像頁碼的字」
            H, W = page.rect.height, page.rect.width
            items = []
            for b in page.get_text("dict")["blocks"]:
                if b.get("type") != 0:
                    continue
                for ln in b["lines"]:
                    d = ln.get("dir", (1, 0))
                    if abs(d[0] - 1) > 0.01 or abs(d[1]) > 0.01:
                        continue  # 只處理橫排文字
                    for sp in ln["spans"]:
                        t = sp["text"]
                        if not t.strip():
                            continue
                        x0, _, x1, _ = sp["bbox"]
                        items.append({"str": t, "x": x0, "x1": x1, "y": sp["origin"][1], "size": sp["size"] or 10,
                                      "bold": bool(sp["flags"] & 16) or bool(BOLD_RE.search(sp["font"]))})
            zone = [i for i in items if i["y"] < H * 0.10 or i["y"] > H * 0.92]
            cands = []
            for i in zone:
                m = PGRE.match(i["str"].strip())
                if not m:
                    continue
                crowded = any(o is not i and abs(o["y"] - i["y"]) < 3 and (
                    (o["x"] >= i["x"] and o["x"] - i["x1"] < 30) or (o["x"] < i["x"] and i["x"] - o["x1"] < 30)) for o in zone)
                if not crowded:
                    v = m.group(1)
                    cands.append({"val": v, "num": int(v) if v.isdigit() else None, "zone": "bot" if i["y"] > H * 0.92 else "top"})
            raw.append({"H": H, "W": W, "items": items, "cands": cands})

        # 印的頁碼：先找出最多頁共同符合的「頁碼減頁次」差距，再逐頁挑符合的那一個。
        # 這樣目錄頁最下面一行的數字不會被誤當成頁碼。
        votes = {}
        for i, r in enumerate(raw):
            for c in r["cands"]:
                if c["num"] is not None:
                    k = (c["num"] - (i + 1), c["zone"])
                    votes[k] = votes.get(k, 0) + 1
        best = max(votes, key=votes.get) if votes else None
        strong = best is not None and votes[best] >= max(2, len(raw) * 0.3)
        off, dz = (best if best else (None, "bot"))
        for i, r in enumerate(raw):
            c = None
            if strong:
                c = next((x for x in r["cands"] if x["num"] is not None and x["zone"] == dz and x["num"] - (i + 1) == off), None) \
                    or next((x for x in r["cands"] if x["zone"] == dz and x["num"] is None), None)
            else:
                c = next((x for x in r["cands"] if x["zone"] == dz), None) or (r["cands"][0] if r["cands"] else None)
            r["label"] = c["val"] if c else None

        # 正文欄位的左右邊界：用整份文件裡夠長的文字片段來定，頁邊的章節標籤落在邊界外
        longs = [i for r in raw for i in r["items"] if len(i["str"].strip()) >= 30]
        col_l, col_r = float("-inf"), float("inf")
        if len(longs) >= 5:
            xs = sorted(i["x"] for i in longs)
            xe = sorted(i["x1"] for i in longs)
            col_l = xs[int(len(xs) * 0.02)]
            col_r = xe[min(len(xe) - 1, int(len(xe) * 0.98))]

        for idx, r in enumerate(raw):  # 第二遍：組成一行一行
            p, H = idx + 1, r["H"]
            items = [i for i in r["items"] if not (len(i["str"].strip()) <= 4 and (i["x1"] < col_l - 8 or i["x"] > col_r + 8))]
            items.sort(key=lambda i: (i["y"], i["x"]))
            groups, cur = [], None
            for it in items:
                if cur and abs(it["y"] - cur["y"]) <= max(it["size"], cur["size"]) * 0.45:
                    cur["items"].append(it)
                    cur["size"] = max(cur["size"], it["size"])
                else:
                    cur = {"y": it["y"], "size": it["size"], "items": [it]}
                    groups.append(cur)
            pl = []
            for g in groups:
                its = sorted(g["items"], key=lambda i: i["x"])
                text, prev_end, chars, bchars, size = "", None, 0, 0, 0
                for it in its:
                    if prev_end is not None and it["x"] - prev_end > it["size"] * 0.15 and not text.endswith(" "):
                        text += " "
                    text += it["str"]
                    prev_end = it["x1"]
                    n = len(it["str"].strip())
                    chars += n
                    bchars += n if it["bold"] else 0
                    size = max(size, it["size"])
                text = re.sub(r"\s+", " ", text).strip()
                if not text:
                    continue
                top, bottom = g["y"] - size * 0.82, g["y"] + size * 0.26
                last_num = None
                if len(its) >= 2 and PGRE.match(its[-1]["str"].strip()):
                    last_num = (its[-1]["str"].strip(), its[-1]["x"] - its[-2]["x1"])
                pl.append(Line(p=p, text=text, x0=its[0]["x"], x1=max(i["x1"] for i in its), top=top, bottom=bottom, size=size,
                               bold=chars > 0 and bchars / chars > 0.9, margin=(bottom < H * 0.10) or (top > H * 0.93), last_num=last_num))
            self.pages.append({"w": r["W"], "h": H, "lines": pl, "label": r["label"]})
            self.lines.extend(pl)

        hist = {}
        for l in self.lines:
            if not l.margin:
                k = round(l.size * 2) / 2
                hist[k] = hist.get(k, 0) + len(l.text)
        self.body_size = max(hist, key=hist.get) if hist else 10
        body = [l for l in self.lines if not l.margin]
        tot = sum(len(l.text) for l in body) or 1
        self.use_bold = sum(len(l.text) for l in body if l.bold) / tot < 0.35
        self.label_to_page = {}
        for i, pg in enumerate(self.pages):
            if pg["label"] is not None:
                self.label_to_page.setdefault(str(pg["label"]).lower(), i + 1)

    def _mark_headings(self):
        for pg in self.pages:
            ls = [l for l in pg["lines"] if not l.margin]
            for i, l in enumerate(ls):
                prev = ls[i - 1] if i > 0 else None
                nxt = ls[i + 1] if i + 1 < len(ls) else None
                words = wc(l.text)
                if len(l.text) > 120 or is_item_start(l.text) or words < 1:
                    continue
                if l.size >= self.body_size * 1.12:
                    l.heading, l.h_by = True, "size"
                    continue
                if self.use_bold and l.bold and l.size >= self.body_size * 0.98 and words <= 16 and not re.search(r"[.;,]$", l.text):
                    prev_bold = prev is not None and prev.bold and (l.top - prev.bottom) < l.size * 0.9
                    next_bold = (nxt is not None and nxt.bold and (nxt.top - l.bottom) < l.size * 0.9 and not re.search(r"[.;,:]$", l.text)
                                 and nxt.size < self.body_size * 1.12 and wc(nxt.text) > 16)
                    if not prev_bold and not next_bold:
                        l.heading, l.h_by = True, "bold"

    # ------------------------------------------------------------------ 目錄
    def _read_outline(self):
        out = []
        try:
            toc = self.pdf.get_toc(simple=False)
        except Exception:
            toc = []
        for lvl, title, page, dest in toc:
            y = None
            to = dest.get("to") if isinstance(dest, dict) else None
            if to is not None and 1 <= page <= len(self.pages):
                y = to.y  # PDF 座標，由下往上算
            out.append({"level": min(lvl, 6), "title": re.sub(r"\s+", " ", title or "").strip(), "page": page if page and page > 0 else None, "y": y})
        return out

    @staticmethod
    def _toc_line(l):
        m = TOC_RE.match(l.text)
        if m:
            return m.group(1), m.group(2)
        if l.last_num and l.last_num[1] >= 18:
            t = re.sub(r"[.·…\s]+$", "", l.text[: l.text.rfind(l.last_num[0])]).strip()
            if len(t) >= 2:
                return t, PGRE.match(l.last_num[0]).group(1)
        return None

    def _read_printed_toc(self):
        n = len(self.pages)
        lim = min(n, max(12, -(-n * 2 // 10)))
        entries, started, self.toc_pages = [], False, []
        for p in range(1, n + 1):
            ls = [l for l in self.pages[p - 1]["lines"] if not l.margin]
            parsed = [self._toc_line(l) for l in ls]
            cnt = sum(1 for x in parsed if x)
            if not (cnt >= 4 and cnt / len(ls) >= 0.4):
                if started or p >= lim:
                    break  # 目錄只會從前段開始，但開始之後可以一直延續
                continue
            started = True
            self.toc_pages.append(p)
            pend = None
            for l, e in zip(ls, parsed):
                if e:
                    join = pend is not None and abs(pend.x0 - l.x0) < 40
                    entries.append({"title": ((pend.text + " ") if join else "") + e[0], "label": e[1],
                                    "x0": min(pend.x0, l.x0) if join else l.x0, "size": l.size})
                    pend = None
                else:
                    pend = None if re.match(r"^(table of )?contents$", l.text, re.I) else l
        # 頁碼要大致由小到大才算目錄，避免把零件表、價目表誤認成目錄而整頁排除
        nums = [int(e["label"]) for e in entries if e["label"].isdigit()]
        up = sum(1 for i in range(1, len(nums)) if nums[i] >= nums[i - 1])
        if len(entries) < 5 or len(nums) < len(entries) * 0.6 or up / max(1, len(nums) - 1) < 0.85:
            self.toc_pages = []
            return []
        sizes = sorted(e["size"] for e in entries)
        med = sizes[len(sizes) // 2] if sizes else 10
        key = lambda e: round(e["x0"] / 4) * 4 - (1000 if e["size"] >= med * 1.12 else 0)
        xs = sorted(set(key(e) for e in entries))
        for e in entries:
            e["title"] = e["title"].strip()
            e["level"] = min(6, xs.index(key(e)) + 1)
            e["page"] = self.label_to_page.get(str(e["label"]).lower())
            e["y"] = None
        return entries

    def _locate(self, e):
        if not e.get("page"):
            return {"status": "miss"}

        def hit(l, key):
            t = norm(l.text)
            return t.startswith(key) or (len(t) >= 6 and key.startswith(t))

        for pp in (e["page"], e["page"] + 1):
            if not (1 <= pp <= len(self.pages)):
                continue
            pg = self.pages[pp - 1]
            ls = pg["lines"]
            if e.get("y") is not None and pp == e["page"]:
                top = pg["h"] - e["y"]
                l = next((x for x in ls if not x.margin and x.bottom > top - 2), None)
                if l:
                    return {"page": pp, "line": l, "status": "ok"}
            key = norm(e["title"])[:28]
            if len(key) >= 4:
                l = next((x for x in ls if not x.margin and x.heading and hit(x, key)), None) or next((x for x in ls if not x.margin and hit(x, key)), None)
                if l:
                    return {"page": pp, "line": l, "status": "ok" if pp == e["page"] else "next"}
        first = next((x for x in self.pages[e["page"] - 1]["lines"] if not x.margin), None)
        return {"page": e["page"], "line": first, "status": "top"} if first else {"status": "miss"}

    def _build_toc(self):
        printed = self._read_printed_toc()  # 即使有書籤也先跑一次，為了知道印刷目錄在哪幾頁
        entries, source = self._read_outline(), "outline"
        if sum(1 for e in entries if e["page"]) < 3:
            entries, source = printed, "printed"
        if len(entries) < 3:
            self.toc = None
            return
        for e in entries:
            e["loc"] = self._locate(e)
        self.toc = {"source": source, "entries": entries}

    # ------------------------------------------------------------------ 切法
    def body_lines(self):
        """內文：不含頁首頁尾，也不含印刷目錄頁。"""
        skip = set(self.toc_pages)
        return [l for l in self.lines if not l.margin and l.p not in skip]

    def sections(self):
        secs, cur = [], {"title": "", "lines": []}
        for l in self.body_lines():
            if l.heading:
                if cur["lines"]:
                    secs.append(cur)
                cur = {"title": l.text, "lines": [l]}
            else:
                cur["lines"].append(l)
        if cur["lines"]:
            secs.append(cur)
        return secs

    @staticmethod
    def merge_short(segs, mn, keep):
        """把太短的段併進下一段（最後一段太短則併回上一段）。"""
        out, carry = [], None
        for k, s in enumerate(segs):
            lines = (carry["lines"] + s["lines"]) if carry else s["lines"]
            n = carry["n"] + 1 if carry else 1
            first = carry["first"] if carry else s["title"]
            w = sum(wc(l.text) for l in lines)
            if w < mn and k < len(segs) - 1:
                carry = {"lines": lines, "n": n, "first": first}
                continue
            carry = None
            out.append({"title": f"{first} (+{n - 1} more)" if keep == "count" and n > 1 else s["title"], "lines": lines, "w": w, "n": n})
        if len(out) > 1 and out[-1]["w"] < mn:
            t = out.pop()
            p = out[-1]
            p["lines"] = p["lines"] + t["lines"]
            p["w"] += t["w"]
            p["n"] += t["n"]
            if keep == "count":
                p["title"] = re.sub(r" \(\+\d+ more\)$", "", p["title"]) + f" (+{p['n'] - 1} more)"
        return out

    @staticmethod
    def _mk(method, title, lines):
        rects = {}
        for l in lines:
            r = rects.setdefault(l.p, [l.x0, l.top, l.x1, l.bottom])
            r[0], r[1], r[2], r[3] = min(r[0], l.x0), min(r[1], l.top), max(r[2], l.x1), max(r[3], l.bottom)
        text = "\n".join(l.text for l in lines)
        return {"method": method, "title": title or "", "text": text, "words": wc(text), "pages": sorted(rects), "rects": rects}

    def _split_fixed(self, method, title, lines, size, over):
        out, i = [], 0
        while i < len(lines):
            n, j = 0, i
            while j < len(lines) and (n < size or j == i):
                n += wc(lines[j].text)
                j += 1
            out.append(self._mk(method, title, lines[i:j]))
            if j >= len(lines):
                break
            back, k = 0, j
            while k > i + 1 and back < over:
                k -= 1
                back += wc(lines[k].text)
            i = max(k, i + 1) if over > 0 else j
        return out

    def _capped(self, method, title, lines, mx):
        c = self._mk(method, title, lines)
        return self._split_fixed(method, title, lines, round(mx * 0.6), round(mx * 0.08)) if c["words"] > mx else [c]

    def _cut_items(self, method, title, lines, mx):
        """一節之內：一個項目或步驟連同底下的說明算一段。"""
        starts = [l for l in lines if is_item_start(l.text)]
        if not starts:
            return self._capped(method, title, lines, mx)
        min_x = min(l.x0 for l in starts)
        groups, g = [], []
        for l in lines:
            if is_item_start(l.text) and l.x0 <= min_x + 4 and g:
                groups.append(g)
                g = []
            g.append(l)
        if g:
            groups.append(g)
        out = []
        for m in self.merge_short([{"title": title, "lines": x} for x in groups], 15, "last"):
            out.extend(self._capped(method, title, m["lines"], mx))
        return out

    def _cut(self, m):
        P = self.params
        mx = P["max_words"]
        if m == "fixed":
            return self._split_fixed("fixed", "", self.body_lines(), P["fx_size"], P["fx_over"])
        if m == "page":
            by = {}
            for l in self.body_lines():
                by.setdefault(l.p, []).append(l)
            return [self._mk("page", "", by[p]) for p in sorted(by)]
        if m == "heading":
            return [c for s in self.merge_short(self.sections(), 20, "count") for c in self._capped("heading", s["title"], s["lines"], mx)]
        if m == "item":
            return [c for s in self.merge_short(self.sections(), 20, "count") for c in self._cut_items("item", s["title"], s["lines"], mx)]
        if m == "toc":
            if not self.toc:
                return []
            body = self.body_lines()
            at = {id(l): i for i, l in enumerate(body)}
            stack, marks = [], []
            for e in self.toc["entries"]:
                stack = stack[: e["level"] - 1] + [""] * max(0, e["level"] - 1 - len(stack)) + [e["title"]]
                loc = e["loc"]
                if loc["status"] == "miss" or id(loc["line"]) not in at:
                    continue
                marks.append((at[id(loc["line"])], " › ".join(x for x in stack if x)))
            marks.sort(key=lambda x: x[0])
            uniq = []
            for mk_ in marks:
                if uniq and uniq[-1][0] == mk_[0]:
                    uniq[-1] = mk_
                else:
                    uniq.append(mk_)
            segs = []
            if uniq and uniq[0][0] > 0:
                segs.append({"title": "(Before the table of contents)", "lines": body[: uniq[0][0]]})
            for k, (i, title) in enumerate(uniq):
                segs.append({"title": title, "lines": body[i: uniq[k + 1][0] if k + 1 < len(uniq) else len(body)]})
            out = []
            for s in self.merge_short(segs, 15, "last"):  # 只有標題、幾乎沒內容的條目（例如章名）併到下一條
                out.extend(self._cut_items("toc", s["title"], s["lines"], mx) if s["w"] > mx else [self._mk("toc", s["title"], s["lines"])])
            return out
        raise ValueError(m)

    def _extend_rects(self, lst):
        """把每段的框往下延伸到同頁下一段之前，夾在中間的圖會一起框進來。"""
        by = {}
        for c in lst:
            for p in c["pages"]:
                by.setdefault(p, []).append(c)
        for p, arr in by.items():
            pg = self.pages[p - 1]
            ls = [l for l in pg["lines"] if not l.margin]
            if not ls:
                continue
            x0, x1 = min(l.x0 for l in ls) - 6, max(l.x1 for l in ls) + 6
            arr = sorted(arr, key=lambda c: c["rects"][p][1])
            for i, c in enumerate(arr):
                r = c["rects"][p]
                r[0], r[2] = x0, x1
                nxt = arr[i + 1] if i + 1 < len(arr) else None
                if nxt and nxt["rects"][p][1] > r[3]:
                    r[3] = nxt["rects"][p][1] - 3
                elif not nxt:
                    r[3] = max(r[3], pg["h"] * 0.93)

    def cut_all(self, **params):
        self.params.update({k: v for k, v in params.items() if v})
        self.chunks = {}
        if not self.an["text_ok"]:
            return
        for m in ORDER:
            if m == "toc" and not self.toc:
                continue
            lst = [c for c in self._cut(m) if c["words"] > 0]
            for i, c in enumerate(lst):
                c["idx"] = i
            self._extend_rects(lst)
            self.chunks[m] = lst

    # ------------------------------------------------------------------ 分析與建議
    def _analyse(self):
        all_ = [l for l in self.lines if not l.margin]
        n = len(self.pages)
        body = self.body_lines()
        cp = max(1, n - len(self.toc_pages))
        n_lab = sum(1 for pg in self.pages if pg["label"] is not None)
        toc = None
        if self.toc:
            toc = {"source": self.toc["source"], "n": len(self.toc["entries"]), "matched": sum(1 for e in self.toc["entries"] if e["loc"]["status"] != "miss")}
        heads = [l for l in body if l.heading]
        secs = self.sections()
        raw = [sum(wc(l.text) for l in s["lines"]) for s in secs]
        merged = self.merge_short(secs, 20, "count")
        dense = {"short": (sum(1 for w in raw if w < 20) / len(raw)) if raw else 0, "raw_n": len(raw), "merged_n": len(merged),
                 "merged_avg": round(sum(s["w"] for s in merged) / len(merged)) if merged else 0,
                 "bold_share": (sum(1 for l in heads if l.h_by == "bold") / len(heads)) if heads else 0,
                 "lines_per": (len(body) / len(heads)) if heads else float("inf")}
        self.an = {"text_ok": len(all_) >= n * 3, "pages": n, "cp": cp, "lines": len(all_), "n_lab": n_lab, "lab_ok": n_lab >= max(1, n * 0.6),
                   "toc": toc, "n_h": len(heads), "dense": dense, "wpp": round(sum(wc(l.text) for l in body) / cp)}

    def _recommend(self):
        """有目錄且對得回頁面 → 照目錄；否則標題夠多 → 照標題（標題過多時先合併，疑似誤認則跳過）；
        否則每頁字數不多 → 一頁一段；其餘 → 固定長度。"""
        a, notes = self.an, {}
        if not a["text_ok"]:
            return {"m": None, "why": "", "notes": notes}
        if a["toc"]:
            t = a["toc"]
            if t["matched"] / t["n"] >= 0.9:
                return {"m": "toc", "why": f"目錄有 {t['n']} 條，其中 {t['matched']} 條對得回頁面。", "notes": notes}
            notes["toc"] = f"目錄有 {t['n']} 條，但只有 {t['matched']} 條對得回頁面（不到九成），不建議使用。"
        else:
            notes["toc"] = "這份文件沒有找到目錄。"
        per = a["cp"] / max(1, a["n_h"])
        per_txt = round(per) if per >= 10 else round(per * 10) / 10
        pre = "目錄對不太上；" if a["toc"] else "沒有目錄；"
        head_word = "標題很少"
        if a["n_h"] >= 3 and per <= 3:
            d = a["dense"]
            if d["short"] < 0.3:
                return {"m": "heading", "why": f"{pre}認出 {a['n_h']} 個標題，平均每 {per_txt} 頁一個。", "notes": notes}
            fake = d["bold_share"] >= 0.5 or d["lines_per"] < 2 or d["merged_avg"] < 25
            if not fake:
                return {"m": "heading", "why": f"{pre}認出 {a['n_h']} 個標題。標題很密（{round(d['short'] * 100)}% 的小節少於 20 字），過短的小節已合併，{d['raw_n']} 節併成 {d['merged_n']} 段。", "notes": notes}
            reason = "多半只是粗體字" if d["bold_share"] >= 0.5 else ("幾乎每兩行就一個" if d["lines_per"] < 2 else "合併後每段仍然太短")
            notes["heading"] = f"認出 {a['n_h']} 個標題，但{reason}，很可能不是真的標題，不建議照標題。"
            head_word = "標題不可靠"
        else:
            notes["heading"] = f"只認出 {a['n_h']} 個標題" + (f"，平均每 {per_txt} 頁一個" if a["n_h"] else "") + "，照標題會切得太粗。"
        if a["wpp"] <= 500:
            return {"m": "page", "why": f"沒有可用的目錄，{head_word}，每頁平均 {a['wpp']} 字，一頁當一段大小適中。", "notes": notes}
        notes["page"] = f"每頁平均 {a['wpp']} 字，一頁當一段偏長。"
        return {"m": "fixed", "why": f"沒有可用的目錄，{head_word}，每頁平均 {a['wpp']} 字偏多，用固定長度切比較平均。", "notes": notes}

    # ------------------------------------------------------------------ 給畫面用
    def page_name(self, p, use_label=True):
        lab = self.pages[p - 1]["label"]
        return lab if (use_label and self.an["lab_ok"] and lab is not None) else str(p)

    def pages_from_text(self, s, use_label=True):
        """把「12、12,13、12-14」換成 PDF 頁次的集合。使用紙上頁碼時先換算。"""
        out = set()
        lab = use_label and self.an["lab_ok"]

        def conv(v):
            if lab:
                return self.label_to_page.get(str(v).lower())
            return int(v) if str(v).isdigit() and 1 <= int(v) <= len(self.pages) else None

        for part in re.split(r"[,，、]", s):
            t = part.strip()
            if not t:
                continue
            m = re.match(r"^(\d+)\s*[-–~]\s*(\d+)$", t)
            if m and int(m.group(2)) >= int(m.group(1)) and not (lab and t.lower() in self.label_to_page):
                for i in range(int(m.group(1)), int(m.group(2)) + 1):
                    p = conv(str(i))
                    if p:
                        out.add(p)
            else:
                p = conv(t)
                if p:
                    out.add(p)
        return out

    def summary(self):
        a, r = self.an, self.rec
        opts = []
        for m in ORDER:
            lst = self.chunks.get(m)
            opts.append({"m": m, "rec": m == r["m"], "disabled": lst is None,
                         "n": len(lst) if lst else 0, "avg": round(sum(c["words"] for c in lst) / len(lst)) if lst else 0,
                         "why": ""})   # 說明文字由畫面依語言組成，後端不回傳
        toc = None
        if self.toc:
            st = {}
            for e in self.toc["entries"]:
                st[e["loc"]["status"]] = st.get(e["loc"]["status"], 0) + 1
            toc = {"source": self.toc["source"], "n": len(self.toc["entries"]), "status": st, "toc_pages": self.toc_pages}
        d = dict(a["dense"])
        if d["lines_per"] == float("inf"):
            d["lines_per"] = None
        return {"name": self.name, "pages": a["pages"], "analysis": {**a, "dense": d}, "rec": r["m"], "options": opts, "toc": toc,
                "params": self.params, "labels": [pg["label"] for pg in self.pages]}
