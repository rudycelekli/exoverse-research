# Stateful agent environments

Exoverse will use the existing frozen protocol and offline evidence workflow
to compare agents across stateful tool, browser and desktop environments.
These are integration candidates. Each starts with one reproducible task.

| Priority | Project | Research use | First integration check |
| --- | --- | --- | --- |
| P0 | [ThinkingBox data](https://github.com/microsoft/thinkingbox-data/blob/main/README.md) and [runtime](https://github.com/microsoft/thinkingbox) | Stateful enterprise MCP environments | Freeze a synthetic scenario and its starting records, reset both arms independently, and check terminal backend state and side effects. |
| P0 | [TheAgentCompany](https://github.com/TheAgentCompany/TheAgentCompany) | Simulated software company workflows | Run one document or project-coordination task and retain the native evaluator result and terminal artifact. |
| P0 | [AgentLab](https://github.com/ServiceNow/AgentLab) | Reproducible web-agent experiments | Import one browser run with benchmark version, task ID, terminal status and native result. Verify the receipt offline. |
| P1 | [Arga Labs](https://www.argalabs.com/) | Commercial service twins | Verify sandbox reset and export capabilities with approved synthetic records before connecting a provider. |
| P1 | [ArgaBench](https://github.com/ArgaLabs/arga-twins-benchmark) | Multi-application evaluation | Replay one multi-app case and index the final state evidence by application. |
| P1 | [AppWorld](https://github.com/StonyBrookNLP/appworld) | Stateful application API interactions | Reproduce one task from the same starting database and compare terminal evaluator receipts. |
| P1 | [WebArena](https://github.com/web-arena-x/webarena) | Self-hosted web environments | Run one benign workflow against an isolated snapshot and confirm the reset after a state change. |
| P1 | [OSWorld](https://github.com/xlang-ai/OSWorld) | Desktop computer-use evaluation | Pin the VM image and task definition, then verify the resulting artifact and evaluator receipt. |
| P1 | [AgentDojo](https://github.com/ethz-spylab/agentdojo) | Defensive evaluation of agent behavior with untrusted tool content | Check benign task completion and policy adherence using synthetic records and calculate separate utility and policy results. |

## First P0 implementation

Start with ThinkingBox. The upstream split between [scenario data and MCP
servers](https://github.com/microsoft/thinkingbox-data) and the
[runtime](https://github.com/microsoft/thinkingbox) fits Exoverse's existing
separation between task identity, execution and evidence review. Keep the
upstream runtime responsible for evaluating scenario assertions.

1. Pin the runtime and benchmark revisions and select a synthetic task
   with executable terminal-state checks. Record licensing and any
   redistribution restrictions before bundling upstream files.
2. Pin the scenario, initial records, tool definitions, evaluator and
   exact configurations. Declare the single difference between arms.
3. Reset a clean session per arm. Record a model-free control where
   available, terminal state, evaluator output and the trace fingerprint.
   Preserve failures as unscored and record the reason.
4. Recompute the evidence summary offline from exported receipts. Check
   that an altered receipt is rejected and that the second arm cannot
   inherit state from the first. Keep raw traces local by default.
5. Repeat the same study with multiple trials per arm before making any
   reliability claims. Record coverage, per-criterion outcomes and
   differences within matched pairs.

TheAgentCompany exercises a second style of stateful workflow. AgentLab
exercises the browser execution boundary. Each gets a single-task proof
before broad coverage or out-of-box support is claimed.
