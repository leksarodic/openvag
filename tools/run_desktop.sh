#!/usr/bin/env bash
# Run the desktop application with the built-in simulator.
set -euo pipefail
cd "$(dirname "$0")/../desktop"
if [ ! -d .venv ]; then
  python3 -m venv .venv
  . .venv/bin/activate
  pip install -r requirements.txt
else
  . .venv/bin/activate
fi
python -m openvag_app --simulate
