from openvag_app.protocols import kwp


def test_vehicle_database_hex_addresses():
    from openvag_app.vehicle_data.loader import VehicleDatabase
    db = VehicleDatabase()
    assert db.module(0x01)["name"] == "Engine"
    assert db.module(0x15)["name"] == "Airbag"
    assert db.module(0x17)["name"] == "Instruments"
    assert db.module(0x19)["name"] == "CAN Gateway"
    assert db.module(0x25)["name"] == "Immobilizer"
    assert db.module(0x42)["name"] == "Driver Door"


def test_builders():
    assert kwp.session() == bytes([0x10, 0x89])
    assert kwp.read_dtc() == bytes([0x18, 0x02, 0xFF, 0x00])
    assert kwp.clear_dtc() == bytes([0x14, 0xFF, 0x00])
    assert kwp.read_local(11) == bytes([0x21, 0x0B])
    assert kwp.read_identification(0x90) == bytes([0x1A, 0x90])


def test_measuring_parse_and_decode():
    payload = bytes([0x61, 0x01, 0x01, 100, 200, 0x1A, 0, 90, 0x25, 0, 0])
    group, values = kwp.parse_measuring(payload)
    assert group == 1
    assert values[0].value == 100 * 200 / 5
    assert values[0].unit == "rpm"
    assert values[1].value == 90
    assert values[1].unit == "degC"
    assert values[2].value is None


def test_dtc_parse():
    payload = bytes([0x58, 0x02, 0x46, 0x24, 0x3D, 0x40, 0x66, 0x21])
    dtcs = kwp.parse_dtc(payload)
    assert len(dtcs) == 2
    assert dtcs[0].code == 0x4624
    assert dtcs[0].status == 0x3D
    assert "confirmed" in dtcs[0].status_flags
    assert dtcs[1].code == 0x4066


def test_negative_response():
    assert kwp.is_negative(bytes([0x7F, 0x18, 0x12]))
    try:
        kwp.raise_if_negative(bytes([0x7F, 0x18, 0x12]))
    except kwp.KwpError as exc:
        assert exc.nrc == 0x12
    else:
        raise AssertionError("expected KwpError")


def test_install_list():
    payload = bytes([0x5A, 0x9F, 0x01, 0x01, 0x00, 0x01, 0x17, 0x17, 0x00, 0x01])
    records = kwp.parse_install_list(payload)
    assert records == [(0x01, 0x01, 0x01), (0x17, 0x17, 0x01)]
