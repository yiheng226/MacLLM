"""帳號、密碼、登入狀態。密碼只存處理過的結果，無法還原。"""
import hashlib
import hmac
import secrets
import time

from . import db

COOKIE = "sid"
MIN_PW = 8


PBKDF2_ROUNDS = 600_000   # 沒有 scrypt 時改用的做法（Python 內建一定有）；次數照 OWASP 對 PBKDF2-SHA256 的建議


def _scrypt(pw, salt):
    return hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)


def hash_pw(pw):
    """有 scrypt 就用 scrypt；Mac 內建的 Python 沒有 scrypt，就改用 PBKDF2（兩種都能登入）。"""
    salt = secrets.token_bytes(16)
    if hasattr(hashlib, "scrypt"):
        return "scrypt$" + salt.hex() + "$" + _scrypt(pw, salt).hex()
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, PBKDF2_ROUNDS, dklen=32)
    return f"pbkdf2${PBKDF2_ROUNDS}$" + salt.hex() + "$" + h.hex()


def check_pw(pw, stored):
    try:
        kind, *rest = stored.split("$")
        if kind == "scrypt":
            salt, h = rest
            calc = _scrypt(pw, bytes.fromhex(salt))
        elif kind == "pbkdf2":
            rounds, salt, h = rest
            calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), int(rounds), dklen=32)
        else:
            return False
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
