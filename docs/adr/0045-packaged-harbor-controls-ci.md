# 0045 Qualify packaged Harbor controls on Linux Docker

## Context

Mocked tests exercise orchestration. They cannot prove that packaged runner
commands and the resulting native Harbor receipts agree.

## Decision

Run a synthetic document review through Harbor 0.25.0 and Docker from the
exact archive. Replay both control results in a separate network namespace.

## Alternatives

Desktop-only qualification depends on local Docker availability. Mocked
tests cannot measure real container behavior.

## Consequences

The check provisions dependencies and an image on hosted Linux. It uses
zero model calls. Live model-backed agents require separate qualification.

## Validation

The job requires a measured zero for NOP, a measured one for Oracle, and
successful independent bundle replay.
