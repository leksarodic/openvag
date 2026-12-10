#!/usr/bin/env bash
# Run the deterministic software checks and, if KiCad is available, ERC/DRC.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "== firmware host tests =="
cd "$ROOT/firmware"
clang -std=c11 -Wall -Wextra -Werror \
  -Icomponents/usb_protocol/include -Icomponents/tp20/include \
  -Icomponents/isotp/include -Icomponents/kwp/include \
  -Icomponents/uds/include -Icomponents/kline/include \
  test/test_main.c components/usb_protocol/ov_frame.c \
  components/usb_protocol/ov_sha256.c components/tp20/ov_tp20.c \
  components/isotp/ov_isotp.c components/kwp/ov_kwp.c \
  components/uds/ov_uds.c components/kline/ov_kline.c \
  -o /tmp/openvag_host_tests -lm
/tmp/openvag_host_tests

echo "== docs site =="
cd "$ROOT"
python3 tools/check_site.py

echo "== desktop tests =="
cd "$ROOT/desktop"
if [ -n "${OPENVAG_PYTHON:-}" ]; then PY="$OPENVAG_PYTHON"; elif [ -x .venv/bin/python ]; then PY=.venv/bin/python; else PY=python3; fi
"$PY" -m pytest -q

KICAD_CLI="${KICAD_CLI:-$HOME/Applications/KiCad.app/Contents/MacOS/kicad-cli}"
if [ -x "$KICAD_CLI" ]; then
  echo "== ERC =="
  cd "$ROOT/hardware/kicad"
  "$KICAD_CLI" sch erc --output ../manufacturing/erc-report.txt --severity-all openvag.kicad_sch
  echo "== DRC =="
  "$KICAD_CLI" pcb drc --output ../manufacturing/drc-report.txt --severity-all openvag.kicad_pcb
else
  echo "KiCad CLI not found; skipping ERC/DRC"
fi
