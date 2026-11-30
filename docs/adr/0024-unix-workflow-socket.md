# ADR 0024 — Carry native action requests over a mounted Unix socket

## Context

A native agent in a Docker network namespace needs local HTTP. The
gateway must remain reachable without connecting that agent to an
external network.

## Decision

Allow the existing authenticated listener to bind a Unix socket instead
of TCP. Add a client-side loopback relay that forwards bounded POSTs and
native turn credentials to that single configured socket. The gateway
listener still owns token checks and the bridge still owns request limits.

## Alternatives

A regular Docker network would require separate controls to prevent an
agent from bypassing its gateway. Direct Unix HTTP is unavailable as a
native CLI provider URL.

## Consequences

The coordinator must provision a private directory for each arm in a live
run, with only that arm's socket and local token available to the client.
Use Docker network isolation separately. The socket relay retains bounded
responses and uses socket idle timeouts.

## Validation

Unit tests exercised Unix HTTP and loopback relay. A separate Docker
fixture used two client containers with networking disabled and a synthetic
sidecar on a shared scratch volume. Both clients reached the authenticated
gateway across the Unix socket and direct IPv4 connects failed. Invalid
credentials and duplicate turns were refused. Two mocked upstream requests
exhausted the fixture's shared ledger ceiling. Offline verification checked
the retained receipt and its fingerprint. The fixture used HTTP test clients,
with no provider traffic or native CLI execution in Docker.

A subsequent Linux arm64 run exercised the real Claude Code 2.1.322 and
Codex 0.167.0-alpha.3.2 binaries, extracted from integrity-checked registry
archives. Each used a separate network-disabled container with its own
socket mount. Both returned the expected action for the same synthetic
observation and each direct IPv4 connection failed as unreachable. The
sidecar enforced the 32-token fixture limit on each tool-free request,
committed two 100-dollar fixture holds, and refused a third hold.
A separate offline process verified the retained receipt fingerprint,
arm outcomes and budget invariants. This qualifies the native socket and
reservation path with a mocked upstream. The run made zero provider calls.
