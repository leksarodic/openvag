# Compatibility Matrix

## 1. Feature status

| Feature | Implemented | Unit tested | Simulator tested | Bench tested | Vehicle tested |
|---|---|---|---|---|---|
| USB framing / CRC / COBS | Yes | Yes | Yes | No | — |
| Device info / serial | Yes | Yes | Yes | No | — |
| CAN listen-only | Yes | — | Yes | No | No |
| CAN active TX | Yes | — | Yes | No | No |
| CAN filters | Yes | — | Yes | No | No |
| Bus-off reporting/recovery | Yes | — | No | No | No |
| VW TP 2.0 | Yes | Yes | Yes | No | No |
| KWP2000 builders/parsers | Yes | Yes | Yes | No | No |
| Gateway installation list | Yes | Yes | Yes | No | No |
| VIN read | Yes | Yes | Yes | No | No |
| Module identification | Yes | Yes | Yes | No | No |
| DTC read | Yes | Yes | Yes | No | No |
| DTC clear | Yes | Yes | Yes | No | No |
| Measuring blocks | Yes | Yes | Yes | No | No |
| Live graphing/recording | Yes | — | Yes | No | No |
| CSV/JSON/HTML reports | Yes | Yes | Yes | — | — |
| ISO-TP | Yes | Yes | Yes | No | — |
| UDS | Yes | Yes | Partly | No | — |
| K-line 5-baud init | Yes | Partly | No | No | No |
| Coding write | **No (disabled)** | — | — | — | — |
| Adaptation write | **No (disabled)** | — | — | — | — |
| Basic settings/output tests | **No (disabled)** | — | — | — | — |
| ECU flashing | **Prohibited** | — | — | — | — |
| Immobilizer/key programming | **Prohibited** | — | — | — | — |

## 2. Vehicle compatibility

| Vehicle | Platform | Transport | Status |
|---|---|---|---|
| VW Golf V 2005 1.9 TDI BKC | PQ35 / 1K | TP 2.0 + KWP2000 | **Target, not vehicle-tested** |
| Other PQ35 (Jetta V, Octavia II, Leon II, A3 8P) | PQ35 | TP 2.0 + KWP2000 | Architecture ready, untested |
| PQ46 (Passat B6/CC) | PQ46 | TP 2.0 + KWP2000 | Architecture ready, untested |
| MQB (Golf VII, Octavia III) | MQB | ISO-TP + UDS | ISO-TP/UDS code exists, untested |
| Older K-line VAG (Golf IV, Passat B5) | — | KW1281/KWP2000 | K-line hardware, KW1281 not implemented |
| CAN-FD vehicles | MEB/MQB Evo | CAN-FD | **Not supported** (ESP32-S3 TWAI is classical CAN) |

## 3. What "supported" means here

A vehicle is only listed as supported when:

1. The adapter was bench-tested.
2. A real session was recorded on that vehicle.
3. The scan, VIN, module list, DTC read and at least the documented measuring groups were
   exercised.
4. The results are recorded in `docs/test-results.md` and the compatibility row is updated.

Simulator success alone is not vehicle compatibility.

## 4. Known vehicle-specific unknowns

- Whether this 2005 BKC has K-line on pin 7.
- Exact BKC measuring-group field names/units.
- Gateway installation-list response layout.
- DTC status-bit semantics.
- VAG DTC-to-P-code mapping.
- TP 2.0 timing tolerances of the J533 and engine ECU.

These are tracked in `docs/open-questions.md`.
