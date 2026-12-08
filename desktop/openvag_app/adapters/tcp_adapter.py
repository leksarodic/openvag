from __future__ import annotations

import socket
import time

from .base import Transport


class TcpTransport(Transport):
    def __init__(self, host: str = "127.0.0.1", port: int = 5555, connect_timeout: float = 2.0):
        self.host = host
        self.port = port
        self.connect_timeout = connect_timeout
        self._sock: socket.socket | None = None

    def open(self) -> None:
        self._sock = socket.create_connection((self.host, self.port), timeout=self.connect_timeout)
        self._sock.settimeout(0.05)

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None

    def read(self, max_bytes: int = 4096, timeout: float = 0.05) -> bytes:
        if self._sock is None:
            return b""
        self._sock.settimeout(timeout)
        try:
            data = self._sock.recv(max_bytes)
            if not data:
                raise ConnectionError("TCP connection closed")
            return data
        except socket.timeout:
            return b""
        except OSError as exc:
            raise ConnectionError("TCP connection closed") from exc

    def write(self, data: bytes) -> None:
        if self._sock is None:
            raise ConnectionError("TCP transport is not open")
        self._sock.sendall(data)

    @property
    def is_open(self) -> bool:
        return self._sock is not None

    @property
    def description(self) -> str:
        return f"tcp://{self.host}:{self.port}"

    @classmethod
    def from_uri(cls, uri: str) -> "TcpTransport":
        raw = uri.removeprefix("tcp://")
        host, _, port = raw.partition(":")
        return cls(host or "127.0.0.1", int(port or 5555))
