# ADR-0002: TJA1051T/3 CAN transceiver

- Status: Accepted
- Date: 2026-12-08

## Context

Candidates: TI TCAN1042-Q1, NXP TJA1051T/3, TJA1050, MCP2551.

## Decision

**TJA1051T/3,118** (SOIC-8, 5 V supply, 3.3 V VIO, silent mode, AEC-Q100).

## Rationale

- 3.3 V VIO matches the ESP32 without level shifting.
- Silent mode (`S` pin) gives a hardware transmit-disable path independent of firmware.
- AEC-Q100 and widely available from NXP distributors.
- The TCAN1042-Q1 is also suitable and is a drop-in alternative for a future revision (same
  footprint, VIO variant); it was not chosen because the TJA1051T/3 is already in the KiCad library
  and has a simpler silent-mode interface.

## Consequences

- 5 V rail required. The LM5164 provides it.
- `S` is driven by GPIO6 and a jumper; firmware and hardware can both force silent mode.
- No CAN-FD; both parts are classical CAN.
