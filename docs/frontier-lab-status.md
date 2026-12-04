# Exoverse Research frontier-lab status

Updated December 4, 2026. Exoverse Research is an open-source workbench for
turning a research question into a controlled agent comparison and sharing
evidence that another researcher can verify offline.

## Published release

[v0.6.7](https://github.com/rudycelekli/exoverse-research/releases/tag/v0.6.7)
is the latest published version. [PR #56](https://github.com/rudycelekli/exoverse-research/pull/56)
merged the frontier-lab wave to public main at
`da4f73af9c32e57f9dbb15c6d36afd75617cf224`.

## What works in rehearsal

| Capability | Evidence |
| --- | --- |
| Frozen study and rubric | Task manifests bind Harbor inputs. The comparison changes one agent selection. Linked scoring rejects a replacement rubric when the protocol pins the original. |
| Portable evidence | A recipient project reproduced a Harbor paper from one linked receipt. The receipt reports per-case scores, coverage, paired deltas and explicit unscored results. |
| Real Docker controls | Harbor NOP scored 0 and Oracle scored 1 on a synthetic document-review task in hosted Linux. A separate network namespace replayed both scores. [CI run](https://github.com/rudycelekli/exoverse-research/actions/runs/46697051860/job/142819834227) |
| Judge calibration | Synthetic labels and recorded judgments exercised false passes, false fails, abstentions and tamper rejection. |
| Install and recovery | Fresh Claude Code and Codex profiles verified the combined pre-browser-report candidate offline. In-place upgrade, rollback and reinstall preserved retained evidence. |
| Browser review | The built-in environment runs and replays in a browser. [#54](https://github.com/rudycelekli/exoverse-research/pull/54) introduced a standalone HTML export. [#55](https://github.com/rudycelekli/exoverse-research/pull/55) added replay from a loopback browser page. Chrome opened the exact package's report offline and displayed criterion outcomes for five matched pairs. |

## Exact main qualification

The 0.6.8 ZIP built from `da4f73a` has SHA-256
`b40a0704ad1923d0f571a3d765bb27e29620f4f380950e82384ef070fbfb20d4`.
Fresh Claude Code and Codex installs matched all 30 plugin files with
networking denied. The package's Harbor browser verifier replayed a valid
five-pair study and a comparison with no matched pairs. It rejected an
edited receipt with a recomputed fingerprint and a foreign-origin request.
The browser page runs against a local Python process.

Independent assessment confirmed that public main has the same source tree
as the reviewed integration revision, which passed all six hosted checks.
The public release remains v0.6.7.

## Next

1. Add hosted browser regression coverage for valid, forged and unscored
   Harbor receipts. Test the generated archive and its loopback interface.
2. Run a live comparison on one authorized professional Harbor task once
   the isolated runner and shared provider spend controls are verified.
   For subjective criteria, measure a live judge against held-out expert labels.
3. Run an unaided design-partner trial with one evaluator and one independent
   reviewer. Measure first result, hands-on effort, interventions and
   independent reproduction. Snorkel AI is the proposed first partner.

Local engineering and offline qualification can proceed independently
of publication, live execution and partner availability.

See the [stateful environment roadmap](stateful-environment-roadmap.md) for
ThinkingBox, TheAgentCompany, AgentLab, and the P1 integration candidates.
