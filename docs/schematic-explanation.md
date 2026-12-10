# Schematic Explanation

The editable KiCad schematic is `hardware/kicad/openvag.kicad_sch`; the PDF is
`hardware/manufacturing/schematic/openvag-schematic.pdf`. The schematic is drawn in a
net-label style: each pin has a short wire and a named label, which keeps the single-sheet A0
drawing readable and makes the netlist easy to audit.

## 1. Input protection and reverse polarity

`J1` pin 1 is OBD pin 16 (KL30). `F1` is a 0.75 A hold PTC. `D1` is an SMCJ33CA bidirectional transient clamp
(33 V standoff, 53.3 V max clamp). `Q1` is a DMPH6050SK3Q-13 (-60 V) P-MOSFET in the high side:

- Source to `VBAT_F`, drain to `VBAT_PROT`.
- `R1` 100 kΩ gate-source keeps it off.
- `R2` 10 kΩ gate-ground turns it on (Vgs ≈ −10.9 V at 12 V).
- `D2` is a 15 V gate-source zener.
- Reverse polarity reverse-biases the body diode and the gate, so the load is disconnected.

The TVS clamp is below the LM5164 100 V absolute maximum, leaving margin for a 24 V jump start.
This is **not** an ISO 7637-2 validation.

## 2. 5 V buck

`U3` LM5164-Q1 is a 100 V, 1 A synchronous buck.

| Item | Value | Calculation |
|---|---|---|
| Output | 5.2 V | compensates the ORing diode |
| Feedback top | 100 kΩ | |
| Feedback bottom | 30.1 kΩ | 1.2 × (1 + 100/30.1) = 5.19 V |
| RON | 32.4 kΩ | Fsw = 5.19 × 2500 / 32.4 ≈ 400 kHz |
| Inductor | 22 µH | ΔI ≈ 0.33 A at 12 V, 0.5 A load |
| UVLO top/bottom | 100 k / 22 k | 1.5 V at ≈ 8.3 V rising, 1.1 V at ≈ 6.1 V falling |
| Input caps | 2 × 10 µF/50 V + 100 nF | |
| Output caps | 2 × 22 µF/10 V + 100 nF | |
| Bootstrap | 2.2 nF/50 V | |

`R8` pulls PGOOD up to 3.3 V; the ESP32 monitors it on GPIO7. `D9` (SS14) ORs the buck output
into `5V_SYS`, preventing backfeed from USB.

## 3. 3.3 V LDO

`U4` TPS7B8233-Q1 is a 40 V, 300 mA, fixed 3.3 V LDO. `R10` pulls EN up to 5V_SYS. Input 1 µF,
output 10 µF + 100 nF. Worst-case dissipation at 170 mA is (4.9 − 3.3) × 0.17 ≈ 0.27 W; the
HVSSOP exposed pad is connected to the GND plane. Wi-Fi/BLE must remain disabled.

## 4. USB power and data

`J2` is a USB-C 16-pin receptacle. `R14`/`R15` are 5.1 kΩ Rd on CC1/CC2 (sink only). `D8` (SS14)
ORs USB VBUS into `5V_SYS`. There is no backfeed between USB and OBD.

`U6` USBLC6-2SC6 protects D+/D− and VBUS. `R16`/`R17` are 22 Ω series resistors to the ESP32
native USB pins GPIO19/20. The device uses USB Serial/JTAG; no USB-UART bridge is fitted.

## 5. CAN interface

`U2` TJA1051T/3:

| Pin | Connection |
|---|---|
| 1 TXD | GPIO4, 10 kΩ pull-up to 3.3 V |
| 2 GND | GND |
| 3 VCC | 5V_SYS, 100 nF |
| 4 RXD | GPIO5 |
| 5 VIO | 3.3 V, 100 nF |
| 6 CANL | CAN_L_TRX |
| 7 CANH | CAN_H_TRX |
| 8 S | GPIO6 + J3 jumper, 100 kΩ pulldown |

`J3` 1–2 = S low (normal), 2–3 = S high (silent). `R30`/`R31` are 0 Ω bypasses for the optional
CMC `L2` (DNP). `D4` PESD2CAN clamps CANH/CANL to GND. **No 120 Ω termination is fitted.**
`R42`/`R43`/`C28` are DNP split-termination parts for bench experiments only.

## 6. K-line interface

`U5` L9637D:

- VS from `VBAT_PROT` through `R35` 100 Ω and `D5` SMBJ22A (clamp ≈35.5 V, below the 36 V
  recommended max).
- VCC from 5V_SYS; 100 nF + 10 µF.
- K pin has `R36` 510 Ω to VS (through `J4`), `D6` ESD clamp, and `R37` 0 Ω to the connector.
- `U7`/`U8` SN74LVC1T45 translate TX/RX between 3.3 V and 5 V. `U7` DIR = 3.3 V (A→B),
  `U8` DIR = GND (B→A).
- `R40` 10 kΩ keeps TX high if the ESP32 is reset.
- L-line is not connected.

K-line is optional and independently disabled by removing `J4`.

## 7. Senses and status

- VBAT sense: 150 kΩ / 10 kΩ divider, 100 nF, 3.3 V zener, GPIO1. At 38 V the divider gives
  ≈2.37 V.
- Ignition sense: OBD pin 1 through 150 kΩ / 22 kΩ, 100 nF, 3.3 V zener, GPIO8. This is optional;
  the firmware does not depend on it.
- LEDs: green power, blue status on GPIO38, amber CAN activity on GPIO39, all active low.
- Reset: 10 kΩ pull-up + 100 nF on EN, SW1 to GND.
- Boot: 10 kΩ pull-up on GPIO0, SW2 to GND, 100 nF.
- GPIO45/46 have 10 kΩ pulldowns for deterministic strapping.

## 8. ESP32 pin map

| Function | GPIO |
|---|---|
| CAN TX / RX | 4 / 5 |
| CAN silent | 6 |
| Buck PGOOD | 7 |
| Ignition sense | 8 |
| K-line TX / RX | 17 / 18 |
| USB D− / D+ | 19 / 20 |
| Status / CAN LED | 38 / 39 |
| VBAT sense | 1 |
| BOOT | 0 |
| UART0 TX / RX | 43 / 44 |

## 9. Connector

`J1` is a 6-pin JST-GH for the OBD pigtail. It is not a PCB-mounted 16-pin OBD plug. The cable
pinout is in `docs/assembly-guide.md`. Only the pins used by this design are connected; unused
OBD pins are left open.
