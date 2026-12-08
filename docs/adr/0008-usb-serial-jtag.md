# ADR-0008: USB Serial/JTAG for the first release

- Status: Accepted
- Date: 2026-12-08

## Context

The ESP32-S3 exposes a native USB Serial/JTAG controller and a USB OTG controller on the same
D+/D- pins. Options:

1. USB Serial/JTAG (built into the ROM and ESP-IDF), class-compatible CDC.
2. TinyUSB CDC-ACM with a custom VID/PID and descriptors.
3. A separate USB-UART bridge (CP2102/CH340).

## Decision

Use **USB Serial/JTAG** for the Rev A application protocol and for recovery flashing. Keep the
binary protocol independent of the USB transport so a future TinyUSB or Wi-Fi transport can be
added without changing the desktop protocol.

## Rationale

- No managed component or custom descriptor risk; builds offline with the ESP-IDF checkout.
- Works on macOS and Linux without a driver; Windows 10/11 binds the class-compatible CDC driver.
- The ROM downloader is always available (hold BOOT, tap RESET), which gives a reliable recovery
  path even if the application or OTA is broken.
- Device identity is carried by the protocol (`HELLO`/`INFO`), not by a custom VID/PID.
- OTA over the application protocol is implemented for normal updates.

## Consequences

- The USB device uses Espressif's VID/PID, so multiple Espressif devices may look similar. The
  desktop identifies the adapter by protocol handshake and serial number.
- A production revision should consider a custom VID/PID and TinyUSB descriptors; the protocol
  layer is already transport-agnostic.
- USB Serial/JTAG and USB OTG cannot be used simultaneously; debug logging is on UART0 test pads.
