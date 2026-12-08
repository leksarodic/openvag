# PCB Manufacturing

## 1. Board specification

| Item | Value |
|---|---|
| Size | 120.0 × 80.0 mm |
| Layers | 4 |
| Thickness | 1.6 mm |
| Outer copper | 1 oz (35 µm) |
| Inner copper | 0.5 oz (17.5 µm) |
| Finish | ENIG |
| Solder mask | Green (any standard colour) |
| Silkscreen | White |
| Min track / space | 0.10 / 0.15 mm |
| Min finished hole | 0.20 mm (ESP32 thermal vias) |
| Min via | 0.60 mm / 0.30 mm drill |
| Impedance control | Not required |
| Castellation / edge plating | None |
| Blind/buried vias | None |

The 0.10 mm minimum track is used only for short autorouter escape stubs (BST, LDO_EN, USB_VBUS).
If your fab cannot do 0.10 mm, widen those stubs to 0.15 mm and re-run DRC.

## 2. Recommended stackup

| Layer | Function |
|---|---|
| F.Cu | signals, components, GND pour |
| In1.Cu | continuous GND plane |
| In2.Cu | split 3V3 / 5V_SYS power plane |
| B.Cu | signals, GND pour, test pads |

The USB pair is short and does not require controlled impedance. Keep the pair together and
avoid stubs. The CAN pair is 500 kbit/s; keep it short and do not add termination.

## 3. Generated files

```
hardware/manufacturing/
  gerbers/                 Gerber X2, 12 files + .gbrjob
  drill/                   Excellon PTH/NPTH, drill maps, drill report
  bom/                     openvag-bom.csv, openvag-bom-with-dnp.csv
  pick-and-place/          openvag-cpl.csv, openvag-pos-raw.csv
  assembly/                assembly top/bottom, fabrication, PCB layout PDFs
  schematic/               openvag-schematic.pdf
  3d/                      openvag.step, top/bottom PNG renders
  pcbway/                  copy of the above + README.txt
  openvag-gerbers.zip      Gerbers + drill for a PCB-only order
  openvag-pcbway-upload.zip  complete upload package
```

The CPL uses a bottom-left Y origin (KiCad's Y-up position file is converted by
`H + PosY`). All placements are top-side; the bottom side has bare test pads only.

## 4. DRC and ERC results

**PCB DRC:** 0 electrical/mechanical errors, 0 unconnected items, **16 silkscreen warnings**.
The warnings are:

- 8 × silkscreen overlap (reference/value text close together),
- 5 × silkscreen clipped by solder mask (text over a pad),
- 3 × silkscreen clipped by board edge.

These are cosmetic. A fab may trim the silkscreen. Before a production run, move the affected
reference designators or hide the values. No copper, clearance, drill or connectivity errors
remain.

**Schematic ERC:** 2 warnings, both `pin_to_pin` on the SN74LVC1T45 DIR pins tied to 3V3/GND.
The standard KiCad symbol declares DIR as bidirectional; it is an input in the real device. The
connection is intentional and electrically correct. A future symbol library cleanup can change
the pin type to input and remove the warning.

Reports: `hardware/manufacturing/drc-report.txt` and `erc-report.txt`.

## 5. PCBWay order

1. Upload `openvag-pcbway-upload.zip` (or `openvag-gerbers.zip` for the bare PCB).
2. Select: 4 layers, 120 × 80 mm, 1.6 mm, 1 oz outer / 0.5 oz inner, ENIG, green mask.
3. Set minimum track/space to 0.10/0.15 mm and minimum hole to 0.20 mm.
4. Choose 5 pieces for the prototype.
5. For assembly, upload `bom/openvag-bom.csv` and `pick-and-place/openvag-cpl.csv`.
   Select **top-side SMD assembly only**. Do not fit the DNP parts.
6. Confirm that no 120 Ω termination is fitted.
7. Ask for first-article photos and, if possible, an X-ray of the ESP32 module and USB-C.

## 6. What is not claimed

- No ISO 7637-2, ISO 16750, ISO 10605 or CISPR 25 validation.
- No impedance-controlled USB/CAN measurement.
- No thermal chamber test.
- No conformal-coat or potting process.
- No panelization or assembly fixture.

The board is a Rev A prototype. Treat the first article as a bench unit, not a production part.
