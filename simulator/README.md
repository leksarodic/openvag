# OpenVAG Simulator

A protocol-level virtual VAG vehicle that speaks the OpenVAG adapter protocol over TCP. It is a
development tool, not a vehicle model.

## Run

```bash
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --mode idle
# or
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --mode drive
```

Connect the desktop with `python -m openvag_app --tcp 127.0.0.1:5555`.

## Architecture

```
TCP USB-frame server → SimAdapter → TP 2.0 client → virtual CAN bus → TP 2.0 servers → ECUs
```

The simulator now uses real TP 2.0 framing: channel setup on `0x200`, negotiated module/tester
CAN IDs, parameters, segmented requests/responses, sequence numbers and ACKs. It is not a direct
function-call shortcut.

## Simulated modules

| Address | Module | Notes |
|---|---|---|
| 0x01 | Engine | VIN, DTCs, groups 001/003/004/007/010/011/013 |
| 0x03 | ABS/ESP | identification, DTC |
| 0x08 | Heating / Air Conditioning | identification, DTC |
| 0x09 | Central electronics | identification, DTC |
| 0x15 | Airbag | identification, DTC |
| 0x17 | Instruments | VIN, identification |
| 0x19 | Gateway | 13-module installation list |
| 0x25 | Immobilizer | identification only |
| 0x42 | Driver door | identification, DTC |
| 0x44 | Steering assist | identification, DTC |
| 0x46 | Central convenience | identification, DTC |
| 0x52 | Passenger door | identification, DTC |
| 0x56 | Radio | identification, DTC |

## Fault injection

```bash
--timeout-module 0x01       # module never answers; transport result 2
--malformed-module 0x03     # malformed DTC response
--disconnect-after 20       # drop the TCP connection after 20 frames
--no-events                 # no periodic CAN frames
```

## Tests

`desktop/tests/test_tp20_emulator.py` covers channel setup, multi-frame responses, session
requirements, NRCs, timeout/malformed faults and the full gateway installation list.
`desktop/tests/test_simulator.py` covers the desktop end-to-end scan, status, live data, DTC
read/clear and disconnect detection.

## Limits

- No real TP 2.0 timing, no ECU-specific quirks, no K-line path.
- No ISO-TP/UDS ECU profile yet.
- The VIN and part numbers are synthetic.
- Simulator success is not a vehicle compatibility claim.

See `docs/emulator.md` for the full scope and for the policy on ECU binaries/captures.
