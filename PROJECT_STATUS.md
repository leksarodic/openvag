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
- [x] Public repository, GitHub Pages site and a wiki knowledge base.
- [x] Wi-Fi SoftAP, embedded mobile browser UI and JSON HTTP API.
- [x] BLE GATT status/control service (status, emergency stop; active mode refused).
- [x] Wireless safety model, ADR-0009 and `docs/wireless.md`.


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
| Wi-Fi AP + mobile UI | Implemented, firmware builds | `firmware/components/webui/`, `docs/wireless.md` |
| BLE status/control | Implemented, firmware builds | `firmware/components/webui/ov_ble.c` |
| Wireless power budget | Calculated, **not bench tested**; TX capped at 8.5 dBm | `docs/hardware-overview.md` |
| CI | Added | `.github/workflows/ci.yml` |
| Site | Deployed | <https://leksarodic.github.io/openvag/> |
| Wiki | Deployed | <https://github.com/leksarodic/openvag/wiki> |
| Real vehicle | **Not tested** | — |
| Bench hardware | **Not tested** | — |

## Test results (2026-12-10)

- Firmware host tests: **all passed** (COBS/CRC/SHA, frame, KWP, ISO-TP, UDS, K-line, TP 2.0).
- Desktop tests: **23 passed** (frame, KWP, TP 2.0/ISO-TP segmentation, simulator scan/VIN/DTC/
  live data/timeout/status/disconnect).
- Firmware build: **success** with Wi-Fi + BLE, `openvag.bin` 0x103210 bytes (~1.01 MiB),
  19% free in the 1.25 MiB factory slot (partition table resized).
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
3. **Wireless bench validation (new, blocking for Wi-Fi claims):** measure the 3.3 V rail and
   reset behavior with the AP active at the 8.5 dBm cap, phone at 1 m and 5 m; check thermal rise;
   verify the mobile page scan/live/emergency-stop path on iOS Safari and Android Chrome; verify
   BLE status and that BLE refuses `active`.
4. **Decide the Rev B regulator:** replace the 300 mA TPS7B8233 with a 1 A+ 3.3 V automotive buck
   and add bulk capacitance before claiming full-power Wi-Fi or long range.
5. **Real-vehicle validation on the 2005 Golf V 1.9 TDI BKC:** gateway install list, VIN,
   module identification, DTCs, groups 001/003/004/010/011/013.
6. **Confirm BKC-specific measuring-block names/units** against observed values.
7. **Confirm DTC status bits and VAG-to-P-code mapping** for observed codes.
8. **Controlled-area network / EMC / transient tests** if the design is to be used beyond a
   personal prototype.
9. **Fix cosmetic silkscreen warnings** before a production run.
10. **Migrate the legacy TWAI driver** to `esp_twai` (ESP-IDF 6.1 deprecates the legacy API).
11. **Decide on TinyUSB/custom VID/PID** for a future hardware revision.
12. **Coding/adaptation** remains disabled until read/backup/restore and recovery are tested.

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

- The repository is public; wikis and Pages on private repositories would require a paid plan.
- No CAN-FD (ESP32-S3 TWAI is classical CAN only).
- Wi-Fi is range-limited and power-capped at 8.5 dBm; the 300 mA LDO is close to the estimated
  worst case and has not been characterized on hardware. No full-power Wi-Fi claim.
- The mobile page has no user accounts; anyone on the AP can enable active diagnostics.
- BLE supports status and emergency stop only; it cannot enable active mode and is not a
  diagnostic transport.
- OTA over Wi-Fi is not implemented; updates go over USB.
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
