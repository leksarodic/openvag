"""Simulated VAG control modules. All values and part numbers are synthetic test data."""
from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field

VIN = "WVWZZZ1KZ5W000001"


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def enc_rpm(rpm: float) -> tuple[int, int, int]:
    b = int(clamp(round(rpm / 20.0), 0, 255))
    return 0x01, 100, b  # 100*b/5 = 20*b


def enc_temp(c: float) -> tuple[int, int, int]:
    return 0x1A, 0, int(clamp(round(c), 0, 255))


def enc_mbar(mbar: float) -> tuple[int, int, int]:
    b = int(clamp(round(mbar / 4.0), 0, 255))
    return 0x12, 100, b  # 100*b/25 = 4*b


def enc_pct(pct: float) -> tuple[int, int, int]:
    # formula 0x14: a*b/128 - 1; with a=128, b = pct + 1
    b = int(clamp(round(pct + 1.0), 0, 255))
    return 0x14, 128, b


def enc_mg(mg: float) -> tuple[int, int, int]:
    # formula 0x31: a*b/40; use a=40 for 1 mg resolution up to 255 mg
    b = int(clamp(round(mg), 0, 255))
    return 0x31, 40, b


def enc_raw(value: int) -> tuple[int, int, int]:
    value = int(clamp(value, 0, 65535))
    return 0x08, value >> 8, value & 0xFF


@dataclass
class SimState:
    t0: float = field(default_factory=time.monotonic)
    mode: str = "idle"

    def t(self) -> float:
        return time.monotonic() - self.t0

    @property
    def rpm(self) -> float:
        t = self.t()
        if self.mode == "drive":
            return 2200 + 600 * math.sin(t / 3.0)
        return 870 + 25 * math.sin(t / 2.0)

    @property
    def coolant(self) -> float:
        return 88 + 2 * math.sin(self.t() / 20.0)

    @property
    def iat(self) -> float:
        return 32 + 3 * math.sin(self.t() / 15.0)

    @property
    def boost(self) -> float:
        if self.mode == "drive":
            return 1750 + 250 * math.sin(self.t() / 2.5)
        return 1000

    @property
    def boost_req(self) -> float:
        if self.mode == "drive":
            return 1850 + 200 * math.sin(self.t() / 2.5 + 0.2)
        return 1000

    @property
    def maf(self) -> float:
        if self.mode == "drive":
            return 700 + 150 * math.sin(self.t() / 2.0)
        return 280

    @property
    def pedal(self) -> float:
        if self.mode == "drive":
            return 35 + 20 * math.sin(self.t() / 2.0)
        return 0

    @property
    def speed(self) -> float:
        return 80 + 15 * math.sin(self.t() / 4.0) if self.mode == "drive" else 0

    @property
    def fuel_temp(self) -> float:
        return 45 + 2 * math.sin(self.t() / 30.0)

    @property
    def battery(self) -> float:
        return 14.1 + 0.1 * math.sin(self.t() / 3.0)


class EcuModule:
    def __init__(self, address: int, name: str, part: str, sw: str, hw: str,
                 coding: str, dvcs: list[tuple[int, int]] | None = None,
                 state: SimState | None = None, vin: bool = False):
        self.address = address
        self.name = name
        self.part = part
        self.sw = sw
        self.hw = hw
        self.coding = coding
        self.dtcs = dvcs or []
        self.state = state or SimState()
        self.has_vin = vin
        self.session = 0x01
        self.fault_timeout = False
        self.fault_malformed = False

    def long_id(self) -> bytes:
        return (f"{self.part} {self.sw} {self.name}    Coding {self.coding}").encode("ascii", "replace")

    def handle(self, req: bytes) -> bytes | None:
        if self.fault_timeout:
            return None
        if not req:
            return b"\x7f\x00\x13"
        sid = req[0]
        if sid == 0x10:
            sub = req[1] if len(req) > 1 else 0x89
            self.session = sub
            return bytes([0x50, sub])
        if sid == 0x3E:
            return b"\x7e\x00"
        if sid == 0x1A:
            opt = req[1] if len(req) > 1 else 0
            if opt == 0x90:
                return bytes([0x5A, 0x90]) + (VIN.encode() if self.has_vin else b"")
            if opt == 0x91:
                return bytes([0x5A, 0x91]) + self.hw.encode()
            if opt == 0x9A:
                return bytes([0x5A, 0x9A]) + self.coding.encode()
            if opt == 0x9B:
                return bytes([0x5A, 0x9B]) + self.long_id()
            if opt == 0x86:
                return bytes([0x5A, 0x86]) + f"SIM{self.address:02X}".encode()
            if opt == 0x9F:
                return bytes([0x5A, 0x9F])  # gateway overrides
            return b"\x7f\x1a\x12"
        if sid in (0x21, 0x18, 0x14):
            if self.session not in (0x89, 0x86, 0x03, 0x92):
                return bytes([0x7F, sid, 0x22])
        if sid == 0x21:
            group = req[1] if len(req) > 1 else 1
            return self.measuring_block(group)
        if sid == 0x18:
            if self.fault_malformed:
                return b"\x58\xff\x00\x00"
            return self.dtc_response()
        if sid == 0x14:
            self.dtcs.clear()
            return b"\x54"
        if sid in (0x22, 0x27, 0x2E, 0x31, 0x3B):
            return bytes([0x7F, sid, 0x11])
        return bytes([0x7F, sid, 0x11])

    def measuring_block(self, group: int) -> bytes:
        st = self.state
        fields: list[tuple[int, int, int]] = []
        if group == 1:
            fields = [enc_rpm(st.rpm), enc_mg(6.5), enc_raw(0), enc_temp(st.coolant)]
        elif group == 3:
            fields = [enc_rpm(st.rpm), enc_mg(st.maf / 50), enc_mg(st.maf / 55), enc_pct(35)]
        elif group == 4:
            fields = [enc_rpm(st.rpm), enc_raw(430), enc_raw(480), enc_raw(0)]
        elif group == 7:
            fields = [enc_temp(st.fuel_temp), enc_temp(st.iat), enc_temp(st.coolant), enc_temp(st.coolant)]
        elif group == 10:
            fields = [enc_mg(st.maf / 50), enc_mbar(1000), enc_mbar(st.boost), enc_pct(st.pedal)]
        elif group == 11:
            fields = [enc_rpm(st.rpm), enc_mbar(st.boost_req), enc_mbar(st.boost), enc_pct(78)]
        elif group == 13:
            fields = [enc_mg(0.4), enc_mg(-0.2 + 0.1), enc_mg(0.1), enc_mg(-0.3 + 0.1)]
        else:
            return b"\x7f\x21\x12"
        return bytes([0x61, group]) + b"".join(bytes(v) for v in fields)

    def dtc_response(self) -> bytes:
        count = min(len(self.dtcs), 255)
        out = bytearray([0x58, count])
        for code, status in self.dtcs[:count]:
            out += bytes([(code >> 8) & 0xFF, code & 0xFF, status])
        return bytes(out)


class Gateway(EcuModule):
    def __init__(self, modules: list[EcuModule], state: SimState):
        super().__init__(0x19, "CAN Gateway", "1K0 907 530 K", "0120", "1K0 907 530 K",
                         "000000", [(0x0100, 0x35)], state)
        self.modules = modules + [self]

    def handle(self, req: bytes) -> bytes:
        if len(req) >= 2 and req[0] == 0x1A and req[1] == 0x9F:
            out = bytearray([0x5A, 0x9F])
            for m in self.modules:
                # Community layout: module number, diagnostic address, reserved, status.
                out += bytes([m.address, m.address, 0x00, 0x01])
            return bytes(out)
        return super().handle(req)


class Engine(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x01, "Engine", "03G 906 021 BQ", "9970", "03G 906 021 BQ",
                         "0000071", [(0x4623, 0x35), (0x4624, 0x25), (0x4625, 0x21)],
                         state, vin=True)


class Abs(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x03, "ABS/ESP", "1K0 907 379 AC", "0100", "1K0 907 379 AC",
                         "0000000", [(0x0140, 0x35)], state)


class Cluster(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x17, "Instruments", "1K0 920 950 D", "0102", "1K0 920 950 D",
                         "0000000", [], state, vin=True)


class CentralElectronics(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x09, "Central Electronics", "1K0 937 049 F", "0050", "1K0 937 049 F",
                         "0000000", [(0x0200, 0x25)], state)


class Airbag(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x15, "Airbag", "1K0 909 605 F", "0300", "1K0 909 605 F",
                         "0000000", [(0x0300, 0x35)], state)


class Hvac(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x08, "Heating / Air Conditioning", "1K0 907 044 BK", "0200",
                         "1K0 907 044 BK", "0000000", [], state)


class Steering(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x44, "Steering Assist", "1K0 909 144 M", "0210", "1K0 909 144 M",
                         "0000000", [], state)


class Convenience(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x46, "Central Convenience", "1K0 959 433 AR", "0110",
                         "1K0 959 433 AR", "0000000", [(0x0400, 0x25)], state)


class DriverDoor(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x42, "Driver Door", "1K0 959 701 R", "0100", "1K0 959 701 R",
                         "0000000", [], state)


class PassengerDoor(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x52, "Passenger Door", "1K0 959 702 R", "0100", "1K0 959 702 R",
                         "0000000", [], state)


class Radio(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x56, "Radio", "1K0 035 186 AA", "0040", "1K0 035 186 AA",
                         "0000000", [], state)


class Immobilizer(EcuModule):
    def __init__(self, state: SimState):
        super().__init__(0x25, "Immobilizer", "1K0 953 257", "0100", "1K0 953 257",
                         "0000000", [], state)


def default_modules(state: SimState | None = None) -> list[EcuModule]:
    st = state or SimState()
    modules: list[EcuModule] = [
        Engine(st),
        Abs(st),
        Hvac(st),
        CentralElectronics(st),
        Airbag(st),
        Cluster(st),
        Immobilizer(st),
        DriverDoor(st),
        Steering(st),
        Convenience(st),
        PassengerDoor(st),
        Radio(st),
    ]
    gateway = Gateway(modules, st)
    return modules + [gateway]
