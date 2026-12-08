from __future__ import annotations

import sys
import time
from datetime import datetime
from pathlib import Path

import pyqtgraph as pg
from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
    QCheckBox,
)

from ..adapters.base import Transport
from ..adapters.tcp_adapter import TcpTransport
from ..core.client import AdapterClient, AdapterError, DeviceInfo
from ..diagnostics.live_data import LiveDataPoller, LiveSample, clear_dtcs, read_dtcs
from ..diagnostics.scanner import VehicleScanner
from ..reports import exporters
from ..storage.session_store import SessionStore
from ..vehicle_data.loader import VehicleDatabase
from .dialogs import AboutDialog, ClearCodesDialog, ConnectDialog


class TaskSignals(QObject):
    result = Signal(object)
    error = Signal(str)


class Task(QRunnable):
    def __init__(self, fn, signals: TaskSignals):
        super().__init__()
        self.fn = fn
        self.signals = signals

    def run(self) -> None:
        try:
            result = self.fn()
        except Exception as exc:
            self.signals.error.emit(str(exc))
        else:
            self.signals.result.emit(result)


class MainWindow(QMainWindow):
    task_progress = Signal(str, int, int)
    log_event = Signal(str, object)
    live_sample = Signal(object)
    disconnected_signal = Signal(str)
    adapter_event = Signal(bytes)
    ota_progress = Signal(int, int)

    def __init__(self, db: VehicleDatabase | None = None):
        super().__init__()
        self.db = db or VehicleDatabase()
        self.client: AdapterClient | None = None
        self.scan = None
        self.poller: LiveDataPoller | None = None
        self.live_records: list[dict] = []
        self.live_curve_data: dict[int, tuple[list[float], list[float]]] = {}
        self.live_t0 = time.time()
        self.session = SessionStore()
        self.simulator = None
        self._tasks: list[Task] = []
        self._connected = False
        self._mode_active = False

        self.setWindowTitle("OpenVAG — VAG diagnostic interface")
        self.resize(1240, 820)
        self._build_actions()
        self._build_ui()
        self._wire_signals()
        self._set_connected(False)
        self._populate_live_modules()
        self.log_message(f"Session log: {self.session.path}")
        self.log_message("OpenVAG started. No vehicle communication until you connect and scan.")

    # ------------------------------------------------------------------
    def _build_actions(self) -> None:
        self.act_connect = QAction("Connect", self)
        self.act_connect.setShortcut("Ctrl+K")
        self.act_connect.triggered.connect(self.show_connect)

        self.act_disconnect = QAction("Disconnect", self)
        self.act_disconnect.setShortcut("Ctrl+Shift+K")
        self.act_disconnect.triggered.connect(self.disconnect_adapter)

        self.act_scan = QAction("Scan vehicle (transmits on CAN)", self)
        self.act_scan.triggered.connect(self.scan_vehicle)

        self.act_dtc = QAction("Refresh fault codes", self)
        self.act_dtc.triggered.connect(self.refresh_dtcs)

        self.act_emergency = QAction("Emergency stop", self)
        self.act_emergency.setShortcut("Ctrl+Shift+E")
        self.act_emergency.triggered.connect(self.emergency_stop)

        self.act_update = QAction("Update firmware…", self)
        self.act_update.triggered.connect(self.update_firmware)

        self.act_about = QAction("About", self)
        self.act_about.triggered.connect(lambda: AboutDialog(self).exec())

        toolbar = QToolBar("Main")
        toolbar.setMovable(False)
        toolbar.addAction(self.act_connect)
        toolbar.addAction(self.act_disconnect)
        toolbar.addSeparator()
        toolbar.addAction(self.act_scan)
        toolbar.addAction(self.act_dtc)
        toolbar.addSeparator()
        toolbar.addAction(self.act_emergency)
        toolbar.addSeparator()
        toolbar.addAction(self.act_update)
        toolbar.addAction(self.act_about)
        self.addToolBar(toolbar)

    def _build_ui(self) -> None:
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_overview(), "Overview")
        self.tabs.addTab(self._build_dtc_tab(), "Fault codes")
        self.tabs.addTab(self._build_live_tab(), "Live data")
        self.tabs.addTab(self._build_can_tab(), "CAN monitor")
        self.tabs.addTab(self._build_log_tab(), "Session log")
        self.tabs.addTab(self._build_coding_tab(), "Coding / adaptations")
        self.setCentralWidget(self.tabs)

        self.status_adapter = QLabel("Adapter: disconnected")
        self.status_vehicle = QLabel("Vehicle: not identified")
        self.status_mode = QLabel("CAN: —")
        self.statusBar().addWidget(self.status_adapter, 1)
        self.statusBar().addPermanentWidget(self.status_vehicle, 1)
        self.statusBar().addPermanentWidget(self.status_mode)

    def _build_overview(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        cards = QHBoxLayout()
        self.adapter_card = QGroupBox("Adapter")
        form = QVBoxLayout(self.adapter_card)
        self.lbl_adapter = QLabel("Not connected")
        self.lbl_adapter.setWordWrap(True)
        form.addWidget(self.lbl_adapter)
        self.lbl_mode = QLabel("Mode: —")
        form.addWidget(self.lbl_mode)
        form.addStretch(1)
        cards.addWidget(self.adapter_card, 1)

        self.vehicle_card = QGroupBox("Vehicle")
        vform = QVBoxLayout(self.vehicle_card)
        self.lbl_vehicle = QLabel("No vehicle scanned")
        self.lbl_vehicle.setWordWrap(True)
        vform.addWidget(self.lbl_vehicle)
        self.lbl_vin = QLabel("VIN: —")
        self.lbl_vin.setTextInteractionFlags(Qt.TextSelectableByMouse)
        vform.addWidget(self.lbl_vin)
        vform.addStretch(1)
        cards.addWidget(self.vehicle_card, 1)
        layout.addLayout(cards)

        self.module_table = QTableWidget(0, 10)
        self.module_table.setHorizontalHeaderLabels([
            "Addr", "Module", "Status", "Part number", "SW", "HW", "Coding",
            "Protocol", "DTCs", "Verification",
        ])
        self.module_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.module_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.module_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.module_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        layout.addWidget(self.module_table, 1)

        self.overview_notes = QPlainTextEdit()
        self.overview_notes.setReadOnly(True)
        self.overview_notes.setMaximumHeight(110)
        self.overview_notes.setPlaceholderText("Scan notes appear here.")
        layout.addWidget(self.overview_notes)
        return page

    def _build_dtc_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        note = QLabel(
            "Fault codes are read from the last scan. Clearing codes is a separate, confirmed "
            "operation and is never part of a scan."
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QHBoxLayout()
        self.btn_dtc_refresh = QPushButton("Read fault codes")
        self.btn_dtc_refresh.clicked.connect(self.refresh_dtcs)
        self.btn_dtc_json = QPushButton("Export JSON")
        self.btn_dtc_json.clicked.connect(lambda: self.export_scan("json"))
        self.btn_dtc_csv = QPushButton("Export CSV")
        self.btn_dtc_csv.clicked.connect(lambda: self.export_scan("csv"))
        self.btn_dtc_html = QPushButton("Export HTML")
        self.btn_dtc_html.clicked.connect(lambda: self.export_scan("html"))
        self.btn_dtc_clear = QPushButton("Clear fault codes…")
        self.btn_dtc_clear.setStyleSheet("QPushButton { color: #a00000; font-weight: 600; }")
        self.btn_dtc_clear.clicked.connect(self.clear_codes)
        for b in (self.btn_dtc_refresh, self.btn_dtc_json, self.btn_dtc_csv,
                  self.btn_dtc_html):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(self.btn_dtc_clear)
        layout.addLayout(buttons)

        self.dtc_table = QTableWidget(0, 6)
        self.dtc_table.setHorizontalHeaderLabels([
            "Module", "Code", "Status", "Flags", "Description", "Verification",
        ])
        self.dtc_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.dtc_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.dtc_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.dtc_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        layout.addWidget(self.dtc_table, 1)
        return page

    def _build_live_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        controls = QHBoxLayout()

        self.live_module = QComboBox()
        self.live_group = QComboBox()
        self.live_interval = QSpinBox()
        self.live_interval.setRange(100, 2000)
        self.live_interval.setSingleStep(50)
        self.live_interval.setValue(250)
        self.live_interval.setSuffix(" ms")
        self.btn_live_start = QPushButton("Start")
        self.btn_live_stop = QPushButton("Stop")
        self.btn_live_stop.setEnabled(False)
        self.chk_record = QCheckBox("Record")
        self.chk_record.setChecked(True)
        self.btn_live_export = QPushButton("Export CSV")
        self.btn_live_export.clicked.connect(self.export_live_csv)
        self.live_status = QLabel("Idle")

        controls.addWidget(QLabel("Module"))
        controls.addWidget(self.live_module)
        controls.addWidget(QLabel("Group"))
        controls.addWidget(self.live_group)
        controls.addWidget(QLabel("Interval"))
        controls.addWidget(self.live_interval)
        controls.addWidget(self.btn_live_start)
        controls.addWidget(self.btn_live_stop)
        controls.addWidget(self.chk_record)
        controls.addStretch(1)
        controls.addWidget(self.live_status)
        controls.addWidget(self.btn_live_export)
        layout.addLayout(controls)

        split = QSplitter(Qt.Vertical)
        self.live_table = QTableWidget(0, 7)
        self.live_table.setHorizontalHeaderLabels([
            "Field", "Value", "Unit", "Formula", "A", "B", "Verification",
        ])
        self.live_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.live_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.live_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        split.addWidget(self.live_table)

        self.plot = pg.PlotWidget()
        self.plot.setBackground("w")
        self.plot.showGrid(x=True, y=True, alpha=0.25)
        self.plot.setLabel("bottom", "Time", units="s")
        self.plot.addLegend(offset=(10, 10))
        self.plot_curves: dict[int, pg.PlotDataItem] = {}
        split.addWidget(self.plot)
        split.setSizes([260, 360])
        layout.addWidget(split, 1)

        self.btn_live_start.clicked.connect(self.start_live)
        self.btn_live_stop.clicked.connect(self.stop_live)
        self.live_module.currentIndexChanged.connect(self._populate_groups)
        return page

    def _build_can_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        note = QLabel(
            "Passive CAN monitor. Frames are received only; the adapter does not ACK or transmit "
            "unless active diagnostics are explicitly enabled. The table keeps the last 1000 frames."
        )
        note.setWordWrap(True)
        row.addWidget(note, 1)
        self.chk_can_pause = QCheckBox("Pause")
        self.chk_can_pause.toggled.connect(lambda on: setattr(self, "can_paused", on))
        btn_clear = QPushButton("Clear")
        btn_clear.clicked.connect(self.clear_can)
        btn_export = QPushButton("Export CSV")
        btn_export.clicked.connect(self.export_can_csv)
        row.addWidget(self.chk_can_pause)
        row.addWidget(btn_clear)
        row.addWidget(btn_export)
        layout.addLayout(row)
        self.can_table = QTableWidget(0, 6)
        self.can_table.setHorizontalHeaderLabels(["Time (ms)", "ID", "Ext", "DLC", "Data", "Dir"])
        self.can_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.can_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.can_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        layout.addWidget(self.can_table, 1)
        self.can_paused = False
        self.can_rows: list[list[str]] = []
        return page

    def _build_log_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        row = QHBoxLayout()
        row.addWidget(QLabel("Append-only local log with requests, responses and safety events."))
        row.addStretch(1)
        btn_folder = QPushButton("Open session folder")
        btn_folder.clicked.connect(self._open_session_folder)
        row.addWidget(btn_folder)
        layout.addLayout(row)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setFont(QFont("Menlo", 10))
        layout.addWidget(self.log_view, 1)
        return page

    def _build_coding_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        title = QLabel("Coding, adaptations, basic settings and output tests are disabled")
        title.setStyleSheet("font-size: 15px; font-weight: 700; color: #8a3b00;")
        body = QLabel(
            "This release is deliberately read-only for configuration. The data model and "
            "protocol primitives exist, but the write paths are behind a disabled feature flag.\n\n"
            "Before any write feature is enabled it must implement: read current value, save "
            "original with checksum, range validation, explicit confirmation, write, read-back "
            "comparison, full logging, and a tested restore path. Coding is not available until "
            "that is done and validated on a bench and a real vehicle.\n\n"
            "ECU flashing, immobilizer programming, key programming and security-access bypass "
            "are not implemented and are out of scope."
        )
        body.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(body)
        layout.addStretch(1)
        return page

    # ------------------------------------------------------------------
    def _wire_signals(self) -> None:
        self.task_progress.connect(self._on_progress)
        self.log_event.connect(self._on_log_event)
        self.live_sample.connect(self._apply_live_sample)
        self.disconnected_signal.connect(self._on_disconnected)
        self.adapter_event.connect(self._on_adapter_event)
        self.ota_progress.connect(self._on_ota_progress)

    def _run_task(self, fn, on_done=None, on_error=None) -> None:
        signals = TaskSignals()
        if on_done:
            signals.result.connect(on_done)
        signals.error.connect(on_error or self._task_error)
        signals.result.connect(lambda _: None)
        task = Task(fn, signals)
        self._tasks.append(task)
        signals.result.connect(lambda _: self._tasks.remove(task) if task in self._tasks else None)
        signals.error.connect(lambda _: self._tasks.remove(task) if task in self._tasks else None)
        QThreadPool.globalInstance().start(task)

    def _task_error(self, message: str) -> None:
        self.log_message(f"ERROR: {message}")
        QMessageBox.warning(self, "Operation failed", message)

    def _on_progress(self, text: str, done: int, total: int) -> None:
        if total:
            self.statusBar().showMessage(f"{text} ({done}/{total})")
        else:
            self.statusBar().showMessage(text)

    def log_message(self, text: str) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{stamp}] {text}")
        try:
            self.session.log("ui", {"text": text})
        except OSError:
            pass

    def _on_log_event(self, kind: str, payload: object) -> None:
        if kind == "diag" and isinstance(payload, dict):
            req = payload.get("request", "")
            resp = payload.get("response", "")
            self.log_message(f"CAN request {req} → {resp} (result {payload.get('result')})")
            self.session.log("diag", payload)
        else:
            self.log_message(str(payload))

    def _open_session_folder(self) -> None:
        path = str(self.session.path)
        QApplication.clipboard().setText(path)
        QMessageBox.information(self, "Session folder", f"Path copied to clipboard:\n{path}")

    # ------------------------------------------------------------------
    def show_connect(self) -> None:
        dialog = ConnectDialog(self)
        if dialog.exec() != ConnectDialog.Accepted:
            return
        if dialog.use_simulator:
            self.connect_simulator()
        else:
            transport = dialog.transport()
            if transport is None:
                QMessageBox.warning(self, "Connect", "No transport selected.")
                return
            self.connect_transport(transport)

    def connect_simulator(self) -> None:
        try:
            try:
                from simulator.vag_sim import SimulatorServer
            except ImportError:
                sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
                from simulator.vag_sim import SimulatorServer
            self.simulator = SimulatorServer(port=0, send_events=True)
            port = self.simulator.start()
        except Exception as exc:
            QMessageBox.critical(self, "Simulator", f"Could not start simulator: {exc}")
            return
        self.connect_transport(TcpTransport("127.0.0.1", port), "built-in simulator")

    def connect_transport(self, transport: Transport, label: str = "") -> None:
        if self.client is not None:
            self.disconnect_adapter()
        self.client = AdapterClient(
            transport,
            on_event=lambda body: self.adapter_event.emit(body),
            on_disconnect=lambda msg: self.disconnected_signal.emit(msg),
        )
        self.status_adapter.setText(f"Adapter: connecting to {label or transport.description}…")
        self.log_message(f"Connecting to {label or transport.description}")

        def do_connect():
            return self.client.connect()

        self._run_task(do_connect, self._on_connect_ok,
                       lambda msg: self._on_connect_failed(msg))

    def _on_connect_ok(self, info: DeviceInfo) -> None:
        self._connected = True
        self._mode_active = False
        self._set_connected(True)
        text = (
            f"Connected to {self.client.description}\n"
            f"Hardware {info.hw_rev} · firmware {info.fw_ver}\n"
            f"Serial {info.serial} · protocol {info.protocol}\n"
            f"Uptime {info.uptime_s}s · caps 0x{info.caps:08X}"
        )
        self.lbl_adapter.setText(text)
        self.lbl_mode.setText("Mode: listen-only (no transmission)")
        self.status_adapter.setText(f"Adapter: connected · {self.client.description}")
        self.status_mode.setText("CAN: listen-only")
        self.session.set_metadata({
            "adapter": {
                "description": self.client.description,
                "hw_rev": info.hw_rev,
                "fw_ver": info.fw_ver,
                "serial": info.serial,
                "build": info.build_id,
            }
        })
        self.log_message(text.replace("\n", " · "))
        self._populate_live_modules()

    def _on_connect_failed(self, message: str) -> None:
        self.client = None
        self._connected = False
        self._set_connected(False)
        self.status_adapter.setText("Adapter: connection failed")
        self.log_message(f"Connection failed: {message}")
        QMessageBox.warning(self, "Connection failed", message)

    def disconnect_adapter(self) -> None:
        self.stop_live()
        if self.client is not None:
            try:
                self.client.close()
            except Exception:
                pass
            self.client = None
        self._connected = False
        self._set_connected(False)
        self.lbl_adapter.setText("Not connected")
        self.lbl_mode.setText("Mode: —")
        self.status_adapter.setText("Adapter: disconnected")
        self.status_mode.setText("CAN: —")
        self.log_message("Adapter disconnected")

    def _on_disconnected(self, message: str) -> None:
        self._connected = False
        self._set_connected(False)
        self.status_adapter.setText("Adapter: disconnected")
        self.status_mode.setText("CAN: —")
        self.log_message(f"Disconnected: {message}")
        self.stop_live(quiet=True)

    def _set_connected(self, connected: bool) -> None:
        self.act_connect.setEnabled(not connected)
        self.act_disconnect.setEnabled(connected)
        self.act_scan.setEnabled(connected)
        self.act_dtc.setEnabled(connected and self.scan is not None)
        self.act_emergency.setEnabled(connected)
        self.act_update.setEnabled(connected)
        self.btn_dtc_refresh.setEnabled(connected)
        self.btn_dtc_clear.setEnabled(connected and self.scan is not None)
        self.btn_live_start.setEnabled(connected)

    def _on_adapter_event(self, body: bytes) -> None:
        if not body:
            return
        if body[0] == 1 and len(body) >= 2:
            count = body[1]
            self.can_frame_count = getattr(self, "can_frame_count", 0) + count
            pos = 2
            for _ in range(count):
                if pos + 18 > len(body):
                    break
                ts = int.from_bytes(body[pos:pos + 4], "little")
                can_id = int.from_bytes(body[pos + 4:pos + 8], "little")
                flags = body[pos + 8]
                dlc = body[pos + 9]
                data = body[pos + 10:pos + 18][:dlc]
                self._add_can_row(ts, can_id, bool(flags & 1), bool(flags & 2), data)
                pos += 18
            self.status_mode.setText(
                f"CAN: listen-only · {self.can_frame_count} frames"
                if not self._active else f"CAN: active · {self.can_frame_count} frames"
            )
        elif body[0] == 2 and len(body) >= 5:
            state = int.from_bytes(body[1:5], "little")
            names = {0: "stopped", 1: "running", 2: "bus-off", 3: "recovering"}
            self.log_event.emit("event", f"CAN bus state: {names.get(state, state)}")
            self.status_mode.setText(f"CAN: {names.get(state, state)}")

    def _add_can_row(self, ts: int, can_id: int, ext: bool, rtr: bool, data: bytes) -> None:
        if self.can_paused:
            return
        id_text = f"0x{can_id:08X}" if ext else f"0x{can_id:03X}"
        row = [f"{ts}", id_text, "yes" if ext else "no", str(len(data)),
               " ".join(f"{b:02X}" for b in data) + (" [RTR]" if rtr else ""),
               "RX"]
        self.can_rows.append(row)
        self.can_rows = self.can_rows[-1000:]
        self.can_table.insertRow(0)
        for col, text in enumerate(row):
            self.can_table.setItem(0, col, QTableWidgetItem(text))
        while self.can_table.rowCount() > 1000:
            self.can_table.removeRow(self.can_table.rowCount() - 1)

    def clear_can(self) -> None:
        self.can_rows.clear()
        self.can_table.setRowCount(0)

    def export_can_csv(self) -> None:
        if not self.can_rows:
            QMessageBox.information(self, "Export", "No CAN frames recorded yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export CAN log", "openvag-can.csv",
                                              "CSV files (*.csv)")
        if not path:
            return
        import csv
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["time_ms", "id", "extended", "dlc", "data", "direction"])
            writer.writerows(self.can_rows)
        self.log_message(f"CAN log exported: {path}")
        self.statusBar().showMessage(f"Exported {len(self.can_rows)} CAN frames", 4000)

    @property
    def _active(self) -> bool:
        return self._mode_active

    # ------------------------------------------------------------------
    def scan_vehicle(self) -> None:
        if not self.client or not self._connected:
            QMessageBox.warning(self, "Scan", "Connect the adapter first.")
            return
        answer = QMessageBox.question(
            self,
            "Scan vehicle",
            "The scan transmits read-only diagnostic requests on CAN.\n\n"
            "It will not clear fault codes or change any configuration.\n\n"
            "Start the scan?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        self._begin_scan()

    def _begin_scan(self) -> None:
        if not self.client:
            return
        self._mode_active = True
        self.lbl_mode.setText("Mode: active (read-only scan)")
        self.status_mode.setText("CAN: active")
        self.log_message("Vehicle scan started (active diagnostics; read-only)")
        scanner = VehicleScanner(self.client, self.db,
                                 log=lambda kind, payload: self.log_event.emit(kind, payload))

        def work():
            return scanner.scan(progress=lambda text, done, total:
                                self.task_progress.emit(text, done, total))

        self._run_task(work, self._on_scan_done, self._on_scan_error)

    def _on_scan_done(self, result) -> None:
        self._mode_active = False
        self.lbl_mode.setText("Mode: listen-only")
        self.status_mode.setText("CAN: listen-only")
        self.scan = result
        self.overview_notes.setPlainText("\n".join(result.notes) or "No scan notes.")
        self.lbl_vin.setText(f"VIN: {result.vin or 'not read'} ({result.vin_source or 'n/a'})")
        profile = result.profile
        self.lbl_vehicle.setText(
            f"{profile.get('make','')} {profile.get('model','')} {profile.get('year','')}\n"
            f"{profile.get('engine','')} {profile.get('engine_code','')} · "
            f"{profile.get('platform','')} · {profile.get('transport','')}"
        )
        self.status_vehicle.setText(f"Vehicle: {result.vin or 'unidentified'}")
        self._populate_modules()
        self._populate_dtc_table()
        self.act_dtc.setEnabled(True)
        self.btn_dtc_clear.setEnabled(True)
        total_dtcs = sum(len(m.fault_codes) for m in result.modules)
        self.log_message(
            f"Scan complete: {len(result.present_modules)} module(s), {total_dtcs} fault code(s), "
            f"VIN {result.vin or 'not read'}"
        )
        self._populate_live_modules()
        path = self.session.save_json("scan.json", exporters.scan_to_dict(result))
        self.log_message(f"Scan saved: {path}")
        self.statusBar().showMessage("Scan complete", 5000)

    def _on_scan_error(self, message: str) -> None:
        self.log_message(f"Scan failed: {message}")
        QMessageBox.warning(self, "Scan failed", message)

    def _populate_modules(self) -> None:
        modules = self.scan.modules if self.scan else []
        self.module_table.setRowCount(len(modules))
        for row, m in enumerate(modules):
            values = [
                f"0x{m.address:02X}", m.name, m.status, m.part_number, m.sw_version,
                m.hw_number, m.coding, m.protocol, str(len(m.fault_codes)), m.verification,
            ]
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                if m.status != "ok":
                    item.setForeground(QColor("#8a6d3b"))
                self.module_table.setItem(row, col, item)

    def _populate_dtc_table(self) -> None:
        rows = []
        if self.scan:
            for module in self.scan.modules:
                for dtc in module.fault_codes:
                    rows.append((module, dtc))
        self.dtc_table.setRowCount(len(rows))
        for row, (module, dtc) in enumerate(rows):
            values = [
                f"0x{module.address:02X} {module.name}",
                f"{dtc.code_hex} ({dtc.code})",
                f"0x{dtc.status:02X}",
                "; ".join(dtc.status_flags),
                dtc.description or "no sourced description — raw code retained",
                dtc.verification or "unknown",
            ]
            for col, text in enumerate(values):
                self.dtc_table.setItem(row, col, QTableWidgetItem(text))

    def refresh_dtcs(self) -> None:
        if not self.client or not self._connected or not self.scan:
            return
        modules = [m.address for m in self.scan.present_modules]
        if not modules:
            return

        def work():
            self.client.set_mode(True)
            out = {}
            try:
                for address in modules:
                    try:
                        codes, raw = read_dtcs(self.client, self.db, address)
                        out[address] = (codes, raw)
                    except Exception as exc:
                        out[address] = (exc, b"")
            finally:
                try:
                    self.client.set_mode(False)
                except AdapterError:
                    pass
            return out

        self._run_task(work, self._on_dtc_refresh_done, self._task_error)

    def _on_dtc_refresh_done(self, result: dict) -> None:
        if not self.scan:
            return
        for module in self.scan.modules:
            if module.address not in result:
                continue
            codes, raw = result[module.address]
            if isinstance(codes, Exception):
                module.error = str(codes)
                continue
            from ..vehicle_data.loader import FaultCode
            module.fault_codes = [
                FaultCode(
                    address=module.address,
                    module=module.name,
                    code=dtc.code,
                    status=dtc.status,
                    description=desc,
                    verification=verification,
                    raw=raw,
                )
                for dtc, desc, verification in codes
            ]
            module.raw_responses["18"] = raw
        self._populate_modules()
        self._populate_dtc_table()
        total = sum(len(m.fault_codes) for m in self.scan.modules)
        self.log_message(f"Fault codes refreshed: {total} code(s)")
        self.statusBar().showMessage("Fault codes refreshed", 4000)

    def clear_codes(self) -> None:
        if not self.client or not self._connected or not self.scan:
            return
        dialog = ClearCodesDialog(self.scan, self)
        if dialog.exec() != ClearCodesDialog.Accepted:
            return
        addresses = dialog.selected()
        if not addresses:
            return
        self.log_message(f"CLEAR requested for modules: {', '.join(f'0x{a:02X}' for a in addresses)}")

        def work():
            self.client.set_mode(True)
            try:
                for address in addresses:
                    clear_dtcs(self.client, address)
            finally:
                try:
                    self.client.set_mode(False)
                except AdapterError:
                    pass
            return addresses

        self._run_task(work, self._on_clear_done, self._task_error)

    def _on_clear_done(self, addresses) -> None:
        self.log_message(f"Clear completed for {len(addresses)} module(s); refreshing codes")
        self.refresh_dtcs()

    # ------------------------------------------------------------------
    def _populate_live_modules(self) -> None:
        current = self.live_module.currentData()
        self.live_module.blockSignals(True)
        self.live_module.clear()
        modules = self.scan.modules if self.scan else [
            type("M", (), {"address": a, "name": self.db.module_name(a)})()
            for a in sorted(self.db.modules)
        ]
        for module in modules:
            if not getattr(module, "present", True) and self.scan:
                continue
            self.live_module.addItem(f"0x{module.address:02X} {module.name}", module.address)
        if current is not None:
            index = self.live_module.findData(current)
            if index >= 0:
                self.live_module.setCurrentIndex(index)
        self.live_module.blockSignals(False)
        self._populate_groups()

    def _populate_groups(self) -> None:
        self.live_group.clear()
        for group in self.db.measuring["groups"]:
            self.live_group.addItem(f"{group['group']:03d} — {group['name']}", group["group"])

    def start_live(self) -> None:
        if not self.client or not self._connected:
            return
        address = self.live_module.currentData()
        group = self.live_group.currentData()
        if address is None or group is None:
            return
        self.stop_live(quiet=True)
        self.live_records.clear()
        self.live_curve_data.clear()
        self.plot.clear()
        self.plot_curves.clear()
        self.live_t0 = time.time()
        self.live_table.setRowCount(0)
        self.poller = LiveDataPoller(
            self.client, self.db, int(address), int(group), self.live_interval.value(),
            callback=lambda sample: self.live_sample.emit(sample),
        )
        self.poller.start()
        self.btn_live_start.setEnabled(False)
        self.btn_live_stop.setEnabled(True)
        self.live_status.setText("Polling")
        self._mode_active = True
        self.lbl_mode.setText("Mode: active (live data)")
        self.status_mode.setText("CAN: active")
        self.log_message(f"Live data started: module 0x{address:02X}, group {group}")

    def stop_live(self, quiet: bool = False) -> None:
        if self.poller is not None:
            self.poller.stop()
            self.poller = None
            if not quiet:
                self.log_message("Live data stopped")
        self.btn_live_start.setEnabled(bool(self.client and self._connected))
        self.btn_live_stop.setEnabled(False)
        self.live_status.setText("Idle")
        if self._mode_active:
            self._mode_active = False
            self.lbl_mode.setText("Mode: listen-only")
            self.status_mode.setText("CAN: listen-only")

    def _apply_live_sample(self, sample: LiveSample) -> None:
        if sample.error:
            self.live_status.setText(f"Error: {sample.error}")
            return
        self.live_status.setText(f"Group {sample.group} · {len(sample.values)} value(s)")
        self.live_table.setRowCount(len(sample.values))
        for row, value in enumerate(sample.values):
            cells = [
                value["name"],
                "" if value["value"] is None else f"{value['value']:.2f}",
                value["unit"],
                f"0x{value['formula']:02X}",
                f"0x{value['a']:02X}",
                f"0x{value['b']:02X}",
                value["verification"],
            ]
            for col, text in enumerate(cells):
                self.live_table.setItem(row, col, QTableWidgetItem(text))
        t = sample.timestamp - self.live_t0
        colors = ["#0066cc", "#cc6600", "#009933", "#aa00aa", "#666600", "#006666"]
        for index, value in enumerate(sample.values):
            if value["value"] is None:
                continue
            if index not in self.plot_curves:
                self.plot_curves[index] = self.plot.plot(
                    [], [], pen=pg.mkPen(colors[index % len(colors)], width=2),
                    name=value["name"])
                self.live_curve_data[index] = ([], [])
            xs, ys = self.live_curve_data[index]
            xs.append(t)
            ys.append(float(value["value"]))
            if len(xs) > 600:
                del xs[0]
                del ys[0]
            self.plot_curves[index].setData(xs, ys)
        if self.chk_record.isChecked():
            module = self.live_module.currentText()
            for value in sample.values:
                self.live_records.append({
                    "timestamp": datetime.fromtimestamp(sample.timestamp).isoformat(timespec="milliseconds"),
                    "module_address": f"0x{sample.address:02X}",
                    "module": module,
                    "group": sample.group,
                    "field_index": value["index"],
                    "name": value["name"],
                    "value": "" if value["value"] is None else value["value"],
                    "unit": value["unit"],
                    "formula": f"0x{value['formula']:02X}",
                    "a": value["a"],
                    "b": value["b"],
                    "raw": int.from_bytes(sample.raw, "big"),
                    "verification": value["verification"],
                })

    def export_live_csv(self) -> None:
        if not self.live_records:
            QMessageBox.information(self, "Export", "No live data recorded yet.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export live data", "openvag-live.csv",
                                              "CSV files (*.csv)")
        if not path:
            return
        exporters.export_live_csv(path, self.live_records)
        self.log_message(f"Live data exported: {path}")
        self.statusBar().showMessage(f"Exported {len(self.live_records)} rows", 4000)

    # ------------------------------------------------------------------
    def export_scan(self, fmt: str) -> None:
        if not self.scan:
            QMessageBox.information(self, "Export", "Run a scan first.")
            return
        filt = {"json": "JSON files (*.json)", "csv": "CSV files (*.csv)",
                "html": "HTML files (*.html)"}[fmt]
        path, _ = QFileDialog.getSaveFileName(self, "Export report", f"openvag-report.{fmt}", filt)
        if not path:
            return
        adapter = {
            "description": self.client.description if self.client else "",
            "hw_rev": self.client.info.hw_rev if self.client else "",
            "fw_ver": self.client.info.fw_ver if self.client else "",
            "serial": self.client.info.serial if self.client else "",
        }
        if fmt == "json":
            exporters.export_json(path, self.scan, adapter)
        elif fmt == "csv":
            exporters.export_dtc_csv(path, self.scan)
        else:
            exporters.export_html(path, self.scan, adapter)
        self.log_message(f"Report exported: {path}")
        self.statusBar().showMessage(f"Report exported: {path}", 5000)

    def update_firmware(self) -> None:
        if not self.client or not self._connected:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Select firmware image", "",
                                              "Firmware images (*.bin)")
        if not path:
            return
        answer = QMessageBox.question(
            self, "Update firmware",
            "The adapter will receive a new firmware image over USB and reboot.\n\n"
            "Do not disconnect USB until the update completes. Do not update with the adapter "
            "connected to a vehicle if it can be avoided.\n\nContinue?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return
        self.log_message(f"Firmware update started: {path}")
        self._ota_total = 0
        self._ota_current = 0

        def work():
            self.client.ota_update(path, progress=lambda done, total:
                                   self.ota_progress.emit(done, total))
            return path

        self._run_task(work, self._on_ota_done, self._on_ota_error)

    def _on_ota_progress(self, done: int, total: int) -> None:
        self._ota_total = total
        self.statusBar().showMessage(f"Firmware update: {done}/{total} bytes")

    def _on_ota_done(self, path: str) -> None:
        self.log_message(f"Firmware update sent: {path}; adapter is rebooting")
        QMessageBox.information(self, "Firmware update",
                                "Firmware image verified and written. The adapter is rebooting.")
        self.disconnect_adapter()

    def _on_ota_error(self, message: str) -> None:
        self.log_message(f"Firmware update failed: {message}")
        QMessageBox.warning(self, "Firmware update failed", message)

    def emergency_stop(self) -> None:
        if not self.client:
            return
        self.log_message("EMERGENCY STOP requested")
        self.stop_live(quiet=True)
        try:
            self.client.emergency_stop()
            self.status_mode.setText("CAN: listen-only (emergency stop)")
            self.lbl_mode.setText("Mode: listen-only (emergency stop)")
        except Exception as exc:
            self.log_message(f"Emergency stop error: {exc}")
        self.statusBar().showMessage("Emergency stop sent", 5000)

    # ------------------------------------------------------------------
    def closeEvent(self, event) -> None:
        try:
            self.stop_live(quiet=True)
            if self.client is not None:
                self.client.close()
        finally:
            if self.simulator is not None:
                self.simulator.stop()
                self.simulator = None
        event.accept()
