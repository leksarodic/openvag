OpenVAG Rev A — PCBWay manufacturing package
=============================================

Project: OpenVAG diagnostic adapter for Volkswagen Golf V (PQ35), ESP32-S3.
Board: openvag.kicad_pcb, revision A, 2026-12-08.
Design files: hardware/kicad/ (KiCad 10.0.8).
License: hardware CERN-OHL-S-2.0; firmware/desktop GPL-3.0-or-later.

ORDER SPECIFICATION
-------------------
* 4 copper layers
* 120.0 x 80.0 mm, rectangular outline
* 1.6 mm FR-4, Tg 150 or better
* 1 oz (35 um) outer copper, 0.5 oz (17.5 um) inner copper
* ENIG finish
* Green solder mask, white silkscreen (or any standard colour)
* Min track/space: 0.10 mm / 0.15 mm
* Min finished hole: 0.20 mm (ESP32 thermal vias); 0.30 mm vias elsewhere
* No controlled impedance requirement
* No castellation, no edge plating, no blind/buried vias
* Top-side SMD assembly only; bottom side has bare test pads (no components)
* 5 pieces prototype quantity recommended

ASSEMBLY
--------
* BOM: bom/openvag-bom.csv (fitted parts only)
* CPL: pick-and-place/openvag-cpl.csv (top side only; Y origin bottom-left)
* DNP parts are excluded from the CPL and the fitted BOM:
  - D3 (second TVS; footprint omitted in Rev A)
  - L2 (optional common-mode choke)
  - R42, R43, C28 (optional split termination; bench only, never fit in a vehicle)
* U1 (ESP32-S3-WROOM-1) is a module; do not reflow it with a hobby heat gun without a stencil.
* J1 is a JST-GH 6-pin connector for the OBD pigtail, not a 16-pin OBD connector.
* U4 uses the TPS7B8233 HVSSOP-8 footprint. The 3D STEP file uses a SOIC-8 placeholder model
  because the KiCad 10 library has no HVSSOP-8 3D model; the footprint/pads are correct.

IMPORTANT
---------
* Do NOT fit a 120 ohm termination resistor. The vehicle bus is already terminated.
* The adapter must be flashed and bench-tested before connection to a vehicle.
* No ISO 7637-2, ISO 16750 or EMC compliance is claimed. This is a prototype.
* U1 antenna keepout must remain free of copper and metal.

FILES
-----
gerbers/                 Gerber X2, all copper/mask/silk/paste/edge layers
drill/                   Excellon PTH/NPTH + drill maps + drill report
bom/                     BOM CSV (fitted and with-DNP)
pick-and-place/          CPL CSV + raw KiCad position file
assembly/                Assembly top/bottom, fabrication and PCB layout PDFs
schematic/               Schematic PDF
3d/                      STEP model + top/bottom renders
erc-report.txt           Schematic ERC report (2 benign warnings)
drc-report.txt           PCB DRC report (0 errors, 16 silkscreen warnings)
