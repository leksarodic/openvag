"""Transport-layer fragmentation helpers used by the simulator and its tests."""
from __future__ import annotations


def segment_tp20(payload: bytes) -> list[bytes]:
    """Segment a KWP payload into VW TP 2.0 data frames (without ACK frames)."""
    if not payload:
        payload = b""
    out: list[bytes] = []
    first = payload[:5]
    rest = payload[5:]
    total = len(payload)
    out.append(bytes([0x10 if not rest else 0x00, (total >> 8) & 0xFF, total & 0xFF]) + first)
    seq = 1
    while rest:
        chunk, rest = rest[:7], rest[7:]
        out.append(bytes([(0x10 if not rest else 0x00) | (seq & 0x0F)]) + chunk)
        seq = (seq + 1) & 0x0F
    return out


def reassemble_tp20(frames: list[bytes]) -> bytes:
    if not frames:
        return b""
    first = frames[0]
    if len(first) < 3:
        raise ValueError("short TP 2.0 frame")
    total = (first[1] << 8) | first[2]
    out = bytearray(first[3:])
    for frame in frames[1:]:
        if not frame:
            raise ValueError("empty TP 2.0 frame")
        out += frame[1:]
    return bytes(out[:total])


def segment_isotp(payload: bytes, pad: int = 0x00) -> list[bytes]:
    if len(payload) <= 7:
        frame = bytes([len(payload)]) + payload
        return [frame + bytes([pad]) * (8 - len(frame))]
    out = [bytes([0x10 | ((len(payload) >> 8) & 0x0F), len(payload) & 0xFF]) + payload[:6]]
    rest = payload[6:]
    sn = 1
    while rest:
        chunk, rest = rest[:7], rest[7:]
        frame = bytes([0x20 | sn]) + chunk
        out.append(frame + bytes([pad]) * (8 - len(frame)))
        sn = (sn + 1) & 0x0F
    return out


def reassemble_isotp(frames: list[bytes]) -> bytes:
    if not frames:
        return b""
    first = frames[0]
    if (first[0] & 0xF0) == 0:
        n = first[0] & 0x0F
        return first[1 : 1 + n]
    total = ((first[0] & 0x0F) << 8) | first[1]
    out = bytearray(first[2:])
    for frame in frames[1:]:
        out += frame[1:]
    return bytes(out[:total])
