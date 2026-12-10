from __future__ import annotations

import hashlib
import queue
import struct
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from ..adapters.base import Transport
from .frame import Frame, FrameDecoder, MSG, ProtocolError, error_text, make


class AdapterError(Exception):
    def __init__(self, code: int | None, message: str):
        self.code = code
        super().__init__(message)


@dataclass
class DeviceInfo:
    protocol: int = 1
    caps: int = 0
    uptime_s: int = 0
    hw_rev: str = ""
    fw_ver: str = ""
    serial: str = ""
    build_id: str = ""

    @property
    def supports_tp20(self) -> bool:
        return bool(self.caps & (1 << 1))

    @property
    def supports_ota(self) -> bool:
        return bool(self.caps & (1 << 6))


@dataclass
class DeviceStatus:
    uptime_s: int = 0
    mode: int = 0
    can_state: int = 0
    bitrate: int = 0
    rx_frames: int = 0
    tx_frames: int = 0
    rx_dropped: int = 0
    bus_off_count: int = 0
    vbat_mv: int = 0
    pgood: bool = False
    usb_connected: bool = False
    adc_valid: bool = False
    reset_reason: int = 0
    free_heap: int = 0
    min_free_heap: int = 0

    @property
    def mode_name(self) -> str:
        return "active" if self.mode else "listen-only"

    @property
    def can_state_name(self) -> str:
        return {0: "stopped", 1: "running", 2: "bus-off", 3: "recovering"}.get(
            self.can_state, f"state {self.can_state}")


@dataclass
class DiagSession:
    handle: int
    address: int
    protocol: int
    tx_id: int
    rx_id: int


class AdapterClient:
    def __init__(self, transport: Transport,
                 on_event: Callable[[bytes], None] | None = None,
                 on_disconnect: Callable[[str], None] | None = None):
        self.transport = transport
        self.on_event = on_event
        self.on_disconnect = on_disconnect
        self.info = DeviceInfo()
        self._decoder = FrameDecoder()
        self._reader: threading.Thread | None = None
        self._stop = threading.Event()
        self._connected = threading.Event()
        self._seq = 0
        self._seq_lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._responses: dict[int, queue.Queue[Frame | None]] = {}
        self._responses_lock = threading.Lock()
        self.last_error: str = ""

    # ------------------------------------------------------------------
    def connect(self, timeout: float = 3.0) -> DeviceInfo:
        self.transport.open()
        self._stop.clear()
        self._reader = threading.Thread(target=self._read_loop, name="adapter-reader", daemon=True)
        self._reader.start()
        self._connected.set()
        self.info = self.hello(timeout)
        return self.info

    def close(self) -> None:
        self._stop.set()
        self._connected.clear()
        try:
            self.transport.close()
        finally:
            if self._reader is not None:
                self._reader.join(timeout=1.0)
                self._reader = None

    @property
    def connected(self) -> bool:
        return self._connected.is_set() and self.transport.is_open

    @property
    def description(self) -> str:
        return self.transport.description

    # ------------------------------------------------------------------
    def _next_seq(self) -> int:
        with self._seq_lock:
            self._seq = (self._seq + 1) & 0xFFFF
            return self._seq

    def _send(self, frame: Frame) -> None:
        with self._write_lock:
            self.transport.write(frame.encode())

    def _read_loop(self) -> None:
        while not self._stop.is_set():
            try:
                data = self.transport.read(4096, 0.05)
            except Exception as exc:  # transport closed
                self.last_error = str(exc)
                break
            if not data:
                continue
            for frame in self._decoder.feed(data):
                if frame.type == MSG["EVENT"]:
                    if self.on_event:
                        try:
                            self.on_event(frame.body)
                        except Exception:
                            pass
                    continue
                with self._responses_lock:
                    q = self._responses.get(frame.seq)
                if q is not None:
                    q.put(frame)
        self._connected.clear()
        with self._responses_lock:
            queues = list(self._responses.values())
        for q in queues:
            q.put(None)
        if self.on_disconnect:
            try:
                self.on_disconnect(self.last_error or "adapter disconnected")
            except Exception:
                pass

    def request(self, type_name: str, body: bytes = b"", timeout: float = 2.0,
                expected: tuple[str, ...] = ()) -> Frame:
        if not self.connected:
            raise AdapterError(None, "adapter is not connected")
        seq = self._next_seq()
        q: queue.Queue[Frame | None] = queue.Queue(maxsize=1)
        with self._responses_lock:
            self._responses[seq] = q
        try:
            self._send(make(type_name, body, seq))
            try:
                frame = q.get(timeout=timeout)
            except queue.Empty as exc:
                raise AdapterError(None, f"timeout waiting for {type_name} response") from exc
            if frame is None:
                raise AdapterError(None, "adapter disconnected")
            if frame.type == MSG["ERROR"]:
                raise AdapterError(None, error_text(frame))
            if expected and frame.type not in {MSG[name] for name in expected}:
                raise AdapterError(None, f"unexpected response 0x{frame.type:02X}")
            return frame
        finally:
            with self._responses_lock:
                self._responses.pop(seq, None)

    # ------------------------------------------------------------------
    def hello(self, timeout: float = 3.0) -> DeviceInfo:
        name = b"openvag-desktop"
        body = bytes([1, 1, len(name)]) + name
        frame = self.request("HELLO", body, timeout, ("HELLO_ACK",))
        return self._parse_info(frame.body)

    def get_info(self) -> DeviceInfo:
        frame = self.request("GET_INFO", b"", 2.0, ("INFO",))
        self.info = self._parse_info(frame.body)
        return self.info

    @staticmethod
    def _parse_info(body: bytes) -> DeviceInfo:
        if len(body) < 13:
            raise AdapterError(None, "short INFO response")
        info = DeviceInfo()
        info.protocol = body[0]
        info.caps = struct.unpack_from("<I", body, 1)[0]
        info.uptime_s = struct.unpack_from("<I", body, 5)[0]
        pos = 9

        def take() -> str:
            nonlocal pos
            if pos >= len(body):
                return ""
            n = body[pos]
            pos += 1
            raw = body[pos : pos + n]
            pos += n
            return raw.decode("utf-8", "replace")

        info.hw_rev = take()
        info.fw_ver = take()
        info.serial = take()
        info.build_id = take()
        return info

    def get_status(self) -> DeviceStatus:
        frame = self.request("GET_STATUS", b"", 2.0, ("STATUS",))
        b = frame.body
        if len(b) < 38:
            raise AdapterError(None, "short STATUS response")
        st = DeviceStatus()
        st.uptime_s = struct.unpack_from("<I", b, 0)[0]
        st.mode = b[4]
        st.can_state = b[5]
        st.bitrate = struct.unpack_from("<I", b, 6)[0]
        st.rx_frames = struct.unpack_from("<I", b, 10)[0]
        st.tx_frames = struct.unpack_from("<I", b, 14)[0]
        st.rx_dropped = struct.unpack_from("<I", b, 18)[0]
        st.bus_off_count = struct.unpack_from("<I", b, 22)[0]
        st.vbat_mv = struct.unpack_from("<H", b, 26)[0]
        flags = b[28]
        st.pgood = bool(flags & 1)
        st.usb_connected = bool(flags & 2)
        st.adc_valid = bool(flags & 4)
        st.reset_reason = b[29]
        st.free_heap = struct.unpack_from("<I", b, 30)[0]
        st.min_free_heap = struct.unpack_from("<I", b, 34)[0]
        return st

    def set_mode(self, active: bool, timeout: float = 2.5) -> None:
        frame = self.request("SET_MODE", bytes([1 if active else 0]), timeout, ("MODE",))
        if not frame.body or frame.body[0] != (1 if active else 0):
            raise AdapterError(None, "adapter rejected mode change")

    def can_send(self, can_id: int, data: bytes, extended: bool = False) -> None:
        if len(data) > 8:
            raise ValueError("classical CAN payload is at most 8 bytes")
        body = struct.pack("<IBB", can_id, 1 if extended else 0, len(data)) + data
        self.request("CAN_SEND", body, 1.5, ("CAN_TX_RESULT",))

    def can_filter(self, filters: list[tuple[int, int, bool]]) -> None:
        body = bytearray([len(filters)])
        for can_id, mask, ext in filters:
            body += struct.pack("<IIB", can_id, mask, 1 if ext else 0)
        self.request("CAN_FILTER", bytes(body), 1.5, ("CAN_FILTER_ACK",))

    def diag_open(self, address: int, protocol: int = 1, tx_id: int = 0,
                  rx_id: int = 0, timeout: float = 3.0) -> DiagSession:
        body = bytes([address & 0xFF, protocol, 0]) + struct.pack("<II", tx_id, rx_id)
        frame = self.request("DIAG_OPEN", body, timeout, ("DIAG_OPEN_ACK",))
        if len(frame.body) < 12:
            raise AdapterError(None, "short DIAG_OPEN_ACK")
        handle, addr, proto, result = frame.body[:4]
        if result != 0:
            raise AdapterError(result, "diagnostic channel open failed")
        tx, rx = struct.unpack_from("<II", frame.body, 4)
        return DiagSession(handle, addr, proto, tx, rx)

    def diag_request(self, handle: int, payload: bytes, timeout_ms: int = 2000) -> tuple[int, bytes]:
        timeout_ms = max(50, min(30000, int(timeout_ms)))
        body = bytes([handle]) + struct.pack("<H", timeout_ms) + payload
        frame = self.request("DIAG_REQUEST", body, timeout_ms / 1000.0 + 1.5, ("DIAG_RESPONSE",))
        if len(frame.body) < 2:
            raise AdapterError(None, "short DIAG_RESPONSE")
        return frame.body[0], frame.body[2:] if frame.body[1] == 0 else frame.body[2:]

    def diag_result(self, handle: int, payload: bytes, timeout_ms: int = 2000) -> tuple[int, bytes]:
        """Return (result, payload), preserving the result byte."""
        timeout_ms = max(50, min(30000, int(timeout_ms)))
        body = bytes([handle]) + struct.pack("<H", timeout_ms) + payload
        frame = self.request("DIAG_REQUEST", body, timeout_ms / 1000.0 + 1.5, ("DIAG_RESPONSE",))
        if len(frame.body) < 2:
            raise AdapterError(None, "short DIAG_RESPONSE")
        return frame.body[1], frame.body[2:]

    def diag_close(self, handle: int) -> None:
        self.request("DIAG_CLOSE", bytes([handle]), 1.5, ("DIAG_CLOSE_ACK",))

    def emergency_stop(self) -> None:
        seq = self._next_seq()
        q: queue.Queue[Frame | None] = queue.Queue(maxsize=1)
        with self._responses_lock:
            self._responses[seq] = q
        try:
            self._send(make("EMERGENCY_STOP", b"", seq))
            try:
                frame = q.get(timeout=1.0)
                if frame is not None and frame.type == MSG["ERROR"]:
                    raise AdapterError(None, error_text(frame))
            except queue.Empty:
                pass
        finally:
            with self._responses_lock:
                self._responses.pop(seq, None)

    def kline_init(self, address: int, timeout_ms: int = 1000) -> tuple[int, int, int, int]:
        body = bytes([address, 0]) + struct.pack("<H", timeout_ms)
        frame = self.request("KLINE_INIT", body, timeout_ms / 1000.0 + 1.0, ("KLINE_INIT_ACK",))
        if len(frame.body) < 4:
            raise AdapterError(None, "short KLINE_INIT_ACK")
        return frame.body[0], frame.body[1], frame.body[2], frame.body[3]

    def ota_update(self, image_path: str | Path,
                   progress: Callable[[int, int], None] | None = None,
                   chunk_size: int = 4096) -> None:
        data = Path(image_path).read_bytes()
        digest = hashlib.sha256(data).digest()
        begin = struct.pack("<I", len(data)) + digest
        ack = self.request("OTA_BEGIN", begin, 5.0, ("OTA_BEGIN_ACK",))
        max_chunk = struct.unpack_from("<H", ack.body, 0)[0] if len(ack.body) >= 2 else 1024
        chunk_size = max(64, min(chunk_size, max_chunk, 4096))
        offset = 0
        while offset < len(data):
            chunk = data[offset : offset + chunk_size]
            body = struct.pack("<I", offset) + chunk
            self.request("OTA_DATA", body, 5.0, ("OTA_DATA_ACK",))
            offset += len(chunk)
            if progress:
                progress(offset, len(data))
        self.request("OTA_END", b"", 15.0, ("OTA_END_ACK",))
