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
