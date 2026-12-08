# Supported Modules

## 1. Golf V module map

The scan uses the gateway installation list (`1A 9F` on address 19) when available. If the list is
unavailable or malformed, it probes the addresses below with a bounded, read-only identification
request. A module that does not answer is shown as "not present / no response", not as an error.

| Address | Module | Typical presence | Functions in this release | Notes |
|---|---|---|---|---|
| 0x01 | Engine | Always | ID, DTC read, measuring blocks, VIN (fallback) | BKC EDC16 |
| 0x02 | Automatic transmission | Only if equipped | ID, DTC read | DSG/automatic; manual cars usually absent |
| 0x03 | ABS / ESP | Always | ID, DTC read | Bosch |
| 0x08 | Heating / A/C | Often | ID, DTC read | Climatronic |
| 0x09 | Central electronics (BCM) | Always | ID, DTC read | Long coding read only |
| 0x15 | Airbag | Always | ID, DTC read | Read-only; no coding |
| 0x17 | Instrument cluster | Always | ID, VIN, DTC read, measuring blocks | VIN source |
| 0x19 | CAN gateway | Always | ID, installation list, DTC read | J533 |
| 0x25 | Immobilizer | Often | ID only | Identification only; no security access |
| 0x42 | Driver door | Often | ID, DTC read | Convenience CAN via gateway |
| 0x44 | Steering assist | Often | ID, DTC read | Electromechanical power steering |
| 0x46 | Central convenience | Often | ID, DTC read | Comfort module |
| 0x52 | Passenger door | Often | ID, DTC read | |
| 0x56 | Radio | Often | ID, DTC read | Aftermarket radios may not answer |

**Assumption:** all of the above use TP 2.0/KWP2000 on this model year. A module that responds with
UDS or a different transport is reported accurately and not forced into the KWP path.

## 2. Module identification

For each module, the scan attempts:

| Request | Data | UI field |
|---|---|---|
| `1A 9B` | Long identification: part number, SW version, system name, coding | Part number, SW, system |
| `1A 91` | Hardware number | Hardware |
| `1A 9A` | Coding / long coding | Coding (read-only) |
| `1A 90` | VIN | VIN (cluster/engine only) |
| `1A 86` | Serial number | Serial (if supported) |
| `18 02 FF 00` | DTCs | Fault count |

Every request is logged with module address, raw request, raw response, elapsed time and result.
Negative responses are shown with their NRC, not converted to a generic failure.

## 3. Address discovery and probing

- If the gateway installation list is available, use it; verify each listed address with `1A 9B`.
- If not, probe the table above sequentially. Each probe:
  1. opens a TP 2.0 channel (300 ms timeout);
  2. sends `1A 9B` (2 s timeout);
  3. closes the channel cleanly.
- Probing is only performed after the user presses "Scan vehicle"; it is never automatic on
  connect.
- The scan stops immediately on emergency stop or adapter disconnect.

## 4. Immobilizer policy

Module 25 is treated as identification-only. The application never sends security-access,
key-adaptation, component-protection or login requests. If the module refuses `1A 9B`, it is shown
as "present, identification refused" and skipped. This is a hard policy, not a configuration
option in the UI.

## 5. Module database

`desktop/openvag_app/vehicle_data/modules_pq35.json` contains:

```json
{
  "address": 1,
  "name": "Engine",
  "aliases": ["Engine Electronics"],
  "platforms": ["PQ35"],
  "identification": {"service": "1A9B"},
  "functions": ["identify", "read_dtc", "measuring_blocks"],
  "verification": "verified-platform",
  "sources": ["VAG workshop module numbering", "community TP 2.0 logs"]
}
```

`verification` is one of `verified-vehicle`, `verified-platform`, `community`, `hypothesis`.
The UI must display the level next to any non-verified data.
