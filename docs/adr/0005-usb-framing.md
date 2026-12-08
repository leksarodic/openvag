# ADR-0005: COBS-framed binary USB protocol

- Status: Accepted
- Date: 2026-12-08

## Context

Alternatives: newline-delimited JSON, protobuf, COBS+CRC binary, SLIP.

## Decision

COBS-framed binary with a fixed header, sequence number and CRC32.

## Rationale

- COBS removes the need for escaping and is trivial to implement in C and Python.
- Fixed header keeps parsing deterministic and bounded.
- CRC32 detects corruption; USB CDC already has CRC at the USB level, but framing errors and
  firmware bugs still occur.
- JSON is readable but larger, slower and harder to validate on a microcontroller.
- Protobuf adds a code-generation dependency and is overkill for a small command set.

## Consequences

- A protocol document and shared test vectors are required. See `docs/protocol-architecture.md`.
- Debug logs are kept off this channel (UART0).
