# Safety

This is automotive diagnostic hardware connected to a safety-critical vehicle network. Safety
takes priority over features. Read this before connecting the adapter to a car.

## 1. Electrical safety

- The adapter is powered from OBD pin 16 (KL30) and/or USB. It is **not** galvanically isolated
  from the vehicle. When a laptop is connected and charging, the laptop ground and vehicle ground
  are tied together. Use a reliable, undamaged charger and avoid touching exposed vehicle ground
  and laptop metal simultaneously in wet conditions.
- Do not connect the adapter to a vehicle with a known battery/charging-system fault, a loose
  battery terminal, or a disconnected ground strap.
- Do not hot-plug the OBD connector while the ignition is on unless necessary; connect first, then
  turn ignition on. Disconnect after turning ignition off.
- The board has ESD and transient protection, but it is **not** validated to ISO 7637-2 or
  ISO 16750. Do not use it for production, fleet or warranty work until those tests are done.
- The CAN transceiver is 5 V; the ESP32 is 3.3 V. Never probe or inject voltages into the board.
- The board does not terminate the CAN bus. Do not add a 120 Ω resistor; the vehicle already has
  termination.

## 2. Communication safety

1. **Boot in listen-only.** TWAI starts listen-only. No ACK, no error frames, no transmission.
2. **Active mode is explicit.** The user must press "Enable active diagnostics". The firmware
   refuses DIAG_* commands in listen-only mode.
3. **No automatic transmissions.** Connecting, scanning for adapters, reading device info and
   passive CAN logging never transmit on the vehicle bus.
4. **No periodic messages.** The only unsolicited traffic is TP 2.0 ACK/keep-alive during an open
   channel, and only while a session is active. The channel closes after 5 s of inactivity.
5. **Bounded retries.** TP 2.0 retransmits an ACK only within its negotiated T1. Diagnostic
   requests are not blindly replayed; a timeout is reported to the user.
6. **Bus-off handling.** On bus-off, the firmware stops transmitting, waits 1 s, attempts recovery
   up to 3 times, then requires the user to re-enable active mode. It never loops forever.
7. **Emergency stop.** A dedicated command aborts operations and closes channels immediately.
8. **Disconnect handling.** USB disconnect closes all channels and returns to listen-only.
9. **Logging.** Every request and response is logged with timestamps, module, raw bytes and result.
   The log is local and never uploaded automatically.

## 3. Read versus write

Even "read-only" diagnostic queries transmit request frames to the vehicle. The UI makes this
explicit:

- Passive monitor: **no transmission**.
- Active diagnostics: **transmits read requests**. The button says "Start active diagnostics
  (transmits on CAN)".
- DTC clear: **modifies ECU fault memory**. Separate confirmation.
- Coding/adaptation: **modifies configuration**. Disabled in this release.
- Output tests: **actuates components**. Disabled; can move pumps, fans, injectors or brakes on
  some modules.

Never treat ordinary vehicle CAN traffic as safe to replay into another vehicle. Frames are
vehicle- and configuration-specific. The "replay" feature does not exist.

## 4. Vehicle-specific hazards

- **Airbag module (0x15):** read-only identification and DTCs. Never send coding, adaptation,
  basic settings or output tests.
- **ABS/ESP (0x03):** read-only. Do not actuate valves or pumps.
- **Steering assist (0x44):** read-only. Coding changes can affect steering assistance.
- **Immobilizer (0x25):** identification only. No security access, no key adaptation.
- **Gateway (0x19):** installation list and identification only. Coding the gateway can disable
  modules or change bus topology.
- **Engine (0x01):** measuring blocks and DTCs. Do not run basic settings or output tests while
  the engine is running unless the workshop procedure explicitly requires it.

## 5. Data safety

- Clearing DTCs erases freeze frames and can reset readiness monitors. It may cause an emissions
  test failure. The confirmation dialog states this.
- Backups: before any future write operation, the original coding/adaptation is saved with a
  SHA-256 checksum and a timestamp. Restore is a separate, confirmed action.
- Session logs may contain VIN, part numbers and fault data. They are personal data; store them
  accordingly and do not upload them without consent.

## 6. Firmware update safety

- Do not update firmware with the adapter connected to a vehicle if it can be avoided. Power the
  adapter from USB only during OTA.
- Keep the USB cable connected until the update completes and the device reboots.
- Recovery requires holding BOOT and tapping RESET, then flashing over the ROM USB downloader.
  This is documented in `docs/firmware-installation.md`.
- A failed update must leave the previous application bootable. The partition table has two OTA
  slots; verify this on the bench before trusting it.

## 7. Reporting a safety issue

Do not open a public issue for a vulnerability that could cause vehicle damage or injury. Follow
`SECURITY.md`.
