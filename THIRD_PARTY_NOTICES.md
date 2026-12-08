# Third-Party Notices

OpenVAG is an independent community project. This file records third-party software, libraries,
reference projects and design tools. It is not legal advice.

## Build and runtime dependencies

| Component | License | Use |
|---|---|---|
| ESP-IDF 6.1 | Apache-2.0 | ESP32-S3 firmware framework |
| ESP-IDF `usb_serial_jtag`, `driver/twai`, `app_update`, `nvs_flash` | Apache-2.0 | firmware components |
| PySide6 / Qt 6 | LGPL-3.0 (or GPL-3.0 / commercial) | desktop UI |
| pyqtgraph | MIT | live plotting |
| pyserial | BSD-3-Clause | serial transport |
| NumPy | BSD-3-Clause | numeric arrays |
| pytest / pytest-qt | MIT | tests |
| build123d / OpenCASCADE | Apache-2.0 / LGPL-2.1 with exception | enclosure CAD |
| KiCad 10 | GPL-3.0 | EDA tool |
| KiCad symbol/footprint libraries | CC-BY-SA 4.0 with library exception | schematic symbols and footprints |
| Freerouting 2.6 | Apache-2.0 | initial PCB routing (tool, not included) |

The KiCad libraries are used under their design-use exception. Modifications to local footprints
are documented in the repository.

## Reference projects (no code copied)

| Project | License | How it was used |
|---|---|---|
| `muki01/VAG_KW1281` | GPL-3.0 | Protocol/timing reference for K-line; no code copied |
| `rigred/VAGDIAG` | No clear license (placeholder text) | TP 2.0/KWP reference; no code or tables copied |
| `yonghan/Vaw-diagnosis-` | No license file | Architecture reference; no code copied |
| `bri3d/mcd-diag-rs` | BSD-3-Clause (code); MCD data proprietary | Format/architecture reference; no code or data copied |

Protocol understanding also draws on public standards (ISO 11898-1, ISO 15765-2, ISO 14229,
ISO 14230-3, ISO 9141-2) and the community TP 2.0 description at `jazdw.net/tp20`.

## Prohibited material

No proprietary VCDS software, label files, MCD databases, manufacturer repair data, ECU flash
images, immobilizer data or security-access algorithms are included. Vehicle brand names are
trademarks of their owners and are used only descriptively.
