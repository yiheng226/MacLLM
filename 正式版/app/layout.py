"""照版面把一頁讀成一行一行的字，順序和人讀的一樣。只看位置和線，不認內容（零件號碼、錯誤碼、品牌都不管）。

- 橫著存的頁面先轉正。
- 畫了格線的表格：一列一行，每一格前面帶欄名，例如「Item: A | Default: 6」。合併的格子，它蓋到的每一列都帶到。
- 左右兩欄：左欄從上讀到下，再讀右欄；橫跨兩欄的標題或表格把頁面分成上下幾段。
- 並排的小段文字（例如圖旁邊的說明）：各自讀完，不會左右接在一起。
"""
import bisect
import re
from collections import defaultdict

BOLD_RE = re.compile(r"bold|black|heavy|semibold|demi", re.I)
SEP = " | "
CARRY = 60              # 合併格的字比這個長，就只寫在第一列，不重複帶
T = 2                   # 線和線差幾點以內算碰到


READER = 4          # 讀法改了就加一：更新後第一次啟動，用舊讀法讀過的 PDF 會在背景重讀


def _spans(page):
    """橫排的文字片段。b 是它在 PDF 裡屬於哪一個文字區塊。"""
    out = []
    for bi, b in enumerate(page.get_text("dict")["blocks"]):
        for ln in b.get("lines", []):
            d = ln.get("dir", (1, 0))
            if abs(d[0] - 1) > 0.01 or abs(d[1]) > 0.01:
                continue
            for sp in ln["spans"]:
                if sp["text"].strip():
                    x0, y0, x1, y1 = sp["bbox"]
                    out.append({"str": sp["text"], "x": x0, "x1": x1, "y": sp["origin"][1], "top": y0, "bot": y1, "size": sp["size"] or 10, "b": bi,
                                "bold": bool(sp["flags"] & 16) or bool(BOLD_RE.search(sp["font"]))})
    return out


# ---------------------------------------------------------------- 表格：靠真的碰在一起的線拼出來
def _segments(page):
    H, V = [], []

    def add(x0, y0, x1, y1):
        if abs(y0 - y1) <= 1 and abs(x1 - x0) >= 5:
            H.append([(y0 + y1) / 2, min(x0, x1), max(x0, x1)])
        elif abs(x0 - x1) <= 1 and abs(y1 - y0) >= 5:
            V.append([(x0 + x1) / 2, min(y0, y1), max(y0, y1)])
    for g in page.get_drawings():
        for i in g["items"]:
            if i[0] == "l":
                add(i[1].x, i[1].y, i[2].x, i[2].y)
            elif i[0] == "re":
                r = i[1]
                if r.height <= 2 or r.width <= 2:              # 很細的長方形就是線
                    if r.width > r.height:
                        add(r.x0, (r.y0 + r.y1) / 2, r.x1, (r.y0 + r.y1) / 2)
                    else:
                        add((r.x0 + r.x1) / 2, r.y0, (r.x0 + r.x1) / 2, r.y1)
                elif "s" in (g.get("type") or ""):
                    add(r.x0, r.y0, r.x1, r.y0), add(r.x0, r.y1, r.x1, r.y1), add(r.x0, r.y0, r.x0, r.y1), add(r.x1, r.y0, r.x1, r.y1)

    def merge(S):                                               # 同一條線常常被拆成好幾截
        S.sort(key=lambda s: (round(s[0]), s[1]))
        out = []
        for s in S:
            for o in reversed(out[-6:]):
                if abs(o[0] - s[0]) <= 0.8 and s[1] <= o[2] + 1.5 and s[2] >= o[1] - 1.5:
                    o[1], o[2] = min(o[1], s[1]), max(o[2], s[2])
                    break
            else:
                out.append(list(s))
        return out
    return merge(H), merge(V)


def _uniq(vals):
    out = []
    for v in sorted(vals):
        if not out or v - out[-1] > 2.5:
            out.append(v)
    return out


def _grids(page):
    """每一組碰在一起的線是一張表格：外框、每一條橫線和直線的位置。"""
    H, V = _segments(page)
    n = len(H)
    par = list(range(n + len(V)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    order = sorted(range(len(V)), key=lambda j: V[j][0])
    xs = [V[j][0] for j in order]
    for i, (y, a, b) in enumerate(H):
        for k in range(bisect.bisect_left(xs, a - T), bisect.bisect_right(xs, b + T)):
            x, c, d = V[order[k]]
            if c - T <= y <= d + T:
                par[find(i)] = find(n + order[k])
    comp = defaultdict(lambda: ([], []))
    for i, h in enumerate(H):
        comp[find(i)][0].append(h)
    for j, v in enumerate(V):
        comp[find(n + j)][1].append(v)
    out = []
    for hs, vs in comp.values():
        ys, xs_ = _uniq(h[0] for h in hs), _uniq(v[0] for v in vs)
        if len(ys) >= 2 and len(xs_) >= 3 and len(ys) * len(xs_) <= 6000:
            out.append({"x0": xs_[0], "x1": xs_[-1], "y0": ys[0], "y1": ys[-1], "xs": xs_, "ys": ys, "hs": hs, "vs": vs})
    return out


def _inside(s, g):
    return g["x0"] - 1 <= (s["x"] + s["x1"]) / 2 <= g["x1"] + 1 and g["y0"] - 1 <= (s["top"] + s["bot"]) / 2 <= g["y1"] + 1


def _join(spans):
    """同一行的片段接成一串字。"""
    text, end = "", None
    for s in sorted(spans, key=lambda s: s["x"]):
        if end is not None and s["x"] - end > s["size"] * 0.15 and not text.endswith(" "):
            text += " "
        text += s["str"]
        end = s["x1"]
    return re.sub(r"\s+", " ", text).strip()


def _rows(spans):
    """依基線分成一行一行：[(基線, [片段])]。"""
    out = []
    for s in sorted(spans, key=lambda s: (s["y"], s["x"])):
        if out and abs(out[-1][0] - s["y"]) <= max(s["size"], out[-1][1][0]["size"]) * 0.45:
            out[-1][1].append(s)
        else:
            out.append((s["y"], [s]))
    return out


def _cells(g, spans):
    """表格的每一格：(第幾列, 到第幾列, 第幾欄, 到第幾欄, 裡面的片段)。中間沒有線隔開的算同一格。"""
    xs, ys = g["xs"], g["ys"]
    hline = lambda y, x: any(abs(h[0] - y) <= 2.5 and h[1] - T <= x <= h[2] + T for h in g["hs"])
    vline = lambda x, y: any(abs(v[0] - x) <= 2.5 and v[1] - T <= y <= v[2] + T for v in g["vs"])
    at = defaultdict(list)
    for s in spans:
        c = bisect.bisect_right(xs, (s["x"] + s["x1"]) / 2) - 1
        r = bisect.bisect_right(ys, (s["top"] + s["bot"]) / 2) - 1
        at[max(0, min(r, len(ys) - 2)), max(0, min(c, len(xs) - 2))].append(s)
    out, seen = [], set()
    for r in range(len(ys) - 1):
        for c in range(len(xs) - 1):
            if (r, c) in seen:
                continue
            c2 = c
            while c2 + 1 < len(xs) - 1 and (r, c2 + 1) not in seen and not vline(xs[c2 + 1], (ys[r] + ys[r + 1]) / 2):
                c2 += 1
            r2 = r
            while r2 + 1 < len(ys) - 1 and not hline(ys[r2 + 1], (xs[c] + xs[c + 1]) / 2):
                r2 += 1
            inner = []
            for a in range(r, r2 + 1):
                for b in range(c, c2 + 1):
                    if (a, b) not in seen:
                        seen.add((a, b))
                        inner += at.get((a, b), [])
            out.append((r, r2, c, c2, inner))
    return out


def _sub_rows(cells):
    """有些表格好幾列才畫一條橫線：同一格裡有好幾行，而且每一欄的行都對齊。找出每一列從哪個高度開始；只有一列就回傳空的。"""
    filled = [[y for y, _ in _rows(sp)] for *_, sp in cells if sp]
    if len(filled) < 2:
        return []
    lines = []
    for y in sorted(y for f in filled for y in f):
        if not lines or y - lines[-1] > 3:
            lines.append(y)
    starts = [y for y in lines if (k := sum(any(abs(v - y) <= 3 for v in f) for f in filled)) >= 2 and k >= len(filled) / 2]
    return starts if len(starts) >= 2 else []


def _same_cols(a, b):
    """兩張表是不是同一種：欄數一樣，每一欄的寬度也一樣。"""
    return len(a) == len(b) and all(abs(x - y) < 2.5 for x, y in zip(a, b))


def _table_lines(g, spans, before=(), on_top=False):
    """before：前面（上一頁、或這一頁左欄）有標題的表格 [(每一欄的位置, 欄名, 標題是不是粗體)]。on_top：這張表上面沒有別的內容，可能是接著前面的。
    讀完會在 g 記下 cols、head、head_bold，給下一張表用。"""
    cells = _cells(g, spans)
    n_rows, n_cols = len(g["ys"]) - 1, len(g["xs"]) - 1
    full = [c for c in cells if c[4]]
    if len(full) < 2 or not any(sum(1 for c in full if c[0] <= r <= c[1]) >= 2 for r in range(n_rows)):
        return None                                              # 只是一個框，不是表格
    txt = lambda sp: re.sub(r"\s+", " ", " ".join(_join(x) for _, x in _rows(sp))).strip()

    def cell(sp, right):
        """格子裡有好幾行：上一行後面明明還放得下，卻換了行，就是另外一項，用「;」分開；放不下才換行的，是同一句。"""
        s, end = "", 0
        for _, x in _rows(sp):
            t = _join(x)
            first = (t.split() or [""])[0]
            room = right - end - len(first) * (max(i["x1"] for i in x) - min(i["x"] for i in x)) / max(1, len(t))
            s += ("" if not s else "; " if room > x[0]["size"] and not s.endswith((",", ":", "-", "/", "(")) and not t[:1].islower() else " ") + t
            end = max(i["x1"] for i in x)
        return re.sub(r"\s+", " ", s).strip()
    # 表頭：最上面幾列（分成上下層的合在一起）。幾乎每一欄都有短短的字、不是純數字、彼此不同，才算表頭
    head, depth = {}, 0
    for r0 in range(min(3, n_rows - 2) if n_cols >= 3 else 0):
        top = [c for c in cells if c[0] == r0]
        d = max((c[1] for c in top), default=0) + 1
        bold = lambda r: (lambda s: bool(s) and all(x["bold"] for x in s))([x for c in cells if c[0] == r for x in c[4]])
        if r0 and bold(r0 - 1) and not bold(r0):                 # 粗體的標題已經過了，這一列是資料
            break
        if bold(r0):                                             # 標題是粗體：往下不是粗體的那一列就是資料了，不能算進標題
            d = next((r for r in range(r0 + 1, d) if any(c[0] == r and c[4] for c in cells) and not bold(r)), d)
        names = defaultdict(list)
        for r, r2, c, c2, sp in cells:
            if r < d and sp:
                for k in range(c, c2 + 1):
                    names[k].append(txt(sp))
        got = {k: " ".join(v) for k, v in names.items()}
        own = {txt(c[4]) for c in top if c[4]}
        if d <= 4 and d < n_rows and len(got) >= n_cols * (0.6 if bold(r0) else 0.7) and len(own) >= 2 and all(len(v) <= 60 for v in got.values()) \
                and not any(re.fullmatch(r"[\d.,\-– ]+", v) for v in got.values()) and (bold(r0) or not _sub_rows(top)):
            head, depth = got, d
            break
    cols = [x - g["x0"] for x in g["xs"]]
    is_bold = bool(depth) and all(s["bold"] for c in cells if c[0] < depth for s in c[4])
    old = next((b for b in reversed(before) if _same_cols(b[0], cols)), None) if on_top and n_cols >= 3 else None
    if old and (not depth or (not is_bold and list(head.values()) != list(old[1].values()))):      # 接著前面的表，這裡沒有再寫一次標題（或是把第一列資料當成標題了）
        again = depth and len(head) == len(old[1]) and all(v in head.get(k, "") for k, v in old[1].items())        # 其實有再寫一次，只是混進了別的字
        head, depth, is_bold = old[1], depth if again else 0, old[2]
    g.update(cols=cols, head=head, head_bold=is_bold)
    lost = on_top and not head and n_cols >= 3                   # 不知道每一欄是什麼，又在最上面：可能接前一頁
    out = []

    def put(parts, y0, y1, first):
        """parts：[(第幾欄, 文字)]。同一個欄名佔好幾欄的，合在一起寫一次。"""
        seen_name, words = None, []
        for c, s in parts:
            nm = head.get(c, "")
            if words and nm and nm == seen_name:
                words[-1] += " " + s
            else:
                words.append((nm + ": " if nm else "") + s)
            seen_name = nm
        if words:
            sz = max((s["size"] for s in first), default=10)
            out.append({"text": SEP.join(words), "x0": g["x0"], "x1": g["x1"], "top": y0, "bottom": y1, "size": sz, "bold": False, "table": True, "last_num": None, "head": 2 if lost else 0})
    if depth:
        hs = [s for c in cells if c[0] < depth for s in c[4]]
        out.append({"text": SEP.join(dict.fromkeys(head[k] for k in sorted(head))), "x0": g["x0"], "x1": g["x1"], "top": g["ys"][0], "bottom": g["ys"][depth], "size": hs[0]["size"] if hs else 10, "bold": False, "table": True, "last_num": None, "head": True})
    for r in range(depth, n_rows):
        here = [c for c in cells if c[0] <= r <= c[1]]
        new = [c for c in here if c[0] == r and c[4]]
        if not new:
            continue
        y0, y1 = g["ys"][r], g["ys"][r + 1]
        carried = {c[2]: txt(c[4]) for c in here if c[0] < r and c[4] and len(txt(c[4])) <= CARRY}
        edge = lambda c: g["xs"][c[3] + 1]
        starts = _sub_rows(new) if len(new) >= 2 else []
        left = sorted({c[2] for c in here})[:3]
        if not starts:
            put(sorted([(c[2], cell(c[4], edge(c))) for c in new] + list(carried.items())), y0, y1, new[0][4])
            continue
        above = {}                                               # 左邊幾欄空白＝跟上一列一樣（只在同一組橫線裡面）
        for i, y in enumerate(starts):
            lo, hi = (y - 3 if i else y0), (starts[i + 1] - 3 if i + 1 < len(starts) else y1 + 99)
            parts, sp_all = list(carried.items()), []
            for c in new:
                sp = [s for s in c[4] if lo <= s["y"] < hi]
                if sp:
                    parts.append((c[2], cell(sp, edge(c))))
                    sp_all += sp
            if sp_all:
                got = dict(parts)
                parts += [(c, v) for c, v in above.items() if c not in got and len(v) <= CARRY]
                above = {c: v for c, v in parts if c in left}
                put(sorted(parts), min(s["top"] for s in sp_all) - 1, max(s["bot"] for s in sp_all) + 1, sp_all)
    return out


# ---------------------------------------------------------------- 表格以外的字
def _stacks(spans):
    """並排的小段文字：兩個都是好幾行、上下重疊、左右分開的文字區塊。這種要各自讀完，不能照高度左右接起來。"""
    by = defaultdict(list)
    for s in spans:
        by[s["b"]].append(s)
    box = {}
    for b, sp in by.items():
        rows = _rows(sp)
        lefts = [min(x["x"] for x in r) for _, r in rows]
        if len(rows) >= 2 and max(lefts) - min(lefts) < max(s["size"] for s in sp) * 2:
            box[b] = (min(s["x"] for s in sp), min(s["top"] for s in sp), max(s["x1"] for s in sp), max(s["bot"] for s in sp), len(rows), sp[0]["size"])
    out = set()
    ks = list(box)
    for i, a in enumerate(ks):
        for b in ks[i + 1:]:
            A, B = box[a], box[b]
            gap = max(B[0] - A[2], A[0] - B[2])
            if gap > 0.5 * min(A[5], B[5]) and min(A[3], B[3]) - max(A[1], B[1]) > 1.2 * min(A[5], B[5]):
                out |= {a, b}
    return out, box


def _gutter(items, W):
    """兩欄中間的空白在哪裡；只有一欄就回傳 None。items：[(x0, x1, 上, 下)]。"""
    tot = sum(b - a for _, _, a, b in items) or 1
    best = None
    for x in range(int(W * 0.35), int(W * 0.65), 3):
        L = [i for i in items if i[1] <= x + 1]
        R = [i for i in items if i[0] >= x - 1]
        hl, hr = sum(i[3] - i[2] for i in L), sum(i[3] - i[2] for i in R)
        cross = sum(i[3] - i[2] for i in items if i[0] < x - 1 and i[1] > x + 1)
        if min(hl, hr) <= tot * 0.15 or cross >= tot * 0.25:
            continue
        gap = min(i[0] for i in R) - max(i[1] for i in L)
        if gap < 6:
            continue
        # 右邊只是短短的數值，而且每一行都對著左邊的一行（目錄的頁碼、沒畫線的對照表）：那是同一行，不是兩欄
        ys = [i[3] for i in L]
        lined = sum(any(abs(i[3] - y) < 2.5 for y in ys) for i in R) / len(R)
        wide = sorted(i[1] - i[0] for i in R)[len(R) // 2]
        if lined >= 0.8 and wide < W * 0.2:
            continue
        key = (cross, -gap)
        if best is None or key < best[0]:
            best = (key, x)
    return best[1] if best else None


def _text_line(sp, last_num_re):
    its = sorted(sp, key=lambda s: s["x"])
    text = re.sub(r"^(\d{1,3})\.(?=[A-Za-z0-9]{5,})", r"\1. ", _join(its))        # 「36.AB012110」是第 36 項，不是號碼的一部分
    if not text:
        return None
    n = sum(len(s["str"].strip()) for s in its)
    size = max(s["size"] for s in its)
    y = its[0]["y"]
    last = None
    if len(its) >= 2 and last_num_re.match(its[-1]["str"].strip()):
        last = (its[-1]["str"].strip(), its[-1]["x"] - its[-2]["x1"])
    return {"text": text, "x0": its[0]["x"], "x1": max(s["x1"] for s in its), "top": y - size * 0.82, "bottom": y + size * 0.26, "size": size,
            "bold": n > 0 and sum(len(s["str"].strip()) for s in its if s["bold"]) / n > 0.9, "table": False, "last_num": last}


def read_page(page, last_num_re, keep=lambda s: True, before=None):
    """before：到上一頁為止讀到的表格標題，跨頁的表格要用；讀完會換成這一頁的。回傳這一頁的 (寬, 高, 行)。每一行的 col：0 是整頁寬，1 左欄，2 右欄。"""
    if page.rotation:
        page.remove_rotation()
    W, H = page.rect.width, page.rect.height
    spans = [s for s in _spans(page) if keep(s)]
    blocks, used, tables = [], [], []                                         # blocks：[(x0, x1, 上, 下, 行)]，之後才排順序
    for g in sorted(_grids(page), key=lambda g: -(g["x1"] - g["x0"]) * (g["y1"] - g["y0"])):
        sp = [s for s in spans if id(s) not in used and _inside(s, g)]
        if len(sp) < 2:
            continue
        if _table_lines(g, sp):
            used += [id(s) for s in sp]
            tables.append((g, sp))
    before = {} if before is None else before
    prev, now = before.get("heads", []), []
    same = lambda s: re.sub(r"[\d\s]+", "", s["str"])
    above = {same(s) for s in spans if s["y"] <= H * 0.1}          # 頁面最上面的字：上一頁也有的是頁首，沒有的是新的標題（那就不是接著上一頁的表）
    fresh = lambda s: s["y"] > H * 0.1 or same(s) not in before.get("above", above)
    for g, sp in sorted(tables, key=lambda t: (t[0]["x0"] > W * 0.45, t[0]["y0"])):       # 左欄由上往下，再右欄：右欄開頭的表可能接左欄最後的
        over = lambda x0, x1: x0 < g["x1"] and x1 > g["x0"]
        top = not any(over(s["x"], s["x1"]) and s["y"] < g["y0"] and same(s) and fresh(s) for s in spans if id(s) not in used) and not any(t is not g and over(t["x0"], t["x1"]) and t["y1"] <= g["y0"] + 2 for t, _ in tables)
        blocks.append((g["x0"], g["x1"], g["y0"], g["y1"], _table_lines(g, sp, prev + now, top)))
        if g["head"]:
            if len(g["ys"]) > 5:                                 # 只有兩三列的小框，第一列多半不是標題
                now.append((g["cols"], g["head"], g["head_bold"]))
    before.update(heads=now, above=above)
    done = set(used)
    free = [s for s in spans if id(s) not in done]
    stacked, box = _stacks(free)
    loose = [s for s in free if s["b"] not in stacked]
    segs = []                                                     # 找兩欄用：同一行裡離得遠的算不同段
    for _, r in _rows(loose):
        r = sorted(r, key=lambda s: s["x"])
        cur = [r[0]]
        for s in r[1:]:
            if s["x"] - max(x["x1"] for x in cur) > max(6, s["size"]):
                segs.append(cur)
                cur = [s]
            else:
                cur.append(s)
        segs.append(cur)
    probe = [b[:4] for b in blocks] + [(box[b][0], box[b][2], box[b][1], box[b][3]) for b in stacked] \
        + [(c[0]["x"], max(s["x1"] for s in c), min(s["top"] for s in c), max(s["bot"] for s in c)) for c in segs]
    probe = [i for i in probe if H * 0.06 < (i[2] + i[3]) / 2 < H * 0.93]        # 頁首頁尾不算
    gx = _gutter(probe, W) if len(probe) >= 4 else None
    side = lambda x0, x1: 0 if gx is None else 1 if x1 <= gx + 1 else 2 if x0 >= gx - 1 else 0
    for b in stacked:
        ls = [l for _, r in _rows([s for s in free if s["b"] == b]) if (l := _text_line(r, last_num_re))]
        if ls:
            blocks.append((box[b][0], box[b][2], box[b][1], box[b][3], ls))
    groups = defaultdict(list)
    for c in segs:
        groups[side(c[0]["x"], max(s["x1"] for s in c))] += c
    for sp in groups.values():
        for _, r in _rows(sp):
            l = _text_line(r, last_num_re)
            if l:
                blocks.append((l["x0"], l["x1"], l["top"], l["bottom"], [l]))
    items = sorted(((side(b[0], b[1]), b) for b in blocks), key=lambda i: (i[1][2], i[1][0]))
    if gx is not None:                                            # 橫跨兩欄的把頁面分成上下幾段，每段先左後右
        order, seg = [], []
        for it in items:
            if it[0] == 0:
                order += [x for x in seg if x[0] == 1] + [x for x in seg if x[0] == 2] + [it]
                seg = []
            else:
                seg.append(it)
        items = order + [x for x in seg if x[0] == 1] + [x for x in seg if x[0] == 2]
    # blk：同一小段文字（例如圖旁邊的一則說明）同一個號碼；表格每一列自己一個
    return W, H, [dict(l, col=c, blk=(k, j if l["table"] else 0)) for k, (c, b) in enumerate(items) for j, l in enumerate(b[4])]
