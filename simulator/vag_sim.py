"""TCP adapter simulator speaking the OpenVAG USB frame protocol."""
from __future__ import annotations

import socket
import struct
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "desktop"))

from openvag_app.core.frame import (  # noqa: E402
    Frame,
    FrameDecoder,
    MSG,
    ProtocolError,
    crc32,
    make,
)
from simulator.can_bus import CanFrame  # noqa: E402
from simulator.tp20 import Tp20Client, Tp20Error  # noqa: E402
from simulator.vehicle import VehicleFaults, VirtualVehicle  # noqa: E402


@dataclass
class Faults:
    timeout_modules: set[int] = field(default_factory=set)
    malformed_modules: set[int] = field(default_factory=set)
    disconnect_after: int | None = None
    timeout_s: float = 0.5


CAPS = (1 << 0) | (1 << 1) | (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5) | (1 << 6) | (1 << 8)


def info_body() -> bytes:
    def s(value: str) -> bytes:
        raw = value.encode()
        return bytes([len(raw)]) + raw

    body = bytearray()
    body += bytes([1])
    body += struct.pack("<I", CAPS)
    body += struct.pack("<I", int(time.monotonic()))
    body += s("SIM-A")
    body += s("0.1.0-sim")
    body += s("SIM000000001")
    body += s("simulator")
    return bytes(body)


class SimAdapter:
    def __init__(self, faults: Faults | None = None, mode: str = "idle",
                 send_events: bool = True):
        self.faults = faults or Faults()
        self.vehicle = VirtualVehicle(mode, VehicleFaults(
            timeout_modules=set(self.faults.timeout_modules),
            malformed_modules=set(self.faults.malformed_modules),
        ))
        self.state = self.vehicle.state
        self.tp = Tp20Client(self.vehicle.bus, "adapter")
        self.active = False
        self.bitrate = 500000
        self.filters: list[tuple[int, int, bool]] = []
        self.sessions: dict[int, int] = {}
        self.requests = 0
        self.send_events = send_events
        self.last_event = 0.0
        self._last_handle = 0

    def _open(self, addr: int, proto: int) -> tuple[int, int, int]:
        if not self.active:
            raise ProtocolError("not active")
        if proto != 1:
            raise ProtocolError("only TP 2.0/KWP2000 is emulated")
        if addr not in self.vehicle.servers:
            raise ProtocolError("module absent")
        tx, rx = self.tp.open_channel(addr)
        handle = self._last_handle
        self._last_handle = (self._last_handle + 1) % 4
        self.sessions[handle] = addr
        return handle, tx, rx

    def handle(self, frame: Frame) -> list[Frame]:
        t = frame.type
        b = frame.body
        try:
            if t == MSG["HELLO"]:
                return [make("HELLO_ACK", info_body(), frame.seq)]
            if t == MSG["GET_INFO"]:
                return [make("INFO", info_body(), frame.seq)]
            if t == MSG["GET_STATUS"]:
                body = struct.pack(
                    "<IBBIIIIIHB", int(time.monotonic()), 1 if self.active else 0,
                    1, self.bitrate, len(self.vehicle.bus.log), 0, 0, 0, 12180, 0x07)
                body += bytes([0]) + struct.pack("<II", 180000, 160000)
                return [make("STATUS", body, frame.seq)]
            if t == MSG["SET_MODE"]:
                if not b:
                    return [self._error(frame.seq, 4, "short SET_MODE")]
                self.active = bool(b[0])
                if not self.active:
                    self.tp.close_channel(silent=True)
                    self.sessions.clear()
                return [make("MODE", bytes([1 if self.active else 0, 0]), frame.seq)]
            if t == MSG["CAN_CONFIG"]:
                if len(b) < 5:
                    return [self._error(frame.seq, 4, "short CAN_CONFIG")]
                self.bitrate = struct.unpack_from("<I", b)[0]
                self.active = bool(b[4])
                if not self.active:
                    self.tp.close_channel(silent=True)
                return [make("CAN_CONFIG_ACK", struct.pack("<I", self.bitrate) + bytes([b[4]]), frame.seq)]
            if t == MSG["CAN_SEND"]:
                if not self.active:
                    return [self._error(frame.seq, 5, "not active")]
                if len(b) < 6:
                    return [self._error(frame.seq, 4, "short CAN_SEND")]
                can_id = struct.unpack_from("<I", b)[0]
                flags = b[4]
                dlc = b[5]
                if dlc > 8 or len(b) < 6 + dlc:
                    return [self._error(frame.seq, 4, "bad CAN length")]
                self.vehicle.bus.transmit(
                    CanFrame(can_id, b[6:6 + dlc], bool(flags & 1)), "adapter")
                return [make("CAN_TX_RESULT", b"\x00", frame.seq)]
            if t == MSG["CAN_FILTER"]:
                return [make("CAN_FILTER_ACK", bytes([b[0] if b else 0]), frame.seq)]
            if t == MSG["DIAG_OPEN"]:
                if len(b) < 3:
                    return [self._error(frame.seq, 4, "short DIAG_OPEN")]
                try:
                    handle, tx, rx = self._open(b[0], b[1])
                except ProtocolError as exc:
                    return [self._error(frame.seq, 5 if not self.active else 0x0C, str(exc))]
                body = bytes([handle, b[0], b[1], 0]) + struct.pack("<I", tx) + struct.pack("<I", rx)
                return [make("DIAG_OPEN_ACK", body, frame.seq)]
            if t == MSG["DIAG_CLOSE"]:
                if b:
                    self.sessions.pop(b[0], None)
                    self.tp.close_channel()
                return [make("DIAG_CLOSE_ACK", bytes([b[0] if b else 0, 0]), frame.seq)]
            if t == MSG["DIAG_REQUEST"]:
                if len(b) < 3:
                    return [self._error(frame.seq, 4, "short DIAG_REQUEST")]
                handle = b[0]
                addr = self.sessions.get(handle)
                if addr is None:
                    return [self._error(frame.seq, 0x0A, "unknown handle")]
                try:
                    resp = self.tp.request(b[3:])
                except Tp20Error:
                    return [make("DIAG_RESPONSE", bytes([handle, 2]), frame.seq)]
                self.requests += 1
                return [make("DIAG_RESPONSE", bytes([handle, 0]) + resp, frame.seq)]
            if t == MSG["KLINE_INIT"]:
                return [make("KLINE_INIT_ACK", bytes([0xFF, 0x8F, 0xE9, 2]), frame.seq)]
            if t == MSG["EMERGENCY_STOP"]:
                self.active = False
                self.tp.close_channel(silent=True)
                self.sessions.clear()
                return [make("EMERGENCY_STOP_ACK", b"\x00", frame.seq)]
            if t in (MSG["OTA_BEGIN"], MSG["OTA_DATA"], MSG["OTA_END"]):
                return [self._error(frame.seq, 0x10, "OTA not enabled in simulator")]
            return [self._error(frame.seq, 3, "unknown command")]
        except Exception as exc:  # keep the simulator alive for fault injection
            return [self._error(frame.seq, 0x0C, f"simulator error: {exc}")]

    @staticmethod
    def _error(seq: int, code: int, text: str) -> Frame:
        raw = text.encode()
        body = struct.pack("<H", code) + bytes([len(raw)]) + raw
        return make("ERROR", body, seq)

    def can_events(self, now: float) -> list[Frame]:
        if not self.send_events:
            return []
        if now - self.last_event < 0.2:
            return []
        self.last_event = now
        frames = [(f.can_id, f.data) for f in self.vehicle.broadcast_frames(now)]
        body = bytearray([1, len(frames)])
        for can_id, data in frames:
            body += struct.pack("<I", int(now * 1000) & 0xFFFFFFFF)
            body += struct.pack("<I", can_id)
            body += bytes([0, len(data)])
            body += data + b"\x00" * (8 - len(data))
        return [make("EVENT", bytes(body))]


class SimulatorServer:
    def __init__(self, host: str = "127.0.0.1", port: int = 0,
                 faults: Faults | None = None, mode: str = "idle",
                 send_events: bool = True):
        self.host = host
        self.port = port
        self.faults = faults or Faults()
        self.mode = mode
        self.send_events = send_events
        self._sock: socket.socket | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._ready = threading.Event()
        self.error: Exception | None = None

    def start(self, timeout: float = 2.0) -> int:
        self._thread = threading.Thread(target=self._run, name="sim-server", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout):
            raise RuntimeError("simulator did not start")
        if self.error:
            raise self.error
        assert self._sock is not None
        return self._sock.getsockname()[1]

    def stop(self) -> None:
        self._stop.set()
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def _run(self) -> None:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((self.host, self.port))
            sock.listen(1)
            sock.settimeout(0.2)
            self._sock = sock
            self._ready.set()
            while not self._stop.is_set():
                try:
                    client, _ = sock.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break
                self._serve_client(client)
        except Exception as exc:  # pragma: no cover - exercised by tests on failure
            self.error = exc
            self._ready.set()
        finally:
            if self._sock is not None:
                try:
                    self._sock.close()
                except OSError:
                    pass

    def _serve_client(self, client: socket.socket) -> None:
        adapter = SimAdapter(self.faults, self.mode, self.send_events)
        decoder = FrameDecoder()
        client.settimeout(0.05)
        count = 0
        try:
            while not self._stop.is_set():
                now = time.monotonic()
                for event in adapter.can_events(now):
                    client.sendall(event.encode())
                try:
                    data = client.recv(4096)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not data:
                    break
                for frame in decoder.feed(data):
                    count += 1
                    if self.faults.disconnect_after is not None and count > self.faults.disconnect_after:
                        return
                    for response in adapter.handle(frame):
                        client.sendall(response.encode())
        finally:
            try:
                client.close()
            except OSError:
                pass


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="OpenVAG VAG ECU simulator")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5555)
    parser.add_argument("--tcp", metavar="HOST:PORT", default=None,
                        help="shortcut for --host/--port")
    parser.add_argument("--mode", choices=["idle", "drive"], default="idle")
    parser.add_argument("--timeout-module", type=lambda s: int(s, 0), action="append", default=[])
    parser.add_argument("--malformed-module", type=lambda s: int(s, 0), action="append", default=[])
    parser.add_argument("--disconnect-after", type=int, default=None)
    parser.add_argument("--no-events", action="store_true")
    args = parser.parse_args()
    if args.tcp:
        host, _, port = args.tcp.removeprefix("tcp://").partition(":")
        args.host = host or "127.0.0.1"
        args.port = int(port or 5555)
    faults = Faults(
        timeout_modules=set(args.timeout_module),
        malformed_modules=set(args.malformed_module),
        disconnect_after=args.disconnect_after,
    )
    server = SimulatorServer(args.host, args.port, faults, args.mode, not args.no_events)
    port = server.start()
    print(f"OpenVAG simulator listening on {args.host}:{port}", flush=True)
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()


if __name__ == "__main__":
    main()
