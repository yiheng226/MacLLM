#!/bin/bash
# 點兩下啟動。第一次會自動安裝；之後每次只是把 Ollama 叫起來、啟動系統、打開瀏覽器。
# 這個視窗開著系統就在執行；關掉視窗（或按 Ctrl+C）就是停止。
cd "$(dirname "$0")" || exit 1
PORT=8000
URL="http://127.0.0.1:$PORT"
OLLAMA="${OLLAMA_URL:-http://127.0.0.1:11434}"

say()  { printf '\n  %s\n' "$1"; }
stop() { printf '\n  %s\n\n  You can close this window.\n' "$1"; read -r -p "  Press Return to close. " _; exit 1; }
show() { command -v open >/dev/null 2>&1 && open "$1"; }

printf '\n  Manual Assistant\n  ----------------\n'

# 1. 已經在執行：不重複啟動，直接打開瀏覽器
if curl -s -o /dev/null --max-time 2 "$URL/api/me"; then
  say "Already running. Opening $URL"
  show "$URL"
  sleep 2
  exit 0
fi

# 2. Python
command -v python3 >/dev/null 2>&1 || stop "Python 3 is not installed. Install it from https://www.python.org/downloads/ and start again."
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || stop "Python 3.9 or newer is needed. This Mac has $(python3 --version 2>&1). Install a newer one from https://www.python.org/downloads/"

# 3. 第一次使用（或套件不完整）：自動安裝
if [ ! -x .venv/bin/python ] || ! .venv/bin/python -c 'import fastapi, uvicorn, pymupdf' >/dev/null 2>&1; then
  say "First start: setting things up. This takes a few minutes and needs the internet once."
  [ -x .venv/bin/python ] || python3 -m venv .venv || stop "Could not create the Python environment."
  .venv/bin/python -m pip install --quiet --upgrade pip >/dev/null 2>&1
  .venv/bin/python -m pip install --quiet -r requirements.txt || stop "Could not install the required packages. Check the internet connection and start again."
  say "Setup finished."
fi

# 4. Ollama：沒開就把它叫起來，等它準備好
if ! curl -s -o /dev/null --max-time 2 "$OLLAMA/api/version"; then
  say "Starting Ollama..."
  if [ -d "/Applications/Ollama.app" ] && command -v open >/dev/null 2>&1; then
    open -g -a Ollama
  elif command -v ollama >/dev/null 2>&1; then
    (ollama serve >/dev/null 2>&1 &)
  else
    say "Ollama is not installed. Install it from https://ollama.com/download"
    say "The assistant will start anyway, but it cannot answer until Ollama is running."
  fi
  for _ in $(seq 1 "${OLLAMA_WAIT:-30}"); do
    curl -s -o /dev/null --max-time 2 "$OLLAMA/api/version" && break
    sleep 1
  done
fi

# 5. 模型：缺的話用白話說明要執行哪一行（不擋啟動）
if curl -s -o /dev/null --max-time 2 "$OLLAMA/api/version"; then
  say "Ollama is running."
  OLLAMA_URL="$OLLAMA" .venv/bin/python - <<'PY'
import sys
sys.path.insert(0, ".")
from app import ollama
st = ollama.status()
if st["ok"]:
    if not st["models"]:
        print("\n  No answer model was found. Open the Terminal app and run, for example:\n      ollama pull gemma4:e4b")
    if not st["embed_models"]:
        print("\n  No matching model was found. Open the Terminal app and run:\n      ollama pull nomic-embed-text")
    if st["models"] and st["embed_models"]:
        print(f"  Models found: {len(st['models'])} for answering, {len(st['embed_models'])} for matching.")
PY
else
  say "Ollama did not respond. The assistant will start, but it cannot answer until Ollama is running."
fi

# 6. 啟動。固定用同一個網址，方便加書籤。
mkdir -p data
echo $$ > data/app.pid
say "Starting. Keep this window open while you use the assistant."
say "To stop: close this window, or double-click Stop."
exec .venv/bin/python run.py --port "$PORT"
