from __future__ import annotations

from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow
from .vehicle_data.loader import VehicleDatabase


def run() -> int:
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("OpenVAG")
    window = MainWindow(VehicleDatabase())
    window.show()
    return app.exec()
