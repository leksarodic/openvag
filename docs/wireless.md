# Wireless (Wi-Fi AP + BLE)

OpenVAG Rev A can expose a local Wi-Fi access point and a BLE status service. The primary mobile
path is the browser UI over Wi-Fi; BLE is for discovery and safe status/emergency control.

## Wi-Fi access point

| Item | Value |
|---|---|
| SSID | `OpenVAG-XXXX` (last two bytes of the Wi-Fi MAC, uppercase hex) |
| Password | `openvag-xxxx` (same bytes, lowercase hex); derived, not a secret |
| Address | `http://192.168.4.1` |
| Security | WPA2-PSK, local only, no internet |
| Max clients | 4 |
| TX power | capped at 8.5 dBm in firmware |

The desktop shows the adapter serial (12 hex characters). The last four characters are `XXXX`.
Label the enclosure with the SSID/password before putting it into service.

### Mobile workflow

1. Connect the phone to `OpenVAG-XXXX`.
2. Open `http://192.168.4.1` in the browser.
3. Read the adapter status.
4. Press **Enable active diagnostics** and confirm.
5. **Scan vehicle**, open a module row, read fault codes or start live data.
6. To clear fault codes, hold the adapter BOOT button while pressing **Clear**.
7. Press **STOP** at any time to abort and return to listen-only.

The mobile page is static, served from the firmware. It has no cloud dependency.

## HTTP API

All responses are JSON. The API is intentionally small; scan orchestration lives in the firmware
for the mobile view.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/info` | Hardware, firmware, serial, mode, AP credentials, IP |
| GET | `/api/status` | Mode, CAN state/bitrate/counters, VBAT, PGOOD, heap |
| POST | `/api/mode` | `{"active":true|false}`; explicit active mode |
| GET | `/api/scan` | Read-only 13-module scan (identification, VIN, DTCs) |
| GET | `/api/live?module=1&group=11` | Read one measuring group |
| GET | `/api/live/stop` | Close the live channel |
| POST | `/api/dtc/clear` | `{"module":1,"confirm":"CLEAR"}` **and** the adapter BOOT button held |
| POST | `/api/emergency` | Abort and return to listen-only |

The scan endpoint requires active mode. It never clears codes. Clearing requires the literal
`CLEAR`, an explicit module and the **BOOT button held on the adapter**. The button is the only
physical-presence gate: it keeps a bystander on the AP from wiping fault memory, without adding
accounts or a provisioning workflow.

## BLE

- Device name: `OpenVAG`
- Service: `0xFFF0`
- Status characteristic: `0xFFF1` (read, JSON)
- Control characteristic: `0xFFF2` (write)

BLE control accepts `listen` and `emergency` only. It **rejects `active`**: enabling active
diagnostics over an unauthenticated BLE link would be unsafe. Use the Wi-Fi browser or USB to
enable active mode.

BLE is not a full diagnostic transport. It is for discovery, status and a safe emergency stop.

## Power and thermal constraints (important)

The ESP32-S3 Wi-Fi PA draws up to ~340 mA at 21 dBm (datasheet, 100% TX). Rev A uses a
**TPS7B8233-Q1 300 mA LDO** on the 3.3 V rail. Full-power Wi-Fi would exceed that rail.

Firmware therefore:

- caps Wi-Fi TX at **8.5 dBm** (`esp_wifi_set_max_tx_power(34)`);
- starts the AP and BLE at boot, with no internet uplink;
- keeps wireless outside the wired power budget (estimated ~240 mA worst case, not measured).

This is a **bench-verification item**. If the adapter resets or browns out with Wi-Fi active, do
not use the radio; a Rev B board should replace U4 with a 3.3 V buck rated for at least 1 A
(for example an automotive 36–60 V buck) and add bulk capacitance. Do not claim full-power Wi-Fi
operation.

## Battery drain

The Wi-Fi AP and BLE keep the ESP32 active. Do not leave the adapter connected to a vehicle with
the ignition off for long periods. Disconnect it when diagnostics are finished.

## Security

- The AP is local and WPA2-protected, but the password is derived from the SSID, which is
  broadcast. **It is a convenience, not a secret.** Anyone within radio range who can see the SSID
  can derive the password and join. Do not use the AP near untrusted people or in a shared space.
  For a stronger deployment, change the derivation to a per-device random secret stored in NVS and
  provision it over USB.
- Anyone on the AP can enable active diagnostics and read data. Clearing fault memory additionally
  requires the BOOT button to be held, which a remote client cannot do.
- There is no user account, audit log or per-user permission; the page is a single-user tool.
- No cloud, no remote access, no port forwarding. Do not expose the AP to a public network.
- BLE active mode is blocked.
- OTA over Wi-Fi is **not** enabled; firmware updates go over USB.

## Not implemented

- Station mode / joining an existing Wi-Fi network.
- mDNS (`openvag.local`).
- OTA over Wi-Fi.
- BLE diagnostic transport.
- Captive portal DNS.
- User accounts or per-user audit.
