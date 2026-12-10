# Bill of Materials

The complete BOM is `hardware/manufacturing/bom/openvag-bom.csv` (fitted parts only) and
`openvag-bom-with-dnp.csv` (includes the five DNP options). The CPL is
`hardware/manufacturing/pick-and-place/openvag-cpl.csv`.

No prices are included: distributor pricing and stock change constantly. The supplier column
says "DigiKey / Mouser / LCSC (search MPN)" rather than inventing a stock code.

## Key components

| Ref | Part | Manufacturer | Package | Why |
|---|---|---|---|---|
| U1 | ESP32-S3-WROOM-1-N8R2 | Espressif | module | 8 MB flash, 2 MB PSRAM, native USB, TWAI |
| U2 | TJA1051T/3,118 | NXP | SOIC-8 | 5 V CAN transceiver, 3.3 V VIO, silent mode, AEC-Q100 |
| U3 | LM5164QDDARQ1 | TI | HSOP-8 | 100 V, 1 A automotive buck, 5.2 V rail |
| U4 | TPS7B8233QDGNRQ1 | TI | HVSSOP-8 | 40 V, 300 mA, 3.3 V automotive LDO |
| U5 | L9637D013TR | ST | SOIC-8 | ISO 9141-2 K-line transceiver |
| Q1 | DMPH6050SK3Q-13 | Diodes | TO-252 | AEC-Q101 -60 V P-MOSFET, reverse-polarity protection |
| D1 | SMCJ33CA | Littelfuse | SMC | 1500 W bidirectional transient clamp |
| D4 | PESD2CAN,215 | Nexperia | SOT-23 | CAN ESD protection |
| D6 | PESD15VL1BA,115 | Nexperia | SOD-323 | K-line ESD protection |
| U6 | USBLC6-2SC6 | ST | SOT-23-6 | USB ESD protection |
| U7/U8 | SN74LVC1T45DCKR | TI | SC-70-6 | K-line 3.3 V / 5 V level shifting |
| J1 | SM06B-GHS-TB(LF)(SN) | JST | 1.25 mm GH | OBD pigtail connector |
| J2 | TYPE-C-31-M-12 | HRO | USB-C 16P | USB-C receptacle |
| F1 | 0ZCK0075FF2E | Bel Fuse | 1206 | 0.75 A resettable fuse |

## Power budget

| Rail | Typical | Worst case | Notes |
|---|---|---|---|
| 3.3 V | 55 mA | 170 mA | ESP32 radio idle; flash-write peaks |
| 3.3 V with Wi-Fi AP | 110 mA | ~240 mA (est.) | TX capped at 8.5 dBm; not characterized |
| 5 V (incl. LDO) | 90 mA | 230 mA | CAN + K-line + LDO |
| Vehicle idle | <1 mA | <2 mA | buck + LDO quiescent; measure on bench |

The TPS7B8233 300 mA rating is adequate with the radio idle. Firmware caps Wi-Fi TX at 8.5 dBm to
stay below the rating, but the AP worst case is an estimate. Measure the rail with the AP active;
if it sags, Rev B needs a 1 A+ 3.3 V buck. See `docs/wireless.md`.

## DNP options

| Ref | Part | Purpose | Fit rule |
|---|---|---|---|
| D3 | SMCJ33CA | optional second input clamp | not placed in Rev A; reserved |
| L2 | 744232090 (WE-SL2 51 µH) | optional CAN common-mode choke | DNP; fit only after SI test and remove R30/R31 bypasses |
| R42 | 60.4 Ω | optional split termination | **never fit in a vehicle** |
| R43 | 60.4 Ω | optional split termination | **never fit in a vehicle** |
| C28 | 4.7 nF | optional split termination capacitor | **never fit in a vehicle** |

## Alternatives

Alternatives are listed per line in the BOM. They are engineering suggestions, not drop-in
guarantees. Verify pinout, VIO variant, package and automotive qualification before substituting.
The TJA1051T/3 can be replaced by a TCAN1042HGV-Q1 only after checking the VIO variant and the
silent-mode pin behaviour.

## Off-board cable assembly

The PCB uses a compact 6-pin JST-GH connector instead of a large PCB-mounted 16-pin OBD plug.
The cable assembly uses a standard **16-pin male OBD-II (SAE J1962) plug** with solder cups or
crimp terminals, plus a 6-pin JST-GH housing. This is an off-board BOM item and is not placed by
the PCB assembly house. Recommended: a generic J1962M 16-pin male plug, 26–28 AWG wire, twisted
pair for CANH/CANL, and a short strain-relieved cable. Pinout in `docs/assembly-guide.md`.

## Assembly notes

- U4 uses a custom copy of the HVSSOP-8 footprint with a SOIC-8 3D placeholder; pads are correct.
- U1 is a module with an antenna keepout. Do not place copper or metal under the antenna end.
- Test points are bare 1.5 mm pads on the bottom side; they are not BOM items.
- The OBD pigtail cable is a separate assembly: 16-pin male OBD-II plug to the 6-pin JST-GH.
  Pinout: 1 VBAT (OBD 16), 2 GND (OBD 4/5), 3 CANH (6), 4 CANL (14), 5 K-line (7), 6 IGN (1).
