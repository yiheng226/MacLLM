"""啟動：python run.py

會在本機開一個網頁，並自動用瀏覽器打開。預設只有這台電腦連得到；
設定頁打開「讓同一個網路的電腦連進來」之後，會改成同一個網路的電腦也連得到（重新啟動後生效，會自動重新啟動）。
按 Ctrl+C 結束。
"""
import socket
import sys
import threading
import time
import webbrowser

if sys.version_info < (3, 9):
    sys.exit("Python 3.9 or newer is required. This is " + sys.version.split()[0])
try:
    import fastapi  # noqa: F401
    import pymupdf  # noqa: F401
    import uvicorn
except ImportError as e:
    sys.exit(f"Missing package: {e.name}\nActivate the environment first, then run: pip install -r requirements.txt")


def lan_on():
    """設定裡有沒有打開「讓同一個網路的電腦連進來」。讀不到就當沒打開。"""
    try:
        import json, sqlite3
        from pathlib import Path
        f = Path(__file__).resolve().parent / "data" / "app.db"
        if not f.exists():
            return False
        with sqlite3.connect(f) as c:
            r = c.execute("SELECT v FROM settings WHERE k = 'lanAccess'").fetchone()
        return bool(r and json.loads(r[0]))
    except Exception:
        return False


HOST = "0.0.0.0" if lan_on() else "127.0.0.1"


def free_port(start=8000):
    for p in range(start, start + 20):
        with socket.socket() as s:
            try:
                s.bind((HOST, p))
                return p
            except OSError:
                continue
    sys.exit("Ports 8000 to 8019 are all in use. Stop other running programs and try again.")


def fixed_port(p):
    """啟動檔用固定的網址（方便加書籤）。被占用時直接說明，不改用別的。"""
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # 剛停止又馬上啟動時，不要被系統暫時保留的連接埠擋住
        try:
            s.bind((HOST, p))
            return p
        except OSError:
            sys.exit(f"Port {p} is already in use. If the assistant is already running, just open http://127.0.0.1:{p} in a browser.")


if __name__ == "__main__":
    port = fixed_port(int(sys.argv[sys.argv.index("--port") + 1])) if "--port" in sys.argv else free_port()
    url = f"http://127.0.0.1:{port}"
    import os
    os.environ["MA_HOST"], os.environ["MA_PORT"] = HOST, str(port)
    if HOST != "127.0.0.1":
        print("\n  Other computers on the same network may connect (see Settings for their address).")
    print(f"\n  Started: {url}\n  The browser opens by itself. If it does not, paste the address above into a browser.\n  Press Ctrl+C to stop.\n")
    if "--no-browser" not in sys.argv:
        threading.Thread(target=lambda: (time.sleep(1.2), webbrowser.open(url)), daemon=True).start()
    uvicorn.run("app.server:app", host=HOST, port=port, log_level="warning")
