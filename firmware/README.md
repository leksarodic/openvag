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
  webui/                    Wi-Fi SoftAP, HTTP/JSON API, embedded mobile page, BLE GATT
  device_info/              hardware/firmware/serial/capabilities, VBAT/PGOOD status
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

Output: `build/openvag.bin`. Current size ~1.01 MiB with Wi-Fi + BLE; the factory partition is
1.25 MiB (19 % free). Prebuilt images are in `releases/`.

## Wi-Fi and BLE

The build enables a WPA2 SoftAP (`OpenVAG-XXXX`, `http://192.168.4.1`) with an embedded mobile
page and a BLE status/emergency-stop service. Wi-Fi TX is capped at 8.5 dBm because the Rev A
300 mA 3.3 V LDO is below the ESP32-S3 full-power peak. Do not raise the cap without a hardware
change and bench evidence. BLE refuses active diagnostics. Details: `docs/wireless.md`.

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
- Wi-Fi AP and BLE start at boot; the CAN layer still starts listen-only. Active mode over the
  mobile page requires an explicit confirmation. BLE cannot enable active mode.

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
- Wi-Fi is capped at 8.5 dBm and not bench-validated on Rev A; range is short.
- BLE is status/emergency-stop only, not a diagnostic transport.
- TP 2.0 timing is based on community data; validate on the car.
- Legacy TWAI driver is used in ESP-IDF 6.1; migration to `esp_twai` is planned.
