import pytest

from simulator.tp20 import Tp20Client, Tp20Timeout
from simulator.vehicle import VehicleFaults, VirtualVehicle


def test_tp20_channel_and_multiframe_response():
    vehicle = VirtualVehicle()
    client = Tp20Client(vehicle.bus, "tester", timeout=0.5)
    module_tx, tester_tx = client.open_channel(0x01)
    assert module_tx == 0x300
    assert tester_tx > 0x700
    assert client.request(b"\x10\x89") == b"\x50\x89"
    ident = client.request(b"\x1a\x9b")
    assert ident.startswith(b"\x5a\x9b")
    assert len(ident) > 40
    dtcs = client.request(b"\x18\x02\xff\x00")
    assert dtcs[0] == 0x58 and dtcs[1] >= 1
    measuring = client.request(b"\x21\x01")
    assert measuring[0] == 0x61 and measuring[1] == 0x01
    client.close_channel()


def test_tp20_session_required_for_dtc_and_negative_response():
    vehicle = VirtualVehicle()
    client = Tp20Client(vehicle.bus, "tester", timeout=0.5)
    client.open_channel(0x03)
    assert client.request(b"\x18\x02\xff\x00") == b"\x7f\x18\x22"
    assert client.request(b"\x10\x89") == b"\x50\x89"
    assert client.request(b"\x18\x02\xff\x00")[0] == 0x58
    assert client.request(b"\x21\xfe") == b"\x7f\x21\x12"
    client.close_channel()


def test_tp20_timeout_and_malformed_faults():
    vehicle = VirtualVehicle(faults=VehicleFaults(timeout_modules={0x01}))
    client = Tp20Client(vehicle.bus, "tester", timeout=0.15)
    with pytest.raises(Tp20Timeout):
        client.open_channel(0x01)

    vehicle2 = VirtualVehicle(faults=VehicleFaults(malformed_modules={0x03}))
    client2 = Tp20Client(vehicle2.bus, "tester", timeout=0.5)
    client2.open_channel(0x03)
    client2.request(b"\x10\x89")
    bad = client2.request(b"\x18\x02\xff\x00")
    assert bad == b"\x58\xff\x00\x00"


def test_gateway_installation_list_has_full_vehicle():
    vehicle = VirtualVehicle()
    client = Tp20Client(vehicle.bus, "tester", timeout=0.5)
    client.open_channel(0x19)
    client.request(b"\x10\x89")
    payload = client.request(b"\x1a\x9f")
    assert payload[:2] == b"\x5a\x9f"
    records = [payload[i:i + 4] for i in range(2, len(payload), 4)]
    addresses = {record[1] for record in records if len(record) == 4}
    assert {0x01, 0x03, 0x08, 0x09, 0x15, 0x17, 0x19, 0x25, 0x42, 0x44, 0x46, 0x52, 0x56} <= addresses
    client.close_channel()
