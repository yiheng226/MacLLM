"""帳號、密碼、登入狀態。密碼只存處理過的結果，無法還原。"""
import hashlib
import hmac
import secrets
import time

from . import db

COOKIE = "sid"
MIN_PW = 8


def hash_pw(pw):
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return "scrypt$" + salt.hex() + "$" + h.hex()


def check_pw(pw, stored):
    try:
        _, salt, h = stored.split("$")
        calc = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(calc.hex(), h)
    except Exception:
        return False


def public(u):
    return {"username": u["username"], "name": u["name"], "role": u["role"], "active": bool(u["active"]), "last_login": u["last_login"]}


def new_session(user_id):
    tok = secrets.token_urlsafe(32)
    db.ex("INSERT INTO sessions(token, user_id, created) VALUES(?, ?, ?)", (tok, user_id, time.time()))
    return tok


def user_from(request):
    tok = request.cookies.get(COOKIE)
    if not tok:
        return None
    u = db.one("SELECT u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token = ?", (tok,))
    return u if u and u["active"] else None


def end_session(request):
    tok = request.cookies.get(COOKIE)
    if tok:
        db.ex("DELETE FROM sessions WHERE token = ?", (tok,))


def end_all_sessions(user_id):
    db.ex("DELETE FROM sessions WHERE user_id = ?", (user_id,))
