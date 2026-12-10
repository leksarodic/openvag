# Testing

## 1. Test levels

| Level | What it proves | What it does not prove |
|---|---|---|
| Unit | C/Python code behaves as specified | Hardware, timing on a real bus |
| Simulator | Desktop ↔ simulator protocol and scan flow | Firmware on silicon, vehicle behaviour |
| Bench | Board powers up, CAN/K-line/USB work | Vehicle-specific module behaviour |
| Vehicle | The named car answers the requests | Other model years, other modules |
| Environmental | EMC/transient/thermal robustness | — (not performed) |

Do not promote a feature to "supported" on the vehicle list until it has a vehicle result.

## 2. Firmware host unit tests

These compile the portable protocol layers without ESP-IDF:

```bash
cd firmware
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

Coverage:

- COBS round-trip and overflow handling;
- CRC-32 IEEE vector;
- SHA-256 "abc" vector;
- frame encode/decode, bad CRC, max body;
- KWP builders, DTC parse, measuring-block formula decode, negative response;
- ISO-TP single-frame, multi-frame reassembly and flow control;
- UDS builders/parsers;
- K-line checksum/frame verify;
- TP 2.0 open, two requests with continuing sequence numbers, keep-alive, close, replaying the
  published 26-byte measuring-block exchange.

## 3. Firmware build

```bash
cd firmware
. $IDF_PATH/export.sh
idf.py set-target esp32s3
idf.py build
```

Expected: `openvag.bin` generated, fits the 1.25 MiB factory partition. The current build with
Wi-Fi + BLE is ~1.02 MiB (19% free); without the radio it was ~242 KiB.

### Embedded mobile page

```bash
python3 - <<'EOF'
import pathlib, re
html = pathlib.Path("firmware/components/webui/web/index.html").read_text()
pathlib.Path("/tmp/openvag_mobile.js").write_text(re.search(r"<script>(.*)</script>", html, re.S).group(1))
EOF
node --check /tmp/openvag_mobile.js
```

CI runs this in the `mobile-ui` job. It catches script syntax errors only; it cannot test the
HTTP API or the browser behaviour.

## 4. Desktop tests

```bash
cd desktop
python -m pytest -q
```

Coverage:

- frame codec (CRC, COBS, round-trip, bad CRC, 2 KiB body);
- KWP builders/parsers/formulas;
- TP 2.0 and ISO-TP segmentation helpers;
- simulator end-to-end: HELLO, INFO, scan, VIN, module identification, DTC read, DTC clear,
  live-data polling, timeout injection;
- report exporters.

## 5. Simulator scenarios

The simulator is a protocol-level virtual vehicle with a virtual CAN bus, TP 2.0 servers and 13
PQ35 modules. Start it and connect the desktop:

```bash
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --mode drive
python -m openvag_app --tcp 127.0.0.1:5555
```

Fault injection:

```bash
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --timeout-module 0x01
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --malformed-module 0x03
python -m simulator.vag_sim --tcp 127.0.0.1:5555 --disconnect-after 20
```

Expected: the scan continues on a module timeout, shows a parse warning on malformed data, and
the client reports the disconnect. No automatic retransmission storms. A normal scan reports 13
modules including the gateway, engine, ABS, airbag, cluster, central electronics and convenience
modules.

## 6. Automated bench bring-up tool

`tools/bench_check.py` connects to a real adapter or the simulator and records the adapter's own
state:

```bash
# Simulator smoke test
python tools/bench_check.py --tcp 127.0.0.1:5555 --active --can-id 0x123 --can-data 0102 --scan

# Real adapter
python tools/bench_check.py --serial /dev/cu.usbmodem* --active --scan --out bench-result.json
```

It checks device identity, listen-only default, PGOOD, VBAT sense, CAN controller state, heap,
explicit active-mode entry, optional CAN transmit, return to listen-only, and an optional read-only
scan. A CAN transmit check still requires a terminated bench bus with a second node. It writes a
JSON report and never claims vehicle compatibility.

## 7. Hardware bench checklist

Complete every item before connecting to a vehicle. Record the results in
`docs/test-results.md`.

### Power

- [ ] USB-only: 5V_SYS 4.6–4.9 V, 3V3 3.25–3.35 V, current <100 mA.
- [ ] 12 V OBD: VBAT_PROT ≈12 V, 5V_SYS 4.8–4.95 V, 3V3 3.25–3.35 V, current <150 mA.
- [ ] Reverse polarity: no current, no damage.
- [ ] 24 V input for 10 s: no damage, rails within limits (bench only).
- [ ] PGOOD high after startup.
- [ ] No excessive temperature on U3/U4 after 10 minutes.

### CAN

- [ ] Listen-only: adapter does not ACK or transmit.
- [ ] Active: transmits a frame, analyzer sees correct ID/data.
- [ ] 500 kbit/s, 11-bit and 29-bit IDs.
- [ ] Bus-off (disconnect CANL) reported; recovery works; no infinite loop.
- [ ] No 120 Ω resistance across CANH/CANL with the board unpowered (measure with a meter).
- [ ] CANH/CANL ESD diodes not shorted.

### K-line

- [ ] 5-baud init waveform on a scope.
- [ ] TX/RX level translation 3.3 V ↔ 5 V.
- [ ] 510 Ω pull-up to VS, no short to GND.
- [ ] J4 removal disables the pull-up.

### USB and firmware

- [ ] Enumerates on macOS, Windows and Linux.
- [ ] HELLO/INFO returns hardware A, firmware version, serial.
- [ ] OTA update succeeds; power-cut at 50% leaves the previous image bootable.
- [ ] BOOT + RESET recovery with esptool.
- [ ] Emergency stop returns to listen-only.

### Wireless (Wi-Fi AP + BLE)

- [ ] AP `OpenVAG-XXXX` appears within 5 s of boot; password `openvag-xxxx` joins.
- [ ] `http://192.168.4.1` loads on iOS Safari and Android Chrome.
- [ ] `/api/info` and `/api/status` return valid JSON; mode shows listen-only.
- [ ] BLE device `OpenVAG` advertises; status characteristic returns the same JSON.
- [ ] BLE write `active` is rejected; write `listen` aborts.
- [ ] With active mode on, mobile scan returns 13 modules and the same VIN as USB.
- [ ] Emergency stop from the phone aborts a live-data loop and drops to listen-only.
- [ ] Clear over Wi-Fi is refused unless BOOT is held; with BOOT held it succeeds.
- [ ] **Measure TP3 (3V3) and input current with the AP active at 1 m and 5 m.** Confirm no sag
      below 3.2 V, no reset over 10 minutes, and check U4 temperature.
- [ ] Repeat with a laptop connected to USB to confirm the diode-OR path and ground reference.

### Mechanical

- [ ] USB-C and JST align with enclosure openings.
- [ ] Buttons accessible, LEDs visible.
- [ ] Antenna keepout free of copper/metal.
- [ ] Mounting screws do not short the PCB.
- [ ] Label the enclosure with the AP SSID/password derived from the serial.

## 8. Real-vehicle checklist (Golf V BKC)

Do this only after the bench checklist passes and with the owner's consent.

- [ ] Connect with ignition off; adapter powers from OBD.
- [ ] Listen-only CAN monitor shows traffic; no ACK.
- [ ] Enable active diagnostics explicitly.
- [ ] Gateway installation list (`1A 9F`) — record raw response.
- [ ] VIN from cluster (`1A 90`) — compare with the registration document.
- [ ] Engine identification (`1A 9B`, `1A 91`, `1A 9A`).
- [ ] Engine DTC read (`18 02 FF 00`).
- [ ] Measuring blocks 001, 003, 004, 010, 011, 013 at idle; record raw and decoded values.
- [ ] Clear a known, safe DTC only with explicit confirmation (e.g., after fixing a fault).
- [ ] Emergency stop, disconnect, reconnect; ensure listen-only on reconnect.
- [ ] Record the session JSON and export a report.

If a module refuses a request, record the NRC and do not guess. If TP 2.0 timing fails, capture
the CAN trace before changing constants.

## 9. Environmental tests (not performed)

- ISO 7637-2 pulses 1, 2a, 2b, 3a, 3b, 4, 5.
- ISO 16750-2 load dump, jump start, reverse polarity, superimposed AC.
- ISO 10605 ESD.
- CISPR 25 conducted/radiated emissions.
- Thermal soak at −40 °C and +85 °C.

Do not claim any of these without a test report.
