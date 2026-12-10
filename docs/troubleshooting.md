# Troubleshooting

| Symptom | Likely cause | Check / fix |
|---|---|---|
| No USB device on macOS | Charge-only cable, bad connector, no firmware | Try a known data cable; check 3V3; hold BOOT + reset for ROM mode |
| No COM port on Windows | USB CDC not enumerated | Device Manager; try the Espressif USB Serial/JTAG driver; avoid hubs |
| Port busy | `idf.py monitor` or another terminal owns it | Close it; use UART0 test pads for logs |
| Adapter connects but scan fails immediately | Not in active mode, CAN wiring, gateway not powered | Enable active diagnostics; check 12 V and CANH/CANL; listen-only monitor first |
| CAN frames but no ACK | Adapter is listen-only (expected) | Active mode requires explicit user action |
| Bus-off right after enabling active | CANH/CANL swapped, no second node, wrong bitrate | Check pins 6/14, 120 Ω at both ends, 500 kbit/s |
| TP 2.0 open timeout | Gateway asleep, wrong address, CAN wiring | Ignition on; try 0x19; capture CAN; check 0x200/0x201 |
| TP 2.0 opens but request times out | KWP session not started, T1 too short | Send `10 89`; record raw frames; do not guess timing |
| DTC read returns NRC 0x12 | Module uses a different DTC service/group | Record NRC; try only documented variants; do not brute force |
| Measuring block returns `7F 21 12` | Group not supported by that ECU | Use a supported group; show raw |
| Values look wrong | Formula byte differs by ECU generation | Use the ECU formula, not a guessed label; mark unverified |
| VIN not read | Cluster/engine refuses `1A 90` | Try engine then gateway; enter profile manually; mark unidentified |
| Live data stops | Adapter disconnected, timeout, bus-off | Check log; emergency stop; reconnect; active mode resets to listen-only |
| Clear codes fails | Session not active, NRC, module refuses | Check confirmation and NRC; never retry blindly |
| K-line init fails | Pin 7 not populated, no pull-up, wrong address | Scope K-line; check J4; try engine address 0x01 |
| K-line works but no response | 5-baud sync/keywords mismatch | Capture sync/keyword bytes; try ISO 9141 vs KWP framing |
| OTA fails at `OTA_BEGIN` | Image too large, wrong file, no OTA partition | Use `build/openvag.bin`; check partition table; check SHA |
| OTA fails at `OTA_END` | SHA mismatch, power/USB interruption | Reboot; retry; recovery via BOOT + esptool |
| Device reboots after OTA | New image invalid / rollback | Check serial log on UART0; reflash factory image |
| 5V rail low | USB source weak, diode drop, buck not running | Measure TP2; USB current; PGOOD; check L1/U3 |
| 3V3 rail low | LDO thermal/current, short | Measure TP3; current; check U4 and decoupling |
| Board resets when connecting OBD | Supply transient, ground bounce | Connect ground first; check TVS/fuse; bench supply current limit |
| CAN errors only with adapter connected | Extra termination fitted | Remove R42/R43; check no 120 Ω on adapter |
| AP `OpenVAG-XXXX` not visible | Radio did not start; wrong SSID | UART0 log should print the SSID/password; rescan; use the last 4 serial characters |
| Mobile page does not load | Phone still on another network, wrong address | Disable mobile data or "private DNS"; open `http://192.168.4.1` explicitly (not HTTPS) |
| Page shows "offline" | Left the AP, firmware hung, scan in progress | Rejoin the AP; check UART0; the page polls every 2 s |
| Adapter resets when AP starts | 3.3 V LDO cannot supply Wi-Fi peak | Power from USB; do not use wireless until the rail is fixed (Rev B regulator) |
| Wi-Fi range is short | TX capped at 8.5 dBm by design | Expected on Rev A; stay within a few metres; do not raise the cap without a hardware change |
| BLE cannot enable active mode | Intentional safety rule | Use the Wi-Fi page or USB for active diagnostics |
| Clear returns "hold the BOOT button" | Physical-presence gate on fault-code clear | Hold BOOT (SW2) on the adapter while pressing Clear, or clear over USB |
| Mobile scan takes a long time | 13 modules, each with a 300 ms open timeout | Normal; do not refresh mid-scan; use STOP to abort |
| Enclosure does not close | 3D print tolerance, USB/JST height | Check standoffs, connector openings, antenna clearance |

## Logs to collect

- Desktop session JSONL (`~/.openvag/sessions/.../events.jsonl`).
- UART0 log at 115200 on TP13/TP14.
- CAN trace with timestamps (listen-only).
- Photos of the board and connector orientation.
- Exact firmware version, hardware revision and serial.

## Safety

If the adapter or vehicle behaves unexpectedly, press **Emergency stop**, disconnect USB, turn
the ignition off, and do not reconnect until the cause is understood. See `docs/safety.md`.
