"""OpenVAG adapter protocol framing (must match firmware/components/usb_protocol)."""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

FRAME_VERSION = 1
MAX_BODY = 4096
HEADER = struct.Struct("<BBBHHI")  # version, type, flags, seq, len (crc appended separately)
# Actually version(1) type(1) flags(1) seq(2) len(2) = 7 bytes
HEADER = struct.Struct("<BBBHH")

MSG = {
    "HELLO": 0x01,
    "HELLO_ACK": 0x81,
    "GET_INFO": 0x02,
    "INFO": 0x82,
    "SET_MODE": 0x03,
    "MODE": 0x83,
    "CAN_CONFIG": 0x04,
    "CAN_CONFIG_ACK": 0x84,
    "CAN_SEND": 0x05,
    "CAN_TX_RESULT": 0x85,
    "CAN_FILTER": 0x06,
    "CAN_FILTER_ACK": 0x86,
    "GET_STATUS": 0x07,
    "STATUS": 0x87,
    "DIAG_OPEN": 0x10,
    "DIAG_OPEN_ACK": 0x90,
    "DIAG_CLOSE": 0x11,
    "DIAG_CLOSE_ACK": 0x91,
    "DIAG_REQUEST": 0x12,
    "DIAG_RESPONSE": 0x92,
    "KLINE_INIT": 0x13,
    "KLINE_INIT_ACK": 0x93,
    "OTA_BEGIN": 0x20,
    "OTA_BEGIN_ACK": 0xA0,
    "OTA_DATA": 0x21,
    "OTA_DATA_ACK": 0xA1,
    "OTA_END": 0x22,
    "OTA_END_ACK": 0xA2,
    "EMERGENCY_STOP": 0x30,
    "EMERGENCY_STOP_ACK": 0xB0,
    "EVENT": 0xE0,
    "ERROR": 0xFF,
}
MSG_NAMES = {v: k for k, v in MSG.items()}

ERRORS = {
    0x0001: "Malformed frame",
    0x0002: "Unsupported version",
    0x0003: "Unknown command",
    0x0004: "Invalid argument",
    0x0005: "Not in active mode",
    0x0006: "Bus not ready",
    0x0007: "Bus-off",
    0x0008: "Timeout",
    0x0009: "No free diagnostic handle",
    0x000A: "Invalid handle",
    0x000B: "Negative response from ECU",
    0x000C: "Transport error",
    0x000D: "OTA image too large",
    0x000E: "OTA verification failed",
    0x000F: "Emergency stop active",
    0x0010: "Feature disabled by policy",
}


class ProtocolError(Exception):
    pass


def crc32(data: bytes) -> int:
    crc = 0xFFFFFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xEDB88320 & -(crc & 1))
    return (~crc) & 0xFFFFFFFF


def cobs_encode(data: bytes) -> bytes:
    out = bytearray([0])
    code_index = 0
    code = 1
    for byte in data:
        if byte == 0:
            out[code_index] = code
            code = 1
            code_index = len(out)
            out.append(0)
        else:
            out.append(byte)
            code += 1
            if code == 0xFF:
                out[code_index] = code
                code = 1
                code_index = len(out)
                out.append(0)
    out[code_index] = code
    return bytes(out)


def cobs_decode(data: bytes) -> bytes:
    out = bytearray()
    i = 0
    while i < len(data):
        code = data[i]
        if code == 0:
            raise ProtocolError("zero byte in COBS payload")
        i += 1
        for _ in range(1, code):
            if i >= len(data):
                raise ProtocolError("truncated COBS payload")
            out.append(data[i])
            i += 1
        if code < 0xFF and i < len(data):
            out.append(0)
    return bytes(out)


@dataclass
class Frame:
    type: int
    body: bytes = b""
    seq: int = 0
    flags: int = 0
    version: int = FRAME_VERSION

    def encode(self) -> bytes:
        if len(self.body) > MAX_BODY:
            raise ProtocolError("body too large")
        header = HEADER.pack(self.version, self.type, self.flags, self.seq & 0xFFFF, len(self.body))
        payload = header + self.body
        payload += struct.pack("<I", crc32(payload))
        return cobs_encode(payload) + b"\x00"


class FrameDecoder:
    """Incremental delimiter-based decoder for a byte stream."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self.errors = 0

    def feed(self, data: bytes) -> list[Frame]:
        frames: list[Frame] = []
        for byte in data:
            if byte == 0:
                if self._buf:
                    try:
                        frames.append(self._decode(bytes(self._buf)))
                    except ProtocolError:
                        self.errors += 1
                    self._buf.clear()
            else:
                if len(self._buf) > MAX_BODY + 16:
                    self._buf.clear()
                    self.errors += 1
                else:
                    self._buf.append(byte)
        return frames

    @staticmethod
    def _decode(raw: bytes) -> Frame:
        payload = cobs_decode(raw)
        if len(payload) < HEADER.size + 4:
            raise ProtocolError("short frame")
        version, mtype, flags, seq, length = HEADER.unpack_from(payload)
        if version != FRAME_VERSION:
            raise ProtocolError(f"bad version {version}")
        if length > MAX_BODY or len(payload) != HEADER.size + length + 4:
            raise ProtocolError("bad length")
        want = struct.unpack_from("<I", payload, len(payload) - 4)[0]
        got = crc32(payload[:-4])
        if want != got:
            raise ProtocolError("bad crc")
        body = payload[HEADER.size : HEADER.size + length]
        return Frame(type=mtype, body=body, seq=seq, flags=flags, version=version)


def make(type_name: str, body: bytes = b"", seq: int = 0, flags: int = 0) -> Frame:
    return Frame(type=MSG[type_name], body=body, seq=seq, flags=flags)


def error_text(frame: Frame) -> str:
    if len(frame.body) < 3:
        return "malformed error frame"
    code = struct.unpack_from("<H", frame.body)[0]
    n = frame.body[2]
    text = frame.body[3 : 3 + n].decode("utf-8", "replace")
    return f"{ERRORS.get(code, hex(code))}: {text}" if text else ERRORS.get(code, hex(code))
