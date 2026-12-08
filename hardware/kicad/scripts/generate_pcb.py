#!/usr/bin/env python3
"""Create the OpenVAG Rev A PCB, place footprints and assign nets from the KiCad netlist.

Run with the KiCad Python:
  ~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3.9 \
      scripts/generate_pcb.py
"""
from __future__ import annotations

import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[1]
NETLIST = ROOT / "openvag.net"
BOARD = ROOT / "openvag.kicad_pcb"
FP_LIB = Path.home() / "Applications/KiCad.app/Contents/SharedSupport/footprints"

W, H = 120.0, 80.0

def mm(v: float) -> int:
    return pcbnew.FromMM(v)

# ref: (x, y, rotation_deg, footprint_override | None)
PLACE = {
    "U1": (32, 38, 270, None),
    "J1": (12, 55, 90, None),
    "J2": (114, 38, 270, None),

    # input protection / power
    "F1": (56, 67, 0, None), "D1": (64, 67, 0, None), "Q1": (78, 67, 0, None),
    "D2": (50, 62, 0, None), "R1": (56, 62, 0, None), "R2": (62, 62, 0, None),
    "C1": (92, 67, 0, None), "C2": (100, 67, 0, None), "C3": (108, 67, 0, None),

    # buck
    "U3": (60, 55, 0, None), "L1": (68, 55, 0, None),
    "C5": (52, 51, 0, None), "C6": (56, 51, 0, None),
    "C7": (74, 47, 0, None), "C8": (82, 47, 0, None), "C9": (90, 47, 0, None),
    "C29": (50, 58, 0, None), "R6": (48, 51, 0, None), "R7": (48, 55, 0, None),
    "R9": (68, 62, 0, None), "R4": (74, 58, 0, None), "R5": (78, 58, 0, None),
    "R8": (82, 58, 0, None), "D9": (94, 60, 0, None), "C4": (64, 50, 0, None),

    # LDO / USB power OR
    "U4": (104, 55, 0, None), "R10": (108, 51, 0, None),
    "C12": (100, 49, 0, None), "C13": (112, 62, 0, None), "C14": (108, 58, 0, None),
    "C10": (96, 74, 0, None), "C11": (102, 74, 0, None), "D8": (74, 75, 0, None),

    # USB
    "U6": (100, 23, 0, None), "R14": (96, 27, 0, None), "R15": (100, 27, 0, None),
    "R16": (104, 23, 0, None), "R17": (104, 20, 0, None), "C15": (96, 20, 0, None),

    # LEDs
    "LED1": (106, 10, 0, None), "R11": (110, 10, 0, None),
    "LED2": (102, 10, 0, None), "R12": (106, 13, 0, None),
    "LED3": (98, 10, 0, None), "R13": (102, 13, 0, None),

    # CAN
    "U2": (60, 12, 0, None), "C22": (66, 9, 0, None), "C23": (70, 9, 0, None),
    "D4": (66, 15, 0, None), "L2": (45, 20, 0, None), "R30": (51, 12, 0, None),
    "R31": (51, 16, 0, None), "R42": (74, 15, 0, None), "R43": (74, 18, 0, None),
    "C28": (78, 15, 0, None),

    # K-line
    "U5": (60, 35, 0, None), "R35": (66, 32, 0, None), "D5": (72, 32, 0, None),
    "C24": (78, 32, 0, None), "C25": (84, 32, 0, None), "J4": (51, 41, 0, None),
    "R36": (57, 41, 0, None), "D6": (61, 41, 0, None), "R37": (65, 41, 0, None),
    "U7": (69, 38, 0, None), "U8": (73, 38, 0, None), "C26": (77, 38, 0, None),
    "C27": (81, 38, 0, None), "R40": (78, 35, 0, None),

    # senses
    "R24": (54, 22, 0, None), "R25": (58, 22, 0, None), "C20": (62, 22, 0, None),
    "D10": (66, 22, 0, None), "R26": (54, 26, 0, None), "R27": (58, 26, 0, None),
    "C21": (62, 26, 0, None), "D11": (66, 26, 0, None),

    # jumpers
    "J3": (100, 35, 0, None),

    # ESP support / buttons
    "R18": (38, 51, 0, None), "C16": (42, 51, 0, None),
    "SW1": (32, 55, 0, None), "R19": (38, 55, 0, None), "C17": (42, 55, 0, None),
    "SW2": (32, 62, 0, None), "R20": (52, 47, 0, None), "R21": (56, 47, 0, None),
    "C18": (38, 63, 0, None), "C19": (42, 63, 0, None), "R22": (46, 63, 0, None),
    "R23": (48, 67, 0, None),

    # test points (bottom side, accessible during bench testing)
    **{f"TP{i}": (25 + (i - 1) * 4.2, 76, 0, None) for i in range(1, 15)},
}

# Footprint overrides where the schematic footprint naming needs a specific variant.
FP_OVERRIDE = {
    "J2": "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
    "U1": "openvag:ESP32-S3-WROOM-1_OV",
}
for _i in range(1, 15):
    FP_OVERRIDE[f"TP{_i}"] = "openvag:TestPoint_Pad_D1.5mm_B"

def load_netlist() -> tuple[dict, dict]:
    tree = ET.parse(NETLIST)
    root = tree.getroot()
    nets: dict[str, int] = {}
    node_net: dict[tuple[str, str], str] = {}
    comps: dict[str, dict] = {}
    for net in root.findall(".//nets/net"):
        name = net.get("name").lstrip("/")
        code = int(net.get("code"))
        nets[name] = code
        for node in net.findall("node"):
            node_net[(node.get("ref"), node.get("pin"))] = name
    for comp in root.findall(".//components/comp"):
        ref = comp.get("ref")
        comps[ref] = {
            "value": comp.findtext("value", ""),
            "footprint": comp.findtext("footprint", ""),
            "description": comp.findtext("description", ""),
        }
    return nets, node_net, comps


def main() -> None:
    nets, node_net, comps = load_netlist()
    board = pcbnew.CreateEmptyBoard()
    board.SetCopperLayerCount(4)
    board.GetDesignSettings().SetBoardThickness(mm(1.6))

    ds = board.GetDesignSettings()
    ds.m_MinClearance = mm(0.15)
    ds.m_TrackMinWidth = mm(0.2)
    ds.m_ViasMinSize = mm(0.6)
    ds.m_ViasMinDrill = mm(0.2)
    ds.m_MinThroughDrill = mm(0.2)
    ds.m_CopperEdgeClearance = mm(0.3)

    # Nets
    netitems: dict[str, pcbnew.NETINFO_ITEM] = {}
    for name, code in nets.items():
        ni = pcbnew.NETINFO_ITEM(board, name, code)
        board.Add(ni)
        netitems[name] = ni

    # Footprints
    placed = {}
    for ref, (x, y, rot, fp_override) in PLACE.items():
        if ref not in comps:
            raise SystemExit(f"placement ref {ref} not in netlist")
        fp_name = FP_OVERRIDE.get(ref) or comps[ref]["footprint"]
        if ":" not in fp_name:
            raise SystemExit(f"{ref}: bad footprint {fp_name!r}")
        lib, name = fp_name.split(":", 1)
        libdir = (ROOT / "lib" / f"{lib}.pretty") if lib == "openvag" else (FP_LIB / f"{lib}.pretty")
        fp = pcbnew.FootprintLoad(str(libdir), name)
        if fp is None:
            raise SystemExit(f"footprint not found: {fp_name}")
        fp.SetReference(ref)
        fp.SetValue(comps[ref]["value"])
        fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        fp.SetOrientationDegrees(rot)
        board.Add(fp)
        placed[ref] = fp
        # Assign nets. DNP option footprints stay unconnected so the router does not
        # waste effort on parts that will not be fitted.
        if ref not in {"D3", "L2", "R42", "R43", "C28"}:
            for pad in fp.Pads():
                key = (ref, pad.GetNumber())
                if key in node_net:
                    netname = node_net[key]
                    if netname.startswith("unconnected-"):
                        continue
                    pad.SetNet(netitems[netname])
                elif ref == "U4" and pad.GetNumber() == "":
                    # Thermal vias in the HVSSOP footprint belong to the exposed pad.
                    pad.SetNet(netitems["GND"])
        # DNP flags from schematic values / known refs
        if ref in {"D3", "L2", "R42", "R43", "C28"}:
            try:
                fp.SetDNP(True)
            except AttributeError:
                pass
            fp.SetExcludedFromBOM(True)
            fp.SetExcludedFromPosFiles(True)

    # Mounting holes (not in netlist)
    for i, (x, y) in enumerate([(3, 3), (117, 3), (3, 77), (117, 77)], 1):
        fp = pcbnew.FootprintLoad(str(FP_LIB / "MountingHole.pretty"),
                                  "MountingHole_2.2mm_M2_Pad_Via")
        fp.SetReference(f"H{i}")
        fp.SetValue("M2.5")
        fp.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        board.Add(fp)
        for pad in fp.Pads():
            pad.SetNet(netitems["GND"])

    # Board outline
    for (x1, y1, x2, y2) in [
        (0, 0, W, 0), (W, 0, W, H), (W, H, 0, H), (0, H, 0, 0)
    ]:
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetStart(pcbnew.VECTOR2I(mm(x1), mm(y1)))
        seg.SetEnd(pcbnew.VECTOR2I(mm(x2), mm(y2)))
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetWidth(mm(0.1))
        board.Add(seg)

    # Logo footprint
    fp = pcbnew.FootprintLoad(str(ROOT / "lib" / "openvag.pretty"), "OV_Logo_8x4mm")
    if fp is not None:
        fp.SetReference("LOGO1")
        fp.SetValue("OpenVAG")
        fp.SetPosition(pcbnew.VECTOR2I(mm(7), mm(6)))
        board.Add(fp)

    # Simple board text
    for text, x, y, size in [
        ("OpenVAG Rev A", 5, 9.5, 1.5),
        ("Golf V PQ35 | CAN 500k | OBD 6/14", 5, 11.5, 1.0),
        ("NO 120R TERMINATION", 55, 75, 1.0),
    ]:
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(0.15))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        board.Add(t)

    board.BuildConnectivity()
    pcbnew.SaveBoard(str(BOARD), board)
    print(f"wrote {BOARD}")
    print(f"footprints: {len(placed)}, nets: {len(netitems)}")
    print(f"unconnected: {board.GetConnectivity().GetUnconnectedCount(False)}")
    dsn = ROOT / "openvag.dsn"
    pcbnew.ExportSpecctraDSN(board, str(dsn))
    print(f"wrote {dsn}")


if __name__ == "__main__":
    main()
