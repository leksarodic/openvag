# ADR-0009: Wi-Fi AP + BLE for mobile access

- Status: Accepted (Rev A limited power)
- Date: 2026-12-10

## Context

The adapter should be usable from a phone browser without installing a desktop application.
ESP32-S3 supports 2.4 GHz Wi-Fi (802.11b/g/n) and Bluetooth LE 5. It does not support Bluetooth
Classic.

The Rev A 3.3 V rail uses a 300 mA TPS7B8233-Q1 LDO. ESP32-S3 Wi-Fi TX peaks at ~340 mA at
21 dBm, so full-power Wi-Fi is outside the rail's rating.

## Decision

1. Provide a **Wi-Fi access point** and an embedded mobile web UI/HTTP API.
2. Cap Wi-Fi TX power at **8.5 dBm** in firmware.
3. Provide a **BLE GATT status service** and a control characteristic for `listen` and
   `emergency` only. Reject `active` over BLE.
4. Gate fault-code clear over the AP on the physical BOOT button.
5. Keep USB as the primary desktop transport and the OTA path.
6. Treat full-power Wi-Fi as a **Rev B hardware change**, not a Rev A promise.

## Rationale

- Browser access is universal on iOS/Android; Web Bluetooth is not reliable on iOS.
- An AP on the adapter needs no existing network and no cloud.
- The 8.5 dBm cap is sufficient for a phone within a few metres and keeps the LDO within a
  plausible peak budget. It must be bench-verified.
- Unauthenticated BLE must never enable active diagnostic transmission.
- The AP password is SSID-derived and therefore public; the BOOT-button gate protects the one
  destructive operation instead of pretending the link is authenticated.
- OTA over Wi-Fi would add a large attack surface; USB OTA is already implemented.

## Consequences

- Rev A radio use is range-limited and requires bench validation.
- Battery drain is significant while the AP is active; disconnect after use.
- A future Rev B should use a 1 A+ 3.3 V buck and add bulk capacitance before claiming full-power
  Wi-Fi or long-range operation.
- The mobile UI duplicates a subset of the desktop scan/KWP logic in firmware; the desktop remains
  the reference implementation.
