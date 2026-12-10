#!/usr/bin/env python3
"""OpenVAG Rev A bench bring-up check.

Connects to a real adapter or the simulator, reads device status, and records a JSON report.
This tool does not prove vehicle compatibility; it only checks the adapter's own state.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))
sys.path.insert(0, str(ROOT))

from openvag_app.adapters.serial_adapter import SerialTransport  # noqa: E402
from openvag_app.adapters.tcp_adapter import TcpTransport  # noqa: E402
from openvag_app.core.client import AdapterClient  # noqa: E402
from openvag_app.diagnostics.scanner import VehicleScanner  # noqa: E402
from openvag_app.reports import exporters  # noqa: E402
from openvag_app.vehicle_data.loader import VehicleDatabase  # noqa: E402


def check(name: str, ok: bool | None, detail: str) -> dict:
    status = "skip" if ok is None else ("pass" if ok else "fail")
    return {"name": name, "status": status, "detail": detail}


def main() -> int:
    parser = argparse.ArgumentParser(description="OpenVAG adapter bench check")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--serial", metavar="PORT", help="USB serial port")
    group.add_argument("--tcp", metavar="HOST:PORT", default=None,
                       help="TCP endpoint (default 127.0.0.1:5555 if no serial port)")
    parser.add_argument("--active", action="store_true",
                        help="explicitly enable active CAN mode for the check")
    parser.add_argument("--can-id", type=lambda s: int(s, 0), default=None,
                        help="optional CAN ID to transmit while active")
    parser.add_argument("--can-data", default="", help="optional CAN data bytes, e.g. 0102")
    parser.add_argument("--scan", action="store_true", help="run a read-only vehicle scan")
    parser.add_argument("--out", default="bench-result.json", help="JSON report path")
    args = parser.parse_args()

    if args.serial:
        transport = SerialTransport(args.serial)
    else:
        transport = TcpTransport.from_uri(args.tcp or "tcp://127.0.0.1:5555")

    client = AdapterClient(transport)
    report: dict = {
        "tool": "OpenVAG bench_check",
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "transport": transport.description,
        "checks": [],
        "status": None,
        "scan": None,
    }
    try:
        info = client.connect()
        report["adapter"] = {
            "hw_rev": info.hw_rev,
            "fw_ver": info.fw_ver,
            "serial": info.serial,
            "caps": info.caps,
            "build": info.build_id,
        }
        report["checks"].append(check(
            "device_info", bool(info.hw_rev and info.fw_ver and info.serial),
            f"hw={info.hw_rev} fw={info.fw_ver} serial={info.serial}"))

        st = client.get_status()
        report["status"] = st.__dict__
        report["checks"].append(check(
            "listen_only_default", st.mode == 0, f"mode={st.mode_name}"))
        report["checks"].append(check(
            "buck_pgood", st.pgood, f"pgood={st.pgood}"))
        if st.adc_valid:
            if 8000 <= st.vbat_mv <= 16000:
                report["checks"].append(check(
                    "vbat_sense", True, f"{st.vbat_mv} mV (12 V nominal)"))
            elif st.vbat_mv < 1000:
                report["checks"].append(check(
                    "vbat_sense", None, f"{st.vbat_mv} mV (likely USB-only)"))
            else:
                report["checks"].append(check(
                    "vbat_sense", False, f"{st.vbat_mv} mV outside 8-16 V"))
        else:
            report["checks"].append(check("vbat_sense", None, "ADC not valid"))
        report["checks"].append(check(
            "can_controller", st.can_state in (0, 1), f"state={st.can_state_name}"))
        report["checks"].append(check(
            "heap", st.free_heap > 50000, f"free={st.free_heap} min={st.min_free_heap}"))

        if args.active:
            client.set_mode(True)
            st2 = client.get_status()
            report["checks"].append(check(
                "explicit_active_mode", st2.mode == 1, f"mode={st2.mode_name}"))
            if args.can_id is not None:
                data = bytes.fromhex(args.can_data.replace(" ", "")) if args.can_data else b""
                if len(data) > 8:
                    raise SystemExit("CAN data must be 0-8 bytes")
                client.can_send(args.can_id, data)
                report["checks"].append(check(
                    "can_transmit", True,
                    f"id=0x{args.can_id:X} data={data.hex()} (requires a terminated bus)"))
            client.set_mode(False)
            report["checks"].append(check(
                "return_to_listen_only", client.get_status().mode == 0, "mode reset"))

        if args.scan:
            db = VehicleDatabase()
            client.set_mode(True)
            result = VehicleScanner(client, db).scan(keep_active=False)
            report["scan"] = {
                "vin": result.vin,
                "vin_source": result.vin_source,
                "modules": [
                    {"address": m.address, "name": m.name, "status": m.status,
                     "part": m.part_number, "dtcs": len(m.fault_codes)}
                    for m in result.modules
                ],
            }
            scan_path = Path(args.out).with_suffix(".scan.json")
            exporters.export_json(scan_path, result, report.get("adapter"))
            report["scan_report"] = str(scan_path)
    except Exception as exc:
        report["error"] = str(exc)
        report["checks"].append(check("connection", False, str(exc)))
    finally:
        try:
            client.close()
        except Exception:
            pass

    Path(args.out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    for c in report["checks"]:
        print(f"{c['status']:4}  {c['name']:24} {c['detail']}")
    if report.get("error"):
        print(f"ERROR: {report['error']}")
    print(f"report: {args.out}")
    return 0 if all(c["status"] != "fail" for c in report["checks"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
