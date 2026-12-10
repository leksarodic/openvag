# Changelog

## Unreleased — Rev A pre-order review

- Fixed U4 LDO enable pull-up: R10 now goes to 5V_SYS, not 3V3; PCB rerouted and DRC-clean.
- Replaced Q1 with a -60 V AEC-Q101 P-MOSFET for margin above the TVS clamp.
- Replaced D1 with a bidirectional SMCJ33CA to avoid reverse-battery conduction.
- Added `GET_STATUS` with VBAT/PGOOD/CAN/heap/reset diagnostics.
- Added `tools/bench_check.py` and GitHub Actions CI.
- Added design review and refreshed manufacturing outputs.
- Rebuilt the simulator around a virtual CAN bus and real TP 2.0 client/server framing;
  added 13 PQ35 modules, sessions, NRCs, DTC clear and fault injection.

## 0.1.0 — 2026-12-08

Initial engineering release.

### Hardware

- ESP32-S3-WROOM-1-N8R2 adapter, 120 × 80 mm 4-layer PCB.
- TJA1051T/3 CAN transceiver, 500 kbit/s, no bus termination, silent-mode jumper.
- LM5164-Q1 5.2 V buck and TPS7B8233-Q1 3.3 V LDO, OBD/USB diode ORing.
- Reverse-polarity P-FET, TVS, PTC, ESD protection.
- L9637D K-line interface with 5 V level shifting.
- USB-C, status LEDs, reset/boot buttons, test points, mounting holes.
- KiCad 10 project, ERC/DRC reports, Gerbers, drill, BOM, CPL, assembly/fab PDFs, STEP.
- OpenSCAD and STEP/STL enclosure.

### Firmware

- ESP-IDF 6.1 firmware for ESP32-S3.
- CAN/TWAI management, listen-only default, active mode, filters, bus-off recovery.
- VW TP 2.0 transport with channel setup, parameters, sequencing, ACKs, keep-alive.
- KWP2000 builders/parsers, DTC, measuring blocks, identification.
- ISO-TP and UDS layers.
- K-line 5-baud init and KWP framing.
- COBS/CRC32 USB protocol, device info, OTA with SHA-256 and rollback, emergency stop.
- Host unit tests.

### Desktop

- PySide6 application with adapter connection, vehicle scan, module table, VIN, DTC read/clear,
  live data graphs, recording, CSV/JSON/HTML reports, session log, emergency stop, OTA UI.
- Python simulator with engine, ABS, cluster, central electronics and gateway; fault injection.
- 23 automated tests.

### Documentation

- Architecture, protocol, hardware, schematic, manufacturing, assembly, testing, safety,
  compatibility, troubleshooting, research review and ADRs.
