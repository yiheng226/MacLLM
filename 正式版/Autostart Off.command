#!/bin/bash
# 點兩下：關掉開機自動啟動，並停止背景執行的那一個。之後要用就點 Start。
cd "$(dirname "$0")" || exit 1
LABEL="local.manual-assistant"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
printf '\n  Manual Assistant\n  ----------------\n'
if [ -f "$PLIST" ] || launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; then
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null
  rm -f "$PLIST"
  printf '\n  Autostart is off and the background assistant has stopped.\n  To use it, double-click Start.\n\n'
else
  printf '\n  Autostart was already off.\n\n'
fi
read -r -p "  Press Return to close. " _
