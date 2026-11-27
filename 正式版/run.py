"""啟動：python run.py

會在本機開一個只有這台電腦連得到的網頁，並自動用瀏覽器打開。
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


def free_port(start=8000):
    for p in range(start, start + 20):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    sys.exit("Ports 8000 to 8019 are all in use. Stop other running programs and try again.")


def fixed_port(p):
    """啟動檔用固定的網址（方便加書籤）。被占用時直接說明，不改用別的。"""
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # 剛停止又馬上啟動時，不要被系統暫時保留的連接埠擋住
        try:
            s.bind(("127.0.0.1", p))
            return p
        except OSError:
            sys.exit(f"Port {p} is already in use. If the assistant is already running, just open http://127.0.0.1:{p} in a browser.")


if __name__ == "__main__":
    port = fixed_port(int(sys.argv[sys.argv.index("--port") + 1])) if "--port" in sys.argv else free_port()
    url = f"http://127.0.0.1:{port}"
    print(f"\n  Started: {url}\n  The browser opens by itself. If it does not, paste the address above into a browser.\n  Press Ctrl+C to stop.\n")
    if "--no-browser" not in sys.argv:
        threading.Thread(target=lambda: (time.sleep(1.2), webbrowser.open(url)), daemon=True).start()
    uvicorn.run("app.server:app", host="127.0.0.1", port=port, log_level="warning")
