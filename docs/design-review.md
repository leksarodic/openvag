# Design Review — Rev A

Date: 2026-12-10. Scope: schematic, PCB, power tree, CAN/K-line interfaces, firmware pin map.

This review is a pre-order check, not a validation report. It records the issues found and the
changes made before fabrication.

## Findings

### DR-001 — LDO enable pulled up to its own output (critical)

`R10` was connected between `U4` EN and the **3.3 V output** instead of the 5 V input. At startup
the 3.3 V rail is 0 V, so EN would stay low and the LDO would never start.

**Fix:** `R10.1` moved to `5V_SYS`, schematic and netlist regenerated. On the routed PCB the old
3V3 stub was removed; a 0.3 mm track and 0.6/0.3 mm via connect R10.1 to the In2 5V plane. The
5V plane was extended over the right-hand side. DRC: 0 errors, 0 unconnected.

### DR-002 — Reverse-polarity FET voltage rating below TVS clamp (high)

`Q1` was a -40 V DMP4015SK3Q. `D1` clamps at up to 53.3 V, so a load-dump transient could exceed
the FET's Vds rating even though the LM5164 is rated for 100 V.

**Fix:** `Q1` replaced with **DMPH6050SK3Q-13**, AEC-Q101, -60 V, 50 mΩ, same TO-252 footprint.
The 50 mΩ Rds(on) is negligible at the adapter's current. No layout change.

### DR-003 — Unidirectional TVS on a reverse-battery-capable input (medium)

`D1` was an SMCJ33A unidirectional TVS. Under reverse battery it would forward-conduct through the
PTC, which is undesirable and can trip the fuse.

**Fix:** `D1` replaced with **SMCJ33CA**, the bidirectional version, same SMC footprint. The P-FET
now blocks reverse polarity without the TVS conducting.

### DR-004 — L9637 VS clamp margin is narrow (accepted, documented)

`D5` is an SMBJ22A (35.5 V max clamp) on the L9637 VS pin, whose recommended maximum is 36 V. The
100 Ω series resistor and the low L9637 current keep this within the datasheet limit, but the
margin is small. This is accepted for Rev A and must be checked during the transient test; a
future revision should use a lower-clamp automotive TVS or a protected regulator.

### DR-005 — U4 3D model is a placeholder (cosmetic)

The KiCad 10 library has no HVSSOP-8 step model for the TPS7B8233. The PCB footprint and pads are
correct; the STEP file substitutes a SOIC-8 model. Do not use the STEP for mechanical collision
checks around U4 without accounting for the smaller HVSSOP body.

### DR-006 — TP 2.0 timing and install-list layout remain assumptions

No real-vehicle capture exists. The firmware uses the published community timing (T1 = 100 ms,
T3 = 5 ms, block size 15) and accepts the module's negotiated values. The gateway installation-list
parser validates lengths and falls back to probing. Capturing the Golf V traffic is the next
vehicle step; see `docs/open-questions.md`.

## Verification after fixes

| Check | Result |
|---|---|
| Schematic ERC | 2 warnings (SN74LVC1T45 DIR pin type), 0 errors |
| PCB DRC | 0 errors, 0 unconnected, 16 silkscreen warnings |
| Netlist/schematic match | R10.1 = 5V_SYS; Q1 = DMPH6050; D1 = SMCJ33CA |
| Firmware build | Success |
| Host/desktop tests | Host tests pass; 19 desktop tests pass |
| Bench/vehicle | Not performed |

## Remaining pre-order actions

1. Regenerate Gerbers/drill/CPL/STEP/PDFs after the R10, Q1 and D1 changes (done in the same
   change set).
2. Check the first article against this document.
3. Measure Q1/D1 temperatures and input transient behaviour on the bench.
4. Do not claim ISO 7637-2 or ISO 16750 compliance; the TVS/FET margin is engineering judgment,
   not a test result.
