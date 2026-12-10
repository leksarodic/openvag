import time

import pytest

from openvag_app.adapters.tcp_adapter import TcpTransport
from openvag_app.core.client import AdapterClient
from openvag_app.diagnostics.live_data import LiveDataPoller, clear_dtcs, read_dtcs
from openvag_app.diagnostics.scanner import VehicleScanner
from openvag_app.vehicle_data.loader import VehicleDatabase
from simulator.vag_sim import Faults, SimulatorServer


@pytest.fixture
def server():
    srv = SimulatorServer(port=0, send_events=False)
    port = srv.start()
    yield srv, port
    srv.stop()


@pytest.fixture
def client(server):
    _, port = server
    c = AdapterClient(TcpTransport("127.0.0.1", port))
    info = c.connect()
    assert info.serial == "SIM000000001"
    yield c
    c.close()


def test_hello_and_info(client):
    assert client.info.fw_ver == "0.1.0-sim"
    assert client.info.supports_tp20
    info = client.get_info()
    assert info.serial == "SIM000000001"


def test_status(client):
    st = client.get_status()
    assert st.mode == 0
    assert st.mode_name == "listen-only"
    assert st.vbat_mv == 12180
    assert st.pgood
    assert st.free_heap > 0


def test_scan_and_vin(client):
    db = VehicleDatabase()
    scanner = VehicleScanner(client, db)
    result = scanner.scan()
    assert result.vin == "WVWZZZ1KZ5W000001"
    assert result.vin_source == "0x17"
    assert any(m.address == 1 and m.status == "ok" for m in result.modules)
    engine = next(m for m in result.modules if m.address == 1)
    assert engine.part_number
    assert engine.fault_codes
    assert engine.fault_codes[0].code in (0x4623, 0x4624, 0x4625)
    gateway = next(m for m in result.modules if m.address == 0x19)
    assert gateway.status == "ok"
    assert len(result.present_modules) >= 12
    airbag = next(m for m in result.modules if m.address == 0x15)
    assert airbag.name == "Airbag" and airbag.status == "ok"


def test_live_data_and_dtc_clear(client):
    db = VehicleDatabase()
    samples = []
    poller = LiveDataPoller(client, db, 1, 11, 200, samples.append)
    poller.start()
    time.sleep(1.2)
    poller.stop()
    assert samples
    good = [s for s in samples if not s.error and s.values]
    assert good
    assert any(v["name"] == "Boost pressure actual" for v in good[0].values)

    client.set_mode(True)
    codes, raw = read_dtcs(client, db, 1)
    assert codes
    assert raw.startswith(b"\x58")
    clear_dtcs(client, 1)
    codes_after, _ = read_dtcs(client, db, 1)
    assert codes_after == []
    client.set_mode(False)


def test_timeout_fault():
    srv = SimulatorServer(port=0, faults=Faults(timeout_modules={1}), send_events=False)
    port = srv.start()
    try:
        c = AdapterClient(TcpTransport("127.0.0.1", port))
        c.connect()
        db = VehicleDatabase()
        result = VehicleScanner(c, db).scan()
        engine = next(m for m in result.modules if m.address == 1)
        assert engine.status == "no response"
        c.close()
    finally:
        srv.stop()


def test_disconnect_detection():
    srv = SimulatorServer(port=0, faults=Faults(disconnect_after=1), send_events=False)
    port = srv.start()
    try:
        events = []
        c = AdapterClient(TcpTransport("127.0.0.1", port),
                          on_disconnect=lambda msg: events.append(msg))
        c.connect()
        try:
            c.get_info()
        except Exception:
            pass
        time.sleep(0.5)
        assert not c.connected
        assert events
        c.close()
    finally:
        srv.stop()
