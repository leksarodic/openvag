# Research: Existing Open-Source Projects

Date: 2026-12-08. Repositories were cloned at their default branch and inspected locally.
Licenses were checked from the repository files and the GitHub API.

## 1. Summary

| Project | License | Useful for | Reuse decision |
|---|---|---|---|
| `muki01/VAG_KW1281` | GPL-3.0 | ESP32 K-line timing, KW1281 frame shape, simulator ideas | Concepts only; no code copied. GPL-3.0 is compatible with this project's GPL-3.0 firmware. |
| `rigred/VAGDIAG` | No clear license (`NOASSERTION`; LICENSE contains a placeholder "[insert standard GPLv2+ here]") | TP 2.0 state machine, KWP service tables, DTC group notes | **No code or tables copied.** The license is not legally usable as-is. |
| `yonghan/Vaw-diagnosis-` | No license file | Python TP 2.0/ISO-TP structure, simulator idea | **No reuse.** No license means all rights reserved by default. |
| `bri3d/mcd-diag-rs` | BSD-3-Clause (code) | MCD database format research, diagnostic GUI architecture | Code license permits reuse with attribution, but the MCD databases are proprietary VW data. **No code or data copied.** |

All protocol code in OpenVAG was written from public standards and community protocol
descriptions, primarily:

- ISO 11898-1 (CAN data link layer)
- ISO 15765-2 (ISO-TP)
- ISO 14229 (UDS)
- ISO 14230-3 (KWP2000)
- ISO 9141-2 (K-line)
- The community TP 2.0 description at `https://jazdw.net/tp20` (Jared Wiltshire), used as a
  protocol reference, not copied as code.

## 2. `muki01/VAG_KW1281`

- ESP32/Arduino implementation of KW1281 on K-line, with a simulator and a code table.
- Strong points: real 5-baud init timing, complement-byte handling, practical ESP32 UART setup,
  simulator that can answer without a car.
- Weak points: Arduino-only, blocking delays, no CAN, no TP 2.0, no automated tests, little
  protection against bus faults.
- License: GPL-3.0. Compatible with OpenVAG's GPL-3.0 firmware if code were copied. We did not copy
  it; the K-line component is a new implementation with a different, non-blocking state machine.
- Attribution: `THIRD_PARTY_NOTICES.md` records the project as a reference.

## 3. `rigred/VAGDIAG`

- Python TP 2.0 implementation over SocketCAN, KWP2000 service layer, DTC helpers, block decoding.
- Strong points: complete TP 2.0 channel setup/parameters/ACK flow; useful confirmation of CAN IDs
  and frame layouts; KWP service naming.
- Weak points: no clear license (the LICENSE file is a placeholder), limited tests, Python timing
  not suitable for firmware, DTC descriptions partially derived from proprietary label data.
- Decision: **reference only**. The TP 2.0 implementation in OpenVAG follows the public protocol
  description and was independently written and tested. No code, tables or comments were copied.

## 4. `yonghan/Vaw-diagnosis-`

- Python package with `tp20.py`, `isotp.py`, `uds.py`, simulator and CLI.
- Strong points: clean layering, a simulator that models TP 2.0 fragmentation, useful test ideas.
- Weak points: no license file at all; no real-vehicle evidence in the repository; small test
  suite; dependencies and code quality vary.
- Decision: **no reuse**. The architecture (separate tp20/isotp/uds modules) is a natural layering
  also used by ISO standards; OpenVAG's implementation is independent.

## 5. `bri3d/mcd-diag-rs`

- Rust tools for VW MCD databases, including extraction and a GUI.
- Strong points: demonstrates how MCD data is structured and how measuring values can be decoded
  from proprietary databases; good Rust project layout.
- Weak points: depends on MCD databases that are proprietary Volkswagen data; cannot be
  redistributed; the tool is not a diagnostic adapter firmware.
- License: BSD-3-Clause for the code. The data is not covered by that license.
- Decision: **no code or data copied**. OpenVAG does not read or ship MCD files. The vehicle
  database is a hand-curated JSON file with per-entry sources and verification levels.

## 6. Other references

- Ross-Tech CAN interface pages: used to confirm that Golf V (1K) requires CAN diagnostics and
  that the Micro-CAN is not backwards compatible with K-line cars. No proprietary software or
  label files were used.
- VCDS.de wiki (German): used to confirm OBD pin functions and the historical K-line/CAN
  transition. Facts only.
- `jazdw.net/tp20`: the clearest public description of TP 2.0. Used as a protocol reference.
- Open-Vehicle-Monitoring-System 3 `VW-TP-2.0.txt`: a copy of the same community description.
- Public forum captures of TP 2.0 traffic: used to confirm CAN IDs and the 0x740/0x300 example.
  Forum content is not copied into the repository.

## 7. What was deliberately not reused

- Proprietary VCDS software, label files (`.lbl`), MCD databases, firmware or encrypted data.
- VW workshop manuals, wiring diagrams or repair data (copyrighted).
- Any code from projects without a clear license.
- Security-access algorithms, immobilizer data, key programming or ECU flash images.

## 8. Attribution policy

Every third-party component used as a build dependency (ESP-IDF, PySide6, pyqtgraph, pyserial,
etc.) is listed in `THIRD_PARTY_NOTICES.md` with its license. Reference-only projects are listed
there too, clearly marked "reference only, no code included".
