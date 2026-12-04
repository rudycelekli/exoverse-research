# Verify a stateful ThinkingBox study

This synthetic cloud-drive study compares two scripted policies against
the real ThinkingBox MCP Session Proxy. It needs no model account. Both
arms write the same review marker. The candidate preserves the original
text, while the baseline writes the marker alone.

## Setup and run

Install the [ThinkingBox runtime](https://github.com/microsoft/thinkingbox)
at revision `ef2546974a286afa3f189dc711d31bc5aa6d1f39` using its documented
Python environment. Start its bundled cloud-drive server locally.

```sh
uv run tb mcp-start --host 127.0.0.1 --port 7111
```

From the Exoverse package, run the study and save the printed fingerprint
separately from the receipt.

```sh
plugins/exoverse/bin/exoverse-plugin thinkingbox run --port 7111 --out thinkingbox.json
```

Exoverse opens a new session per arm, reads the initial files and effect
log, performs one MCP tool call, reads terminal effects, then destroys the
session. The study requires identical starting contents and no prior effects.
The rubric checks the updated report, unrelated files, and the overwrite log.

## Offline review

Stop the proxy. A second reviewer needs Python and the Exoverse package.
Pass the exact trusted fingerprint as `receipt_sha`.

```sh
plugins/exoverse/bin/exoverse-plugin thinkingbox verify thinkingbox.json --sha256 "$receipt_sha"
```

Replay reconstructs the expected file contents and effects from the frozen
task and declared write. It recomputes both scores and rejects modified
results. File metadata timestamps are outside the scoring contract. The
receipt verifies the saved observations and their consistency with the
task. It does not authenticate a producer or start ThinkingBox again.

The qualification used the runtime's bundled synthetic MCP server and
an original Exoverse task. The separate benchmark dataset is unnecessary
for this study. Wider benchmark support and model-backed runs remain
separate milestones.
