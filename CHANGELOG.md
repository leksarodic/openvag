# Changelog

## 0.2.1 — 2026-12-10

Light UI refresh; no protocol or diagnostic behaviour changes.

### Changed

- Project site and embedded device UI rewritten in a light, system-font design.
- Device UI: status-first mode card, equal-height mode/CAN/STOP pills, accessible
  Scan / Faults / Live tabs, inline empty and error states, light chart.
- Removed the embedded Archivo font and its firmware route; the page uses the system UI font and no
  external assets.
- Rebuilt firmware image; host and desktop tests remain green.

## 0.2.0 — 2026-12-10

Wi-Fi, mobile browser UI and BLE, plus the pre-order design-review fixes.

### Added

- Wi-Fi SoftAP (WPA2, `OpenVAG-XXXX`), embedded mobile page and JSON API: status, explicit mode
  switch, 13-module scan, VIN, DTC read/clear, live data and emergency stop.
- BLE GATT status/control service. BLE cannot enable active diagnostics.
- Physical BOOT-button gate for fault-code clear over Wi-Fi.
- `docs/wireless.md`, ADR-0009, the wiki knowledge base and printable A4 sticker sheets.
- VBAT/PGOOD/BOOT status moved into `device_info`; `GET_STATUS` reports them.
- GitHub Actions CI (host, desktop, site, mobile page, firmware) and Pages deployment.

### Changed

- Partition table: factory 1.25 MiB, two 1.8125 MiB OTA slots; image ~1.01 MiB.
- Wi-Fi TX capped at 8.5 dBm for the Rev A 300 mA 3.3 V LDO.
- USB diagnostic commands and HTTP share a bus lock; emergency stop bypasses it.
- Simulator rebuilt on a virtual CAN bus with real TP 2.0 framing and 13 modules.

### Fixed

- U4 LDO enable pull-up: R10 now goes to 5V_SYS, not 3V3; PCB rerouted and DRC-clean.
- Q1 replaced with a -60 V AEC-Q101 P-MOSFET for margin above the TVS clamp.
- D1 replaced with a bidirectional SMCJ33CA to avoid reverse-battery conduction.

### Known limitations

- No bench or vehicle testing; the Wi-Fi current estimate is not characterized.
- The AP password is derived from the broadcast SSID and is not a secret.
- Coding, adaptation, output tests, flashing, immobilizer and security access are out of scope.
- OTA is USB-only.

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
