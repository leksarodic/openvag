# Firmware Installation

## 1. Prerequisites

- ESP-IDF **6.1.x** (tested with 6.1.1)
- Python 3.11+ for the ESP-IDF tools
- USB-C cable and a Mac, Windows or Linux host

```bash
git clone --recursive https://github.com/espressif/esp-idf.git
cd esp-idf
git checkout v6.1.1
./install.sh esp32s3
. ./export.sh
```

## 2. Build

```bash
cd firmware
idf.py set-target esp32s3
idf.py build
```

The build produces:

- `build/openvag.bin` — application image
- `build/bootloader/bootloader.bin`
- `build/partition_table/partition-table.bin`
- `build/ota_data_initial.bin`

The partition table is `firmware/partitions.csv`:

| Partition | Offset | Size | Purpose |
|---|---|---|---|
| nvs | 0x9000 | 24 KiB | settings |
| otadata | 0xF000 | 8 KiB | OTA state |
| phy_init | 0x11000 | 4 KiB | RF calibration data |
| factory | 0x20000 | 1.25 MiB | factory/recovery app |
| ota_0 | 0x160000 | 1.8125 MiB | OTA slot A |
| ota_1 | 0x330000 | 1.8125 MiB | OTA slot B |
| nvs_keys | 0x500000 | 4 KiB | reserved |

The slot size grew when the Wi-Fi/BLE stack was added; the image is roughly 1.0 MiB and the
factory slot still has about 19 % free. If you have an older partition table on the device, flash
the new `partition-table.bin` at `0x8000` together with the application; the old `ota_0`/`ota_1`
offsets are not compatible.

## 3. Flash over USB

The adapter uses the ESP32-S3 **USB Serial/JTAG** controller on GPIO19/20. No USB-UART bridge is
needed.

1. Connect USB-C.
2. If the application is running, hold **BOOT** (SW2), tap **RESET** (SW1), release BOOT. The ROM
   downloader appears.
3. Flash:

```bash
idf.py -p /dev/cu.usbmodem* flash
```

On Windows use the COM port, e.g. `idf.py -p COM7 flash`. On Linux use
`/dev/ttyACM0` and add your user to `dialout`.

4. Reset the board. The application starts in **listen-only** mode.

After flashing, the USB CDC port is the binary protocol, not a text console. Debug logs are on
UART0 (GPIO43 TX / GPIO44 RX, 115200 8N1) at the TP13/TP14 test pads.

## 4. Monitor

```bash
idf.py -p /dev/cu.usbmodem* monitor
```

If the monitor cannot open the port because the application owns it, use a UART adapter on
TP13/TP14 instead. The USB port is reserved for the framed protocol.

## 5. OTA update

The desktop application has **Update firmware…** in the toolbar. It:

1. reads the `.bin`, computes SHA-256;
2. sends `OTA_BEGIN`, chunks (4 KiB), `OTA_END`;
3. the firmware verifies size and SHA-256, calls `esp_ota_set_boot_partition`, and reboots;
4. the bootloader keeps the previous image if the new image fails to boot; the app calls
   `esp_ota_mark_app_valid_cancel_rollback()` after a successful start.

Do not disconnect USB during OTA. For recovery, use BOOT + RESET and `esptool.py`:

```bash
esptool.py --chip esp32s3 -p /dev/cu.usbmodem* write_flash \
  0x0 build/bootloader/bootloader.bin \
  0x8000 build/partition_table/partition-table.bin \
  0xf000 build/ota_data_initial.bin \
  0x20000 build/openvag.bin
```

## 6. Serial device names

| OS | Typical device |
|---|---|
| macOS | `/dev/cu.usbmodem*` |
| Linux | `/dev/ttyACM0` |
| Windows 10/11 | `COMx` (class-compatible CDC, no driver needed) |

The desktop auto-detects ports and marks likely adapters. If multiple Espressif devices are
present, use the device serial shown in the app after connection.

## 7. First boot checklist

- Green power LED on.
- Blue status LED: solid when USB is connected, slow blink otherwise.
- Desktop `Connect` succeeds and shows hardware revision A, firmware version and serial.
- `CAN: listen-only` is shown. No transmission occurs until **Scan vehicle** or live data is
  explicitly started.
- `Emergency stop` returns the adapter to listen-only.

## 8. Troubleshooting

See `docs/troubleshooting.md`. The most common issues are a charge-only USB cable, the wrong
serial port, or the application holding the port open while `idf.py monitor` tries to use it.
