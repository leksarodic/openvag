"""Transport abstraction for serial USB and TCP (simulator)."""
from __future__ import annotations

from abc import ABC, abstractmethod


class Transport(ABC):
    @abstractmethod
    def open(self) -> None: ...
    @abstractmethod
    def close(self) -> None: ...
    @abstractmethod
    def read(self, max_bytes: int = 4096, timeout: float = 0.05) -> bytes: ...
    @abstractmethod
    def write(self, data: bytes) -> None: ...
    @property
    @abstractmethod
    def is_open(self) -> bool: ...
    @property
    @abstractmethod
    def description(self) -> str: ...
