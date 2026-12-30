#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export PYTHONUTF8=1
if [ -n "${GUANLAN_PYTHON:-}" ];then
  exec "$GUANLAN_PYTHON" server.py "$@"
fi
if ! .venv/bin/python -m pip --version >/dev/null 2>&1;then python3 -m venv .venv;fi
if ! cmp -s requirements.txt .venv/installed.txt;then
  .venv/bin/python -m pip install -r requirements.txt
  cp requirements.txt .venv/installed.txt
fi
exec .venv/bin/python server.py "$@"
