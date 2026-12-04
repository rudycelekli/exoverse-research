# Exoverse Research frontier-lab status

Updated December 1, 2026. Exoverse Research is an open-source workbench for
turning a research question into a controlled agent comparison and sharing
evidence that another researcher can verify offline.

## Published release

[v0.6.7](https://github.com/rudycelekli/exoverse-research/releases/tag/v0.6.7)
is the latest published version. Public main was at `b6302ba` at this
checkpoint. The frontier-lab changes below are candidate work.

## What works in rehearsal

| Capability | Evidence |
| --- | --- |
| Frozen study and rubric | Task manifests bind Harbor inputs. The comparison changes one agent selection. Linked scoring rejects a replacement rubric when the protocol pins the original. |
| Portable evidence | A recipient project reproduced a Harbor paper from one linked receipt. The receipt reports per-case scores, coverage, paired deltas and explicit unscored results. |
| Real Docker controls | Harbor NOP scored 0 and Oracle scored 1 on a synthetic document-review task in hosted Linux. A separate network namespace replayed both scores. [CI run](https://github.com/rudycelekli/exoverse-research/actions/runs/46697051860/job/142819834227) |
| Judge calibration | Synthetic labels and recorded judgments exercised false passes, false fails, abstentions and tamper rejection. |
| Install and recovery | Fresh Claude Code and Codex profiles verified the combined pre-browser-report candidate offline. In-place upgrade, rollback and reinstall preserved retained evidence. |
| Browser review | The built-in environment runs and replays in a browser. Draft [#54](https://github.com/rudycelekli/exoverse-research/pull/54) adds a standalone HTML report generated after CLI verification. Chrome opened the exact package's report offline and displayed criterion outcomes for five matched pairs. |

PRs [#43](https://github.com/rudycelekli/exoverse-research/pull/43) through
[#53](https://github.com/rudycelekli/exoverse-research/pull/53) are awaiting
merge. The browser report is stacked on #53. Its implementation revision
`0dab1f5` passed all five hosted checks.

## Next

1. Build browser-driven Harbor verification. Let a reviewer select a
   receipt, enter its trusted fingerprint, and see verification results
   and scoring coverage. Reuse the verifier and test valid, altered and
   unscored evidence from a clean offline browser profile.
2. When the merge wave is authorized, check the stacked dependencies,
   qualify the exact ZIP built from public main in fresh Claude Code and
   Codex profiles, and repeat the browser and offline reviewer flows.
3. Run a live comparison on one authorized professional Harbor task once
   the isolated runner and shared provider spend controls are verified.
   For subjective criteria, measure a live judge against held-out expert labels.
4. Run an unaided design-partner trial with one evaluator and one
   independent reviewer. Measure time to first result, hands-on review
   effort, interventions, and whether the reviewer reproduced the scores.
   Snorkel AI is the proposed first partner.

Local engineering, synthetic runs, offline qualification and draft PRs can
advance while the merge, live pilot and partner trial are pending.
