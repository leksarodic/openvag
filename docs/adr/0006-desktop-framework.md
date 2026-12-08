# ADR-0006: PySide6 desktop application

- Status: Accepted
- Date: 2026-12-08

## Context

Requirements: Windows 10/11, macOS, Linux; professional UI; live graphs; serial and TCP transports;
offline; Python is acceptable.

Alternatives: Electron + React, Tauri + Rust, Qt/C++, PySide6.

## Decision

**Python 3.11+ with PySide6**, pyqtgraph for live plots, pyserial for USB CDC, pytest for tests.

## Rationale

- One codebase for all three desktop OSes.
- Qt provides mature tables, docking, dialogs and accessibility.
- pyqtgraph handles high-rate live data better than QtCharts for this use case.
- Python keeps the vehicle database and protocol tooling easy to audit and contribute to.
- Packaging with PyInstaller is well understood.

## Consequences

- Distribution size is larger than a native app; acceptable.
- Python 3.11–3.13 are supported; 3.14+ is tested when PySide6 wheels are available.
- The UI layer must not block on serial I/O; a worker thread owns the adapter connection.
