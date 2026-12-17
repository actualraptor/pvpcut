#!/usr/bin/env sh
# pvpcut launcher for Linux/macOS (source code): makes .venv with numpy on first run, then starts pvpcut.
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv || { echo "Need Python 3.10+ with venv:  sudo apt install python3 python3-venv"; exit 1; }
  .venv/bin/pip install -q numpy || exit 1
  .venv/bin/pip install -q pywebview 2>/dev/null || true   # optional: own window instead of the browser
fi
exec .venv/bin/python -m pvpcut "$@"
