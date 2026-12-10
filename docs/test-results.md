# Test Results

Date: 2026-12-10. Host: macOS 27.2.1, arm64, KiCad 10.0.8, ESP-IDF 6.1.1, Python 3.13.

## 1. Firmware host tests

Command: see `docs/testing.md` section 2.

Result: **all firmware host tests passed**.

Covered: COBS, CRC-32, SHA-256, frame codec, KWP, ISO-TP, UDS, K-line, TP 2.0 replay including
two requests with continuing sequence numbers and the 26-byte measuring-block response.

## 2. Desktop tests

Command: `cd desktop && python -m pytest -q`

Result: **23 passed**.

Covered: frame codec, KWP, report parsing, TP 2.0/ISO-TP segmentation, TP 2.0 channel
setup/multi-frame/NRC/timeout/malformed faults, simulator end-to-end scan (13 modules), VIN,
DTC read/clear, live data, status parsing and disconnect detection.

## 3. Firmware build

Command: `cd firmware && idf.py build`

Result: **success**, firmware 0.2.1 with Wi-Fi SoftAP + BLE. `openvag.bin` size **0x1063d0**
bytes (~1.07 MiB), smallest app partition 1.25 MiB, **18% free**. No compiler errors. The build
uses the legacy TWAI driver with the deprecation warning suppressed; migration to `esp_twai` is a
future task. The partition table was resized (factory 1.25 MiB, two 1.8125 MiB OTA slots) when the
radio stack was added; see `docs/firmware-installation.md`.

## 3a. Mobile / wireless checks

- Embedded page: HTML parsed and the inline JavaScript passes `node --check`.
- HTTP/JSON API: compiled and linked into the image; **not exercised on hardware**.
- Wi-Fi AP, BLE GATT, browser fetch, iOS Safari / Android Chrome: **not tested**. No radio has
  been powered on a Rev A board.
- 3.3 V rail with the AP active at the 8.5 dBm cap: **not measured**. This is a blocking bench
  item before claiming Wi-Fi support.

## 4. Schematic ERC

Command: `kicad-cli sch erc ...`

Result: **2 warnings, 0 errors**.

Both warnings are `pin_to_pin` on the SN74LVC1T45 DIR pins tied to 3V3/GND. The symbol declares
DIR as bidirectional; it is an input on the real part. This is a symbol-library issue, not an
electrical fault. Report: `hardware/manufacturing/erc-report.txt`.

## 5. PCB DRC

Command: `kicad-cli pcb drc ...`

Result: **0 errors, 0 unconnected items, 16 silkscreen warnings**.

- 8 silkscreen overlaps (reference/value text),
- 5 silkscreen clipped by solder mask,
- 3 silkscreen clipped by board edge.

These are cosmetic and documented in `docs/pcb-manufacturing.md`. Report:
`hardware/manufacturing/drc-report.txt`.

## 6. Routing

Freerouting 2.6.0, 4 layers, 2 passes + optimization:

- 0 unrouted connections,
- 0 clearance violations at import,
- 3,773 mm trace length, 144 vias (reported by the router),
- final board connectivity: 0 unconnected.

## 7. Bench tool — simulator smoke test

Command:

```bash
python -m simulator.vag_sim --tcp 127.0.0.1:5566 --no-events
python tools/bench_check.py --tcp 127.0.0.1:5566 --active --can-id 0x123 --can-data 0102 --scan
```

Result: **9 checks passed**: device info, listen-only default, PGOOD, VBAT sense, CAN controller,
heap, explicit active mode, CAN transmit result, return to listen-only. The optional scan returned
the simulator VIN and **13 modules** through the virtual TP 2.0/CAN path. This is a simulator
result, not a hardware result.

## 8. Manufacturing outputs

Generated and inspected:

- Gerbers (12 files + job file),
- Excellon PTH/NPTH drill + maps + report,
- BOM (47 fitted groups; 5 DNP),
- CPL (87 top-side placements),
- assembly top/bottom, fabrication and layout PDFs,
- schematic PDF,
- STEP model (4.7 MB) and top/bottom renders,
- PCBWay upload ZIP.

**Not yet done:** physical first-article inspection, X-ray, impedance measurement, assembly.

## 9. Bench tests

**Not performed.** No assembled board exists yet.

## 10. Real-vehicle tests

**Not performed.** No connection to a vehicle has been made. The compatibility matrix therefore
does not claim vehicle-tested status for any function.

## 11. Known test gaps

- No logic-analyzer capture of the real TP 2.0 timing.
- No CAN eye diagram or EMC scan.
- No load-dump/reverse-battery test on hardware.
- No OTA power-cut test on hardware.
- No Windows or Linux desktop run in this session (macOS only).
- The simulator is synthetic; it cannot prove real ECU behaviour.
- The bench tool has been run only against the simulator; it has not been run on the assembled
  Rev A board.
- No mobile-browser run against real firmware, no Wi-Fi range/current measurement, no BLE client
  test, no coexistence or thermal test with the radio active.

## 12. Reproduction

All commands are in `docs/testing.md`. The generated reports are committed under
`hardware/manufacturing/`. If you change the schematic or PCB, regenerate and update this file;
do not copy old results forward.
