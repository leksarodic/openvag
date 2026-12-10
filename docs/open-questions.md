# Open Questions and Assumptions

Each item has an owner, a way to resolve it, and the safest fallback used until then.

| # | Question | Current assumption / fallback | How to resolve |
|---|---|---|---|
| 1 | Does this 2005 BKC have K-line populated at OBD pin 7, and does the engine answer on it? | Assume pin 7 may be present; primary path is CAN. K-line is optional and independently switchable. | Measure pin 7 with ignition on; attempt 5-baud init in listen-only-safe bench setup; record result. |
| 2 | Exact gateway installation-list (`1A 9F`) response layout on J533 | Parse 4-byte records; validate length; fall back to probing known addresses. | Capture the response on the car; compare with the module table. |
| 3 | Exact BKC measuring-block fields and units | Use community group table; always show the ECU formula byte and raw a/b. | Log groups 001/003/004/010/011/013 at idle and during a drive; compare with VCDS/physical values. |
| 4 | DTC status-bit semantics | Show raw status plus a conservative bit decode. | Induce/observe a known fault, compare with VCDS status text. |
| 5 | VAG DTC 16-bit to P-code mapping | Display raw VAG code; description only if sourced. | Build a sourced mapping table for codes observed on the target car. |
| 6 | Is OBD pin 1 ignition-switched on this car? | Used only for an optional ignition-sense input; firmware does not depend on it. | Measure pin 1 with ignition off/on. |
| 7 | Does module 25 answer identification without security access? | Probe `1A 9B` only; skip on refusal. | Test on the car; record. |
| 8 | TP 2.0 timing tolerance of the J533 and engine ECU | Propose T1=100 ms, T3=5 ms, block size 15; use module's negotiated values. | Capture with a CAN analyzer; adjust only with evidence. |
| 9 | KWP2000 session byte for all PQ35 modules (`10 89`) | Use 0x89; if rejected, report NRC and do not guess. | Test each module; record accepted session. |
| 10 | Whether the engine supports `1A 90` VIN | Try cluster first; engine fallback. | Test. |
| 11 | USB VID/PID for production | Rev A uses the ESP32-S3 USB Serial/JTAG (Espressif VID/PID) and identifies the adapter by protocol handshake. | For a custom VID/PID, move to TinyUSB descriptors or obtain an allocation; keep the protocol transport-agnostic. |
| 12 | Enclosure fit and connector orientation | First 3D print is a fit check, not a production enclosure. | Print, assemble, adjust. |
| 13 | Thermal behaviour at 85 °C ambient | First-order calculation only. | Bench soak test in a chamber or with a heat gun, measure LDO/buck temperatures. |
| 14 | Load-dump/transient immunity | Protected but not validated. | ISO 7637-2 test at an accredited lab before any compliance claim. |
| 15 | CAN stub length and optional common-mode choke | Default 0 Ω bypass, no CMC; short stubs. | Signal-integrity test with and without CMC; document eye diagram. |
| 16 | Windows driver behaviour for USB Serial/JTAG | The CDC interface is class-compatible; Windows 10/11 should bind usbser.sys automatically. | Test on Windows 10 and 11; provide a .inf only if needed. |
| 17 | macOS serial device naming and permissions | `/dev/cu.usbmodem*`, no driver needed. | Test on macOS 13–15 and Apple Silicon. |
| 18 | OTA rollback behaviour on power loss | ESP-IDF OTA rollback with two slots; verify on bench. | Cut power at 25/50/75 % of an update; confirm previous app boots. |
| 19 | Whether the 3.3 V LDO can supply the Wi-Fi AP at the 8.5 dBm cap | Estimated ~240 mA worst case vs 300 mA rating; not measured. | Bench current probe and scope TP3 with a phone connected; replace U4 with a 1 A+ buck if it sags. |
| 20 | Legal status of the chosen open-source licenses | GPL-3.0 firmware/desktop, CERN-OHL-S-2.0 hardware, CC BY-SA 4.0 docs. | Legal review before a 1.0 release. |

## Deliberate non-goals

- ECU flashing, immobilizer/key programming, security-access bypass.
- CAN-FD, LIN, FlexRay, Ethernet.
- Cloud services, accounts, telemetry.
- Windows-only or macOS-only behavior.
- Claiming ISO 7637-2 / ISO 16750 / ISO 10605 compliance without test reports.
