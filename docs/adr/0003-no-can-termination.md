# ADR-0003: No CAN termination on the adapter

- Status: Accepted
- Date: 2026-12-08

## Context

A diagnostic adapter is a stub on an already-terminated 120 Ω CAN bus. Adding a third 120 Ω
termination lowers the bus impedance and can cause communication errors.

## Decision

Do **not** fit a 120 Ω resistor. Provide test points and a clearly marked DNP split-termination
footprint for bench experiments only.

## Rationale

- The vehicle gateway and end ECUs terminate the bus.
- A third termination is a common cause of intermittent faults.
- The adapter must work on both 500 kbit/s diagnostic CAN and, if used, other already-terminated
  networks.

## Consequences

- Bench testing on a bare CAN network requires an external 120 Ω termination; the bench procedure
  documents this.
- The DNP footprint must never be populated in a vehicle.
