# System Architecture

## 1. Purpose

OpenVAG is a complete open-source VAG diagnostic path: a protected ESP32-S3 adapter, firmware that
owns timing-critical transport work, a cross-platform desktop application, and a simulator that lets
all software be developed without a vehicle.

The first target is a 2005 Golf V (1K/PQ35) 1.9 TDI BKC. The design keeps the vehicle-facing
electrical layer separate from protocol logic and keeps all active diagnostic transmission behind an
explicit user action.

## 2. End-to-end data path

```
┌──────────────── Desktop (macOS / Windows / Linux) or phone browser ────────────────────────┐
│  PySide6 UI                                            Embedded mobile page (Wi-Fi AP)     │
│    ├── Vehicle view, module list, DTC view, live-data graphs, reports                      │
│    ├── DiagnosticService (safe read operations, scan orchestration)                        │
│    ├── VehicleDatabase (versioned JSON, verification status per definition)                │
│    ├── SessionStore (JSONL logs, CSV recordings, SQLite history)                           │
│    └── AdapterClient (framing, sequence numbers, CRC32, timeouts)                          │
└───────────────────────────────────────┬───────────────────────────────────────────────────┘
                                        │ USB Serial/JTAG CDC-ACM, COBS-framed binary protocol
                                        │ or Wi-Fi AP + JSON over HTTP (mobile, local-only)
                                        │ (or TCP to the simulator)
┌───────────────────────────────────────┴───────────────────────────────────────────────────┐
│                              ESP32-S3 adapter firmware                                     │
│  usb_protocol: frame parser, command dispatch, events, OTA                                 │
│  webui: Wi-Fi SoftAP, HTTP/JSON API, embedded mobile page, BLE GATT status                 │
│  diagnostics: operation state machine, timeouts, scan helpers                              │
│  tp20: VW TP 2.0 channel setup, parameters, segmentation, ACKs                             │
│  isotp: ISO 15765-2 segmentation/reassembly (future UDS vehicles)                          │
│  kwp: KWP2000 service builder/parser (VAG session, DTC, measuring blocks)                  │
│  uds: UDS service builder/parser (future)                                                  │
│  can: TWAI init, filters, listen-only, bus-off recovery, raw log ring                      │
│  kline: UART + L9637D, 5-baud init, ISO 9141/KWP framing (optional)                        │
│  device_info, storage (NVS), status LEDs, power monitoring                                 │
└───────────────────────────────────────┬───────────────────────────────────────────────────┘
                    ┌───────────────────┴────────────────────┐
                    │ TJA1051T/3 @ 500 kbit/s                │ L9637D (optional)
                    │ OBD pins 6 / 14                        │ OBD pin 7
                    └───────────────────┬────────────────────┘
                                        │
                             2005 Golf V PQ35 bus
                             J533 gateway, engine, ABS, cluster, ...
```

## 3. Responsibility split

| Concern | Where it lives | Why |
|---|---|---|
| USB framing, CRC, sequencing | Firmware + desktop | Must be identical and testable on both sides |
| CAN bit timing, ACK, bus-off | Firmware (TWAI) | Hard real-time, cannot depend on USB scheduling |
| TP 2.0 channel state and ACK timing | Firmware | T1/T3 are milliseconds; USB jitter would break sessions |
| ISO-TP flow control | Firmware | Same timing argument |
| KWP2000 service construction | Firmware and desktop | Firmware provides a generic request primitive; desktop owns vehicle semantics |
| Vehicle database and interpretation | Desktop | Easy to update without reflashing; versioned and auditable |
| Safety confirmations | Desktop | User-facing policy and explicit consent |
| Passive CAN logging | Firmware ring buffer + desktop | Firmware timestamps frames; desktop stores/decodes |
| Mobile browser UI | Firmware (`webui`) | The adapter is the AP; no app install and no cloud |
| Wi-Fi/BLE transport | Firmware | Local-only, unauthenticated beyond WPA2; BLE cannot enable active mode |
| OTA | Firmware | Writes OTA partition and verifies image |

## 4. Safety architecture

Three independent layers:

1. **Hardware TX enable.** A 3-pin jumper on the TJA1051 `S` pin can hold the transceiver in
   silent mode. Default is `S = GND` (normal). Removing the jumper forces silent mode.
2. **Firmware listen-only default.** TWAI starts in listen-only mode after boot. The desktop must
   send an explicit `SET_MODE(active)` command before any transmission. The firmware rejects
   diagnostic requests while in listen-only mode.
3. **Desktop explicit action.** Vehicle scan and DTC reading require the user to press a button.
   Clear-DTC requires a separate confirmation dialog with the module list and a typed/checked
   acknowledgement. Coding/adaptation/output tests are disabled in code.

The firmware also enforces:

- no periodic transmissions;
- bounded retries (TP 2.0 ACK retries only, never blind request replay);
- session inactivity timeout that closes TP 2.0 channels and returns to listen-only;
- emergency stop command that aborts the current operation and closes channels;
- bus-off detection with a recovery policy that does not transmit until the user re-enables active
  mode.

## 5. Protocol stack

```
Application      KWP2000 (ISO 14230-3)         UDS (ISO 14229)         OBD-II (future)
                 VAG-specific services          service 0x22/0x19 ...
Transport        VW TP 2.0 (CAN)                ISO-TP (ISO 15765-2)    ISO-TP
Data link        Classical CAN 2.0A/2.0B        Classical CAN 2.0A/2.0B
Physical         TJA1051T/3, 500 kbit/s          TJA1051T/3, 500 kbit/s
                 OBD pins 6/14                  OBD pins 6/14
Legacy path      KWP2000 / ISO 9141-2 over L9637D, OBD pin 7
```

The Golf V PQ35 uses **VW TP 2.0 + KWP2000** for the modules relevant to this project. ISO-TP/UDS
is implemented so later MQB vehicles can be added without a hardware change; it is not the primary
path for the Golf V.

## 6. USB protocol summary

- USB Serial/JTAG CDC-ACM (class-compatible on Windows/macOS/Linux), 115200 baud nominal
  (the CDC baud setting is ignored by the device).
- Frame on the wire: COBS-encoded payload, `0x00` delimiter.
- Payload: `version(1) | type(1) | flags(1) | seq(2 LE) | length(2 LE) | body | crc32(4 LE)`.
- CRC32 covers version through body.
- Max body 4096 bytes; larger diagnostic payloads are segmented by the transport layer, not by
  USB.
- Request/response correlation by `seq`; events use `seq = 0` and a monotonically increasing event
  counter in the body.
- The device sends a `HELLO`/`INFO` response with hardware revision, firmware version, serial
  (chip MAC), capabilities and build ID.
- Incompatible protocol version is rejected with a structured error, not text.

Full specification: `docs/protocol-architecture.md`.

## 7. Deployment

- Firmware: ESP-IDF 6.1, ESP32-S3, 8 MB flash with two OTA slots and a factory/recovery app.
- Desktop: Python 3.11+ / PySide6, packaged with PyInstaller for Windows and macOS in a later
  release step.
- Mobile: any current browser, joining the adapter AP at `http://192.168.4.1`.
- No cloud dependency. Vehicle databases and logs are local files.
- Wireless limits, API and power constraints: `docs/wireless.md`.
