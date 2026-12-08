from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..adapters.serial_adapter import available_ports
from ..adapters.tcp_adapter import TcpTransport
from ..vehicle_data.loader import ScanResult


class ConnectDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, default_tcp: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Connect to OpenVAG adapter")
        self.setMinimumWidth(520)
        self._transport = None

        intro = QLabel(
            "Select a USB serial adapter or connect to the built-in simulator.\n"
            "The adapter starts in CAN listen-only mode; active diagnostics require a separate confirmation."
        )
        intro.setWordWrap(True)

        self.ports = QListWidget()
        for info in available_ports():
            label = f"{info.device} — {info.description}"
            if info.likely_adapter:
                label = "★ " + label
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, info.device)
            self.ports.addItem(item)
        if self.ports.count():
            self.ports.setCurrentRow(0)
        else:
            self.ports.addItem(QListWidgetItem("No USB serial ports found"))
            self.ports.setEnabled(False)

        self.use_sim = QCheckBox("Use built-in simulator (no hardware)")
        self.use_sim.setChecked(not available_ports())
        self.tcp = QLineEdit(default_tcp or "tcp://127.0.0.1:5555")
        self.tcp.setEnabled(not self.use_sim.isChecked())
        self.use_sim.toggled.connect(lambda on: self.tcp.setEnabled(not on))

        form = QFormLayout()
        form.addRow("USB serial port", self.ports)
        form.addRow("", self.use_sim)
        form.addRow("TCP endpoint", self.tcp)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("Connect")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(intro)
        layout.addLayout(form)
        layout.addWidget(buttons)

    @property
    def use_simulator(self) -> bool:
        return self.use_sim.isChecked()

    @property
    def tcp_uri(self) -> str:
        return self.tcp.text().strip()

    @property
    def serial_port(self) -> str:
        item = self.ports.currentItem()
        return item.data(Qt.UserRole) if item else ""

    def transport(self):
        if self.use_simulator:
            return None
        if self.ports.isEnabled() and self.serial_port:
            from ..adapters.serial_adapter import SerialTransport
            return SerialTransport(self.serial_port)
        if self.tcp_uri:
            return TcpTransport.from_uri(self.tcp_uri)
        return None


class ClearCodesDialog(QDialog):
    def __init__(self, scan: ScanResult, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Clear fault codes")
        self.setMinimumWidth(560)
        self._checks: list[tuple[int, QCheckBox]] = []

        warning = QLabel(
            "<b>This modifies the vehicle.</b><br>"
            "Clearing fault codes erases stored codes, freeze frames and readiness information. "
            "Do not clear codes to hide a fault. Read and save the report first."
        )
        warning.setWordWrap(True)

        self.modules = QVBoxLayout()
        for module in scan.modules:
            if not module.fault_codes:
                continue
            box = QCheckBox(
                f"0x{module.address:02X} {module.name} — {len(module.fault_codes)} code(s)"
            )
            self._checks.append((module.address, box))
            self.modules.addWidget(box)
        if not self._checks:
            self.modules.addWidget(QLabel("No stored fault codes were found in the last scan."))

        self.confirm = QLineEdit()
        self.confirm.setPlaceholderText("Type CLEAR to confirm")
        self.confirm.textChanged.connect(self._validate)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.ok = buttons.button(QDialogButtonBox.Ok)
        self.ok.setText("Clear selected codes")
        self.ok.setEnabled(False)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(warning)
        layout.addLayout(self.modules)
        layout.addWidget(QLabel("Confirmation"))
        layout.addWidget(self.confirm)
        layout.addWidget(buttons)

    def _validate(self) -> None:
        self.ok.setEnabled(self.confirm.text() == "CLEAR" and any(
            box.isChecked() for _, box in self._checks))

    def selected(self) -> list[int]:
        return [addr for addr, box in self._checks if box.isChecked()]


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("About OpenVAG")
        text = QLabel(
            "<h3>OpenVAG</h3>"
            "<p>Independent open-source VAG diagnostic project. Not affiliated with Volkswagen AG "
            "or Ross-Tech.</p>"
            "<p>Firmware and desktop software: GPL-3.0-or-later.<br>"
            "Hardware: CERN-OHL-S-2.0. Documentation: CC BY-SA 4.0.</p>"
            "<p><b>Safety:</b> read-only by default. Coding, adaptation, basic settings and output "
            "tests are disabled. ECU flashing and immobilizer operations are not implemented.</p>"
        )
        text.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout = QVBoxLayout(self)
        layout.addWidget(text)
        layout.addWidget(buttons)
