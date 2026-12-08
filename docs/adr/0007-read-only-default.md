# ADR-0007: Read-only default and disabled write features

- Status: Accepted
- Date: 2026-12-08

## Context

Diagnostic tools can damage vehicles through coding, adaptations, basic settings and output tests.
The project's first release must be useful but conservative.

## Decision

- Boot in CAN listen-only.
- Require an explicit active-mode action before any transmission.
- Implement identification, DTC read, measuring blocks, recording and reporting.
- DTC clear is implemented but requires a separate typed confirmation.
- Coding write, adaptation write, basic settings and output tests are **disabled at compile time
  and runtime**.
- ECU flashing, immobilizer/key programming and security-access bypass are prohibited.

## Rationale

- A wrong coding byte can disable a module or a safety system.
- Output tests can actuate injectors, fans, pumps or brakes.
- The target vehicle is a daily driver; recovery options are limited.

## Consequences

- The first release is less capable than VCDS. That is deliberate.
- Enabling any write feature requires an ADR, bench tests and a real-vehicle test plan.
