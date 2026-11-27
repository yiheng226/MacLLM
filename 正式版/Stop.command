#!/bin/bash
# 點兩下停止。
cd "$(dirname "$0")" || exit 1
PORT=8000
printf '\n  Manual Assistant\n  ----------------\n'
STOPPED=0
if [ -f data/app.pid ]; then
  PID=$(cat data/app.pid)
  if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
    kill "$PID" 2>/dev/null && STOPPED=1
  fi
  rm -f data/app.pid
fi
if [ "$STOPPED" = 0 ] && command -v lsof >/dev/null 2>&1; then      # 沒有記錄時，找出占用那個網址的程式
  for PID in $(lsof -ti "tcp:$PORT" -sTCP:LISTEN 2>/dev/null); do
    if ps -p "$PID" -o command= 2>/dev/null | grep -q "run.py"; then kill "$PID" 2>/dev/null && STOPPED=1; fi
  done
fi
if [ "$STOPPED" = 0 ] && command -v pgrep >/dev/null 2>&1; then     # 再不行，用程式名稱找
  for PID in $(pgrep -f "[r]un.py --port $PORT" 2>/dev/null); do kill "$PID" 2>/dev/null && STOPPED=1; done
fi
if [ "$STOPPED" = 1 ]; then printf '\n  Stopped.\n\n'; else printf '\n  It was not running.\n\n'; fi
sleep 2
