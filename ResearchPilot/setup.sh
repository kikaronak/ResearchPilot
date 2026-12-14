#!/usr/bin/env bash
# Linux/macOS equivalent of setup.bat
set -e; cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Python 3.10+ required"; exit 1; }
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install --disable-pip-version-check -q -r requirements.txt
python scripts/setup.py "$@"
