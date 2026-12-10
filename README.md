# OpenVAG

Open-source diagnostic interface and software for Volkswagen Group vehicles, built around an
ESP32-S3 adapter, a cross-platform desktop application and a local mobile browser UI.

The first target vehicle is a **2005 Volkswagen Golf V (1K / PQ35), 1.9 TDI BKC, 105 hp**.
The architecture is extensible to other PQ35/PQ46 and later MQB vehicles, but support is only
claimed where it has been verified.

> **Project site:** <https://leksarodic.github.io/openvag/> (source `docs/index.html`,
> deployed by `.github/workflows/pages.yml`).
>
> **Knowledge base:** <https://github.com/leksarodic/openvag/wiki> — a top-to-bottom explanation of
> the car, CAN, TP 2.0, KWP2000, adapter, firmware, USB, wireless, desktop and simulator.
>
> **Releases:** <https://github.com/leksarodic/openvag/releases> — firmware images and checksums.
>
> **Independent community project.** OpenVAG is not affiliated with, endorsed by, or supported by
> Volkswagen AG, any other Volkswagen Group brand, or Ross-Tech. "VCDS", "VAG-COM" and vehicle
> brand names are trademarks of their respective owners and are used only for descriptive purposes.

## Status

This repository is under active development. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for the
current implementation and verification matrix. **No real-vehicle testing has been performed yet.**
Simulator results are not a claim of vehicle compatibility.

## What is here

| Path | Contents |
|---|---|
| `hardware/kicad/` | KiCad 10 project: schematic, PCB, custom symbols, fabrication outputs generator |
| `hardware/manufacturing/` | Gerbers, drill, BOM, CPL, assembly/fabrication drawings, PDFs, 3D STEP, PCBWay package |
| `hardware/enclosure/` | OpenSCAD enclosure source, STL and STEP |
| `firmware/` | ESP-IDF 6.1 firmware for ESP32-S3 |
| `desktop/` | PySide6 diagnostic application |
| `simulator/` | VAG ECU simulator and adapter emulator |
| `docs/` | Architecture, protocols, hardware, manufacturing, testing, safety and research notes |
| `tests/` | Shared test configuration |
| `tools/` | Development and manufacturing helper scripts |

## Quick start (software only, no hardware)

```bash
# Desktop application
cd desktop
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m openvag_app --simulate

# Tests
pytest -q
```

The simulator starts in-process when `--simulate` is used, or can be run as a TCP service:

```bash
python -m simulator.vag_sim --tcp 127.0.0.1:5555
python -m openvag_app --tcp 127.0.0.1:5555
```

(The simulator does not emulate the Wi-Fi AP; the mobile page talks to real firmware.)

### Mobile browser (on the adapter's Wi-Fi)

The adapter runs its own WPA2 access point and serves a small mobile page from firmware:

1. Connect the phone to `OpenVAG-XXXX` (password `openvag-xxxx`, derived from the adapter serial;
   the last four serial characters replace `XXXX`).
2. Open `http://192.168.4.1`.
3. Enable active diagnostics explicitly, then scan, read fault codes or view live data.
4. Press **STOP** to abort and return to listen-only.

No app install and no cloud. Wi-Fi TX is capped at 8.5 dBm because the Rev A 300 mA LDO is below
the ESP32-S3 full-power peak; see [docs/wireless.md](docs/wireless.md) before relying on it.

## Hardware

| Fully assembled | Enclosure, open |
|---|---|
| ![OpenVAG in the enclosure](docs/images/openvag-assembled.png) | ![OpenVAG enclosure with the PCB](docs/images/openvag-enclosure.png) |

Both images are CAD renders, not photographs: the enclosure has not been printed yet. The board
render below is the real KiCad layout.

| Top 3D render | Bottom 3D render |
|---|---|
| ![PCB top](docs/images/openvag-pcb-top.png) | ![PCB bottom](docs/images/openvag-pcb-bottom.png) |

### Schematic

[Open the full schematic PDF](hardware/manufacturing/schematic/openvag-schematic.pdf) ·
[full schematic PNG](docs/images/openvag-schematic.png)

![Schematic detail: input protection and 5 V buck](docs/images/openvag-schematic-detail.png)

### Design and manufacturing files

- KiCad project: `hardware/kicad/`
- PCBWay upload package: `hardware/manufacturing/openvag-pcbway-upload.zip`
- Gerbers + drill: `hardware/manufacturing/openvag-gerbers.zip`
- 3D STEP: `hardware/manufacturing/3d/openvag.step`
- Enclosure STEP/STL: `hardware/enclosure/`
- BOM and CPL: `hardware/manufacturing/bom/`, `hardware/manufacturing/pick-and-place/`

## Screenshots

![OpenVAG overview](docs/images/openvag-ui-overview.png)

![OpenVAG live data](docs/images/openvag-ui-live.png)

![OpenVAG passive CAN monitor](docs/images/openvag-ui-can.png)

## Stickers and labels

Printable A4 sheets for enclosures, laptops and the OBD pigtail. Vector PDFs, print at 100 %:

- [Square logo stickers](docs/swag/openvag-square-stickers-a4.pdf) — 15 × 48 mm
- [Wordmark stickers](docs/swag/openvag-wordmark-stickers-a4.pdf) — banner + 18 small
- [Device and Wi-Fi labels](docs/swag/openvag-device-labels-a4.pdf) — write-in serial and credentials

![OpenVAG sticker sheet](docs/swag/preview-square.png)

Sources, print notes and the generator: [`docs/swag/`](docs/swag/README.md).

## Hardware in one paragraph

The adapter uses an **ESP32-S3-WROOM-1-N8R2** (8 MB flash, 2 MB PSRAM), native USB-C, the
ESP32-S3 TWAI controller and a **TJA1051T/3** automotive CAN transceiver on OBD pins 6/14 at
500 kbit/s. It deliberately does **not** fit a 120 Ω bus termination; the vehicle bus is already
terminated. A protected automotive buck (**LM5164-Q1**) and 3.3 V LDO (**TPS7B8233-Q1**) power the
board from OBD pin 16, with a diode-OR USB power path. The ESP32-S3 radio provides the mobile
access point; firmware caps Wi-Fi TX at 8.5 dBm to respect the 300 mA LDO rating. An optional **L9637D** K-line interface
(pin 7) is independently controllable. The PCB is a 4-layer design with ground/power planes,
ESD protection, test points and a hardware CAN silent-mode jumper.

**Do not connect this adapter to a vehicle until the bench-test checklist in
[docs/testing.md](docs/testing.md) has been completed.**

## Documentation

- [Releases and firmware images](https://github.com/leksarodic/openvag/releases)
- [Knowledge base (wiki)](https://github.com/leksarodic/openvag/wiki) — start here for an end-to-end
  walkthrough with byte-level traces
- [Architecture](docs/architecture.md)
- [Hardware overview](docs/hardware-overview.md)
- [Schematic explanation](docs/schematic-explanation.md)
- [Protocol architecture](docs/protocol-architecture.md)
- [Supported vehicles](docs/supported-vehicles.md)
- [Supported modules](docs/supported-modules.md)
- [Diagnostic functions](docs/diagnostic-functions.md)
- [Testing](docs/testing.md)
- [Wireless (Wi-Fi AP + BLE)](docs/wireless.md)
- [Safety](docs/safety.md)
- [Troubleshooting](docs/troubleshooting.md)
- [BOM](docs/bom.md)
- [PCB manufacturing](docs/pcb-manufacturing.md)
- [Assembly guide](docs/assembly-guide.md)
- [Firmware installation](docs/firmware-installation.md)
- [Desktop installation](docs/desktop-installation.md)
- [Design review](docs/design-review.md)
- [Emulator](docs/emulator.md)
- [ADR-0009: Wi-Fi AP + BLE](docs/adr/0009-wireless.md)
- [GitHub Pages site](docs/pages.md)
- [Open questions](docs/open-questions.md)
- [Compatibility matrix](docs/compatibility-matrix.md)
- [Research: existing open-source projects](docs/research/open-source-review.md)

## Licensing

- Firmware: GPL-3.0-or-later (`firmware/LICENSE`)
- Desktop software and simulator: GPL-3.0-or-later (`desktop/LICENSE`)
- Hardware design: CERN-OHL-S-2.0 (`LICENSE-HARDWARE`)
- Documentation: CC BY-SA 4.0 (`LICENSE-DOCS`)

Third-party components retain their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Safety-related changes
require bench evidence and an ADR. Never include proprietary VCDS files, manufacturer repair
data, immobilizer bypasses or ECU flash images in this project.
