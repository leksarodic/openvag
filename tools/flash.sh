#!/usr/bin/env bash
# Build and flash the OpenVAG firmware. Requires IDF_PATH.
set -euo pipefail
cd "$(dirname "$0")/../firmware"
if [ -z "${IDF_PATH:-}" ]; then
  echo "IDF_PATH is not set. Run: . /path/to/esp-idf/export.sh" >&2
  exit 1
fi
. "$IDF_PATH/export.sh" >/dev/null
idf.py set-target esp32s3
idf.py build
if [ "${1:-}" != "" ]; then
  idf.py -p "$1" flash
fi
