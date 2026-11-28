#!/bin/bash
# 點兩下：開機登入後自動在背景啟動（不開視窗）；當掉會自己重新啟動。網址固定 http://127.0.0.1:8000
cd "$(dirname "$0")" || exit 1
DIR="$(pwd)"
LABEL="local.manual-assistant"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
printf '\n  Manual Assistant\n  ----------------\n'
end() { printf '\n  %s\n\n' "$1"; read -r -p "  Press Return to close. " _; exit "${2:-0}"; }

[ -x .venv/bin/python ] || end "Double-click Start once first (it sets things up), then double-click Autostart On again." 1
# 已經用視窗開著的先停掉，免得兩個搶同一個網址
[ -f data/app.pid ] && kill "$(cat data/app.pid)" 2>/dev/null; rm -f data/app.pid
for PID in $(lsof -ti tcp:8000 -sTCP:LISTEN 2>/dev/null); do ps -p "$PID" -o command= | grep -q "run.py" && kill "$PID" 2>/dev/null; done
sleep 1
mkdir -p "$HOME/Library/LaunchAgents" data
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array>
    <string>$DIR/.venv/bin/python</string><string>run.py</string><string>--port</string><string>8000</string><string>--no-browser</string>
  </array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>StandardOutPath</key><string>$DIR/data/autostart.log</string>
  <key>StandardErrorPath</key><string>$DIR/data/autostart.log</string>
</dict></plist>
PL
launchctl bootstrap "gui/$(id -u)" "$PLIST" || end "Could not turn on autostart." 1
for _ in $(seq 1 20); do curl -s -o /dev/null --max-time 2 http://127.0.0.1:8000/api/me && break; sleep 1; done
if curl -s -o /dev/null --max-time 2 http://127.0.0.1:8000/api/me; then
  end "Autostart is on. The assistant now runs in the background at http://127.0.0.1:8000 and starts by itself after you log in. To turn it off, double-click Autostart Off."
else
  end "Autostart is on, but the assistant did not answer yet. Check data/autostart.log for the reason." 1
fi
