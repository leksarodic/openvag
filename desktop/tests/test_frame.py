import struct

from openvag_app.core.frame import (
    Frame,
    FrameDecoder,
    MSG,
    cobs_decode,
    cobs_encode,
    crc32,
    make,
)


def test_crc32_vector():
    assert crc32(b"123456789") == 0xCBF43926


def test_cobs_roundtrip():
    data = bytes([0, 1, 2, 0, 3, 4, 0, 0, 255])
    encoded = cobs_encode(data)
    assert 0 not in encoded
    assert cobs_decode(encoded) == data


def test_frame_roundtrip():
    frame = make("HELLO", b"hello", seq=0x1234)
    wire = frame.encode()
    assert wire.endswith(b"\x00")
    decoder = FrameDecoder()
    frames = decoder.feed(wire)
    assert len(frames) == 1
    assert frames[0].type == MSG["HELLO"]
    assert frames[0].seq == 0x1234
    assert frames[0].body == b"hello"


def test_frame_bad_crc():
    frame = make("HELLO", b"hello", seq=1).encode()
    mutated = bytearray(frame)
    mutated[3] ^= 0x01
    decoder = FrameDecoder()
    assert decoder.feed(bytes(mutated)) == []
    assert decoder.errors == 1


def test_frame_large_body():
    body = bytes(range(256)) * 8  # 2048
    frame = make("DIAG_RESPONSE", body, seq=7)
    wire = frame.encode()
    decoder = FrameDecoder()
    frames = decoder.feed(wire)
    assert len(frames) == 1
    assert frames[0].body == body
