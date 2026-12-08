from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Callable

from ..core.client import AdapterClient, AdapterError
from ..protocols import kwp
from ..vehicle_data.loader import VehicleDatabase


@dataclass
class LiveSample:
    address: int
    group: int
    timestamp: float
    raw: bytes
    values: list[dict]
    error: str = ""


class LiveDataPoller:
    def __init__(self, client: AdapterClient, db: VehicleDatabase, address: int,
                 group: int, interval_ms: int,
                 callback: Callable[[LiveSample], None]):
        self.client = client
        self.db = db
        self.address = address
        self.group = group
        self.interval = max(100, interval_ms) / 1000.0
        self.callback = callback
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._error = ""

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="live-data", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def _run(self) -> None:
        session = None
        try:
            self.client.set_mode(True)
            session = self.client.diag_open(self.address, 1, timeout=3.0)
            result, response = self.client.diag_result(session.handle, kwp.session(0x89), 2000)
            if result != 0:
                raise AdapterError(None, f"session result {result}")
            definition = self.db.measuring_group(self.group) or {}
            fields = definition.get("fields", [])
            while not self._stop.is_set():
                started = time.monotonic()
                try:
                    result, response = self.client.diag_result(
                        session.handle, kwp.read_local(self.group), 2500)
                    if result != 0:
                        raise AdapterError(None, f"transport result {result}")
                    _, parsed = kwp.parse_measuring(response)
                    values = []
                    for index, value in enumerate(parsed):
                        meta = fields[index] if index < len(fields) else {}
                        values.append({
                            "index": index,
                            "name": meta.get("name", f"Field {index + 1}"),
                            "unit": value.unit or meta.get("unit", ""),
                            "value": value.value,
                            "formula": value.formula,
                            "a": value.a,
                            "b": value.b,
                            "raw": value.raw,
                            "verification": meta.get("verification", "unknown"),
                        })
                    self.callback(LiveSample(self.address, self.group, time.time(),
                                             response, values))
                except (AdapterError, ValueError, kwp.KwpError) as exc:
                    self.callback(LiveSample(self.address, self.group, time.time(),
                                             b"", [], str(exc)))
                remaining = self.interval - (time.monotonic() - started)
                if remaining > 0:
                    self._stop.wait(remaining)
        except AdapterError as exc:
            self._error = str(exc)
            self.callback(LiveSample(self.address, self.group, time.time(), b"", [], str(exc)))
        finally:
            if session is not None:
                try:
                    self.client.diag_close(session.handle)
                except AdapterError:
                    pass


def read_dtcs(client: AdapterClient, db: VehicleDatabase, address: int) -> tuple[list, bytes]:
    session = client.diag_open(address, 1, timeout=3.0)
    try:
        result, _ = client.diag_result(session.handle, kwp.session(0x89))
        if result != 0:
            raise AdapterError(None, f"session result {result}")
        result, payload = client.diag_result(session.handle, kwp.read_dtc(), 3000)
        if result != 0:
            raise AdapterError(None, f"transport result {result}")
        out = []
        for dtc in kwp.parse_dtc(payload):
            desc, verification = db.dtc_description(dtc.code)
            out.append((dtc, desc, verification))
        return out, payload
    finally:
        try:
            client.diag_close(session.handle)
        except AdapterError:
            pass


def clear_dtcs(client: AdapterClient, address: int) -> bytes:
    session = client.diag_open(address, 1, timeout=3.0)
    try:
        result, _ = client.diag_result(session.handle, kwp.session(0x89))
        if result != 0:
            raise AdapterError(None, f"session result {result}")
        result, payload = client.diag_result(session.handle, kwp.clear_dtc(), 3000)
        if result != 0:
            raise AdapterError(None, f"transport result {result}")
        kwp.raise_if_negative(payload)
        return payload
    finally:
        try:
            client.diag_close(session.handle)
        except AdapterError:
            pass
