# Hardware Overview

## 1. Scope and status

This document describes the Rev A prototype. Component choices were checked against downloaded
manufacturer datasheets. The design has **not** been validated to ISO 7637-2, ISO 16750, ISO 10605
or any automotive EMC standard. Do not describe it as compliant until those tests are performed.

## 2. Block diagram

```
 OBD pin 16 (KL30) ── F1 0.75 A PTC ── D1 SMCJ33CA ── Q1 reverse-polarity P-FET ── VBAT_PROT
                                                                                 │
                                                    ┌────────────────────────────┤
                                                    │                            │
                                          U3 LM5164-Q1 buck 5.2 V        U5 L9637D VS
                                                    │                    (via 100 Ω + 22 V TVS)
                                                    D9 SS14                     │
                                                    │                    K-line pin 7
 USB-C VBUS ── D8 SS14 ─────────────────────────── 5V_SYS ── U4 TPS7B8233 ── 3V3
                                                    │                            │
                                          U2 TJA1051T/3 VCC              U1 ESP32-S3
                                          VIO = 3V3                      WROOM-1-N8R2
                                                    │
 OBD 6/14 ── (optional CMC) ── PESD2CAN ── CANH/CANL
```

## 3. Power architecture

### 3.1 Input protection

| Ref | Part | Function | Notes |
|---|---|---|---|
| F1 | 0.75 A hold PTC, 30 V | Overcurrent / short protection | Resettable; not a substitute for a vehicle fuse |
| D1 | SMCJ33CA | Bidirectional transient/load-dump clamp | 33 V standoff, 53.3 V max clamp; 1500 W peak |
| Q1 | DMPH6050SK3Q-13 | Reverse-polarity protection | AEC-Q101, -60 V, 50 mΩ; margin above the TVS clamp |
| D2 | BZX84C15 | Q1 gate-source clamp | 15 V |
| R1/R2/R3 | 100 k / 10 k / 100 Ω | Q1 gate bias | Q1 on for normal polarity, off for reverse |
| C1/C2 | 10 µF/50 V X7R ×2, 100 nF | Input decoupling | Close to LM5164 VIN |
| D3 | SMCJ33CA (optional second clamp) | Local clamp at buck input | Not placed in Rev A; reserved for Rev B |

The TVS is sized to protect the 100 V-rated LM5164 while surviving a 24 V jump start. It does not
by itself prove ISO 7637-2 pulse 5 immunity; the pulse energy must be tested.

### 3.2 5 V rail

- **U3: LM5164-Q1**, 100 V synchronous buck, 5.2 V output, ~400 kHz.
- Feedback: 100 kΩ / 30.1 kΩ, 1 % (5.19 V nominal).
- Inductor: 22 µH, ≥1.5 A saturation, shielded.
- Input: 2×10 µF/50 V X7R + 100 nF.
- Output: 2×22 µF/10 V X7R + 100 nF.
- Bootstrap: 2.2 nF/50 V X7R.
- UVLO: 100 kΩ / 22 kΩ (≈6.1 V turn-on), 100 nF.
- PGOOD: 100 kΩ pull-up to 3.3 V, monitored on GPIO7.

The 5.2 V setpoint compensates the ORing diode drop. Measured 5V_SYS is expected to be 4.85–4.95 V.
The TJA1051 minimum supply is 4.5 V, so this is acceptable; the LDO has >1.4 V headroom at 3.3 V.

### 3.3 3.3 V rail

- **U4: TPS7B8233-Q1**, 3.3 V fixed, 300 mA, 40 V input, AEC-Q100.
- Input 1 µF, output 10 µF + 100 nF.
- Budget: ESP32-S3 active, radio idle, ~120 mA worst case including flash writes; CAN
  transceiver VIO ~2 mA; LEDs ~6 mA; margin >2×.
- **Wi-Fi is power-limited in firmware.** U4 is rated 300 mA; ESP32-S3 Wi-Fi TX peaks at ~340 mA
  at 21 dBm. The firmware caps TX at 8.5 dBm (`esp_wifi_set_max_tx_power(34)`) to stay below the
  rail rating. This is an estimate, not a characterization: measure the 3.3 V rail with the AP
  active before trusting it. If the rail sags or the adapter resets, do not use wireless and add a
  higher-current regulator (Rev B). See `docs/wireless.md`.
- BLE alone is well within the rail, but it shares the same radio and coexistence scheduler.

### 3.4 USB power path

- USB-C VBUS → D8 (SS14) → 5V_SYS.
- OBD 5V → D9 (SS14) → 5V_SYS.
- Both diodes prevent backfeed. There is no priority mux; the higher source supplies the rail.
- USB data lines are protected by USBLC6-2SC6 and routed directly to ESP32-S3 GPIO19/20.
- USB-C CC1/CC2 each have 5.1 kΩ Rd to GND (sink-only, 5 V).
- USB VBUS is **not** used to charge anything and is not fed to the OBD connector.

### 3.5 Power budget

| Load | Typical | Worst case | Notes |
|---|---|---|---|
| ESP32-S3 (radio idle) | 45 mA @ 3.3 V | 150 mA | Active + flash write peaks |
| ESP32-S3 Wi-Fi AP (TX capped) | 110 mA | ~240 mA (estimated) | Not characterized; bench-verify |
| TJA1051T/3 | 5 mA | 10 mA | Dominant transceiver |
| L9637D | 1.5 mA | 3 mA | Standby when K-line idle |
| LEDs | 3 mA | 9 mA | 3 × ~3 mA |
| LDO quiescent | 0.02 mA | 0.1 mA | |
| **3.3 V total (radio idle)** | **~55 mA** | **~170 mA** | 0.56 W worst case |
| **5 V total (incl. LDO)** | **~90 mA** | **~230 mA** | 1.15 W worst case |
| Buck quiescent (no load) | ~10 µA | — | Battery drain when idle |
| **Vehicle drain, idle** | **<1 mA** | **<2 mA** | Buck + LDO + transceiver standby; measure on bench |

Wireless use adds the Wi-Fi AP row and is **outside** these totals. With the AP active, budget
~240 mA on 3.3 V worst case, close to the 300 mA LDO rating; the LDO dissipation rises to
(4.9 − 3.3) × 0.24 ≈ 0.38 W, still inside the HVSSOP thermal pad limit but no longer generous.

At 12.6 V and 230 mA, input power is ~1.3 W; the buck is >85 % efficient. The LDO dissipates
(4.9 − 3.3) × 0.17 = 0.27 W worst case, within the HVSSOP package with a thermal pad.

### 3.6 Safe power sequencing

- 3.3 V rises after 5V_SYS; the ESP32 EN RC (10 kΩ + 100 nF) holds reset until the rail is stable.
- The CAN transceiver is powered from 5V_SYS; its TXD has a 10 kΩ pull-up to 3.3 V, so the bus is
  recessive while the ESP32 is reset.
- The K-line transceiver is powered from VBAT_PROT; its TX input is pulled high by the level
  shifter's input structure when 3.3 V is absent. This is a **bench-check item**: verify the K-line
  does not drive low during ESP32 reset.

## 4. CAN interface

- **U2: TJA1051T/3,118** (NXP), SOIC-8, 5 V supply, 3.3 V VIO, AEC-Q100.
- TXD ← GPIO4, RXD → GPIO5, S ← GPIO6 and a 3-pin jumper:
  - jumper 1–2: S = GND, normal mode;
  - jumper 2–3: S = 3.3 V, silent mode (transmit disabled, receive active).
- 100 kΩ pull-down on S ensures normal mode if the jumper is removed.
- 10 kΩ pull-up on TXD to 3.3 V keeps the bus recessive if the ESP32 floats.
- No 120 Ω termination is fitted. The vehicle bus is terminated at the gateway and ECUs; adding a
  third termination would overload the bus. An optional split-termination footprint is **not
  populated** and marked DNP.
- Optional common-mode choke L1 (Würth WE-SL2, 51 µH) with 0 Ω bypass resistors R4/R5. Default
  build fits the 0 Ω resistors and leaves L1 DNP. Fitting L1 requires removing R4/R5 and
  re-running signal-integrity tests.
- ESD: PESD2CAN (Nexperia) on CANH/CANL to GND.
- Test points: CANH, CANL, CAN_VCC, CAN_VIO.

## 5. K-line interface (optional)

- **U5: L9637D** (ST), SOIC-8, ISO 9141-2 K-line transceiver.
- VS from VBAT_PROT through 100 Ω and a 22 V TVS (SMBJ22A). This keeps VS within the L9637 36 V
  recommended maximum during a clamped transient. The 100 Ω is negligible for the <3 mA supply.
- VCC from 5V_SYS; 100 nF + 1 µF decoupling.
- K pin: 510 Ω pull-up to VS (required by the L9637 for defined output), TVS to GND, series
  ferrite bead (optional, 0 Ω default), connector pin 7.
- Logic: 2× SN74LVC1T45 level translators:
  - ESP32 GPIO17 (TX) → L9637 TX, A→B, VCCA 3.3 V, VCCB 5 V;
  - L9637 RX → ESP32 GPIO18 (RX), B→A.
- L9637 EN is not available on the D package; the TX line idles high (recessive). The 3-pin
  `KLINE_EN` jumper can disconnect the 510 Ω pull-up if K-line is not used. Default: fitted.
- L-line (pin 15) is **not connected**. This vehicle's diagnostic path is CAN; the L-line is not
  required and adding it would increase connector and protection complexity. Documented as a
  deliberate omission, not an oversight.

## 6. ESP32-S3 pin assignment

| Function | GPIO | Module pin | Notes |
|---|---|---|---|
| CAN TX | 4 | 4 | TWAI TX |
| CAN RX | 5 | 5 | TWAI RX |
| CAN silent | 6 | 6 | TJA1051 S, jumper also drives |
| Buck PGOOD | 7 | 7 | Input, 100 k pull-up |
| Ignition sense | 8 | 12 | OBD pin 1, divider, optional |
| K-line TX | 17 | 10 | UART1 TX → level shifter |
| K-line RX | 18 | 11 | UART1 RX ← level shifter |
| USB D− | 19 | 13 | Native USB |
| USB D+ | 20 | 14 | Native USB |
| Status LED | 38 | 31 | Active low |
| CAN activity LED | 39 | 32 | Active low |
| VBAT sense | 1 | 39 | ADC1_CH0, 150 k/10 k |
| BOOT button | 0 | 27 | Strapping; 10 k pull-up |
| RESET | EN | 3 | 10 k pull-up, 100 nF |
| UART0 TX | 43 | 37 | Test pads, debug console |
| UART0 RX | 44 | 36 | Test pads, debug console |
| Spare | 2, 3, 9–16, 21, 35–37, 40–42, 45–48 | | Not connected / test pads |

GPIO35–37 are unavailable on modules with octal PSRAM (R8/R16V). The selected **N8R2** has
quad PSRAM, so they remain available but are left unconnected to keep the design simple.

## 7. Connectors, test points and mechanical

- **J1**: JST-GH 6-pin, 1.25 mm, keyed:
  1. VBAT (OBD 16)
  2. GND (OBD 4/5)
  3. CANH (OBD 6)
  4. CANL (OBD 14)
  5. K-line (OBD 7)
  6. IGN (OBD 1, optional)
- **J2**: USB-C receptacle, 16-pin, top-mount.
- **J3**: 3-pin 2.54 mm CAN silent-mode jumper.
- **J4**: 2-pin 2.54 mm K-line pull-up enable jumper.
- Test points: VBAT, 5V, 3V3, GND, CANH, CANL, KLINE, TXD, RXD, EN, PGOOD.
- 4× M2.5 mounting holes, 2.2 mm drill, 5.0 mm pad, grounded.
- PCB: 60 × 40 mm, 4 layers, 1.6 mm, ENIG, 1 oz outer / 0.5 oz inner.
- Antenna keepout: 25 × 8 mm at the board edge, no copper on any layer, plastic enclosure only.

## 8. Deliberate omissions

- No CAN termination (see above).
- No LIN, no FlexRay, no Ethernet.
- No CAN-FD: ESP32-S3 TWAI is classical CAN only.
- No 12 V→12 V isolation. The adapter shares vehicle ground. USB ground is also connected to
  vehicle ground through the adapter; this is normal for OBD adapters but means the laptop is
  referenced to vehicle ground. Documented in `docs/safety.md`.
- No L-line.
- No Wi-Fi/BLE antenna keepout beyond the module's own antenna. The module antenna sits at the
  board edge; check the enclosure lid does not cover it with metal or foil.
