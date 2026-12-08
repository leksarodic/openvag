from __future__ import annotations

import time
from dataclasses import dataclass

import serial
from serial.tools import list_ports

from .base import Transport


@dataclass
class SerialPortInfo:
    device: str
    description: str
    vid: int | None
    pid: int | None

    @property
    def likely_adapter(self) -> bool:
        if self.vid == 0x303A:
            return True
        text = f"{self.device} {self.description}".lower()
        return "usbmodem" in text or "usb serial/jtag" in text or "openvag" in text


class SerialTransport(Transport):
    def __init__(self, port: str, baud: int = 115200):
        self.port = port
        self.baud = baud
        self._ser: serial.Serial | None = None

    def open(self) -> None:
        self._ser = serial.Serial(self.port, self.baud, timeout=0.05, write_timeout=2.0)

    def close(self) -> None:
        if self._ser is not None:
            try:
                self._ser.close()
            finally:
                self._ser = None

    def read(self, max_bytes: int = 4096, timeout: float = 0.05) -> bytes:
        if self._ser is None:
            return b""
        self._ser.timeout = timeout
        try:
            return self._ser.read(max_bytes)
        except serial.SerialException as exc:
            raise ConnectionError("serial connection lost") from exc

    def write(self, data: bytes) -> None:
        if self._ser is None:
            raise ConnectionError("serial transport is not open")
        self._ser.write(data)

    @property
    def is_open(self) -> bool:
        return bool(self._ser and self._ser.is_open)

    @property
    def description(self) -> str:
        return f"{self.port} @ {self.baud}"


def available_ports() -> list[SerialPortInfo]:
    out: list[SerialPortInfo] = []
    for p in list_ports.comports():
        out.append(SerialPortInfo(p.device, p.description or "", p.vid, p.pid))
    out.sort(key=lambda p: (not p.likely_adapter, p.device))
    return out
