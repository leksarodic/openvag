# Assembly Guide

## 1. Before you start

- Read `docs/safety.md`.
- Work at an ESD-safe bench. Use a grounded wrist strap.
- Have the stencil, solder paste, tweezers, magnification, multimeter and a current-limited supply.
- Do not connect the board to a vehicle until the full bench checklist in `docs/testing.md` passes.

## 2. Bill of materials

Use `hardware/manufacturing/bom/openvag-bom.csv`. The following are **not fitted**:

- D3 (second TVS; footprint omitted in Rev A)
- L2 (optional common-mode choke)
- R42, R43, C28 (optional split termination; never fit in a vehicle)

U4 is a TPS7B8233 in HVSSOP-8. The 3D STEP uses a SOIC-8 placeholder for U4; the pads and
footprint are correct.

## 3. Stencil and paste

1. Order a 0.10–0.12 mm stainless stencil from the same Gerber set (`F.Paste`).
2. Apply lead-free SAC305 paste. Use a squeegee at 45°.
3. Place U1 (ESP32-S3-WROOM-1), U2, U3, U4, U5, U6, U7, U8, Q1 and the USB-C/JST connectors first.
4. Place passives. Check orientation of:
   - D1 (SMC TVS, cathode band),
   - D2/D10/D11 (zener cathode band),
   - D4 (PESD2CAN pin 3 common cathode to GND),
   - D5/D6 (TVS; bidirectional),
   - LEDs (cathode to the GPIO side),
   - U1 (antenna end at the board edge, keepout clear),
   - J2 USB-C (opening at the right edge).
5. Reflow with a lead-free profile. A typical SAC305 profile: 150–200 °C preheat 60–120 s,
   peak 235–245 °C, time above 217 °C 45–90 s, cool <4 °C/s. Follow the paste datasheet.
6. Inspect under magnification. Fix bridges and tombstones before power-up.

## 4. First power-up (USB only)

1. Set a lab supply to **5.0 V, 100 mA limit**. Do not connect OBD power.
2. Connect USB-C. Measure:
   - `TP2` 5V_SYS: 4.6–4.9 V (diode drop),
   - `TP3` 3V3: 3.25–3.35 V,
   - current: <100 mA (no Wi-Fi).
3. If current is high or a rail is missing, disconnect and inspect U3/U4 for orientation and
   shorts.
4. The green power LED should be on. The blue status LED should blink if USB is not enumerated.
5. Connect USB to the computer. The adapter should enumerate as a USB Serial/JTAG CDC device.

## 5. OBD power test (bench, no vehicle)

Use a bench supply with a 1 A limit and a series 100 Ω resistor for the first test, or a current-
limited supply set to 12 V / 150 mA.

1. Connect 12 V to J1 pin 1 (VBAT), ground to J1 pin 2 (GND).
2. Measure:
   - `TP1` VBAT_PROT: ~12 V,
   - `TP2` 5V_SYS: 4.8–4.95 V,
   - `TP3` 3V3: 3.25–3.35 V,
   - input current: <150 mA.
3. Reverse the supply polarity briefly (current-limited). The board must not draw current; Q1
   blocks. Do not repeat this on a vehicle.
4. Check `TP11` BUCK_PGOOD: high (3.3 V) after startup.
5. Check the CAN silent jumper J3: 1–2 = normal, 2–3 = silent. Default is 1–2.

## 6. CAN bench test

1. Build a bench CAN bus with two nodes and **one 120 Ω termination at each end**. The adapter
   is a stub and must not add termination.
2. Connect CANH to J1 pin 3, CANL to J1 pin 4.
3. Power the adapter from USB or 12 V.
4. In listen-only mode, the adapter must not ACK or transmit. Verify with a CAN analyzer.
5. Enable active mode from the desktop. Send a raw frame with `CAN_SEND` (desktop test tool or
   Python client). Verify the analyzer sees it.
6. Disconnect CANL and confirm the adapter reports bus errors/bus-off and recovers without
   locking up.
7. Reconnect and confirm recovery.

## 7. K-line bench test

1. Connect a 12 V K-line pull-up test fixture to J1 pin 5 (510 Ω to 12 V is already on the board;
   do not add a second pull-up).
2. Run the 5-baud init from the desktop/test tool and observe the waveform on a scope.
3. This is optional for the Golf V CAN path. Do not block the first vehicle test on K-line.

## 8. Buttons, LEDs and test points

- SW1 (reset) resets the ESP32. SW2 (boot) pulls GPIO0 low for the ROM downloader.
- LEDs: power (green), status (blue, GPIO38), CAN activity (amber, GPIO39).
- Test points are on the bottom side: TP1 VBAT_PROT, TP2 5V_SYS, TP3 3V3, TP4 GND, TP5 CANH,
  TP6 CANL, TP7 K-line, TP8 CAN_TX, TP9 CAN_RX, TP10 EN, TP11 PGOOD, TP12 VBAT_SENSE,
  TP13 UART0_TX, TP14 UART0_RX.

## 9. Enclosure

1. Print `hardware/enclosure/openvag-enclosure-base.stl` and `-lid.stl` in PETG or ASA.
2. Use 4 × M2.5 × 8 mm self-tapping screws. The base has 2.2 mm pilot holes.
3. Install the board on the standoffs before closing. The USB-C and JST openings are on the short
   walls.
4. Keep the ESP32 antenna area free of metal. Do not use metallic labels or foil tape.
5. Label the outside with the Wi-Fi SSID and password: `OpenVAG-XXXX` / `openvag-xxxx`, where
   `XXXX` is the last four characters of the adapter serial (shown by the desktop app and the
   mobile page). Keep the label non-metallic.
6. Perform a fit check before potting or conformal coating. No potting is specified.

## 10. Cable assembly

The PCB uses a 6-pin JST-GH connector, not a PCB-mounted 16-pin OBD plug. Build an OBD pigtail:

| J1 pin | Signal | OBD-II pin |
|---|---|---|
| 1 | VBAT | 16 |
| 2 | GND | 4 and 5 |
| 3 | CANH | 6 |
| 4 | CANL | 14 |
| 5 | K-line | 7 |
| 6 | IGN | 1 (optional) |

Use 26–28 AWG twisted pair for CANH/CANL, keep the stub short, and add strain relief. Do not
connect pins 2, 10 or 15. The cable is not a substitute for the vehicle fuse; F1 is a resettable
PTC, not a vehicle fuse.
