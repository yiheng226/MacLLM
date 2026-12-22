"""正式版的後端（第一批）：登入、使用者、文件、問答、設定。"""
import ipaddress
import json
import mimetypes
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import unquote

import pymupdf
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse

from . import access, auth, chat, db, docs, fixes, items_import, ollama, testing, word

app = FastAPI()

# 現在實際在聽的位址（run.py 啟動時寫進環境變數）：127.0.0.1＝只有這台；0.0.0.0＝同一個網路的電腦也連得到
HOST = os.environ.get("MA_HOST", "127.0.0.1")


def _inside(ip):
    """連進來的是這台 Mac 自己，或內部網路的位址（192.168…、10…、172.16–31…、IPv6 的區網位址）。外面網路的位址一律不算。"""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if getattr(a, "ipv4_mapped", None):
        a = a.ipv4_mapped
    if a.is_loopback:
        return True
    if a.version == 4:
        return any(a in ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16"))
    return a in ipaddress.ip_network("fc00::/7") or a.is_link_local


@app.middleware("http")
async def only_allowed(request: Request, call_next):
    """沒打開「讓同一個網路的電腦連進來」：只接受這台 Mac 自己；打開了：再加上內部網路的電腦。"""
    ip = request.client.host if request.client else ""
    try:
        local = ipaddress.ip_address(ip).is_loopback
    except ValueError:
        local = False
    if not local and not (db.settings().get("lanAccess") and _inside(ip)):
        return Response("This computer is not allowed to use the assistant.", status_code=403, media_type="text/plain")
    return await call_next(request)


def lan_urls():
    """別台電腦要打的網址：這台 Mac 在內部網路上的號碼。"""
    port = os.environ.get("MA_PORT", "8000")
    ips = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.254.254.254", 1))           # 不會真的送出東西，只是讓系統選出對外用的那張網卡
            ips.append(s.getsockname()[0])
    except OSError:
        pass
    if sys.platform == "darwin":
        for nic in ("en0", "en1"):
            try:
                ips.append(subprocess.run(["ipconfig", "getifaddr", nic], capture_output=True, text=True, timeout=2).stdout.strip())
            except Exception:
                pass
    return [f"http://{ip}:{port}" for ip in dict.fromkeys(i for i in ips if i and _inside(i) and not i.startswith("127."))]


def restart_soon():
    """改了「讓同一個網路的電腦連進來」：過一秒自己重新啟動，改聽新的位址（帳號、文件、對話都不受影響）。"""
    def go():
        time.sleep(1.0)
        args = [a for a in sys.argv if a != "--no-browser"] + ["--no-browser"]
        os.execv(sys.executable, [sys.executable] + args)
    threading.Thread(target=go, daemon=True).start()
docs.migrate_titles()
access.init_existing_users()
docs.rebuild_index()
IMG_EXT = {"png": "png", "jpg": "jpg", "jpeg": "jpg"}


def err(msg, code=400):
    return JSONResponse({"error": msg}, status_code=code)


def need(request, admin=False):
    """確認已登入；admin 為真時還要是管理員。回傳 (使用者, 錯誤回應)。"""
    u = auth.user_from(request)
    if not u:
        return None, err("Please sign in.", 401)
    if admin and u["role"] != "admin":
        return None, err("Only administrators can do this.", 403)
    return u, None


def ndjson(gen):
    def run():
        try:
            for obj in gen:
                yield json.dumps(obj, ensure_ascii=False) + "\n"
        except ollama.OllamaError as e:
            yield json.dumps({"type": "error", "message": str(e)}, ensure_ascii=False) + "\n"
        except Exception as e:
            yield json.dumps({"type": "error", "message": f"Something went wrong: {type(e).__name__}: {e}"}, ensure_ascii=False) + "\n"
    return StreamingResponse(run(), media_type="application/x-ndjson")


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html", headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- 登入
@app.get("/api/me")
def me(request: Request):
    if not db.one("SELECT id FROM users LIMIT 1"):
        return {"setup": True}
    u = auth.user_from(request)
    if not u:
        return {"user": None}
    s = db.settings()
    can = access.allowed_docs(u)
    mine = [{"id": d["id"], "name": d["name"], "kind": d["kind"], "folder_id": d["folder_id"]} for d in docs.index()["docs"].values() if d["id"] in can]
    need_f, fs = set(), {f["id"]: f for f in access.folders()}
    for d in mine:                       # 只帶出通往這些文件的資料夾
        f = d["folder_id"]
        while f and f not in need_f:
            need_f.add(f)
            f = fs[f]["parent"]
    return {"user": auth.public(u), "cite_mode": s["citeMode"], "ready": bool(s["chatModel"]), "docs": mine, "folders": [fs[i] for i in need_f]}


def _login_response(u):
    db.ex("UPDATE users SET last_login = ? WHERE id = ?", (db.now(), u["id"]))
    r = JSONResponse({"ok": True})
    r.set_cookie(auth.COOKIE, auth.new_session(u["id"]), httponly=True, samesite="lax")
    return r


@app.post("/api/setup")
async def setup(request: Request):
    """第一次啟動：建立第一個管理員。之後這個入口就關閉，所以不會有預設密碼。"""
    if db.one("SELECT id FROM users LIMIT 1"):
        return err("Setup has already been done.", 403)
    b = await request.json()
    un, name, pw = (b.get("username") or "").strip().lower(), (b.get("name") or "").strip(), b.get("password") or ""
    if not un or not name:
        return err("Enter a username and a name.")
    if len(pw) < auth.MIN_PW:
        return err(f"The password must be at least {auth.MIN_PW} characters.")
    uid = db.ex("INSERT INTO users(username, name, role, active, pw) VALUES(?, ?, 'admin', 1, ?)", (un, name, auth.hash_pw(pw)))
    st = ollama.status()        # 順便把模型預選好，管理員之後可以到設定頁改
    if st["ok"]:
        db.save_settings({"chatModel": ollama.pick_answer_model(st), "embModel": st["embed_models"][0] if st["embed_models"] else ""})
    return _login_response(db.one("SELECT * FROM users WHERE id = ?", (uid,)))


@app.post("/api/login")
async def login(request: Request):
    b = await request.json()
    u = db.one("SELECT * FROM users WHERE username = ?", ((b.get("username") or "").strip().lower(),))
    if not u or not auth.check_pw(b.get("password") or "", u["pw"]):
        return err("Username or password is not correct.", 401)
    if not u["active"]:
        return err("This account has been disabled. Ask an administrator.", 403)
    return _login_response(u)


@app.post("/api/logout")
def logout(request: Request):
    auth.end_session(request)
    r = JSONResponse({"ok": True})
    r.delete_cookie(auth.COOKIE)
    return r


# ---------------------------------------------------------------- 使用者（管理員）
@app.get("/api/users")
def users(request: Request):
    u, e = need(request, True)
    return e or {"users": [auth.public(x) for x in db.q("SELECT * FROM users ORDER BY id")]}


@app.post("/api/users")
async def add_user(request: Request):
    u, e = need(request, True)
    if e:
        return e
    b = await request.json()
    un, name, pw, role = (b.get("username") or "").strip().lower(), (b.get("name") or "").strip(), b.get("password") or "", b.get("role")
    if not un or not name or role not in ("admin", "user"):
        return err("Enter a username, a name and a role.")
    if len(pw) < auth.MIN_PW:
        return err(f"The password must be at least {auth.MIN_PW} characters.")
    if db.one("SELECT id FROM users WHERE username = ?", (un,)):
        return err("That username is already taken.")
    uid = db.ex("INSERT INTO users(username, name, role, active, pw) VALUES(?, ?, ?, 1, ?)", (un, name, role, auth.hash_pw(pw)))
    db.ex("INSERT OR IGNORE INTO grants(user_id, node) VALUES(?, 'root')", (uid,))     # 新的使用者預設看得到全部，管理員再到權限頁取消不給看的
    return {"ok": True}


@app.patch("/api/users/{username}")
async def edit_user(username: str, request: Request):
    u, e = need(request, True)
    if e:
        return e
    t = db.one("SELECT * FROM users WHERE username = ?", (username,))
    if not t:
        return err("No such user.", 404)
    b = await request.json()
    me_ = t["id"] == u["id"]
    if "role" in b:
        if me_:
            return err("You cannot change your own role.")
        if b["role"] not in ("admin", "user"):
            return err("Unknown role.")
        db.ex("UPDATE users SET role = ? WHERE id = ?", (b["role"], t["id"]))
    if "active" in b:
        if me_:
            return err("You cannot disable your own account.")
        db.ex("UPDATE users SET active = ? WHERE id = ?", (1 if b["active"] else 0, t["id"]))
        if not b["active"]:
            auth.end_all_sessions(t["id"])       # 停用後立刻登出
    if "password" in b:
        if len(b["password"] or "") < auth.MIN_PW:
            return err(f"The password must be at least {auth.MIN_PW} characters.")
        db.ex("UPDATE users SET pw = ? WHERE id = ?", (auth.hash_pw(b["password"]), t["id"]))
        if not me_:
            auth.end_all_sessions(t["id"])
    return {"ok": True}


# ---------------------------------------------------------------- 文件（管理員）
@app.get("/api/docs")
def list_docs(request: Request):
    u, e = need(request, True)
    return e or {"docs": docs.list_docs(), "folders": access.folders()}


@app.post("/api/docs/analyse")
async def analyse(request: Request):
    u, e = need(request, True)
    if e:
        return e
    data = await request.body()
    if not data[:5].startswith(b"%PDF"):
        return err("This file is not a PDF.")
    try:
        return docs.analyse(data, unquote(request.headers.get("x-filename", "document.pdf")))
    except Exception as ex:
        return err(f"Could not read the file: {type(ex).__name__}: {ex}")


@app.post("/api/docs/commit")
async def commit(request: Request):
    u, e = need(request, True)
    if e:
        return e
    b = await request.json()
    try:
        return {"id": docs.commit_pdf(b.get("token"), b.get("cut"), b.get("replace_id"), folder_id=b.get("folder_id") or None)}
    except ValueError as ex:
        return err(str(ex))


@app.post("/api/docs/image")
async def add_image(request: Request):
    u, e = need(request, True)
    if e:
        return e
    data = await request.body()
    name = unquote(request.headers.get("x-filename", "image.png"))
    caption = unquote(request.headers.get("x-caption", "")).strip()
    ext = IMG_EXT.get(name.rsplit(".", 1)[-1].lower())
    is_img = data[:8] == b"\x89PNG\r\n\x1a\n" or data[:3] == b"\xff\xd8\xff"      # 看檔案內容，不只看副檔名
    if not ext or not is_img:
        return err("Only PNG or JPG images are accepted.")
    try:
        item = json.loads(unquote(request.headers.get("x-item", "")) or "{}")
    except ValueError:
        return err("The item details could not be read.")
    rid, fid = request.headers.get("x-replace-id"), request.headers.get("x-folder-id")
    try:
        return {"id": docs.commit_image(data, name, caption, ext, int(rid) if rid else None, folder_id=int(fid) if fid else None, item=item if isinstance(item, dict) else {})}
    except ValueError as ex:
        return err(str(ex))


@app.post("/api/docs/link")
async def add_link(request: Request):
    """連結：只有網址和描述。系統不會去打開或讀取這個網址。"""
    u, e = need(request, True)
    if e:
        return e
    b = await request.json()
    try:
        return {"id": docs.commit_link(b.get("url"), b.get("caption"), b.get("replace_id") or None, folder_id=b.get("folder_id") or None)}
    except ValueError as ex:
        return err(str(ex))


@app.put("/api/docs/{doc_id}/item")
async def edit_item(doc_id: int, request: Request):
    """改圖片的牌子、型號、描述等資料，不用重新上傳照片。"""
    u, e = need(request, True)
    if e:
        return e
    b = await request.json()
    try:
        docs.edit_item(doc_id, b.get("item") if isinstance(b.get("item"), dict) else {}, b.get("caption") or "")
    except ValueError as ex:
        return err(str(ex))
    return {"ok": True}


@app.get("/api/items/template.csv")
def items_template(request: Request):
    u, e = need(request, True)
    if e:
        return e
    return Response(items_import.template_csv(), media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="items_template.csv"'})


@app.post("/api/items/check")
async def items_check(request: Request):
    """一次匯入的第一步：讀表格、檢查每一列。圖片之後一張一張走原本的上傳。"""
    u, e = need(request, True)
    if e:
        return e
    try:
        return items_import.check(await request.body(), unquote(request.headers.get("x-filename", "")))
    except ValueError as ex:
        return err(str(ex))
    except Exception as ex:        # 表格格式出乎意料：說清楚，不要整個出錯
        return err(f"The table could not be read ({type(ex).__name__}). Save it again as .xlsx or .csv.")


@app.get("/api/suggest/all")
def suggest_all(request: Request, q: str = ""):
    """管理員看所有推薦問題（可以搜尋），用來刪掉不該推薦的。"""
    u, e = need(request, True)
    if e:
        return e
    return {"items": chat.all_suggestions(q)}


@app.delete("/api/suggest")
async def suggest_delete(request: Request):
    u, e = need(request, True)
    if e:
        return e
    chat.delete_suggestion((await request.json()).get("text") or "")
    return {"ok": True}


@app.get("/api/suggest")
def suggest(request: Request, q: str = ""):
    """打字時的推薦問題：所有人問過的整句，照被問過的次數排。"""
    u, e = need(request)
    if e:
        return e
    return {"items": chat.suggestions(q)}


@app.post("/api/docs/word")
async def add_word(request: Request):
    """Word 直接讀文字，自動決定切法，不經過選切法的視窗。"""
    u, e = need(request, True)
    if e:
        return e
    data = await request.body()
    name = unquote(request.headers.get("x-filename", "document.docx"))
    if not name.lower().endswith(".docx") or not word.is_docx(data):
        return err("This file type is not accepted.")
    rid, fid = request.headers.get("x-replace-id"), request.headers.get("x-folder-id")
    try:
        return {"id": docs.commit_word(data, name, int(rid) if rid else None, folder_id=int(fid) if fid else None)}
    except ValueError as ex:
        return err(str(ex))
    except Exception as ex:
        return err(f"Could not read the file: {type(ex).__name__}: {ex}")


@app.get("/api/docs/{doc_id}/preview")
def doc_preview(doc_id: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    return docs.preview(doc_id) or err("No such file.", 404)


@app.get("/api/docs/{doc_id}/page/{p}.png")
def doc_page(doc_id: int, p: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    f = docs.active_file(doc_id)
    if not f:
        return err("No such file.", 404)
    if f["kind"] == "img":
        return FileResponse(f["path"], media_type=mimetypes.guess_type(f["path"])[0] or "image/png")
    if not (1 <= p <= (f["pages"] or 0)):
        return err("No such page.", 404)
    return Response(docs.page_png(f, p), media_type="image/png", headers={"Cache-Control": "private, max-age=600"})


@app.post("/api/docs/{doc_id}/test")
async def doc_test(doc_id: int, request: Request):
    """試問：和正式提問走同一個找資料的程式，範圍限定在這一份文件。"""
    u, e = need(request, True)
    if e:
        return e
    q = ((await request.json()).get("q") or "").strip()
    if not q:
        return err("Type a question.")
    s = db.settings()
    try:
        ranked = chat.retrieve(u, q, s["topk"] * (1 + (s["fbRounds"] if s["fbOn"] else 0)), [doc_id])
    except ollama.OllamaError as ex:
        return err(str(ex))
    return {"hits": [{"cid": c["cid"], "rank": i + 1} for i, c in enumerate(ranked)], "topk": s["topk"]}


@app.patch("/api/chunk/{cid}")
async def chunk_toggle(cid: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    if not db.one("SELECT id FROM chunks WHERE id = ?", (cid,)):
        return err("No such chunk.", 404)
    docs.set_chunk_enabled(cid, bool((await request.json()).get("enabled")))
    return {"ok": True}


def _clean_name(b):
    name = (b.get("name") or "").strip()
    if not name:
        return None, err("Enter a name.")
    if "/" in name or "\\" in name:
        return None, err("A name cannot contain / or \\.")
    return name[:120], None


def _folder_ok(fid):
    return fid is None or bool(db.one("SELECT id FROM folders WHERE id = ?", (fid,)))


@app.patch("/api/docs/{doc_id}")
async def doc_edit(doc_id: int, request: Request):
    """更名或搬到別的資料夾。"""
    u, e = need(request, True)
    if e:
        return e
    if not db.one("SELECT id FROM docs WHERE id = ?", (doc_id,)):
        return err("No such file.", 404)
    b = await request.json()
    try:
        if "name" in b:
            name, e2 = _clean_name(b)
            if e2:
                return e2
            docs.rename_doc(doc_id, name)
        if "folder_id" in b:
            fid = b["folder_id"] or None
            if not _folder_ok(fid):
                return err("No such folder.", 404)
            docs.move_doc(doc_id, fid)
    except ValueError as ex:
        return err(str(ex))
    return {"ok": True}


@app.get("/api/docs/{doc_id}/thumb.png")
def doc_thumb(doc_id: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    png = docs.thumb(doc_id)
    return Response(png, media_type="image/png", headers={"Cache-Control": "private, max-age=600"}) if png else err("No thumbnail.", 404)


@app.post("/api/folders")
async def folder_add(request: Request):
    u, e = need(request, True)
    if e:
        return e
    b = await request.json()
    name, e2 = _clean_name(b)
    if e2:
        return e2
    parent = b.get("parent") or None
    if not _folder_ok(parent):
        return err("No such folder.", 404)
    if access.name_taken(name, parent):
        return err("Something with that name is already here.")
    return {"id": db.ex("INSERT INTO folders(name, parent) VALUES(?, ?)", (name, parent))}


@app.patch("/api/folders/{fid}")
async def folder_edit(fid: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    f = db.one("SELECT * FROM folders WHERE id = ?", (fid,))
    if not f:
        return err("No such folder.", 404)
    b = await request.json()
    if "name" in b:
        name, e2 = _clean_name(b)
        if e2:
            return e2
        if access.name_taken(name, f["parent"], f"f:{fid}"):
            return err("Something with that name is already here.")
        db.ex("UPDATE folders SET name = ? WHERE id = ?", (name, fid))
    if "parent" in b:
        parent = b["parent"] or None
        if not _folder_ok(parent):
            return err("No such folder.", 404)
        if parent is not None and parent in access.folder_path_ids(fid):
            return err("A folder cannot be moved into itself.")
        if access.name_taken(f["name"], parent, f"f:{fid}"):
            return err("Something with that name is already there.")
        db.ex("UPDATE folders SET parent = ? WHERE id = ?", (parent, fid))
    return {"ok": True}


@app.delete("/api/folders/{fid}")
def folder_delete(fid: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    if not db.one("SELECT id FROM folders WHERE id = ?", (fid,)):
        return err("No such folder.", 404)
    if db.one("SELECT id FROM folders WHERE parent = ?", (fid,)) or db.one("SELECT id FROM docs WHERE folder_id = ?", (fid,)):
        return err("This folder is not empty. Move or delete what is inside it first.")
    db.ex("DELETE FROM folders WHERE id = ?", (fid,))
    access.forget(f"f:{fid}")
    return {"ok": True}


# ---------------------------------------------------------------- 權限（管理員）
@app.get("/api/access")
def access_people(request: Request):
    u, e = need(request, True)
    if e:
        return e
    total = len(db.q("SELECT id FROM docs"))
    return {"total": total, "people": [{**auth.public(x), "count": len(access.allowed_docs(x))} for x in db.q("SELECT * FROM users ORDER BY id")]}


def _target(username):
    return db.one("SELECT * FROM users WHERE username = ?", (username,))


@app.get("/api/access/{username}")
def access_view(username: str, request: Request):
    u, e = need(request, True)
    if e:
        return e
    t = _target(username)
    return access.view(t) if t else err("No such user.", 404)


@app.post("/api/access/{username}/toggle")
async def access_toggle(username: str, request: Request):
    u, e = need(request, True)
    if e:
        return e
    t = _target(username)
    if not t:
        return err("No such user.", 404)
    if t["role"] == "admin":
        return err("Administrators can see every file. This cannot be changed here.")
    node = (await request.json()).get("node") or ""
    known = {"root"} | {f"f:{f['id']}" for f in access.folders()} | {f"d:{d['id']}" for d in db.q("SELECT id FROM docs")}
    if node not in known:
        return err("No such folder or file.", 404)
    access.toggle(t["id"], node)
    return access.view(t)


@app.post("/api/access/{username}/copy")
async def access_copy(username: str, request: Request):
    u, e = need(request, True)
    if e:
        return e
    t, f = _target(username), _target((await request.json()).get("from") or "")
    if not t or not f:
        return err("No such user.", 404)
    if t["role"] == "admin" or f["role"] == "admin":
        return err("Administrators can see every file. This cannot be changed here.")
    access.copy(f["id"], t["id"])
    return access.view(t)


@app.delete("/api/docs/{doc_id}")
def doc_delete(doc_id: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    if not db.one("SELECT id FROM docs WHERE id = ?", (doc_id,)):
        return err("No such file.", 404)
    try:
        docs.delete_doc(doc_id)
    except ValueError as ex:
        return err(str(ex))
    return {"ok": True}


# ---------------------------------------------------------------- 設定（管理員）
@app.get("/api/settings")
def get_settings(request: Request):
    u, e = need(request, True)
    if e:
        return e
    st = ollama.status()
    return {"settings": db.settings(), "defaults": db.DEFAULTS, "ranges": db.RANGES, "ollama": {"ok": st["ok"], "error": st.get("error"), "version": st.get("version")},
            "models": {"chat": st["models"], "emb": st["embed_models"]}, "lan": {"open": HOST != "127.0.0.1", "urls": lan_urls()}, "n_docs": len(db.q("SELECT id FROM docs")), "n_pdf": len(db.q("SELECT id FROM docs WHERE kind IN ('pdf', 'docx')"))}


@app.put("/api/settings")
async def put_settings(request: Request):
    u, e = need(request, True)
    if e:
        return e
    new = (await request.json()).get("settings") or {}
    old = db.settings()
    bad = [k for k, (lo, hi) in db.RANGES.items() if not (isinstance(new.get(k), int) and not isinstance(new.get(k), bool) and lo <= new[k] <= hi)]
    if "fxOver" not in bad and "fxSize" not in bad and new["fxOver"] >= new["fxSize"]:
        bad.append("fxOver")
    if new.get("mode") not in ("kw", "emb", "both") or new.get("citeMode") not in ("side", "always") or new.get("cutDefault") not in ("auto", "toc", "heading", "item", "page", "fixed") or new.get("itemMode") not in ("match", "off"):
        bad.append("choice")
    syn = new.get("synonyms", old["synonyms"])
    if not (isinstance(syn, list) and len(syn) <= 500 and all(isinstance(g, list) and 2 <= len(g) <= 30 and all(isinstance(w, str) and 0 < len(w.strip()) <= 60 for w in g) for g in syn)):
        bad.append("synonyms")
    else:
        new["synonyms"] = [[w.strip() for w in g] for g in syn]
    if not isinstance(new.get("lanAccess", old["lanAccess"]), bool):
        bad.append("lanAccess")
    if bad:
        return JSONResponse({"error": "Some values are out of range.", "bad": bad}, status_code=400)
    clean = {k: new.get(k, old[k]) for k in db.DEFAULTS}
    db.save_settings(clean)
    recut = any(clean[k] != old[k] for k in ("fxSize", "fxOver", "maxWords"))
    need_emb = clean["mode"] != "kw" and bool(clean["embModel"]) and (clean["embModel"] != old["embModel"] or old["mode"] == "kw" or not old["embModel"])
    if recut or need_emb:
        docs.reprocess(recut)
    else:
        docs.rebuild_index()
    restart = clean["lanAccess"] != (HOST != "127.0.0.1")
    if restart:
        restart_soon()
    return {"ok": True, "reprocess": recut or need_emb, "restart": restart, "changed": [k for k in clean if clean[k] != old[k]]}


# ---------------------------------------------------------------- 對話與提問
@app.get("/api/convs")
def convs(request: Request):
    u, e = need(request)
    return e or {"convs": db.q("SELECT id, title, updated FROM conversations WHERE user_id = ? ORDER BY updated DESC, id DESC", (u["id"],))}


def _own_conv(u, conv_id):
    return db.one("SELECT * FROM conversations WHERE id = ? AND user_id = ?", (conv_id, u["id"]))


@app.delete("/api/convs/{conv_id}")
def conv_delete(conv_id: int, request: Request):
    """刪除自己的一則對話：訊息和引用紀錄一起刪，之後那些引用的頁面也打不開。還在回答中的會先停下來。"""
    u, e = need(request)
    if e:
        return e
    if not _own_conv(u, conv_id):
        return err("No such conversation.", 404)
    chat.request_stop(conv_id)
    db.ex("DELETE FROM msg_sources WHERE message_id IN (SELECT id FROM messages WHERE conv_id = ?)", (conv_id,))
    db.ex("DELETE FROM messages WHERE conv_id = ?", (conv_id,))
    db.ex("DELETE FROM conversations WHERE id = ?", (conv_id,))
    return {"ok": True}


@app.get("/api/convs/{conv_id}")
def conv(conv_id: int, request: Request):
    u, e = need(request)
    if e:
        return e
    if not _own_conv(u, conv_id):
        return err("No such conversation.", 404)
    rows = db.q("SELECT id, role, text, state, sources, stats, meta FROM messages WHERE conv_id = ? ORDER BY id", (conv_id,))
    can = access.allowed_docs(u)
    out = []
    for r in rows:
        src = json.loads(r["sources"] or "[]")
        alive = {x["id"]: x["doc_id"] for x in db.q(f"SELECT id, doc_id FROM chunks WHERE id IN ({','.join('?' * len(src))})", tuple(s["cid"] for s in src))} if src else {}
        for s in src:
            s["gone"] = s["cid"] not in alive                                   # 這份文件後來被刪除了
            s["denied"] = not s["gone"] and alive[s["cid"]] not in can          # 這個人後來被取消了權限
        out.append({"id": r["id"], "role": r["role"], "text": r["text"], "state": r["state"], "sources": src, "stats": json.loads(r["stats"] or "{}"), "scope": (json.loads(r["meta"] or "{}") or {}).get("scope"),
                    "items": [x for x in ((json.loads(r["meta"] or "{}") or {}).get("items") or []) if x["doc_id"] in can and db.one("SELECT 1 AS x FROM chunks WHERE id = ?", (x["cid"],))],
                    "choices": [x for x in ((json.loads(r["meta"] or "{}") or {}).get("choices") or []) if x["doc_id"] in can and db.one("SELECT 1 AS x FROM chunks WHERE id = ?", (x["cid"],))],
                    "links": [x for x in ((json.loads(r["meta"] or "{}") or {}).get("links") or []) if x["doc_id"] in can and db.one("SELECT 1 AS x FROM chunks WHERE id = ?", (x["cid"],))],
                    "links_ask": bool((json.loads(r["meta"] or "{}") or {}).get("links_ask")), "which": (json.loads(r["meta"] or "{}") or {}).get("which")})
    c = _own_conv(u, conv_id)
    return {"messages": out, "scope": json.loads(c["scope"]) if c.get("scope") else None}


@app.post("/api/ask")
async def ask(request: Request):
    u, e = need(request)
    if e:
        return e
    b = await request.json()
    q = (b.get("q") or "").strip()
    if not q:
        return err("Type a question.")
    conv_id = b.get("conv_id")
    if conv_id is not None and not _own_conv(u, conv_id):
        return err("No such conversation.", 404)
    scope = b.get("scope")
    if scope is not None and not (isinstance(scope, list) and all(isinstance(x, int) for x in scope)):
        return err("The selection of files is not valid.")
    if scope is not None and not scope:
        return err("Choose at least one file to ask a question.")
    pick = b.get("pick_cid")
    if pick is not None and not isinstance(pick, int):
        return err("The chosen item is not valid.")
    about = b.get("about")
    if about is not None and not isinstance(about, int):
        return err("The chosen model is not valid.")
    return ndjson(chat.ask(u, conv_id, q[:2000], scope, (b.get("scope_label") or "")[:200] or None, pick, about))


@app.post("/api/stop")
async def stop(request: Request):
    u, e = need(request)
    if e:
        return e
    conv_id = (await request.json()).get("conv_id")
    if conv_id and _own_conv(u, conv_id):
        chat.request_stop(conv_id)
    return {"ok": True}


# ---------------------------------------------------------------- 修正（答案不對）
@app.post("/api/fix/options")
async def fix_options(request: Request):
    """用他寫的正確答案去找，列出最像的幾段給他挑。"""
    u, e = need(request)
    if e:
        return e
    b = await request.json()
    a = str(b.get("answer") or "").strip()
    if not a:
        return err("Type the correct answer.")
    try:
        return {"options": fixes.options(u, str(b.get("question") or "")[:500], a[:4000])}
    except ollama.OllamaError as ex:
        return err(str(ex))


@app.get("/api/fix/doc/{doc_id}")
def fix_doc(doc_id: int, request: Request):
    u, e = need(request)
    if e:
        return e
    info = fixes.doc_info(doc_id) if doc_id in access.allowed_docs(u) else None
    return info or err("No such file.", 404)


@app.get("/api/fix/doc/{doc_id}/page/{p}.png")
def fix_page(doc_id: int, p: int, request: Request):
    """自己找頁面時看的整頁。只給看得到這份文件的人。"""
    u, e = need(request)
    if e:
        return e
    f = docs.active_file(doc_id) if doc_id in access.allowed_docs(u) else None
    if not f or f["kind"] not in ("pdf", "img"):
        return err("No such file.", 404)
    if f["kind"] == "img":
        return FileResponse(f["path"], media_type=mimetypes.guess_type(f["path"])[0] or "image/png")
    if not (1 <= p <= (f["pages"] or 0)):
        return err("No such page.", 404)
    return Response(docs.page_png(f, p), media_type="image/png", headers={"Cache-Control": "private, max-age=600"})


@app.post("/api/fixes")
async def fix_add(request: Request):
    u, e = need(request)
    if e:
        return e
    try:
        return fixes.add(u, await request.json())
    except ValueError as ex:
        return err(str(ex))


@app.get("/api/fixes")
def fix_list(request: Request):
    u, e = need(request, True)
    return e or {"fixes": fixes.all_fixes()}


@app.put("/api/fixes/{fid}")
async def fix_edit(fid: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    try:
        fixes.edit(u, fid, await request.json())
    except ValueError as ex:
        return err(str(ex))
    return {"ok": True}


@app.post("/api/fixes/{fid}/approve")
def fix_approve(fid: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    fixes.approve(fid)
    return {"ok": True}


@app.delete("/api/fixes/{fid}")
def fix_delete(fid: int, request: Request):
    u, e = need(request, True)
    if e:
        return e
    fixes.delete(fid)
    return {"ok": True}


# ---------------------------------------------------------------- 引用的畫面
def _chunk_for(u, cid):
    """只給看「出現在自己對話裡的引用」。管理員不受限。"""
    c = db.one("SELECT c.*, v.path, v.page_sizes, d.kind FROM chunks c JOIN versions v ON v.id = c.ver_id JOIN docs d ON d.id = c.doc_id WHERE c.id = ?", (cid,))
    if not c:
        return None
    if u["role"] != "admin":
        if not db.one("SELECT 1 AS x FROM msg_sources WHERE user_id = ? AND chunk_id = ?", (u["id"], cid)):
            return None
        if c["doc_id"] not in access.allowed_docs(u):      # 後來被取消權限的，舊對話裡的引用也打不開
            return None
    return c


@app.get("/api/chunk/{cid}/page.png")
def chunk_page(cid: int, request: Request, p: int = 0):
    u, e = need(request)
    if e:
        return e
    c = _chunk_for(u, cid)
    if not c:
        return err("No such source.", 404)
    if c["kind"] == "img":
        return FileResponse(c["path"], media_type=mimetypes.guess_type(c["path"])[0] or "image/png")
    if c["kind"] != "pdf":
        return err("This source has no page image.", 404)
    pages = json.loads(c["pages"])
    p = p if p in pages else pages[0]          # 只能看被引用的那幾頁
    return Response(docs.page_png(c, p), media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


@app.get("/api/chunk/{cid}/crop.png")
def chunk_crop(cid: int, request: Request):
    u, e = need(request)
    if e:
        return e
    c = _chunk_for(u, cid)
    if not c:
        return err("No such source.", 404)
    if c["kind"] == "img":
        return FileResponse(c["path"], media_type=mimetypes.guess_type(c["path"])[0] or "image/png")
    if c["kind"] != "pdf":
        return err("This source has no page image.", 404)
    pages, rects, sizes = json.loads(c["pages"]), json.loads(c["rects"]), json.loads(c["page_sizes"])
    p = pages[0]
    r = rects[str(p)]
    h = sizes[p - 1][1]
    clip = (r[0] - 4, r[1] - 6, r[2] + 4, min(r[3] + 2, h))
    return Response(docs.page_png(c, p, clip, dpi=140), media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})


@app.get("/api/chunk/{cid}/text")
def chunk_text(cid: int, request: Request, near: str = ""):
    """沒有頁面圖的出處（Word）：回傳段落文字。near 是當時一起交給模型的前後段，只接受同一個版本、前後兩段以內的。"""
    u, e = need(request)
    if e:
        return e
    c = _chunk_for(u, cid)
    if not c:
        return err("No such source.", 404)
    ids = {int(x) for x in near.split(",") if x.strip().isdigit()}
    rows = db.q("SELECT id, idx, text FROM chunks WHERE ver_id = ? AND idx BETWEEN ? AND ? ORDER BY idx", (c["ver_id"], c["idx"] - 2, c["idx"] + 2))
    return {"parts": [{"text": r["text"], "near": r["id"] != cid} for r in rows if r["id"] == cid or r["id"] in ids]}


# ---------------------------------------------------------------- 測試頁（管理員）
@app.get("/api/test/options")
def test_options(request: Request):
    u, e = need(request, True)
    if e:
        return e
    st, s = ollama.status(), db.settings()
    return {"docs": testing.testable_docs(), "models": testing.writer_models(st), "ollama": {"ok": st["ok"], "error": st.get("error")},
            "ready": bool(s["chatModel"]), "topk": s["topk"], "rounds": s["fbRounds"] if s["fbOn"] else 0, "max_q": testing.MAX_Q, "max_none": testing.MAX_NONE}


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) else None


@app.post("/api/test/generate")
async def test_generate(request: Request):
    u, e = need(request, True)
    if e:
        return e
    b = await request.json()
    doc_id, model, n, n_none = _int(b.get("doc_id")), (b.get("model") or "").strip(), _int(b.get("n")), _int(b.get("n_none"))
    if n is None or n_none is None or not (0 <= n <= testing.MAX_Q) or not (0 <= n_none <= testing.MAX_NONE):
        return err(f"Questions to write must be 0 to {testing.MAX_Q}, and extra questions 0 to {testing.MAX_NONE}.")
    if n + n_none < 1:
        return err("Ask for at least one question.")
    if not model:
        return err("Choose a model for writing questions.")
    try:
        testing.check_doc(doc_id)
    except ValueError as x:
        return err(str(x))
    return ndjson(testing.generate(doc_id, model, n, n_none))


@app.post("/api/test/run")
async def test_run(request: Request):
    u, e = need(request, True)
    if e:
        return e
    b = await request.json()
    doc_id, raw = _int(b.get("doc_id")), b.get("questions")
    if not isinstance(raw, list) or not raw or len(raw) > testing.MAX_Q + testing.MAX_NONE:
        return err("Write questions first.")
    qs = []
    for x in raw:
        q, page = (x.get("q") or "").strip() if isinstance(x, dict) else "", x.get("page") if isinstance(x, dict) else None
        if not q or (page is not None and _int(page) is None):
            return err("The list of questions is not valid.")
        qs.append({"q": q[:2000], "page": page})
    try:
        testing.check_doc(doc_id)
    except ValueError as x:
        return err(str(x))
    if not db.settings()["chatModel"]:
        return err("No answer model has been chosen. Choose one in Settings.")
    return ndjson(testing.run(u, doc_id, qs))
