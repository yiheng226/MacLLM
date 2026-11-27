"""啟動試驗版：python run.py

會在本機開一個只有這台電腦連得到的網頁，並自動用瀏覽器打開。
按 Ctrl+C 結束。
"""
import socket
import sys
import threading
import time
import webbrowser

if sys.version_info < (3, 9):
    sys.exit("需要 Python 3.9 以上的版本，目前是 " + sys.version.split()[0])
try:
    import fastapi  # noqa: F401
    import pymupdf  # noqa: F401
    import uvicorn
except ImportError as e:
    sys.exit(f"缺少套件：{e.name}\n請先確認已啟用環境，再執行：pip install -r requirements.txt")


def free_port(start=8000):
    for p in range(start, start + 20):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    sys.exit("8000 到 8019 的連接埠都被占用了，請關掉其他正在執行的程式再試。")


if __name__ == "__main__":
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    print(f"\n  試驗版已啟動：{url}\n  瀏覽器會自動打開；沒打開的話，把上面的網址貼到瀏覽器。\n  結束請按 Ctrl+C。\n")
    if "--no-browser" not in sys.argv:
        threading.Thread(target=lambda: (time.sleep(1.2), webbrowser.open(url)), daemon=True).start()
    uvicorn.run("app.server:app", host="127.0.0.1", port=port, log_level="warning")
