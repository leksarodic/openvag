# OpenVAG Desktop

PySide6 diagnostic application for the OpenVAG adapter and simulator.

## Layout

```
openvag_app/
  __main__.py          CLI entry point (--simulate, --tcp, --serial)
  ui/                  main window (overview, DTC, live data, CAN monitor, log), dialogs
  core/                frame codec, adapter client, models
  adapters/            serial and TCP transports
  protocols/           KWP2000 builders/parsers
  diagnostics/         scan, DTC, live data
  vehicle_data/        module, measuring-block and DTC JSON databases
  reports/             JSON/CSV/HTML exporters
  storage/             append-only local session log
tests/                 pytest suite (frame, KWP, simulator, reports)
```

## Run

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m openvag_app --simulate
```

Or connect to hardware:

```bash
python -m openvag_app --serial /dev/cu.usbmodem*
```

## Tests

```bash
python -m pytest -q
```

Current status: 18 passed. The simulator tests cover end-to-end scan, VIN, DTC read/clear,
live data and timeout faults.

## Safety

- The UI starts with no vehicle communication.
- **Scan vehicle** transmits read-only requests on CAN; it asks for confirmation.
- **Clear fault codes** requires typing `CLEAR` and selecting modules.
- Coding, adaptations, basic settings and output tests are disabled.
- Emergency stop returns the adapter to listen-only.

See `../docs/safety.md`.
