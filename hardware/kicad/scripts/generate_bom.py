#!/usr/bin/env python3
"""Generate BOM and CPL files from the reviewed component metadata and KiCad position file."""
from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAN = ROOT.parent / "manufacturing"
DNP = {"D3", "L2", "R42", "R43", "C28"}
EXCLUDE_CPL = {"LOGO1"}
H = 80.0


def load_components() -> dict:
    src = (ROOT / "scripts" / "generate_schematic.py").read_text()
    start = src.index("C = {")
    end = src.index("# Test points are generated separately.")
    ns: dict = {}
    exec(src[start:end], ns)
    comps = ns["C"]
    for i in range(1, 15):
        comps[f"TP{i}"] = ("Connector:TestPoint", f"TP{i}", "TestPoint:TestPoint_Pad_D1.5mm",
                           "TestPoint", "Generic", "Test point", False)
    return comps


def package_of(footprint: str) -> str:
    name = footprint.split(":")[-1]
    patterns = [
        (r"R_0603", "0603"), (r"R_0805", "0805"),
        (r"C_0603", "0603"), (r"C_0805", "0805"), (r"C_1210", "1210"),
        (r"SOT-23-6", "SOT-23-6"), (r"SOT-23", "SOT-23"),
        (r"SOT-363", "SC-70-6"), (r"SOIC-8", "SOIC-8"),
        (r"HSOP-8", "HSOP-8"), (r"HVSSOP-8", "HVSSOP-8"),
        (r"TO-252", "TO-252"), (r"SMA", "SMA"), (r"SMB", "SMB"), (r"SMC", "SMC"),
        (r"SOD-123", "SOD-123"), (r"SOD-323", "SOD-323"),
        (r"L_6.3x6.3", "6.3x6.3 mm"), (r"WE-SL2", "WE-SL2"),
        (r"ESP32-S3-WROOM", "ESP32-S3-WROOM-1"),
        (r"USB_C", "USB-C 16P"), (r"JST_GH", "JST-GH 1.25 mm"),
        (r"PinHeader_1x03", "2.54 mm 1x3"), (r"PinHeader_1x02", "2.54 mm 1x2"),
        (r"LED_0603", "0603"), (r"TestPoint", "1.5 mm pad"),
        (r"SW_Push", "6x6 mm"), (r"Fuse_1206", "1206"),
    ]
    for pattern, pkg in patterns:
        if pattern in name:
            return pkg
    return name


ALTERNATIVES = {
    "TJA1051T/3,118": "TCAN1042HGVDRQ1 (verify VIO variant and pinout)",
    "LM5164QDDARQ1": "LM5164DDAR (non-automotive grade, bench only)",
    "TPS7B8233QDGNRQ1": "TPS7B8233QDGNRQ1 only; no pin-compatible second source verified",
    "L9637D013TR": "L9637D (same die, different packing)",
    "ESP32-S3-WROOM-1-N8R2": "ESP32-S3-WROOM-1-N8R2 only; N8R8/N16R8 change PSRAM/antenna options",
    "TYPE-C-31-M-12": "GCT USB4125-xx-x (check footprint and CC pins)",
    "SM06B-GHS-TB(LF)(SN)": "JST SM06B-GHS-TB; any keyed 1.25 mm 6-pin GH",
    "0ZCK0075FF2E": "Littelfuse 0ZCJ0075AF2E or equivalent 0.75 A hold PTC",
    "SS14": "SMA 1 A 40 V Schottky (SS14, SBR1A40)",
    "SMCJ33CA": "SMCJ33A (unidirectional; not recommended with reverse-battery protection)",
    "TJA1051T/3,118 ": "TCAN1042HGVDRQ1",
}


def main() -> None:
    comps = load_components()
    rows = []
    for ref, (lib, value, footprint, mpn, mfr, desc, dnp) in sorted(comps.items()):
        if ref.startswith("TP"):
            continue
        if ref.startswith("#"):
            continue
        fitted = not dnp and ref not in DNP
        rows.append({
            "reference": ref,
            "value": value,
            "footprint": footprint,
            "package": package_of(footprint),
            "mpn": mpn,
            "manufacturer": mfr,
            "description": desc,
            "dnp": "" if fitted else "DNP",
            "alternative": ALTERNATIVES.get(mpn, "See MPN; no drop-in second source verified"),
        })

    # Group fitted parts by MPN/value/footprint.
    groups: dict[tuple, list[dict]] = {}
    dnp_rows = []
    for row in rows:
        if row["dnp"]:
            dnp_rows.append(row)
            continue
        key = (row["mpn"], row["value"], row["footprint"])
        groups.setdefault(key, []).append(row)

    out = MAN / "bom"
    out.mkdir(parents=True, exist_ok=True)
    cols = ["Item", "Qty", "References", "Value", "Description", "Manufacturer", "MPN",
            "Package", "Footprint", "Supplier", "Alternative", "DNP"]
    with open(out / "openvag-bom.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        writer.writeheader()
        for item, (key, members) in enumerate(sorted(groups.items(), key=lambda kv: kv[1][0]["reference"]), 1):
            m = members[0]
            writer.writerow({
                "Item": item,
                "Qty": len(members),
                "References": " ".join(x["reference"] for x in members),
                "Value": m["value"],
                "Description": m["description"],
                "Manufacturer": m["manufacturer"],
                "MPN": m["mpn"],
                "Package": m["package"],
                "Footprint": m["footprint"],
                "Supplier": "DigiKey / Mouser / LCSC (search MPN)",
                "Alternative": m["alternative"],
                "DNP": "",
            })
    with open(out / "openvag-bom-with-dnp.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        writer.writeheader()
        item = 1
        for key, members in sorted(groups.items(), key=lambda kv: kv[1][0]["reference"]):
            m = members[0]
            writer.writerow({
                "Item": item, "Qty": len(members),
                "References": " ".join(x["reference"] for x in members),
                "Value": m["value"], "Description": m["description"],
                "Manufacturer": m["manufacturer"], "MPN": m["mpn"],
                "Package": m["package"], "Footprint": m["footprint"],
                "Supplier": "DigiKey / Mouser / LCSC (search MPN)",
                "Alternative": m["alternative"], "DNP": "",
            })
            item += 1
        for row in sorted(dnp_rows, key=lambda r: r["reference"]):
            writer.writerow({
                "Item": item, "Qty": 0, "References": row["reference"], "Value": row["value"],
                "Description": row["description"], "Manufacturer": row["manufacturer"],
                "MPN": row["mpn"], "Package": row["package"], "Footprint": row["footprint"],
                "Supplier": "not fitted", "Alternative": row["alternative"], "DNP": "DNP",
            })
            item += 1

    # CPL from the KiCad position file. KiCad uses Y-up; PCBWay expects bottom-left origin.
    raw = MAN / "pick-and-place" / "openvag-pos-raw.csv"
    cpl = MAN / "pick-and-place" / "openvag-cpl.csv"
    with open(raw, encoding="utf-8") as fh, open(cpl, "w", newline="", encoding="utf-8") as out_fh:
        reader = csv.DictReader(fh)
        writer = csv.writer(out_fh, lineterminator="\n")
        writer.writerow(["Designator", "Val", "Package", "Mid X", "Mid Y", "Layer", "Rotation"])
        count = 0
        for row in reader:
            ref = row["Ref"]
            if ref in DNP or ref.startswith("TP") or ref in EXCLUDE_CPL or ref.startswith("H"):
                continue
            x = float(row["PosX"])
            y = H + float(row["PosY"])
            writer.writerow([ref, row["Val"], row["Package"], f"{x:.3f}", f"{y:.3f}",
                             "Top" if row["Side"] == "top" else "Bottom",
                             f"{float(row['Rot']):.3f}"])
            count += 1
    print(f"BOM groups: {len(groups)}, DNP: {len(dnp_rows)}, CPL rows: {count}")


if __name__ == "__main__":
    main()
