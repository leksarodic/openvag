"""KWP2000 (VAG variant) request builders and response parsers."""
from __future__ import annotations

from dataclasses import dataclass


class KwpError(Exception):
    def __init__(self, sid: int, nrc: int):
        self.sid = sid
        self.nrc = nrc
        super().__init__(f"negative response to 0x{sid:02X}: NRC 0x{nrc:02X}")


def build(sid: int, params: bytes = b"") -> bytes:
    return bytes([sid]) + params


def session(session_id: int = 0x89) -> bytes:
    return build(0x10, bytes([session_id]))


def tester_present() -> bytes:
    return build(0x3E, b"\x00")


def read_local(group: int) -> bytes:
    return build(0x21, bytes([group & 0xFF]))


def read_dtc() -> bytes:
    return build(0x18, b"\x02\xff\x00")


def clear_dtc() -> bytes:
    return build(0x14, b"\xff\x00")


def read_identification(option: int) -> bytes:
    return build(0x1A, bytes([option & 0xFF]))


def is_negative(payload: bytes) -> bool:
    return len(payload) >= 3 and payload[0] == 0x7F


def raise_if_negative(payload: bytes) -> None:
    if is_negative(payload):
        raise KwpError(payload[1], payload[2])


def positive_sid(payload: bytes) -> int | None:
    return payload[0] if payload else None


@dataclass
class MeasuringValue:
    formula: int
    a: int
    b: int
    name: str = ""
    value: float | None = None
    unit: str = ""
    raw: bool = False
    verification: str = ""


def decode_value(formula: int, a: int, b: int) -> tuple[float | None, str, bool]:
    if formula == 0x25:
        return None, "", False
    table = {
        0x01: (lambda: a * b / 5.0, "rpm"),
        0x06: (lambda: a * b / 1000.0, "V"),
        0x07: (lambda: 0.01 * a * b, "km/h"),
        0x12: (lambda: a * b / 25.0, "mbar"),
        0x14: (lambda: a * b / 128.0 - 1.0, "%"),
        0x15: (lambda: a * b / 1000.0, "V"),
        0x1A: (lambda: b - a, "degC"),
        0x21: (lambda: 0.0 if a == 0 else 100.0 * b / a, "%"),
        0x22: (lambda: (b - 128) * 0.01 * a, "kW"),
        0x23: (lambda: a * b / 100.0, "l/h"),
        0x27: (lambda: a * b / 256.0, "mg/stk"),
        0x31: (lambda: a * b / 40.0, "mg/stk"),
        0x36: (lambda: float(a * 256 + b), "count"),
        0x37: (lambda: a * b / 200.0, "s"),
    }
    if formula in table:
        fn, unit = table[formula]
        return fn(), unit, False
    return float(a * 256 + b), "raw", True


def parse_measuring(payload: bytes) -> tuple[int, list[MeasuringValue]]:
    raise_if_negative(payload)
    if len(payload) < 2 or payload[0] != 0x61:
        raise ValueError("not a measuring-block response")
    group = payload[1]
    values: list[MeasuringValue] = []
    for i in range(2, len(payload) - 2, 3):
        formula, a, b = payload[i], payload[i + 1], payload[i + 2]
        value, unit, raw = decode_value(formula, a, b)
        values.append(MeasuringValue(formula, a, b, value=value, unit=unit, raw=raw))
    return group, values


@dataclass
class Dtc:
    code: int
    status: int

    @property
    def code_hex(self) -> str:
        return f"0x{self.code:04X}"

    @property
    def code_dec(self) -> int:
        return self.code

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


def parse_dtc(payload: bytes) -> list[Dtc]:
    raise_if_negative(payload)
    if len(payload) < 2 or payload[0] != 0x58:
        raise ValueError("not a DTC response")
    count = payload[1]
    if len(payload) < 2 + count * 3:
        raise ValueError(f"DTC count {count} exceeds payload length")
    return [Dtc((payload[2 + i * 3] << 8) | payload[3 + i * 3], payload[4 + i * 3])
            for i in range(count)]


def parse_identification(payload: bytes) -> tuple[int, bytes]:
    raise_if_negative(payload)
    if len(payload) < 2 or payload[0] != 0x5A:
        raise ValueError("not an identification response")
    return payload[1], payload[2:]


def parse_install_list(payload: bytes) -> list[tuple[int, int, int]]:
    """Parse the community 4-byte gateway installation-list layout.

    Returns (module_number, diagnostic_address, status) with status bit 0 = present.
    """
    raise_if_negative(payload)
    if len(payload) < 2 or payload[0] != 0x5A or payload[1] != 0x9F:
        raise ValueError("not an installation-list response")
    data = payload[2:]
    out: list[tuple[int, int, int]] = []
    for i in range(0, len(data) - 3, 4):
        module, addr, _reserved, status = data[i : i + 4]
        out.append((module, addr, status))
    return out
