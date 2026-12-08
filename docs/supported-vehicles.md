# Supported Vehicles

## 1. Primary target

| Field | Value |
|---|---|
| Manufacturer | Volkswagen |
| Model | Golf V (Golf 5) |
| Chassis / platform | 1K / PQ35 |
| Model year | 2005 |
| Engine | 1.9 TDI PD, 8 valve |
| Engine code | BKC |
| Power | 77 kW / 105 hp |
| Transmission | Manual (assumed; DSG/automatic optional module 02 only if installed) |
| Diagnostic bus | CAN 500 kbit/s, OBD pins 6/14 |
| Gateway | J533, diagnostic address 0x19 |
| Transport | VW TP 2.0 |
| Application | KWP2000 (VAG variant) |
| K-line | Pin 7 may be present; not required for the primary path |

## 2. What is verified

- The Golf V is a PQ35 (1K) vehicle and belongs to the first generation fully networked with CAN
  for diagnostics (introduced with Golf V / Passat B6).
- Diagnostic CAN is 500 kbit/s on OBD pins 6 (CANH) and 14 (CANL).
- The gateway J533 is a separate control unit at diagnostic address 19 and routes diagnostic
  traffic between the CAN networks and the diagnostic connector.
- PQ35 modules use VW TP 2.0 + KWP2000, not ISO-TP/UDS.
- The OBD connector also carries K-line on pin 7 on many VAG cars of this era; the engine may be
  reachable over K-line on some builds.
- The standard module addresses used by VAG (01, 02, 03, 08, 09, 15, 17, 19, 25, 42, 44, 46, 52,
  56) are stable across PQ35.

## 3. What is assumed and must be verified on the car

- Whether this specific 2005 BKC has K-line populated at pin 7 and whether the engine responds on
  it. The primary CAN path does not depend on this.
- The exact gateway installation-list response layout for this gateway firmware.
- The exact BKC measuring-block group contents, units and formulas (see group table below).
- The exact DTC status-bit semantics for each module.
- Whether OBD pin 1 is ignition-switched on this vehicle (used only for optional ignition sensing).
- Whether module 25 (immobilizer) responds to identification-only requests without security access.
  It is probed with read-only identification only, and skipped if it rejects.

## 4. BKC measuring groups (community data, not yet vehicle-verified)

These groups are documented for 1.9 TDI PD EDC16 engines. The field names are the community
consensus; the ECU's formula byte is authoritative. The desktop marks them `community` until a
real-vehicle log is attached to this repository.

| Group | Field 1 | Field 2 | Field 3 | Field 4 |
|---|---|---|---|---|
| 001 | Engine speed (rpm) | Injection quantity (mg/stroke) | Injection duration / specified (module-dependent) | Coolant temperature (°C) |
| 003 | Engine speed (rpm) | Air mass specified (mg/stroke) | Air mass actual (mg/stroke) | EGR duty (%) |
| 004 | Engine speed (rpm) | Start of injection specified | Injection duration / actual | Synchronisation angle (°KW) |
| 010 | Air mass (mg/stroke) | Ambient pressure (mbar) | Boost pressure absolute (mbar) | Accelerator pedal (%) |
| 011 | Engine speed (rpm) | Boost specified (mbar) | Boost actual (mbar) | N75 duty (%) |
| 013 | Cylinder 1 quantity deviation (mg/stroke) | Cylinder 2 | Cylinder 3 | Cylinder 4 |

These are **not** fabricated values; they are published community definitions. They are not
labelled "verified" until compared with the vehicle. Raw responses are always shown.

## 5. Other vehicles

The hardware and protocol code can support other VAG vehicles, but none are claimed:

| Platform | Examples | Transport | Status |
|---|---|---|---|
| PQ35 | Golf V, Jetta V, Octavia II, Leon II, A3 8P | TP 2.0 + KWP2000 | Architecture ready; only Golf V target |
| PQ46 | Passat B6, CC | TP 2.0 + KWP2000 | Architecture ready; untested |
| MQB | Golf VII, Octavia III | ISO-TP + UDS | ISO-TP/UDS implemented; untested |
| Older K-line | Golf IV, Passat B5 | KW1281 / KWP2000 | K-line hardware present; KW1281 not implemented |
| CAN-FD vehicles | MQB Evo, MEB | CAN-FD | **Not supported** by ESP32-S3 TWAI |

Do not add a vehicle to the supported list without a recorded real-vehicle session and a
compatibility-matrix entry.

## 6. VIN and vehicle identification

The scan reads the VIN from (in order):

1. Instrument cluster, address 0x17, KWP2000 `1A 90`;
2. Engine, address 0x01, `1A 90`;
3. Gateway, address 0x19, `1A 90`.

The VIN is validated for length and character set. A failed check digit is shown as a warning, not
a hard failure, because some VAG VINs do not follow the North American check-digit rule. If no VIN
is available, the user selects the vehicle profile manually and the session is marked
"unidentified".
