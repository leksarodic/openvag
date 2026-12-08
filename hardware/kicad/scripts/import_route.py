#!/usr/bin/env python3
"""Import the Freerouting session and add copper zones/planes."""
from __future__ import annotations

from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
BOARD = ROOT / "openvag.kicad_pcb"
SES = ROOT / "openvag.ses"


def mm(v: float) -> int:
    return pcbnew.FromMM(v)


def add_zone(board, netname: str, layer: int, x0: float, y0: float, x1: float, y1: float,
             name: str, clearance: float = 0.25) -> None:
    net = board.FindNet(netname)
    if net is None:
        raise SystemExit(f"net not found: {netname}")
    zone = pcbnew.ZONE(board)
    zone.SetLayer(layer)
    zone.SetNetCode(net.GetNetCode())
    zone.SetZoneName(name)
    zone.SetLocalClearance(mm(clearance))
    zone.SetMinThickness(mm(0.25))
    zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    outline = zone.Outline()
    outline.NewOutline()
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        outline.Append(mm(x), mm(y))
    board.Add(zone)


def main() -> None:
    board = pcbnew.LoadBoard(str(BOARD))
    if not SES.exists():
        raise SystemExit(f"missing {SES}")
    ok = pcbnew.ImportSpecctraSES(board, str(SES))
    print("SES import:", ok)
    board.BuildConnectivity()
    print("unconnected after route:", board.GetConnectivity().GetUnconnectedCount(False))

    # Ground plane on the dedicated inner layer.
    add_zone(board, "GND", pcbnew.In1_Cu, 0.6, 0.6, 119.4, 79.4, "GND_IN1", 0.2)
    # Split power plane on In2: 3V3 / 5V_SYS / VBAT.
    add_zone(board, "3V3", pcbnew.In2_Cu, 0.6, 0.6, 59.0, 79.4, "PWR_3V3", 0.25)
    add_zone(board, "5V_SYS", pcbnew.In2_Cu, 60.0, 0.6, 96.0, 79.4, "PWR_5V", 0.25)
    add_zone(board, "VBAT_PROT", pcbnew.In2_Cu, 97.0, 0.6, 119.4, 79.4, "PWR_VBAT", 0.25)
    # GND pours on the outer layers improve EMC and thermal spread.
    add_zone(board, "GND", pcbnew.F_Cu, 0.6, 0.6, 119.4, 79.4, "GND_F", 0.2)
    add_zone(board, "GND", pcbnew.B_Cu, 0.6, 0.6, 119.4, 79.4, "GND_B", 0.2)

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    board.BuildConnectivity()
    print("unconnected after fill:", board.GetConnectivity().GetUnconnectedCount(False))
    pcbnew.SaveBoard(str(BOARD), board)
    print(f"saved {BOARD}")


if __name__ == "__main__":
    main()
