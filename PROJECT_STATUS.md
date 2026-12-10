# Project Status

Last updated: 2026-12-10

## Verification vocabulary

| Label | Meaning |
|---|---|
| **Implemented** | Code/design exists and builds/plots. |
| **Unit tested** | Deterministic tests pass locally. |
| **Simulator tested** | Exercised against the OpenVAG simulator. |
| **Bench tested** | Exercised on real hardware, not a vehicle. |
| **Vehicle tested** | Exercised on the named real vehicle with results recorded. |
| **Not verified** | Implemented from secondary sources; no independent confirmation. |

## Completed tasks

- [x] Phase 1 research: PQ35 diagnostic architecture, OBD pinout, TP 2.0, KWP2000, module
      addressing, existing open-source projects and licenses.
- [x] Architecture, protocol stack, safety model, ADRs, open questions.
- [x] Licensing: GPL-3.0 firmware/desktop, CERN-OHL-S-2.0 hardware, CC BY-SA 4.0 docs.
- [x] Hardware component selection against downloaded datasheets.
- [x] KiCad 10 schematic, 4-layer PCB, ERC/DRC, routing, ground/power zones.
- [x] Manufacturing outputs: Gerbers, drill, BOM, CPL, assembly/fab PDFs, schematic PDF,
      STEP, renders, PCBWay ZIP.
- [x] Enclosure: OpenSCAD source + STEP/STL base/lid/assembly.
- [x] ESP-IDF firmware: TWAI CAN, VW TP 2.0, KWP2000, ISO-TP, UDS, K-line, USB framing,
      device info, OTA with SHA-256/rollback, emergency stop.
- [x] Firmware host unit tests.
- [x] Desktop application: connection, scan, VIN, modules, DTC read/clear, live data, graphs,
      recording, reports, session log, emergency stop, OTA UI.
- [x] Simulator: gateway, engine, ABS, cluster, central electronics, fault injection,
      transport fragmentation helpers.
- [x] Desktop + simulator automated tests.
- [x] Documentation set.
- [x] Pre-order design review (DR-001..DR-006) and fixes.
- [x] Bench bring-up tool and firmware status command.
- [x] GitHub Actions CI for host tests, desktop tests, site validation and ESP-IDF build.
- [x] Static project site (`docs/index.html`) and Pages deployment workflow.


## Current implementation status

| Subsystem | State | Evidence |
|---|---|---|
| Hardware schematic | Implemented, ERC run | `hardware/manufacturing/erc-report.txt` |
| PCB layout | Implemented, DRC run, routed | `hardware/manufacturing/drc-report.txt` |
| Manufacturing outputs | Implemented | `hardware/manufacturing/pcbway/` |
| Enclosure CAD | Implemented, not printed | `hardware/enclosure/` |
| Firmware build | Implemented | `firmware/releases/openvag-0.1.0.bin` |
| Firmware host tests | Unit tested | `firmware/test/test_main.c` |
| CAN/TWAI | Implemented | not bench tested |
| VW TP 2.0 | Unit + simulator tested | `firmware/test/test_main.c` |
| KWP2000 | Unit + simulator tested | firmware + desktop tests |
| ISO-TP | Unit tested | firmware + simulator tests |
| UDS | Unit tested | firmware tests |
| K-line | Implemented | not bench tested |
| Desktop app | Implemented, simulator tested | `desktop/tests/` |
| Emulator | Implemented, unit + simulator tested | `simulator/`, `docs/emulator.md` |
| Design review | Reviewed, fixes applied | `docs/design-review.md` |
| Bench tool | Implemented, simulator tested | `tools/bench_check.py` |
| CI | Added | `.github/workflows/ci.yml` |
| Site | Implemented; Pages blocked by private plan | `docs/index.html` |
| Real vehicle | **Not tested** | — |
| Bench hardware | **Not tested** | — |

## Test results (2026-12-10)

- Firmware host tests: **all passed** (COBS/CRC/SHA, frame, KWP, ISO-TP, UDS, K-line, TP 2.0).
- Desktop tests: **23 passed** (frame, KWP, TP 2.0/ISO-TP segmentation, simulator scan/VIN/DTC/
  live data/timeout/status/disconnect).
- Firmware build: **success**, `openvag.bin` 0x3b080 bytes (~242 KiB), 77% free in factory slot.
- Schematic ERC: **2 warnings, 0 errors** (SN74LVC1T45 DIR pin type).
- PCB DRC: **0 errors, 0 unconnected, 16 silkscreen warnings** (cosmetic).
- Routing: **0 unrouted**, 0 clearance violations on import.
- Bench: not performed.
- Real vehicle: not performed.

Full details: `docs/test-results.md`.

## Remaining work

1. **Order and assemble Rev A.** Inspect first article, X-ray ESP32/USB-C, check power rails.
2. **Bench validation:** power, reverse polarity, CAN listen-only/active/bus-off, K-line,
   USB on macOS/Windows/Linux, OTA power-cut, enclosure fit.
3. **Real-vehicle validation on the 2005 Golf V 1.9 TDI BKC:** gateway install list, VIN,
   module identification, DTCs, groups 001/003/004/010/011/013.
4. **Confirm BKC-specific measuring-block names/units** against observed values.
5. **Confirm DTC status bits and VAG-to-P-code mapping** for observed codes.
6. **Controlled-area network / EMC / transient tests** if the design is to be used beyond a
   personal prototype.
7. **Fix cosmetic silkscreen warnings** before a production run.
8. **Migrate the legacy TWAI driver** to `esp_twai` (ESP-IDF 6.1 deprecates the legacy API).
9. **Decide on TinyUSB/custom VID/PID** for a future hardware revision.
10. **Coding/adaptation** remains disabled until read/backup/restore and recovery are tested.

## Hardware verification status

| Item | Status |
|---|---|
| Datasheet pinouts checked | Yes (ESP32-S3-WROOM-1, TJA1051, LM5164, TPS7B8233, L9637D, USBLC6, DMPH6050SK3Q / SMCJ33CA) |
| Schematic ERC | 2 benign warnings |
| PCB DRC | 0 errors, 16 silk warnings |
| Power budget | Calculated; bench measurement required |
| Thermal | First-order; bench measurement required |
| CAN termination | None fitted by design |
| Reverse polarity / load dump | Protected, **not validated** |
| ESD | Protection fitted, **not validated** |
| Enclosure fit | CAD generated, not printed |

## Known limitations

- GitHub Pages cannot be enabled for this private repository on the current plan; the site and
  workflow are ready. Make the repository public or use a plan that supports private Pages.

- No CAN-FD (ESP32-S3 TWAI is classical CAN only).
- Wi-Fi/BLE disabled; 3.3 V LDO budget is for wired USB.
- TP 2.0 is community-reverse-engineered; timing and install-list layout are assumptions.
- K-line is implemented but not bench-tested; the Golf V primary path is CAN.
- The desktop vehicle database is small and marks unverified entries; raw responses are retained.
- Coding, adaptation, basic settings and output tests are disabled.
- No ECU flashing, immobilizer, key programming or security-access bypass.
- U4 3D model is a SOIC-8 placeholder; the footprint/pads are correct.
- No ISO 7637-2/16750/10605/EMC compliance claim.

## Next concrete development tasks

1. `idf.py build` and archive the binary + build log.
2. Order the PCBWay package; assemble one board.
3. Run the bench checklist in `docs/testing.md`; record results in `docs/test-results.md`.
4. Capture a real TP 2.0 trace from the Golf V in listen-only mode.
5. Add the confirmed BKC definitions to the vehicle database and mark them `verified-vehicle`.
6. Update `docs/compatibility-matrix.md` only after the vehicle session is recorded.
