from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent


class VehicleDatabase:
    def __init__(self, data_dir: Path | None = None):
        self.data_dir = data_dir or DATA_DIR
        self.vehicles = self._load("vehicles.json")["vehicles"]
        self.modules = {m["address"]: m for m in self._load("modules_pq35.json")["modules"]}
        self.measuring = self._load("measuring_blocks_bkc.json")
        self.dtc = self._load("dtc_descriptions.json")["codes"]

    def _load(self, name: str) -> dict[str, Any]:
        with open(self.data_dir / name, encoding="utf-8") as fh:
            return json.load(fh)

    def default_vehicle(self) -> dict[str, Any]:
        return self.vehicles[0]

    def module(self, address: int) -> dict[str, Any]:
        return self.modules.get(address, {
            "address": address,
            "name": f"Module 0x{address:02X}",
            "functions": ["identify"],
            "verification": "unknown",
        })

    def module_name(self, address: int) -> str:
        return self.module(address)["name"]

    def measuring_group(self, group: int) -> dict[str, Any] | None:
        for item in self.measuring["groups"]:
            if item["group"] == group:
                return item
        return None

    def dtc_description(self, code: int) -> tuple[str, str]:
        entry = self.dtc.get(f"0x{code:04X}")
        if not entry:
            return "", ""
        return entry.get("description", ""), entry.get("verification", "")


@dataclass
class FaultCode:
    address: int
    module: str
    code: int
    status: int
    description: str = ""
    verification: str = ""
    raw: bytes = b""

    @property
    def code_hex(self) -> str:
        return f"0x{self.code:04X}"

    @property
    def status_flags(self) -> list[str]:
        names = [
            "test failed",
            "test failed this cycle",
            "pending",
            "confirmed",
            "warning lamp",
            "test not completed",
            "test failed since clear",
            "test not completed since clear",
        ]
        return [n for bit, n in enumerate(names) if self.status & (1 << bit)]


@dataclass
class ModuleResult:
    address: int
    name: str
    status: str = "not probed"
    part_number: str = ""
    sw_version: str = ""
    hw_number: str = ""
    coding: str = ""
    protocol: str = "VW TP 2.0 / KWP2000"
    functions: list[str] = field(default_factory=list)
    fault_codes: list[FaultCode] = field(default_factory=list)
    identification_raw: str = ""
    error: str = ""
    verification: str = "verified-platform"
    raw_responses: dict[str, bytes] = field(default_factory=dict)

    @property
    def present(self) -> bool:
        return self.status in ("ok", "identification refused", "dtc only")


@dataclass
class ScanResult:
    vin: str = ""
    vin_source: str = ""
    profile: dict[str, Any] = field(default_factory=dict)
    modules: list[ModuleResult] = field(default_factory=list)
    install_list_raw: bytes = b""
    started_iso: str = ""
    finished_iso: str = ""
    notes: list[str] = field(default_factory=list)

    @property
    def present_modules(self) -> list[ModuleResult]:
        return [m for m in self.modules if m.present]
