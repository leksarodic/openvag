#!/usr/bin/env python3
"""Generate the OpenVAG Rev A enclosure (base, lid, assembly) as STEP and STL.

Requires build123d (OpenCASCADE). Dimensions are in mm.
"""
from __future__ import annotations

from pathlib import Path

from build123d import (
    Align,
    Box,
    Cylinder,
    Pos,
    Text,
    export_step,
    export_stl,
    fillet,
)

OUT = Path(__file__).resolve().parent
W, D, H = 128.0, 88.0, 20.0
WALL = 2.0
PCB_T = 1.6
STANDOFF_H = 4.0
PCB_Z = WALL + STANDOFF_H
LID_T = 4.0

# Board mounting holes: board coordinates (3,3), (117,3), (3,77), (117,77)
STANDOFFS = [(-57, -37), (57, -37), (-57, 37), (57, 37)]
# Board features in enclosure coordinates
USB = (60, -2)       # board (120, 38)
JST = (-60, 15)      # board (0, 55)
LED = (44, -30)      # board (104, 10)
SW1 = (-28, 15)      # board (32, 55)
SW2 = (-28, 22)      # board (32, 62)


def base_part():
    outer = Box(W, D, H, align=(Align.CENTER, Align.CENTER, Align.MIN))
    inner = Pos(0, 0, WALL) * Box(W - 2 * WALL, D - 2 * WALL, H - WALL,
                                  align=(Align.CENTER, Align.CENTER, Align.MIN))
    part = outer - inner
    # PCB standoffs and M2.5 pilot holes
    for x, y in STANDOFFS:
        part += Pos(x, y, WALL) * Cylinder(3.0, STANDOFF_H,
                                           align=(Align.CENTER, Align.CENTER, Align.MIN))
        part -= Pos(x, y, WALL) * Cylinder(1.1, STANDOFF_H + 0.2,
                                           align=(Align.CENTER, Align.CENTER, Align.MIN))
    # USB-C cutout in the right wall
    part -= Pos(USB[0] + 2.0, USB[1], PCB_Z + 2.0) * Box(4.0, 10.0, 4.5)
    # JST-GH cutout in the left wall
    part -= Pos(JST[0] - 2.0, JST[1], PCB_Z + 2.0) * Box(4.0, 9.0, 4.0)
    # Ventilation slots in the short walls
    for y in (-24, -12, 0, 12, 24):
        part -= Pos(0, y, 13.0) * Box(W + 1, 1.5, 2.0)
    # Small lid locating lip
    lip = Pos(0, 0, H - 1.0) * Box(W - 2 * WALL - 0.6, D - 2 * WALL - 0.6, 1.0,
                                   align=(Align.CENTER, Align.CENTER, Align.MIN))
    lip -= Pos(0, 0, H - 1.0) * Box(W - 2 * WALL - 1.8, D - 2 * WALL - 1.8, 1.2,
                                    align=(Align.CENTER, Align.CENTER, Align.MIN))
    part += lip
    try:
        part = fillet(part.edges().filter_by(lambda e: e.length > 20), 1.0)
    except Exception:
        pass
    return part


def lid_part():
    outer = Pos(0, 0, H) * Box(W, D, LID_T, align=(Align.CENTER, Align.CENTER, Align.MIN))
    cavity = Pos(0, 0, H) * Box(W - 2 * WALL, D - 2 * WALL, 2.0,
                                align=(Align.CENTER, Align.CENTER, Align.MIN))
    part = outer - cavity
    # Screw clearance holes + counterbores
    for x, y in STANDOFFS:
        part -= Pos(x, y, H) * Cylinder(1.35, LID_T + 0.2,
                                        align=(Align.CENTER, Align.CENTER, Align.MIN))
        part -= Pos(x, y, H + 2.0) * Cylinder(2.5, 2.0,
                                              align=(Align.CENTER, Align.CENTER, Align.MIN))
    # Button access
    for x, y in (SW1, SW2):
        part -= Pos(x, y, H) * Cylinder(2.2, LID_T + 0.2,
                                        align=(Align.CENTER, Align.CENTER, Align.MIN))
    # LED window
    part -= Pos(LED[0], LED[1], H) * Box(10.0, 3.0, LID_T + 0.2,
                                         align=(Align.CENTER, Align.CENTER, Align.MIN))
    # Embossed mark
    try:
        mark = Pos(-22, -34, H + LID_T) * Text("OpenVAG", font_size=7.0)
        mark = mark.extrude(0.6)
        part += mark
    except Exception:
        pass
    return part


def main() -> None:
    base = base_part()
    lid = lid_part()
    export_step(base, str(OUT / "openvag-enclosure-base.step"))
    export_step(lid, str(OUT / "openvag-enclosure-lid.step"))
    export_stl(base, str(OUT / "openvag-enclosure-base.stl"), tolerance=0.05)
    export_stl(lid, str(OUT / "openvag-enclosure-lid.stl"), tolerance=0.05)
    # Assembly: place the lid on the base.
    assembly = base + lid
    export_step(assembly, str(OUT / "openvag-enclosure-assembly.step"))
    export_stl(assembly, str(OUT / "openvag-enclosure-assembly.stl"), tolerance=0.05)
    print("wrote enclosure STEP/STL files")


if __name__ == "__main__":
    main()
