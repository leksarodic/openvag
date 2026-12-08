from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .adapters.serial_adapter import SerialTransport
from .adapters.tcp_adapter import TcpTransport
from .ui.main_window import MainWindow
from .vehicle_data.loader import VehicleDatabase


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="openvag", description="OpenVAG diagnostic desktop application")
    parser.add_argument("--simulate", action="store_true",
                        help="start the built-in VAG simulator and connect to it")
    parser.add_argument("--tcp", metavar="HOST:PORT",
                        help="connect to a simulator/adapter TCP endpoint")
    parser.add_argument("--serial", metavar="PORT",
                        help="connect to a USB serial adapter")
    parser.add_argument("--data-dir", metavar="PATH", help="vehicle database directory")
    parser.add_argument("--no-auto-connect", action="store_true",
                        help="show the connection dialog instead of connecting on startup")
    args = parser.parse_args(argv)

    app = QApplication(sys.argv[:1] + (argv or []))
    app.setApplicationName("OpenVAG")
    app.setOrganizationName("OpenVAG")
    app.setApplicationVersion("0.1.0")

    db = VehicleDatabase(Path(args.data_dir)) if args.data_dir else VehicleDatabase()
    window = MainWindow(db)
    window.show()

    if not args.no_auto_connect:
        if args.simulate:
            QTimer.singleShot(200, window.connect_simulator)
        elif args.tcp:
            QTimer.singleShot(200, lambda: window.connect_transport(TcpTransport.from_uri(args.tcp)))
        elif args.serial:
            QTimer.singleShot(200, lambda: window.connect_transport(SerialTransport(args.serial)))

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
