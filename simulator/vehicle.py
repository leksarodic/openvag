"""Virtual VAG vehicle: a CAN bus with TP 2.0 ECUs and a gateway."""
from __future__ import annotations

from dataclasses import dataclass

from .can_bus import CanFrame, VirtualBus
from .modules import SimState, default_modules
from .tp20 import Tp20Server


@dataclass
class VehicleFaults:
    timeout_modules: set[int] | None = None
    malformed_modules: set[int] | None = None


class VirtualVehicle:
    def __init__(self, mode: str = "idle", faults: VehicleFaults | None = None):
        self.state = SimState(mode=mode)
        self.faults = faults or VehicleFaults()
        self.bus = VirtualBus()
        self.modules = default_modules(self.state)
        self.servers: dict[int, Tp20Server] = {}
        for module in self.modules:
            server = Tp20Server(self.bus, module.address, module.handle)
            server.enabled = module.address not in (self.faults.timeout_modules or set())
            if module.address in (self.faults.malformed_modules or set()):
                module.fault_malformed = True
            self.servers[module.address] = server
        self.gateway = next(m for m in self.modules if m.address == 0x19)

    def broadcast_frames(self, now: float) -> list[CanFrame]:
        rpm = int(self.state.rpm)
        speed = int(self.state.speed * 100)
        return [
            CanFrame(0x280, rpm.to_bytes(2, "little") + int(self.state.coolant * 10).to_bytes(2, "little")),
            CanFrame(0x320, speed.to_bytes(2, "little") + int(self.state.pedal * 10).to_bytes(2, "little")),
        ]

    def status(self) -> dict:
        return {
            "vbat_mv": 12180,
            "pgood": True,
            "adc_valid": True,
            "can_state": 1,
            "bitrate": 500000,
            "rx_frames": 0,
            "tx_frames": 0,
            "rx_dropped": 0,
            "bus_off_count": 0,
            "free_heap": 180000,
            "min_free_heap": 160000,
        }
