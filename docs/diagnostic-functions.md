# Diagnostic Functions

## 1. Feature matrix

| Function | State | Risk | Notes |
|---|---|---|---|
| Adapter connect / info | Implemented | None | USB only; no vehicle traffic |
| Passive CAN monitor | Implemented | None | Listen-only; no ACK, no transmission |
| Active mode enable | Implemented | Low | Explicit user action; required before any request |
| Vehicle scan | Implemented | Low | Read-only identification + DTC read |
| Gateway installation list | Implemented (unverified layout) | Low | `1A 9F` on 0x19 |
| Module identification | Implemented | Low | `1A 9B`, `1A 91`, `1A 9A` |
| VIN read | Implemented | Low | Cluster → engine → gateway |
| DTC read | Implemented | Low | `18 02 FF 00` |
| DTC descriptions | Limited | None | Only sourced entries; unknown shown raw |
| Freeze frame | Architecture only | Low | Not enabled; service variants unverified |
| Measuring blocks | Implemented | Low | Groups 001, 003, 004, 010, 011, 013 for BKC |
| Live graphing / recording | Implemented | None | Up to 8 values per graph |
| CSV/JSON/HTML export | Implemented | None | Raw data included |
| DTC clear | Implemented, confirmation required | **High** | `14 FF 00`; never automatic |
| Coding read | Implemented (read only) | Low | `1A 9A` |
| Coding write | **Disabled** | **Critical** | Architecture present; feature flag off |
| Adaptation read | **Disabled** | Medium | Not implemented |
| Adaptation write | **Disabled** | **Critical** | Not implemented |
| Basic settings | **Disabled** | **Critical** | Not implemented |
| Output tests | **Disabled** | **Critical** | Not implemented |
| ECU flashing | **Prohibited** | **Critical** | Not implemented, not planned |
| Immobilizer/key programming | **Prohibited** | **Critical** | Not implemented |
| Security-access bypass | **Prohibited** | **Critical** | Not implemented |

## 2. Scan flow

```
User presses "Scan vehicle"
  → desktop requires adapter connected
  → desktop sends SET_MODE(active)
  → firmware enables TWAI normal mode, clears any stale session
  → desktop opens gateway channel (0x19)
  → gateway identification
  → gateway installation list (1A 9F)
  → for each installed address:
       open TP 2.0 channel
       identification (1A 9B, 1A 91, 1A 9A)
       DTC read (18 02 FF 00)
       close channel
  → read VIN (cluster first)
  → merge results into vehicle profile
  → return to listen-only unless the user keeps "active" enabled
  → display module table with status and evidence
```

Failures are per-module and do not abort the whole scan unless the adapter disconnects or the user
presses Stop. A module that times out is retried once; a module that returns a negative response is
not retried with a different service.

## 3. Fault codes

### Read

- Request `18 02 FF 00` (status mask 0x02, group 0xFF00).
- Parse `58 <count> [hi, lo, status]...`.
- Validate the count against the received length; if inconsistent, show the raw response and a
  parse warning.
- Display: module, VAG code (hex + decimal), raw status, decoded status flags (conservative),
  description if sourced, first-seen/last-seen only if the module provides it (not assumed).
- Save the complete raw request/response in the session log.

### Clear

- Only from the DTC view.
- Confirmation dialog lists every module that will be cleared, the number of codes, and the
  warning that readiness monitors and freeze frames may be lost.
- The user must type `CLEAR` (case-sensitive) or tick an explicit checkbox; the default button is
  Cancel.
- One module at a time; the result is recorded per module.
- Never part of the scan, never automatic on connect, never retried on timeout.

### Descriptions

The database includes only descriptions with a source URL and a retrieval date. Unknown codes are
shown as `VAG 0x4623 (17955)`. No generated or guessed descriptions.

## 4. Measuring blocks

- User selects a module and one or more groups (1–3 groups is the practical limit for TP 2.0
  polling on this platform; the UI allows more but warns).
- The firmware sends `21 <group>`; the desktop decodes each 3-byte field with the formula table.
- Each value carries: name, raw formula byte, raw a/b, decoded value, unit, min/max observed,
  verification level.
- Unknown formula: show `raw 0xNN (a=0xAA, b=0xBB)`; never invent a value.
- Polling interval default 250 ms per group; configurable 100–2000 ms. The UI displays the actual
  achieved rate.
- Recording writes CSV with ISO-8601 timestamps, session ID, module, group, field, raw values,
  decoded value, unit and verification level.
- Graph uses pyqtgraph; up to 8 curves; pause/resume; export PNG.

## 5. Coding and adaptations (disabled)

The data model and service layer exist so the feature can be added safely:

- Read current coding (`1A 9A`) is allowed and displayed.
- Write operations are behind a compile-time and runtime feature flag, both default off.
- Before any write feature can be enabled, it must implement:
  1. read current value;
  2. save original to a versioned backup file with checksum;
  3. validate parameter ranges and dependencies;
  4. explicit confirmation naming the module and value;
  5. write;
  6. read back and compare;
  7. log every step with timestamps and raw frames;
  8. recovery instructions and a restore path.
- No write feature will be enabled without a bench test and a real-vehicle test on a donated/owned
  vehicle, recorded in `docs/test-results.md`.

## 6. Emergency stop

- Toolbar button and `Ctrl+Shift+E` shortcut.
- Sends `EMERGENCY_STOP`; firmware aborts the current operation, closes all TP 2.0 channels, stops
  polling, sets listen-only, and returns an acknowledgement.
- The desktop disables all active operations until the user re-enables active mode.
- The log records who/when/why (button, disconnect, timeout, bus-off).
