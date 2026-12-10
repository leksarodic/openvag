"""VW TP 2.0 client/server for the virtual CAN bus.

Frame layout and semantics follow the community description at jazdw.net/tp20. This is a
protocol-level emulator: timing is compressed, but channel setup, parameters, segmentation,
sequence numbers and ACKs are exercised.
"""
from __future__ import annotations

import time
from collections import deque
from typing import Callable

from .can_bus import CanEndpoint, CanFrame, VirtualBus


class Tp20Error(Exception):
    pass


class Tp20Timeout(Tp20Error):
    pass


class Tp20Client(CanEndpoint):
    def __init__(self, bus: VirtualBus, name: str = "adapter", timeout: float = 0.5):
        super().__init__(name)
        self.bus = bus
        self.timeout = timeout
        self.open = False
        self.address = 0
        self.module_tx = 0  # module -> tester
        self.tester_tx = 0  # tester -> module
        self.block_size = 15
        self._tx_seq = 0
        self._rx_seq = 0
        bus.register(self)

    def _send(self, can_id: int, data: bytes) -> None:
        self.bus.transmit(CanFrame(can_id, bytes(data)), self.name)

    def _recv(self, wanted: int, timeout: float | None = None) -> CanFrame:
        deadline = time.monotonic() + (timeout if timeout is not None else self.timeout)
        while time.monotonic() < deadline:
            while self.rx:
                frame = self.rx.popleft()
                if frame.can_id == wanted:
                    return frame
            if not self.bus.step():
                time.sleep(0.001)
        raise Tp20Timeout(f"timeout waiting for CAN 0x{wanted:03X}")

    def _wait_ack(self, seq: int, timeout: float | None = None) -> None:
        deadline = time.monotonic() + (timeout if timeout is not None else self.timeout)
        while time.monotonic() < deadline:
            frame = self._recv(self.module_tx, max(0.001, deadline - time.monotonic()))
            if len(frame.data) == 1 and (frame.data[0] & 0xF0) in (0xB0, 0x90):
                if (frame.data[0] & 0x0F) == ((seq + 1) & 0x0F):
                    if (frame.data[0] & 0xF0) == 0xB0:
                        return
                    continue
        raise Tp20Timeout("TP 2.0 ACK timeout")

    def open_channel(self, address: int) -> tuple[int, int]:
        self.close_channel(silent=True)
        self.address = address
        # Request module transmit on 0x300; tester TX is a proposal overridden by the module.
        self._send(0x200, bytes([address, 0xC0, 0x00, 0x10, 0x00, 0x03, 0x01]))
        frame = self._recv(0x200 + address)
        d = frame.data
        if len(d) < 7 or d[0] != 0 or d[1] != 0xD0:
            raise Tp20Error(f"TP 2.0 setup rejected by 0x{address:02X}: {d.hex()}")
        self.module_tx = d[2] | ((d[3] & 0x0F) << 8)
        self.tester_tx = d[4] | ((d[5] & 0x0F) << 8)
        if not self.module_tx or not self.tester_tx:
            raise Tp20Error("invalid TP 2.0 channel IDs")
        self._send(self.tester_tx, bytes([0xA0, 0x0F, 0x8A, 0xFF, 0x32, 0xFF]))
        frame = self._recv(self.module_tx)
        if not frame.data or frame.data[0] != 0xA1:
            raise Tp20Error("TP 2.0 parameter negotiation failed")
        self.open = True
        self._tx_seq = 0
        self._rx_seq = 0
        return self.module_tx, self.tester_tx

    def request(self, payload: bytes) -> bytes:
        if not self.open:
            raise Tp20Error("TP 2.0 channel is not open")
        if len(payload) > 0xFFF:
            raise Tp20Error("request too large")
        self.rx.clear()
        # Send request data, ACK after every packet (allowed even with a larger negotiated block).
        first_payload = payload[:5]
        rest = payload[5:]
        last = not rest
        op = 0x10 if last else 0x00
        first = bytes([op | self._tx_seq, (len(payload) >> 8) & 0xFF,
                       len(payload) & 0xFF]) + first_payload
        self._send(self.tester_tx, first)
        self._wait_ack(self._tx_seq)
        self._tx_seq = (self._tx_seq + 1) & 0x0F
        while rest:
            chunk, rest = rest[:7], rest[7:]
            last = not rest
            op = 0x10 if last else 0x00
            frame = bytes([op | self._tx_seq]) + chunk
            self._send(self.tester_tx, frame)
            self._wait_ack(self._tx_seq)
            self._tx_seq = (self._tx_seq + 1) & 0x0F

        # Receive response frames.
        out = bytearray()
        total = None
        expected = self._rx_seq
        while True:
            frame = self._recv(self.module_tx)
            d = frame.data
            if not d:
                continue
            if len(d) == 1 and (d[0] & 0xF0) in (0xB0, 0x90):
                continue
            seq = d[0] & 0x0F
            op = d[0] >> 4
            if seq != expected:
                raise Tp20Error(f"TP 2.0 sequence gap: got {seq}, expected {expected}")
            if total is None:
                if len(d) < 3:
                    raise Tp20Error("short first TP 2.0 frame")
                total = (d[1] << 8) | d[2]
                out += d[3:]
            else:
                out += d[1:]
            if op in (0, 1):
                ack = 0xB0 | ((seq + 1) & 0x0F)
                self._send(self.tester_tx, bytes([ack]))
            expected = (expected + 1) & 0x0F
            if op in (1, 3):
                break
        self._rx_seq = expected
        return bytes(out[:total])

    def close_channel(self, silent: bool = False) -> None:
        if self.open and not silent:
            self._send(self.tester_tx, b"\xA8")
        self.open = False
        self.rx.clear()


class Tp20Server(CanEndpoint):
    """TP 2.0 server for one virtual ECU."""

    def __init__(self, bus: VirtualBus, address: int, app: Callable[[bytes], bytes | None],
                 name: str | None = None):
        super().__init__(name or f"ecu-{address:02X}")
        self.bus = bus
        self.address = address
        self.app = app
        self.enabled = True
        self.open = False
        self.module_tx = 0x300
        self.tester_tx = 0x740 + address
        self._rx_buf = bytearray()
        self._rx_total = None
        self._rx_seq = 0
        self._pending: deque[bytes] = deque()
        self._tx_seq = 0
        self._waiting_ack = False
        bus.register(self)

    def _send(self, can_id: int, data: bytes) -> None:
        self.bus.transmit(CanFrame(can_id, bytes(data)), self.name)

    def on_frame(self, frame: CanFrame, bus: VirtualBus) -> None:
        if not self.enabled:
            return
        d = frame.data
        if not d:
            return
        if frame.can_id == 0x200 and d[0] == self.address and d[1] == 0xC0:
            if len(d) >= 7:
                self.open = True
                self.module_tx = 0x300
                self.tester_tx = 0x740 + self.address
                self._rx_buf.clear()
                self._rx_total = None
                self._rx_seq = 0
                self._tx_seq = 0
                self._pending.clear()
                self._waiting_ack = False
                resp = bytes([0x00, 0xD0, self.module_tx & 0xFF,
                              (self.module_tx >> 8) & 0x0F,
                              self.tester_tx & 0xFF, (self.tester_tx >> 8) & 0x0F, 0x01])
                self._send(0x200 + self.address, resp)
            return
        if not self.open or frame.can_id != self.tester_tx:
            return
        op = d[0] >> 4
        seq = d[0] & 0x0F
        if op == 0xA:
            if d[0] == 0xA0 and len(d) >= 6:
                self._send(self.module_tx, bytes([0xA1, 0x0F, 0x8A, 0xFF, 0x4A, 0xFF]))
            elif d[0] == 0xA8:
                self.open = False
            return
        if op in (0xB, 0x9):
            if self._waiting_ack and seq == (self._tx_seq & 0x0F):
                self._waiting_ack = False
                self._send_next()
            return
        if op not in (0, 1, 2, 3):
            return
        if self._rx_total is None:
            if len(d) < 3:
                return
            self._rx_total = (d[1] << 8) | d[2]
            self._rx_buf += d[3:]
        else:
            self._rx_buf += d[1:]
        if op in (0, 1):
            self._send(self.module_tx, bytes([0xB0 | ((seq + 1) & 0x0F)]))
        if op in (1, 3):
            payload = bytes(self._rx_buf[:self._rx_total])
            self._rx_buf.clear()
            self._rx_total = None
            response = self.app(payload)
            if response is not None:
                self._start_response(response)

    def _start_response(self, payload: bytes) -> None:
        self._pending.clear()
        total = len(payload)
        if total <= 5:
            self._pending.append(bytes([0x10, 0x00, total]) + payload)
        else:
            first = bytes([0x00, (total >> 8) & 0xFF, total & 0xFF]) + payload[:5]
            self._pending.append(first)
            rest = payload[5:]
            while rest:
                chunk, rest = rest[:7], rest[7:]
                self._pending.append(bytes([0x00 if rest else 0x10]) + chunk)
        self._send_next()

    def _send_next(self) -> None:
        if not self._pending:
            return
        raw = self._pending.popleft()
        op = raw[0] >> 4
        if op in (0x2, 0x3):
            # The pending frame already carries its sequence placeholder; convert it.
            body = raw[1:]
            frame = bytes([(op << 4) | self._tx_seq]) + body
        else:
            body = raw[1:]
            frame = bytes([(op << 4) | self._tx_seq]) + body
        self._send(self.module_tx, frame)
        self._waiting_ack = True
        self._tx_seq = (self._tx_seq + 1) & 0x0F
