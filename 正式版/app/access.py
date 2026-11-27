"""資料夾架構與逐人勾選的權限。

節點的寫法：最上層是 "root"，資料夾是 "f:編號"，文件是 "d:編號"。
勾選資料夾代表「整個資料夾，包含之後放進去的新文件」；勾選文件只代表那一份。
管理員固定看得到全部，不存任何勾選。
"""
from . import db


# ---------------------------------------------------------------- 架構
def folders():
    return db.q("SELECT id, name, parent FROM folders ORDER BY name COLLATE NOCASE")


def _parents():
    """每個節點的上一層是誰。"""
    up = {f"f:{f['id']}": (f"f:{f['parent']}" if f["parent"] else "root") for f in folders()}
    for d in db.q("SELECT id, folder_id FROM docs"):
        up[f"d:{d['id']}"] = f"f:{d['folder_id']}" if d["folder_id"] else "root"
    return up


def chain(node, up=None):
    """從最上層一路到這個節點。"""
    up = up or _parents()
    out = [node]
    while out[0] != "root":
        out.insert(0, up.get(out[0], "root"))
    return out


def children(node, up=None):
    up = up or _parents()
    return [k for k, p in up.items() if p == node]


def descendants(node, up=None):
    up = up or _parents()
    out = []
    for k in children(node, up):
        out.append(k)
        out.extend(descendants(k, up))
    return out


def folder_path_ids(folder_id):
    """某個資料夾以及它底下所有資料夾的編號（搬移時用來擋「搬進自己裡面」）。"""
    return [folder_id] + [int(k[2:]) for k in descendants(f"f:{folder_id}") if k.startswith("f:")]


def name_taken(name, parent, except_node=None):
    """同一個位置不能有兩個同名的東西（資料夾和文件一起算，不分大小寫）。"""
    n = name.strip().lower()
    for f in db.q("SELECT id, name FROM folders WHERE parent IS ?" if parent is None else "SELECT id, name FROM folders WHERE parent = ?", (parent,)):
        if f["name"].lower() == n and f"f:{f['id']}" != except_node:
            return True
    for d in db.q("SELECT id, name FROM docs WHERE folder_id IS ?" if parent is None else "SELECT id, name FROM docs WHERE folder_id = ?", (parent,)):
        if d["name"].lower() == n and f"d:{d['id']}" != except_node:
            return True
    return False


# ---------------------------------------------------------------- 權限
def init_existing_users():
    """升級時做一次：原本每個人都看得到全部，所以替現有的一般使用者勾上「全部」。之後新建的帳號從零開始。"""
    if db.one("SELECT v FROM meta WHERE k = 'acl_init'"):
        return
    for u in db.q("SELECT id FROM users WHERE role != 'admin'"):
        db.ex("INSERT OR IGNORE INTO grants(user_id, node) VALUES(?, 'root')", (u["id"],))
    db.ex("INSERT INTO meta(k, v) VALUES('acl_init', '1')")


def grants(user_id):
    return {r["node"] for r in db.q("SELECT node FROM grants WHERE user_id = ?", (user_id,))}


def allowed_docs(user):
    """這個人看得到的文件編號。"""
    ids = [d["id"] for d in db.q("SELECT id FROM docs")]
    if user["role"] == "admin":
        return set(ids)
    g = grants(user["id"])
    if not g:
        return set()
    up = _parents()
    return {i for i in ids if any(n in g for n in chain(f"d:{i}", up))}


def state(g, node, up, doc_nodes, admin=False):
    """yes：看得到（資料夾則是整個）；some：資料夾裡只看得到一部分；no：看不到。"""
    if admin or any(n in g for n in chain(node, up)):
        return "yes"
    if node.startswith("d:"):
        return "no"
    inside = [k for k in descendants(node, up) if k in doc_nodes]
    return "some" if any(any(n in g for n in chain(k, up)) for k in inside) else "no"


def toggle(user_id, node):
    """勾選或取消一個節點。取消「透過上層資料夾看得到」的項目時，把上層拆開，改成個別勾選其餘的項目。"""
    up = _parents()
    g = grants(user_id)
    path = chain(node, up)
    hit = next((n for n in path if n in g), None)
    if hit is None:                                   # 目前看不到（或只看得到一部分）→ 勾選整個
        for k in descendants(node, up):
            g.discard(k)
        g.add(node)
    else:                                             # 目前看得到 → 取消
        g.discard(hit)
        i = path.index(hit)
        for j in range(i, len(path) - 1):
            for k in children(path[j], up):
                if k != path[j + 1]:
                    g.add(k)
    db.ex("DELETE FROM grants WHERE user_id = ?", (user_id,))
    db.many("INSERT INTO grants(user_id, node) VALUES(?, ?)", [(user_id, n) for n in g])


def copy(from_id, to_id):
    db.ex("DELETE FROM grants WHERE user_id = ?", (to_id,))
    db.many("INSERT INTO grants(user_id, node) VALUES(?, ?)", [(to_id, n) for n in grants(from_id)])


def forget(node):
    """資料夾或文件被刪除後，把指向它的勾選一併清掉。"""
    db.ex("DELETE FROM grants WHERE node = ?", (node,))


def view(user):
    """給設定畫面用：整棵樹，每個節點對這個人是 yes、some 還是 no。"""
    up = _parents()
    admin = user["role"] == "admin"
    g = set() if admin else grants(user["id"])
    fs = {f["id"]: f for f in folders()}
    ds = {d["id"]: d for d in db.q("SELECT id, name, kind, folder_id FROM docs")}
    doc_nodes = {f"d:{i}" for i in ds}
    rows = []

    def walk(node, depth):
        kids = children(node, up)
        fk = sorted([k for k in kids if k.startswith("f:")], key=lambda k: fs[int(k[2:])]["name"].lower())
        dk = sorted([k for k in kids if k.startswith("d:")], key=lambda k: ds[int(k[2:])]["name"].lower())
        for k in fk:
            rows.append({"node": k, "type": "folder", "name": fs[int(k[2:])]["name"], "depth": depth, "state": state(g, k, up, doc_nodes, admin), "whole": k in g})
            walk(k, depth + 1)
        for k in dk:
            d = ds[int(k[2:])]
            rows.append({"node": k, "type": "file", "kind": d["kind"], "name": d["name"], "depth": depth, "state": state(g, k, up, doc_nodes, admin), "whole": False})
    walk("root", 1)
    rows.insert(0, {"node": "root", "type": "folder", "name": "", "depth": 0, "state": state(g, "root", up, doc_nodes, admin), "whole": "root" in g})
    n = sum(1 for r in rows if r["type"] == "file" and r["state"] == "yes")
    return {"rows": rows, "count": n, "total": len(ds), "admin": admin}
