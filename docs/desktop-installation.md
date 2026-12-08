# Desktop Installation

## 1. Requirements

- Python 3.11–3.13 (tested with 3.13)
- macOS, Windows 10/11 or Linux
- USB-C cable (data, not charge-only), or the built-in simulator

## 2. Install

```bash
cd desktop
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` installs PySide6, pyqtgraph, pyserial, numpy and pytest.

## 3. Run

```bash
# Built-in simulator, no hardware
python -m openvag_app --simulate

# External simulator or a TCP adapter bridge
python -m openvag_app --tcp 127.0.0.1:5555

# USB serial adapter
python -m openvag_app --serial /dev/cu.usbmodem1234

# Choose in the connection dialog
python -m openvag_app
```

On Windows use `--serial COM7`. On Linux use `/dev/ttyACM0` and ensure your user is in the
`dialout` group.

The application starts with **no vehicle communication**. The adapter firmware boots in CAN
listen-only mode. Click **Scan vehicle (transmits on CAN)** and confirm the read-only scan dialog.

## 4. Simulator

The simulator is a separate package at the repository root:

```bash
python -m simulator.vag_sim --tcp 127.0.0.1:5555
```

Options:

- `--mode drive` changes RPM, boost, MAF and speed;
- `--timeout-module 0x01` makes the engine time out;
- `--malformed-module 0x03` returns a malformed DTC response;
- `--disconnect-after 20` drops the connection after 20 frames;
- `--no-events` disables periodic CAN frames.

The simulator speaks the same COBS/CRC frame protocol as the firmware and emulates TP 2.0
fragmentation internally. It is not a vehicle and its values are synthetic.

## 5. Tests

```bash
cd desktop
python -m pytest -q
```

The test suite covers the frame codec, KWP builders/parsers, TP 2.0 and ISO-TP segmentation,
the simulator end-to-end scan, VIN, DTC read/clear, live data, timeout faults, and reports.

## 6. OS notes

### macOS

- No driver needed; the adapter appears as `/dev/cu.usbmodem*`.
- If the port is busy, close `idf.py monitor` or any serial terminal.
- Apple Silicon and Intel are both supported by PySide6.

### Windows

- Windows 10/11 binds the class-compatible CDC driver automatically.
- If a yellow unknown device appears, install the Espressif USB Serial/JTAG driver or use a
  different USB cable. This is a USB enumeration issue, not an OpenVAG protocol issue.
- COM port numbers change; select the port in the connection dialog.

### Linux

- Add your user to `dialout`: `sudo usermod -aG dialout $USER`, then log out/in.
- If ModemManager grabs the port, add a udev rule or stop ModemManager for the session.

## 7. Session data

Logs are written to `~/.openvag/sessions/<timestamp>/`:

- `session.json` — metadata and adapter identity;
- `events.jsonl` — requests, responses, safety events;
- `scan.json` — last scan report when saved;
- exported CSV/HTML/JSON files.

The application is offline by default and never uploads logs.

## 8. Packaging (future)

The current release runs from Python. A later release will provide PyInstaller bundles for
Windows and macOS. The code has no cloud dependency and no dynamic plugin downloads.
