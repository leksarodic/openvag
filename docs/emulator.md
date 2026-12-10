# Emulator

The OpenVAG emulator is a **protocol-level virtual vehicle**, not a CPU-level ECU emulator.

It gives the desktop application a complete VAG diagnostic target without a car:

```
Desktop app
   │ OpenVAG USB frame protocol over TCP
   ▼
SimAdapter (emulates the adapter firmware interface)
   │ TP 2.0 channel client
   ▼
Virtual CAN bus (classical CAN frames, deterministic queue)
   │ TP 2.0 channel servers
   ▼
Engine, ABS, HVAC, central electronics, airbag, cluster, immobilizer,
doors, steering, convenience, radio, gateway
```

## What is emulated

| Layer | Emulated | Notes |
|---|---|---|
| OpenVAG USB framing | Yes | COBS, CRC, sequence, events |
| Adapter status | Yes | mode, VBAT, PGOOD, heap, CAN counters |
| CAN frames | Yes | 11-bit virtual bus, frame queue, listeners |
| VW TP 2.0 | Yes | setup, parameters, segmentation, sequence, ACKs, multi-frame |
| KWP2000 services | Yes | session, ID, DTC read/clear, measuring blocks, NRCs |
| Gateway installation list | Yes | 13-module PQ35 list |
| Multiple ECUs | Yes | 13 modules with independent state |
| Fault injection | Yes | timeouts, malformed DTC responses, disconnects |
| DTC clear | Yes | per ECU, session required |
| Coding write / adaptations | No | deliberately not emulated as writable |
| ISO-TP/UDS ECUs | No | future MQB profile |
| ECU CPU/flash execution | No | out of scope |

## Modules

| Address | Module |
|---|---|
| 0x01 | Engine (VIN, DTCs, groups 001/003/004/007/010/011/013) |
| 0x03 | ABS/ESP |
| 0x08 | Heating / Air Conditioning |
| 0x09 | Central Electronics |
| 0x15 | Airbag |
| 0x17 | Instruments (VIN) |
| 0x19 | CAN Gateway (installation list) |
| 0x25 | Immobilizer (identification only) |
| 0x42 | Driver Door |
| 0x44 | Steering Assist |
| 0x46 | Central Convenience |
| 0x52 | Passenger Door |
| 0x56 | Radio |

The engine and ABS have DTCs; the engine has live measuring groups. Values change with time and
the simulator can run in `idle` or `drive` mode.

## Usage

```bash
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --mode drive
python -m openvag_app --tcp 127.0.0.1:5555
```

Fault injection:

```bash
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --timeout-module 0x01
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --malformed-module 0x03
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --disconnect-after 20
```

The bench tool can exercise the full scan:

```bash
python tools/bench_check.py --tcp 127.0.0.1:5555 --active --scan
```

## Extending the emulator

- Add a module by subclassing `EcuModule` in `simulator/modules.py` and adding it to
  `default_modules()`. The gateway installation list is generated from that list.
- Add a KWP service by handling its SID in `EcuModule.handle()` and returning a positive or
  `0x7F SID NRC` response.
- Add a UDS/ISO-TP profile as a separate transport, rather than mixing it into TP 2.0.

## About ECU binaries and captures

A proprietary ECU flash image is **not required** for this protocol-level emulator. It would only
be relevant to a CPU-level emulation of the ECU firmware, which needs the CPU core, memory map,
peripherals, bootloader and a large legal review. Do not commit such an image to this repository.

What is genuinely useful:

- a **listen-only CAN trace** of a scan and a TP 2.0 session (request/response bytes);
- a VCDS autoscan/controller list from your car;
- measuring-block logs with the raw request and response bytes;
- the exact module part numbers, software versions and VIN.

These can improve the virtual module data and can later be used for a capture-replay mode without
redistributing manufacturer software.

## Limits

- Simulator success is not vehicle compatibility.
- TP 2.0 timing is compressed; it exercises protocol framing, not millisecond timing.
- The values and part numbers are synthetic.
- No security access, coding write, adaptation write or flashing is emulated.
