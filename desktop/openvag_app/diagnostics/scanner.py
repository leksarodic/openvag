from __future__ import annotations

import re
import threading
from datetime import datetime, timezone
from typing import Callable

from ..core.client import AdapterClient, AdapterError
from ..protocols import kwp
from ..vehicle_data.loader import (
    FaultCode,
    ModuleResult,
    ScanResult,
    VehicleDatabase,
)

PART_RE = re.compile(r"^[0-9A-Z]{2,4}[\s-]?[0-9]{2,4}[\s-]?[0-9]{3}[\s-]?[0-9A-Z]{1,3}$")
PART_RE_3 = re.compile(r"^[0-9A-Z]{2,4}[\s-]?[0-9]{2,4}[\s-]?[0-9]{3}$")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class VehicleScanner:
    def __init__(self, client: AdapterClient, db: VehicleDatabase,
                 log: Callable[[str, dict], None] | None = None):
        self.client = client
        self.db = db
        self.log = log or (lambda kind, payload: None)
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def _diag(self, handle: int, request: bytes, timeout_ms: int = 2000) -> tuple[int, bytes]:
        result, response = self.client.diag_result(handle, request, timeout_ms)
        self.log("diag", {
            "handle": handle,
            "request": request.hex(),
            "result": result,
            "response": response.hex(),
        })
        if result != 0:
            raise AdapterError(None, f"diagnostic transport result {result}")
        return result, response

    def _identify(self, address: int, result: ModuleResult) -> None:
        session = self.client.diag_open(address, 1, timeout=3.0)
        try:
            try:
                self._diag(session.handle, kwp.session(0x89))
            except AdapterError as exc:
                result.error = str(exc)
                result.status = "no response"
                return
            ident_ok = False
            for option in (0x9B, 0x91, 0x9A):
                try:
                    _, payload = self._diag(session.handle, kwp.read_identification(option))
                    opt, data = kwp.parse_identification(payload)
                    text = data.decode("latin-1", "replace").strip("\x00 ")
                    result.raw_responses[f"1A{option:02X}"] = payload
                    if option == 0x9B:
                        result.identification_raw = text
                        tokens = text.split()
                        for n in (4, 3, 2, 1):
                            if len(tokens) >= n and (PART_RE.match(" ".join(tokens[:n])) or
                                                     PART_RE_3.match(" ".join(tokens[:n]))):
                                result.part_number = " ".join(tokens[:n])
                                if len(tokens) > n:
                                    result.sw_version = tokens[n]
                                break
                        ident_ok = True
                    elif option == 0x91:
                        result.hw_number = text
                    elif option == 0x9A:
                        result.coding = text
                except (AdapterError, ValueError, kwp.KwpError):
                    continue
            if ident_ok:
                result.status = "ok"
            elif result.status == "not probed":
                result.status = "identification refused"
            try:
                _, dtc_payload = self._diag(session.handle, kwp.read_dtc(), 3000)
                result.raw_responses["18"] = dtc_payload
                for dtc in kwp.parse_dtc(dtc_payload):
                    desc, verification = self.db.dtc_description(dtc.code)
                    result.fault_codes.append(FaultCode(
                        address=address,
                        module=result.name,
                        code=dtc.code,
                        status=dtc.status,
                        description=desc,
                        verification=verification,
                        raw=dtc_payload,
                    ))
                if result.status == "not probed":
                    result.status = "dtc only"
            except (AdapterError, ValueError, kwp.KwpError):
                pass
        finally:
            try:
                self.client.diag_close(session.handle)
            except AdapterError:
                pass

    def _read_vin(self, address: int) -> tuple[str, str]:
        session = self.client.diag_open(address, 1, timeout=3.0)
        try:
            try:
                self._diag(session.handle, kwp.session(0x89))
                _, payload = self._diag(session.handle, kwp.read_identification(0x90))
                _, data = kwp.parse_identification(payload)
                vin = data.decode("ascii", "ignore").strip("\x00 ")
                if len(vin) == 17 and re.match(r"^[A-HJ-NPR-Z0-9]{17}$", vin):
                    return vin, f"0x{address:02X}"
            except (AdapterError, ValueError, kwp.KwpError):
                return "", ""
        finally:
            try:
                self.client.diag_close(session.handle)
            except AdapterError:
                pass
        return "", ""

    def scan(self, profile: dict | None = None, include_dtc: bool = True,
             keep_active: bool = False,
             progress: Callable[[str, int, int], None] | None = None) -> ScanResult:
        self._stop.clear()
        result = ScanResult(profile=profile or self.db.default_vehicle(), started_iso=utc_now())
        progress = progress or (lambda text, done, total: None)
        self.client.set_mode(True)
        addresses: list[int] = []
        try:
            progress("Reading gateway installation list", 0, 1)
            try:
                gw = self.client.diag_open(0x19, 1, timeout=3.0)
                try:
                    self._diag(gw.handle, kwp.session(0x89))
                    _, payload = self._diag(gw.handle, kwp.read_identification(0x9F))
                    result.install_list_raw = payload
                    for module, addr, status in kwp.parse_install_list(payload):
                        if status & 0x01 and addr not in addresses and addr != 0x13:
                            addresses.append(addr)
                finally:
                    self.client.diag_close(gw.handle)
            except (AdapterError, ValueError, kwp.KwpError) as exc:
                result.notes.append(f"Installation list unavailable ({exc}); probing known addresses")
            if 0x19 not in addresses:
                addresses.insert(0, 0x19)
            if not addresses:
                addresses = sorted(self.db.modules)

            # VIN first, from cluster then engine then gateway.
            for address in (0x17, 0x01, 0x19):
                vin, source = self._read_vin(address)
                if vin:
                    result.vin = vin
                    result.vin_source = source
                    break

            total = len(addresses)
            for index, address in enumerate(addresses):
                if self._stop.is_set():
                    result.notes.append("Scan stopped by user")
                    break
                meta = self.db.module(address)
                mod = ModuleResult(
                    address=address,
                    name=meta["name"],
                    functions=list(meta.get("functions", [])),
                    verification=meta.get("verification", "unknown"),
                )
                result.modules.append(mod)
                progress(f"Scanning {mod.name} (0x{address:02X})", index, total)
                if address == 0x25:
                    # Identification-only policy. No security access, ever.
                    mod.functions = ["identify-only"]
                try:
                    self._identify(address, mod)
                except AdapterError as exc:
                    mod.status = "no response"
                    mod.error = str(exc)
                except Exception as exc:  # keep scanning
                    mod.status = "error"
                    mod.error = str(exc)
        finally:
            result.finished_iso = utc_now()
            if not keep_active:
                try:
                    self.client.set_mode(False)
                except AdapterError:
                    pass
            progress("Scan complete", 1, 1)
        return result
