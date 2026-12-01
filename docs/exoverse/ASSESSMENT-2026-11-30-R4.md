# Public research 0.6.8 qualification

PRs #34–40 landed the research evidence wave. The independent assessment
confirmed that merged revision `016169bd1159a6e950e9bd07076b0fd4529f72cb`
matches the reviewed mixed-evidence tree. All 27 tests passed in a disposable
checkout. The wave adds combined Harbor and paired-answer projects, finite
workflow checkpoints, environment discovery, installed-tool diagnostics and
archive integrity checks. The Harbor importer distinguishes missing rewards
from a measured zero.

PR #41 aligned both plugin descriptors and the package metadata at 0.6.8.
The ZIP was built twice from exact public main revision
`588ceebbe8d36d8c4978a726a7db7b6ff8cf7893`. Both builds matched.

- Archive SHA-256 `66214fdba47a21ed87e2970607edbf7648164e1d2f78de3974e470a3dcc43ffe`
- Entries in the archive: 69
- Fresh Claude Code and Codex profiles on macOS each matched all 24 packaged
  plugin files and exercised all eight MCP tools under OS network denial.
  Both made zero model calls and rejected edited papers. Codex calls used
  its native app-server and Claude Code used its registered MCP server.
- Using retained Harbor and paired-answer evidence, a second project
  regenerated the combined draft byte for byte and rejected an edited copy.
  The paper SHA-256 is
  `0d8ee4c9ff46915f7e64909089350aba17d801baf6e6ae5c8f88b1370caa6622`.

Hosted Linux and macOS qualification covers the extracted archive and
paired replay. Native plugin installs for this exact archive were tested
locally on macOS. The unaided researcher trial and live two-agent Portkey
run still need their own evidence. This assessment records qualification
of the archive, with publication handled separately.

[Wave main qualification](https://github.com/rudycelekli/exoverse-research/actions/runs/46577359126)
· [Version PR checks](https://github.com/rudycelekli/exoverse-research/pull/41/checks)
· [Exact main qualification](https://github.com/rudycelekli/exoverse-research/actions/runs/46577583388)
· [Exact main replay](https://github.com/rudycelekli/exoverse-research/actions/runs/46577583517)
