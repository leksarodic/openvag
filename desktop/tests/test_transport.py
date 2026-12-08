from simulator.transport import (
    reassemble_isotp,
    reassemble_tp20,
    segment_isotp,
    segment_tp20,
)


def test_tp20_segmentation_roundtrip():
    payload = bytes(range(80))
    frames = segment_tp20(payload)
    assert len(frames) == 12
    assert reassemble_tp20(frames) == payload
    assert all(1 <= len(f) <= 8 for f in frames)


def test_isotp_segmentation_roundtrip():
    payload = bytes(range(100))
    frames = segment_isotp(payload)
    assert len(frames) == 15
    assert reassemble_isotp(frames) == payload
    assert all(len(f) == 8 for f in frames)
