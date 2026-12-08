from __future__ import annotations

import csv
import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from ..vehicle_data.loader import ScanResult


def scan_to_dict(result: ScanResult, adapter: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "schema": 1,
        "tool": "OpenVAG",
        "created": datetime.now().isoformat(timespec="seconds"),
        "adapter": adapter or {},
        "vehicle": {
            "vin": result.vin,
            "vin_source": result.vin_source,
            "profile": result.profile,
        },
        "scan": {
            "started": result.started_iso,
            "finished": result.finished_iso,
            "notes": result.notes,
            "install_list": result.install_list_raw.hex(),
        },
        "modules": [
            {
                "address": m.address,
                "name": m.name,
                "status": m.status,
                "part_number": m.part_number,
                "sw_version": m.sw_version,
                "hw_number": m.hw_number,
                "coding": m.coding,
                "protocol": m.protocol,
                "functions": m.functions,
                "verification": m.verification,
                "identification_raw": m.identification_raw,
                "error": m.error,
                "fault_codes": [
                    {
                        "code": f"0x{d.code:04X}",
                        "decimal": d.code,
                        "status": f"0x{d.status:02X}",
                        "status_flags": d.status_flags,
                        "description": d.description,
                        "verification": d.verification,
                    }
                    for d in m.fault_codes
                ],
                "raw_responses": {k: v.hex() for k, v in m.raw_responses.items()},
            }
            for m in result.modules
        ],
    }


def export_json(path: str | Path, result: ScanResult, adapter: dict | None = None) -> Path:
    path = Path(path)
    path.write_text(json.dumps(scan_to_dict(result, adapter), indent=2, ensure_ascii=False),
                    encoding="utf-8")
    return path


def export_dtc_csv(path: str | Path, result: ScanResult) -> Path:
    path = Path(path)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["module_address", "module", "code_hex", "code_decimal", "status",
                         "status_flags", "description", "verification"])
        for module in result.modules:
            for dtc in module.fault_codes:
                writer.writerow([
                    f"0x{module.address:02X}", module.name, f"0x{dtc.code:04X}", dtc.code,
                    f"0x{dtc.status:02X}", "; ".join(dtc.status_flags), dtc.description,
                    dtc.verification,
                ])
    return path


def export_live_csv(path: str | Path, records: Iterable[dict[str, Any]]) -> Path:
    path = Path(path)
    columns = ["timestamp", "module_address", "module", "group", "field_index", "name",
               "value", "unit", "formula", "a", "b", "raw", "verification"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns)
        writer.writeheader()
        for row in records:
            writer.writerow({k: row.get(k, "") for k in columns})
    return path


def export_html(path: str | Path, result: ScanResult, adapter: dict | None = None) -> Path:
    path = Path(path)
    data = scan_to_dict(result, adapter)
    esc = html.escape
    rows = []
    for m in data["modules"]:
        dtc_text = ", ".join(
            f"{d['code']} ({d['description'] or 'no sourced description'})"
            for d in m["fault_codes"]
        ) or "none"
        rows.append(
            "<tr>"
            f"<td>0x{m['address']:02X}</td><td>{esc(m['name'])}</td><td>{esc(m['status'])}</td>"
            f"<td>{esc(m['part_number'])}</td><td>{esc(m['sw_version'])}</td>"
            f"<td>{esc(m['protocol'])}</td><td>{esc(dtc_text)}</td>"
            f"<td>{esc(m['verification'])}</td></tr>"
        )
    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>OpenVAG diagnostic report</title>
<style>
body {{ font-family: -apple-system, Segoe UI, Roboto, sans-serif; margin: 2rem; color: #1d232b; }}
h1 {{ margin-bottom: .2rem; }} .sub {{ color: #5b6572; margin-top: 0; }}
table {{ border-collapse: collapse; width: 100%; margin: 1rem 0; font-size: 13px; }}
th, td {{ border: 1px solid #cfd6de; padding: 6px 8px; text-align: left; vertical-align: top; }}
th {{ background: #eef2f6; }} .warn {{ background: #fff4e5; border-left: 4px solid #d98b00; padding: 10px; }}
code {{ background: #f3f5f7; padding: 1px 3px; }}
</style></head><body>
<h1>OpenVAG diagnostic report</h1>
<p class="sub">Generated {esc(data['created'])} · independent community project</p>
<div class="warn"><strong>Not a manufacturer report.</strong> Values marked
<code>community</code> or <code>hypothesis</code> are not verified on this vehicle.
No ECU flashing, immobilizer or security-access operation was performed.</div>
<h2>Vehicle</h2>
<p><strong>VIN:</strong> {esc(data['vehicle']['vin'] or 'not read')}
({esc(data['vehicle']['vin_source'] or 'n/a')})<br>
<strong>Profile:</strong> {esc(str(data['vehicle']['profile'].get('make','')))} 
{esc(str(data['vehicle']['profile'].get('model','')))} 
{esc(str(data['vehicle']['profile'].get('engine_code','')))}</p>
<h2>Adapter</h2>
<pre>{esc(json.dumps(data['adapter'], indent=2))}</pre>
<h2>Modules</h2>
<table><thead><tr><th>Addr</th><th>Module</th><th>Status</th><th>Part number</th>
<th>SW</th><th>Protocol</th><th>Fault codes</th><th>Verification</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table>
<h2>Scan notes</h2><ul>{''.join(f'<li>{esc(n)}</li>' for n in data['scan']['notes'])}</ul>
<p><small>Installation list raw: <code>{esc(data['scan']['install_list'])}</code></small></p>
</body></html>"""
    path.write_text(doc, encoding="utf-8")
    return path
