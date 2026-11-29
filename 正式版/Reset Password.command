#!/bin/bash
# 點兩下：在這台 Mac 上重設某個帳號的密碼（管理員忘記密碼時用）。其他帳號、文件、對話都不動。
cd "$(dirname "$0")" || exit 1
printf '\n  Manual Assistant: reset a password\n  ----------------------------------\n'
printf '  Use this when someone (for example the only administrator) has forgotten their password.\n'
PY=.venv/bin/python; [ -x "$PY" ] || PY=python3
if [ ! -f data/app.db ]; then
  printf '\n  The assistant has not been set up yet. Double-click Start first.\n\n'
else
  "$PY" -m app.reset_password
fi
printf '\n'; read -r -p "  Press Return to close. " _
