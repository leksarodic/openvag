# ADR-0004: TP 2.0 and ISO-TP timing live in firmware

- Status: Accepted
- Date: 2026-12-08

## Context

The desktop could implement TP 2.0 over a raw CAN API, but USB scheduling jitter (1–20 ms) is
comparable to TP 2.0's T3 (1–10 ms).

## Decision

Implement TP 2.0, ISO-TP and K-line framing in the ESP32 firmware. The desktop sends a diagnostic
payload and receives a reassembled response with a result code.

## Rationale

- Timing-critical ACK and consecutive-frame handling must not depend on the host OS scheduler.
- The firmware can timestamp bus events and enforce bus-off/timeout policy.
- The same desktop code works over USB and TCP simulator by changing the transport.

## Consequences

- More firmware complexity; mitigated by host unit tests that compile the protocol layers without
  ESP-IDF.
- The desktop cannot implement a new transport without a firmware update. Accepted for safety and
  determinism.
