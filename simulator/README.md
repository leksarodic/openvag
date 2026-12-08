# OpenVAG Simulator

A synthetic VAG vehicle that speaks the OpenVAG adapter protocol over TCP. It is a development
tool, not a vehicle model.

## Run

```bash
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --mode idle
# or
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --mode drive
```

Connect the desktop with `python -m openvag_app --tcp 127.0.0.1:5555`.

## Simulated modules

| Address | Module | Notes |
|---|---|---|
| 0x01 | Engine | VIN, DTCs, groups 001/003/004/007/010/011/013 |
| 0x03 | ABS/ESP | identification, DTC |
| 0x09 | Central electronics | identification, DTC |
| 0x17 | Instruments | VIN, identification |
| 0x19 | Gateway | installation list (`1A 9F`) |

Values are synthetic and vary with time. The gateway install list uses the community 4-byte
record layout; it is a simulator assumption, not a verified vehicle fact.

## Fault injection

```bash
--timeout-module 0x01       # module never answers; transport result 2
--malformed-module 0x03     # malformed DTC response
--disconnect-after 20       # drop the TCP connection after 20 frames
--no-events                 # no periodic CAN frames
```

## Tests

The desktop test suite imports the simulator and runs a full scan/DTC/live-data session. The
transport helpers in `transport.py` are tested for TP 2.0 and ISO-TP fragmentation/reassembly.

## Limits

- No real TP 2.0 timing, no ECU-specific quirks, no K-line path.
- The VIN and part numbers are synthetic.
- Simulator success is not a vehicle compatibility claim.
