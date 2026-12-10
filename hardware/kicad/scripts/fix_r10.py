#!/usr/bin/env python3
"""Fix Rev A design-review issue: U4 EN pull-up must go to 5V_SYS, not 3V3.

This edits the already-routed board: removes the short 3V3 stub from R10.1, assigns R10.1 to
5V_SYS, adds a via to the 5V plane, and extends the In2 5V_SYS zone over the right-hand area.
"""
from __future__ import annotations

from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "openvag.kicad_pcb"


def mm(v: float) -> int:
    return pcbnew.FromMM(v)


def close(a, b, tol=0.01):
    return abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < tol


def main() -> None:
    board = pcbnew.LoadBoard(str(BOARD))
    five = board.FindNet("5V_SYS")
    three = board.FindNet("3V3")
    if five is None or three is None:
        raise SystemExit("nets missing")

    # 1. Set R10.1 to 5V_SYS.
    r10 = next(fp for fp in board.GetFootprints() if fp.GetReference() == "R10")
    for pad in r10.Pads():
        if pad.GetNumber() == "1":
            pad.SetNet(five)

    # 2. Remove the two 3V3 track segments that connected R10.1 to the 3V3 via.
    kill = [
        ((107.175, 51.0), (107.175, 51.9335)),
        ((107.175, 51.9335), (106.9465, 52.162)),
    ]
    removed = 0
    for t in list(board.GetTracks()):
        if t.GetNetname() != "3V3":
            continue
        p = (pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(t.GetStart().y))
        q = (pcbnew.ToMM(t.GetEnd().x), pcbnew.ToMM(t.GetEnd().y))
        for a, b in kill:
            if (close(p, a) and close(q, b)) or (close(p, b) and close(q, a)):
                board.Remove(t)
                removed += 1
    print("removed 3V3 segments:", removed)

    # 3. Route R10.1 to a 5V via.
    pts = [(107.175, 51.0), (107.8, 51.8), (107.8, 52.3)]
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(pcbnew.VECTOR2I(mm(a[0]), mm(a[1])))
        t.SetEnd(pcbnew.VECTOR2I(mm(b[0]), mm(b[1])))
        t.SetWidth(mm(0.3))
        t.SetLayer(pcbnew.F_Cu)
        t.SetNetCode(five.GetNetCode())
        board.Add(t)

    via = pcbnew.PCB_VIA(board)
    via.SetPosition(pcbnew.VECTOR2I(mm(107.8), mm(52.3)))
    via.SetWidth(mm(0.6))
    via.SetDrill(mm(0.3))
    via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    via.SetNetCode(five.GetNetCode())
    board.Add(via)

    # 4. Extend the 5V plane over the right side. Keep the existing zone and add a
    #    non-overlapping extension from x=96 to the right edge.
    zone = pcbnew.ZONE(board)
    zone.SetLayer(pcbnew.In2_Cu)
    zone.SetNetCode(five.GetNetCode())
    zone.SetZoneName("PWR_5V_RIGHT")
    zone.SetLocalClearance(mm(0.25))
    zone.SetMinThickness(mm(0.25))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    poly = pcbnew.SHAPE_POLY_SET()
    poly.NewOutline()
    for x, y in [(96.5, 0.6), (119.4, 0.6), (119.4, 79.4), (96.5, 79.4)]:
        poly.Append(mm(x), mm(y))
    zone.SetOutline(poly)
    board.Add(zone)

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.BuildConnectivity()
    pcbnew.SaveBoard(str(BOARD), board)
    print("saved", BOARD)


if __name__ == "__main__":
    main()
