# Protocol Architecture

This document is normative for the implementation. Facts marked **verified** are supported by
primary standards, manufacturer documentation, or independent captures cited in
`docs/research/open-source-review.md`. Items marked **assumption** require vehicle or bench
confirmation.

## 1. Physical and data-link layer

### 1.1 Golf V PQ35 diagnostic bus

| Property | Value | Status |
|---|---|---|
| Diagnostic connector | 16-pin OBD-II (SAE J1962) | Verified |
| CAN High | Pin 6 | Verified |
| CAN Low | Pin 14 | Verified |
| Chassis ground | Pin 4 | Verified |
| Signal ground | Pin 5 | Verified |
| Battery + | Pin 16 (KL30) | Verified |
| K-line | Pin 7 (present on many PQ35 cars; engine may be reachable over it) | Verified that pin 7 is K-line; **assumption** for this specific BKC car |
| L-line | Pin 15 (not used by this project) | Verified standard, deliberately unused |
| Bit rate | 500 kbit/s | Verified |
| Frame format | Classical CAN 2.0A (11-bit) for VAG diagnostics; 2.0B supported by hardware | Verified |
| CAN-FD | Not supported by ESP32-S3 TWAI | Verified |
| Termination | Provided by vehicle; adapter must not add 120 Ω | Design rule |

The gateway **J533** (diagnostic address 0x19) is the central diagnostic entry point on PQ35. It
routes diagnostic requests to modules on the powertrain, convenience and infotainment CAN
networks. The OBD connector exposes the diagnostic CAN pair, not the individual internal buses.

### 1.2 CAN identifiers and VW TP 2.0

VW TP 2.0 is a channel-oriented transport over classical CAN. It is **not** ISO-TP.

Channel setup:

| Direction | CAN ID | Data |
|---|---|---|
| Tester → module | `0x200` | `dest, 0xC0, RX_ID_lo, RX_VP, TX_ID_lo, TX_VP, 0x01` |
| Module → tester | `0x200 + dest` | `0x00, 0xD0/0xD6..D8, RX_ID_lo, RX_VP, TX_ID_lo, TX_VP, 0x01` |

- `dest` is the VAG logical module address (0x01 engine, 0x19 gateway, ...).
- `RX_ID` is the identifier the **module** should transmit on; `RX_VP` high nibble 0 = valid,
  1 = invalid ("module chooses").
- `TX_ID` is the identifier the **tester** should transmit on; `TX_VP` high nibble 0 = valid.
- Tester requests `RX_ID = 0x300`; modules commonly reply with `TX_ID = 0x740` (varies by module:
  0x740, 0x7A8, 0x4BF, ...). The firmware must use the identifier returned by the module, not a
  hard-coded one.
- Application byte is `0x01` for KWP2000.

Channel parameters (after setup, on the negotiated IDs):

| Opcode | Meaning | Length |
|---|---|---|
| `0xA0` | Parameters request (tester → module) | 6 |
| `0xA1` | Parameters response | 6 |
| `0xA3` | Channel test / keep-alive | 1 |
| `0xA4` | Break | 1 |
| `0xA8` | Disconnect | 1 |

Timing byte: bits 7:6 = unit (`0` = 0.1 ms, `1` = 1 ms, `2` = 10 ms, `3` = 100 ms), bits 5:0 =
multiplier. T1 (ACK timeout) must be > 4 × T3. The tester proposes block size, T1, T3; the module
returns its accepted values. The implementation uses the **module's** returned values for receive
timeouts and inter-packet gaps.

Data transmission:

| Byte 0 | Meaning |
|---|---|
| `0x0n` | more packets follow, ACK required after block |
| `0x1n` | last packet, ACK required |
| `0x2n` | more packets follow, no ACK |
| `0x3n` | last packet, no ACK |
| `0xBn` | ACK, ready for more |
| `0x9n` | ACK, not ready |

`n` is a 4-bit sequence number, incremented per data packet (not per ACK). The first data packet
contains a 2-byte big-endian total payload length, followed by up to 5 payload bytes. Later packets
carry up to 7 payload bytes. ACK sequence number is the next expected data sequence number.

The transport implementation is in `firmware/components/tp20/` and has host tests replaying the
published example exchange, including the 26-byte measuring-block response.

### 1.3 KWP2000 application layer

VAG uses ISO 14230-3 services over TP 2.0. Positive response = SID + 0x40; negative response =
`0x7F, SID, NRC`.

| Service | Request | Purpose | Safety class |
|---|---|---|---|
| StartDiagnosticSession | `10 89` | VAG diagnostic session | Active, read-only effect |
| TesterPresent | `3E 00` | Keep session alive | Active, no vehicle change |
| ReadECUIdentification | `1A 90` | VIN | Active read |
| ReadECUIdentification | `1A 91` | Hardware number | Active read |
| ReadECUIdentification | `1A 9A` | Coding / long coding | Active read |
| ReadECUIdentification | `1A 9B` | Part number, SW version, system name | Active read |
| ReadECUIdentification | `1A 9F` | Gateway installation list | Active read |
| ReadDataByLocalIdentifier | `21 xx` | Measuring block group `xx` | Active read |
| ReadDTCByStatus | `18 02 FF 00` | Read stored DTCs (status mask 0x02, group 0xFF00) | Active read |
| ClearDiagnosticInformation | `14 FF 00` | Clear DTCs | **Destructive; explicit confirmation only** |
| WriteDataByLocalIdentifier | `3B ...` | Coding/adaptation | **Disabled in this release** |
| Basic setting / output test | `31`, `30`, ... | Actuators | **Disabled in this release** |

**Assumption:** `18 02 FF 00` is the correct DTC request for VAG PQ35 modules. It is used by
multiple community implementations and is the first request to try; a module that rejects it is
reported as "DTC read unsupported" with the NRC, not silently retried with a guessed variant.

#### Measuring blocks

Response: `61 <group> [formula, a, b] × N` (N ≤ 8). Formula bytes decode as:

| Formula | Expression | Unit | Verification |
|---|---|---|---|
| `0x01` | `a * b / 5` | rpm | Verified on multiple VAG ECUs |
| `0x06` | `a * b / 1000` | V | Verified on some VAG ECUs; 0x15 also seen |
| `0x07` | `a * b / 100` | km/h | Community; high-speed range unverified |
| `0x12` | `a * b / 25` | mbar | Verified |
| `0x14` | `a * b / 128 - 1` | % | Community |
| `0x15` | `a * b / 1000` | V | Community; module-dependent |
| `0x1A` | `b - a` | °C | Verified |
| `0x21` | `100 * b / a` (a ≠ 0) | % | Community |
| `0x25` | — | inactive | Verified |
| `0x27` | `a * b / 256` | mg/stroke | Community |
| `0x31` | `a * b / 40` | mg/stroke | Community |

Raw values are always retained and displayed when a formula is not present in the database. The
desktop database records a `verification` field for every definition:
`verified-vehicle`, `verified-platform`, `community`, or `hypothesis`. Only
`verified-vehicle` definitions are used for automatic diagnostics; the UI labels the rest.

**Important:** formula numbers are not universal across ECU generations. The BKC-specific values
must be confirmed against VCDS/observed physical values before being marked verified.

#### DTC response

`58 <count> [DTC_hi, DTC_lo, status] × count`

- DTC is a 16-bit VAG code, e.g. `0x4623` = 17955.
- `status` is a VAG-specific bitmap. The UI shows the raw byte and a conservative decoded set:
  bit 0 test failed, bit 1 test failed this cycle, bit 2 pending, bit 3 confirmed, bit 4
  warning lamp, bit 5 test not completed, bit 6 test failed since clear, bit 7 test not completed
  since clear. **Assumption:** this bit assignment is common VAG practice; verify against a known
  fault on the target car. When in doubt, show raw.
- Do not invent descriptions. The desktop ships only a small DTC description table with source
  citations; unknown codes are displayed as `VAG 0xXXXX` with the option to export raw data.

#### VIN

`1A 90` on the engine returns the VIN in the published TP 2.0/ KWP examples. On PQ35 the
instrument cluster (0x17) is the authoritative VIN source. The scan tries cluster first, then
engine, then gateway; each attempt is logged with the module and result. VIN is validated as 17
characters, `[A-HJ-NPR-Z0-9]`, and checksum-checked only as a warning (some VAG VINs use a
non-standard check digit).

#### Gateway installation list

`1A 9F` on address 0x19. Community implementations parse the response as records of 4 bytes:

```
module_number, diagnostic_address, ?, present_status
```

where `present_status & 0x01` = installed and `(present_status & 0x1E) >> 1` = status. This is an
**assumption**; the parser validates lengths, ignores address 0x13 records, and falls back to
probing the known address list if the response is malformed. The fallback is explicit in the UI.

### 1.4 ISO-TP (ISO 15765-2)

Implemented for future UDS vehicles and for generic OBD-II:

- Normal addressing, 11-bit and 29-bit IDs.
- Single frame, first frame, consecutive frame, flow control.
- Block size, STmin, WAIT, overflow.
- Padding configurable (default 0x00 to 8 bytes).
- Extended addressing optional (one address byte).
- Maximum payload 4095 bytes (firmware limit; configurable).

### 1.5 UDS (ISO 14229)

Implemented service layer:

- `0x10` DiagnosticSessionControl
- `0x11` ECUReset (explicit user action only)
- `0x14` ClearDiagnosticInformation (explicit confirmation)
- `0x19` ReadDTCInformation (subfunctions 0x01, 0x02, 0x0A)
- `0x22` ReadDataByIdentifier
- `0x27` SecurityAccess (request seed only; no bypass/secret algorithms)
- `0x28` CommunicationControl (disabled)
- `0x2E` WriteDataByIdentifier (disabled)
- `0x31` RoutineControl (disabled)
- `0x3E` TesterPresent
- `0x85` ControlDTCSetting (disabled)

UDS is not used for the Golf V's primary modules; it is present so the platform is extensible and
so the simulator can test ISO-TP.

### 1.6 K-line (optional)

- UART 10,400 baud, 8N1, L9637D.
- 5-baud initialization: address byte (module address), inverted address, then `0x55`; expect
  `0x55` + two keyword bytes. Support 0x08/0x94 (ISO 9141) and 0x8F/0xE9 (KWP2000) keyword pairs
  as observed by the module response, without assuming which is present.
- ISO 9141-2 framing (`0x68/0x48` format, checksum) and KWP2000 framing (format byte,
  target/source, length, checksum) selected from the initialization result.
- K-line is independently powered and can be disabled by jumper. It does not share timing code
  with TP 2.0.

**Assumption:** the BKC engine may be reachable on K-line, but the primary path for this project is
CAN/TP 2.0. K-line success on the target car is not claimed until tested.

## 2. USB protocol

### 2.1 Framing

```
COBS(payload) 0x00
payload = version:u8 | type:u8 | flags:u8 | seq:u16le | length:u16le | body[length] | crc32:u32le
```

- `version = 0x01`.
- `crc32` is IEEE 802.3 (poly 0xEDB88320, init 0xFFFFFFFF, final xor 0xFFFFFFFF) over version
  through body.
- Maximum body 4096 bytes.
- COBS overhead ≤ 0.4 % + 1 byte; a 4096-byte body fits in 4110 bytes.
- A frame with a bad CRC or invalid length is dropped and counted; no error response is sent for
  malformed frames (prevents error storms).
- ASCII debug logs use UART0, never this channel.

### 2.2 Message types

| Type | Direction | Body |
|---|---|---|
| `0x01 HELLO` | host → device | `protocol_min:u8, protocol_max:u8, host_name_len:u8, host_name` |
| `0x81 HELLO_ACK` | device → host | `protocol:u8, hw_rev_len, fw_ver_len, serial_len, caps:u32, ...strings` (`caps` bits 9/10 mean Wi-Fi AP/BLE are compiled in) |
| `0x02 GET_INFO` | host → device | empty |
| `0x82 INFO` | device → host | same as HELLO_ACK + uptime, build ID |
| `0x03 SET_MODE` | host → device | `mode:u8` (0 = listen-only, 1 = active) |
| `0x83 MODE` | device → host | `mode:u8, reason:u8` |
| `0x04 CAN_CONFIG` | host → device | `bitrate:u32, mode:u8, filter_count:u8, filters[]` |
| `0x84 CAN_CONFIG_ACK` | device → host | `bitrate:u32, mode:u8` |
| `0x05 CAN_SEND` | host → device | `id:u32, flags:u8, dlc:u8, data[dlc]` |
| `0x85 CAN_TX_RESULT` | device → host | `seq, result:u8` |
| `0x06 CAN_FILTER` | host → device | `filter_count, filters[]` |
| `0x07 GET_STATUS` | host → device | empty |
| `0x87 STATUS` | device → host | uptime, mode, CAN state/bitrate/counters, VBAT mV, PGOOD/USB/ADC flags, reset reason, heap |
| `0x86 CAN_FILTER_ACK` | device → host | count |
| `0x10 DIAG_OPEN` | host → device | `address:u8, protocol:u8, flags:u8` |
| `0x90 DIAG_OPEN_ACK` | device → host | `handle:u8, address, protocol, tx_id:u32, rx_id:u32` |
| `0x11 DIAG_CLOSE` | host → device | `handle:u8` |
| `0x91 DIAG_CLOSE_ACK` | device → host | `handle, result` |
| `0x12 DIAG_REQUEST` | host → device | `handle:u8, timeout_ms:u16, payload[]` |
| `0x92 DIAG_RESPONSE` | device → host | `handle, result, payload[]` |
| `0x13 KLINE_INIT` | host → device | `address:u8, mode:u8, timeout_ms:u16` |
| `0x93 KLINE_INIT_ACK` | device → host | `result, keywords[2], protocol` |
| `0x20 OTA_BEGIN` | host → device | `size:u32, sha256[32]` |
| `0xA0 OTA_BEGIN_ACK` | device → host | `max_chunk:u16` |
| `0x21 OTA_DATA` | host → device | `offset:u32, data[]` |
| `0xA1 OTA_DATA_ACK` | device → host | `offset:u32` |
| `0x22 OTA_END` | host → device | empty |
| `0xA2 OTA_END_ACK` | device → host | `result` |
| `0x30 EMERGENCY_STOP` | host → device | empty |
| `0xB0 EMERGENCY_STOP_ACK` | device → host | `channels_closed:u8` |
| `0xE0 EVENT` | device → host | `event_type:u8, timestamp_us:u64, data[]` |
| `0xFF ERROR` | device → host | `code:u16, detail:u8, text_len:u8, text` |

EVENTs: CAN frame, bus state, TP 2.0 state, K-line state, log message, OTA progress. CAN frames are
batched up to 32 per event or 10 ms, whichever comes first, to avoid USB overhead.

`STATUS` body (38 bytes): `uptime_s:u32, mode:u8, can_state:u8, bitrate:u32, rx_frames:u32,
tx_frames:u32, rx_dropped:u32, bus_off_count:u32, vbat_mv:u16, flags:u8, reset_reason:u8,
free_heap:u32, min_free_heap:u32`. Flags: bit 0 PGOOD, bit 1 USB connected, bit 2 VBAT ADC valid.
`vbat_mv` is an uncalibrated 16:1 divider reading, for bring-up only, not a precision measurement.

### 2.3 Error codes

| Code | Meaning |
|---|---|
| 0x0001 | Malformed frame |
| 0x0002 | Unsupported version |
| 0x0003 | Unknown command |
| 0x0004 | Invalid argument |
| 0x0005 | Not in active mode |
| 0x0006 | Bus not ready |
| 0x0007 | Bus-off |
| 0x0008 | Timeout |
| 0x0009 | No free diagnostic handle |
| 0x000A | Invalid handle |
| 0x000B | Negative response from ECU |
| 0x000C | Transport error |
| 0x000D | OTA image too large |
| 0x000E | OTA verification failed |
| 0x000F | Emergency stop active |
| 0x0010 | Feature disabled by policy |

### 2.4 Sequence and timeout rules

- Every host request has a 16-bit `seq`; the device echoes it in the response. Events carry the
  `seq` of the operation that produced them, or 0 for unsolicited events.
- Host request timeout default 2000 ms; diagnostic requests pass an explicit timeout (100–30000 ms).
- Device closes TP 2.0 channels after 5 s without a DIAG_REQUEST; sends `DIAG_CLOSED` event.
- On USB disconnect, the firmware aborts all diagnostic sessions, closes TP 2.0 channels, and
  returns to listen-only.
- The desktop reconnects with exponential backoff (250 ms → 4 s) but never auto-transmits after a
  reconnect; the user must re-enable active mode.

### 2.5 HTTP/JSON transport (mobile)

The mobile page uses a separate, deliberately small API served by the firmware. It does not
replace the USB binary protocol: the desktop still uses USB framing, and the mobile layer reuses
the same diagnostics/KWP functions inside the firmware.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/info` | hardware, firmware 0.2.0, serial, caps, AP SSID/password |
| GET | `/api/status` | same fields as USB `STATUS` |
| POST | `/api/mode` | `{"active":true}` required before any diagnostic request |
| GET | `/api/scan` | 13-module identification, VIN, DTCs; `aborted:true` if stopped |
| GET | `/api/live?module=&group=` | one measuring group, raw bytes + decoded values |
| GET | `/api/live/stop` | closes the cached live session |
| POST | `/api/dtc/clear` | module + literal `CLEAR` + BOOT button held; modifies fault memory |
| POST | `/api/emergency` | abort, close sessions, listen-only |

- Active mode is never implied: `/api/scan` and `/api/live` return `409` in listen-only.
- Fault-code clear additionally requires the physical BOOT button; a network client alone cannot
  trigger it.
- An emergency stop latches until the user explicitly re-enables active mode. A new diagnostic
  request inside the same scan cannot silently clear the abort.
- The HTTP server and JSON buffers are local; no request leaves the adapter AP.
- BLE exposes one read-only status characteristic and one write-only control characteristic.
  Writes may only request `listen`/`emergency`; `active` is refused.
- Full details and caveats: `docs/wireless.md`.

## 3. Firmware update

- Two OTA app slots plus a factory/recovery app in the partition table.
- `OTA_BEGIN` carries the image size and SHA-256; the device rejects images larger than the OTA
  partition.
- Data is written in order, 4 KiB flash sectors; offsets must be contiguous.
- `OTA_END` verifies SHA-256, calls `esp_ota_set_boot_partition`, and reboots after a 500 ms delay.
- If power fails during OTA, the bootloader keeps the previous valid app; the device exposes
  `OTA_IN_PROGRESS` state after reboot until a valid image is confirmed.
- Recovery: hold BOOT, tap RESET, flash over the ROM USB downloader with `esptool.py`. This path
  does not depend on the application firmware.
- No unsigned remote update: the image is accepted only over the local USB link. Production units
  should enable secure boot and signed images; that is a documented future step, not claimed here.

## 4. Timing constants

| Constant | Value | Source |
|---|---|---|
| TP 2.0 T1 (proposed) | 100 ms | Community example; negotiated |
| TP 2.0 T3 (proposed) | 5 ms | Conservative |
| TP 2.0 T3 (receive, after negotiation) | module value, clamp 1–50 ms | Negotiated |
| TP 2.0 channel setup timeout | 300 ms | Community practice |
| TP 2.0 keep-alive interval | 2 s | Conservative |
| KWP P2 (response) | 50 ms min, 2 s max | ISO 14230 |
| ISO-TP N_Bs | 1000 ms | ISO 15765-2 |
| ISO-TP N_Cr | 1000 ms | ISO 15765-2 |
| Diagnostic inactivity close | 5 s | Project policy |
| Bus-off recovery delay | 1000 ms, max 3 attempts, then require user action | Project policy |
