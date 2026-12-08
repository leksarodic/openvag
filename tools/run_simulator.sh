#!/usr/bin/env bash
# Run the standalone simulator.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ ! -d desktop/.venv ]; then
  echo "Create desktop/.venv first (see docs/desktop-installation.md)" >&2
  exit 1
fi
. desktop/.venv/bin/activate
exec python -m simulator.vag_sim --tcp 127.0.0.1:5555 "$@"
