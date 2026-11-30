# 0026. Identify the Exoverse Portkey client

## Context

The gateway returned Cloudflare error 1010 to authenticated read-only catalog
requests using the default Python client identity. Both approved catalog routes
returned HTTP 200 JSON with a descriptive Exoverse application identity.

## Decision

Send the Exoverse Research application name and version on both fixed Portkey
routes. Keep the same transport, route validation, and shared budget reservation
before a request is sent.

## Alternatives

An environment setting could supply the header, but this application identity
is the same across installations and requires no local configuration.

## Consequences

Gateway operators can identify this client. A successful catalog response
establishes read access. Inference and billing require separate verification.

## Validation

The shared-budget transport test checks the exact application identity on both
routes and checks that a request exceeding the cap never reaches the transport.
The catalog checks sent no inference.
