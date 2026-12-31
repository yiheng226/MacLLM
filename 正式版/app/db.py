"""資料庫：單一檔案（data/app.db）。所有讀寫都經過這裡。"""
import json
import os
import sqlite3
import threading
import time
from array import array
from pathlib import Path  # noqa: F401（docs.py 也經由這裡使用）

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("MACLLM_DATA") or ROOT / "data")          # 測試時可以指到別的資料夾，不會動到真的資料
(DATA / "files").mkdir(parents=True, exist_ok=True)
(DATA / "tmp").mkdir(parents=True, exist_ok=True)

_lock = threading.RLock()
_con = sqlite3.connect(DATA / "app.db", check_same_thread=False)
_con.row_factory = sqlite3.Row
_con.executescript("""
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, name TEXT, role TEXT, active INTEGER DEFAULT 1, pw TEXT, last_login TEXT);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER, created REAL);
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY, name TEXT, kind TEXT, active_ver INTEGER, updated TEXT);
CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY, doc_id INTEGER, version INTEGER, path TEXT, cut TEXT, status TEXT, progress INTEGER DEFAULT 0,
  pages INTEGER, caption TEXT, error TEXT, labels TEXT, page_sizes TEXT, params TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY, ver_id INTEGER, doc_id INTEGER, idx INTEGER, title TEXT, text TEXT, pages TEXT, rects TEXT, words INTEGER, enabled INTEGER DEFAULT 1);
CREATE INDEX IF NOT EXISTS chunks_ver ON chunks(ver_id);
CREATE TABLE IF NOT EXISTS pages(ver_id INTEGER, page INTEGER, lines TEXT, PRIMARY KEY(ver_id, page));
CREATE TABLE IF NOT EXISTS embeddings(chunk_id INTEGER, model TEXT, vec BLOB, PRIMARY KEY(chunk_id, model));
CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY, user_id INTEGER, title TEXT, updated TEXT);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, conv_id INTEGER, role TEXT, text TEXT, state TEXT, sources TEXT, stats TEXT, created TEXT);
CREATE TABLE IF NOT EXISTS msg_sources(message_id INTEGER, chunk_id INTEGER, user_id INTEGER);
CREATE INDEX IF NOT EXISTS msg_sources_u ON msg_sources(user_id, chunk_id);
CREATE TABLE IF NOT EXISTS folders(id INTEGER PRIMARY KEY, name TEXT, parent INTEGER);
CREATE TABLE IF NOT EXISTS grants(user_id INTEGER, node TEXT, PRIMARY KEY(user_id, node));
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS fixes(id INTEGER PRIMARY KEY, question TEXT, answer TEXT, wrong TEXT, chunk_id INTEGER, user_id INTEGER, status TEXT, created TEXT, vec BLOB, vec_model TEXT);
CREATE TABLE IF NOT EXISTS asked(key TEXT PRIMARY KEY, text TEXT, n INTEGER DEFAULT 0, last TEXT);
""")
for _sql in ("ALTER TABLE docs ADD COLUMN folder_id INTEGER", "ALTER TABLE conversations ADD COLUMN scope TEXT", "ALTER TABLE messages ADD COLUMN meta TEXT", "ALTER TABLE versions ADD COLUMN item TEXT"):
    try:                       # 舊版的資料庫沒有這些欄位，補上；已經有的話會出錯，略過即可
        _con.execute(_sql)
        _con.commit()
    except sqlite3.OperationalError:
        pass


def now():
    return time.strftime("%Y-%m-%d %H:%M")


def q(sql, args=()):
    with _lock:
        return [dict(r) for r in _con.execute(sql, args).fetchall()]


def one(sql, args=()):
    r = q(sql, args)
    return r[0] if r else None


def ex(sql, args=()):
    with _lock:
        cur = _con.execute(sql, args)
        _con.commit()
        return cur.lastrowid


def many(sql, rows):
    with _lock:
        _con.executemany(sql, rows)
        _con.commit()


def pack(vec):
    return array("f", vec).tobytes()


def unpack(blob):
    a = array("f")
    a.frombytes(blob)
    return a.tolist()


# ---------------------------------------------------------------- 設定（全系統共用，只有管理員能改）
DEFAULTS = {"chatModel": "", "embModel": "", "numCtx": 8192, "mode": "both", "topk": 3, "fbOn": True, "fbRounds": 1,
            "cutDefault": "auto", "fxSize": 220, "fxOver": 40, "maxWords": 600, "citeMode": "side", "memN": 4, "memRewrite": False, "ctxNeighbors": 0,
            "itemMode": "match", "itemSim": 60, "itemGap": 1, "lanAccess": False,
            "synonyms": [["red", "magenta", "紅色", "洋紅色"], ["blue", "cyan", "藍色", "青色"]]}
RANGES = {"numCtx": (2048, 65536), "topk": (1, 10), "fbRounds": (1, 5), "fxSize": (40, 2000), "fxOver": (0, 500), "maxWords": (100, 5000), "memN": (0, 20), "ctxNeighbors": (0, 2), "itemSim": (30, 95), "itemGap": (1, 20)}


def settings():
    s = dict(DEFAULTS)
    for r in q("SELECT k, v FROM settings"):
        if r["k"] in s:
            s[r["k"]] = json.loads(r["v"])
    if s["itemMode"] not in ("match", "off"):     # 舊版有「交給回答模型選」，已拿掉，改回預設
        s["itemMode"] = "match"
    return s


def save_settings(new):
    many("INSERT INTO settings(k, v) VALUES(?, ?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", [(k, json.dumps(v)) for k, v in new.items() if k in DEFAULTS])
