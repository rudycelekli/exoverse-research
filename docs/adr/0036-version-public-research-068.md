# 0036. Version the expanded research archive as 0.6.8

## Context

The public research archive now contains mixed Harbor and paired-answer
projects, finite workflow checkpoints and an environment inventory.
The published 0.6.7 archive must remain reproducible and identifiable.

## Decision

Move the archive manifest, both plugin descriptors and the Claude Code
marketplace to 0.6.8 together. Point install instructions at the latest published release.
Keep build and qualification evidence tied to the exact source commit.

## Alternatives

Reusing the earlier version can leave clients on cached code and would
make two different archives appear to be the same release.

## Consequences

Both clients install 0.6.8 in version-specific caches. The latest release
link continues to resolve to the published archive during qualification.

## Validation

Build twice from the same commit and compare bytes. Exercise fresh Claude
Code and Codex profiles against the ZIP and replay the paired study.
