# 0032. Check plugin versions at archive build time

## Context

Claude Code and Codex cache the plugin under its declared version. The ZIP
manifest also declares a version. A partial release bump can therefore produce
a checksummed archive that either host installs under an unexpected version.

## Decision

Check the packaged Claude Code plugin, Codex plugin, and Claude Code
marketplace versions against the package manifest before writing the archive.
Codex marketplace entries have no version field. Read the exact bytes that
the build will ship, so a dirty checkout cannot change the check.

## Alternatives

A source lint would catch common editing mistakes. Validating archive entries
also covers the allowlisted path mapping and the exact Git revision selected
for packaging.

## Consequences

All version declarations must move together. Previously consistent archives
retain their byte output. This check runs during the existing cross-platform
qualification workflow. Host install and study replay remain separate checks.

## Validation

Two builds from the same consistent revision must be byte-identical. A test
revision with only the Codex plugin version changed must fail before creating
the archive.

The qualification workflow also extracts both archives into separate
directories, runs the packaged CLI, and compares the reproduced study and
paper byte for byte.
