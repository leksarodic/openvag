# OpenVAG Firmware

ESP-IDF 6.1 firmware for the ESP32-S3-WROOM-1-N8R2 adapter.

## Layout

```
main/                       application entry point, LEDs, boot policy
components/
  can/                      TWAI init, listen-only/active, filters, bus-off
  tp20/                     VW TP 2.0 transport (pure C, host tested)
  isotp/                    ISO 15765-2 (pure C, host tested)
  kwp/                      KWP2000 builders/parsers (pure C, host tested)
  uds/                      UDS builders/parsers (pure C, host tested)
  kline/                    ISO 9141 K-line framing + UART/L9637 driver
  diagnostics/              session orchestration (TP 2.0 / ISO-TP)
  usb_protocol/             COBS/CRC framing, USB Serial/JTAG server, OTA, SHA-256
  device_info/              hardware/firmware/serial/capabilities
  storage/                  NVS settings
test/                       host tests for the portable layers
partitions.csv              factory + two OTA slots
sdkconfig.defaults          target, console, TWAI, rollback
```

## Build

```bash
. $IDF_PATH/export.sh
idf.py set-target esp32s3
idf.py build
```

Output: `build/openvag.bin`. Current size ~229 KiB; the factory partition is 1 MiB.

## Flash

Hold BOOT (SW2), tap RESET (SW1), release BOOT; then:

```bash
idf.py -p /dev/cu.usbmodem* flash
```

The application USB port is the framed protocol, not a text console. UART0 debug is on
GPIO43/44 (TP13/TP14) at 115200.

## Safety defaults

- CAN starts in **listen-only**.
- `SET_MODE(active)` is required before any diagnostic transmission.
- No periodic messages except TP 2.0 ACKs/keep-alive while a channel is open.
- Emergency stop aborts sessions and returns to listen-only.
- OTA verifies size + SHA-256 and uses ESP-IDF rollback.

## Tests

The portable layers compile without ESP-IDF:

```bash
clang -std=c11 -Wall -Wextra -Werror \
  -Icomponents/usb_protocol/include -Icomponents/tp20/include \
  -Icomponents/isotp/include -Icomponents/kwp/include \
  -Icomponents/uds/include -Icomponents/kline/include \
  test/test_main.c components/usb_protocol/ov_frame.c \
  components/usb_protocol/ov_sha256.c components/tp20/ov_tp20.c \
  components/isotp/ov_isotp.c components/kwp/ov_kwp.c \
  components/uds/ov_uds.c components/kline/ov_kline.c \
  -o /tmp/openvag_host_tests -lm
/tmp/openvag_host_tests
```

Current status: all host tests pass; firmware builds. Bench and vehicle testing are pending.
See `../docs/test-results.md`.

## Protocol

The USB protocol is COBS-framed with a 7-byte header, sequence number and CRC-32. The complete
message table and error codes are in `../docs/protocol-architecture.md`.

## Limitations

- Classical CAN only (no CAN-FD).
- Wi-Fi/BLE disabled.
- TP 2.0 timing is based on community data; validate on the car.
- Legacy TWAI driver is used in ESP-IDF 6.1; migration to `esp_twai` is planned.
