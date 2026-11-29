# AI-DLC Framework v0.3

## Purpose
An IDE-independent framework covering 24 stages from Business Intent through Production Deployment. Operations is an explicit hand-off.

## Architecture
`framework/` contains reusable lifecycle definitions, agents, skills, policies and templates. `projects/<project>/ai-dlc/` contains project knowledge: intent, requirements, PDRs, ADRs, design, planning and evidence. The collaborative UI gives lifecycle/governance visibility. IDE adapters such as Kiro project the applicable context into the developer experience.

## Test locally without Git
Run `python server.py`, open `http://127.0.0.1:8765`, then use **New / Initialize Project**. A sandbox is created under `projects/`. No Git repository or cloud service is required. You can later put the same folder under Git.

## Initialize a local folder
`python ai_dlc.py init ./my-project --name "My Project"`

Initialization is idempotent. Re-running it validates/preserves existing project content.

## Decisions
ADRs capture significant architecture decisions; PDRs capture significant product/business decisions. Each record contains a semantic Decision History. Git, when introduced, adds complete technical diffs/commits. Agents may propose/update records but cannot self-approve human decisions.

## IDE model
Developers continue to code/debug/test in their IDE. The central UI handles shared lifecycle state, decisions, governance, visibility and later orchestration. Kiro is the first adapter, not a hard dependency.

## Local server configuration
Edit `config.json` to change the host, port or automatic browser opening. `server.py` and `start.bat` do not contain a port that needs manual synchronization.

## v0.3 Control Tower
Adds lifecycle status, human approvals, notification metadata, ADR/PDR owner/approvers, traceability view, detailed agent/skill registry, light/dark UI and expanded in-app help. Projects initialized from the UI now receive a `.kiro/` adapter projection automatically.


## v0.7 — Guided Start and Local Workspace Synchronization

### Start Here
The Control Tower now includes a Start Here page explaining which project folder to open in Kiro, a copyable bootstrap prompt, expected behavior and anti-patterns.

### Business / solution boundary
The Product Agent and core steering now explicitly distinguish product/business outcomes from implementation choices. PDRs capture significant product choices; ADRs capture architecture-significant implementation choices.

### Local synchronization model
For this local POC, `projects/<id>/ai-dlc/lifecycle/lifecycle-state.json` is the workspace source observed by Control Tower. The server rereads and normalizes it on project requests. The UI automatically refreshes every five seconds and also provides a manual Refresh Project State button.

When an agent marks the current stage `in-review`, Control Tower exposes a pending human gate. `in-review` is intentionally not treated as `completed`.

This is a local filesystem bridge, not the final enterprise orchestration architecture. The target remains agent event/API → Orchestrator validation → authoritative lifecycle transition → Control Tower.


# v0.8 Governance Addendum

## Governed multi-user control
Control Tower now simulates identity, project membership and project-scoped authorization. Human approvals are recorded as first-class approval artifacts and agents are instructed to stop at human gates.

## Lifecycle applicability
The 24 stages are a capability model. Every stage is classified as Required, Not Applicable, Waived, or a runtime progress state. N/A is contextual non-applicability; Waived is an authorized exception and must not be used as a synonym.

## Future identity integration
Production adapters may map Enterprise IdP identities and GitHub users/teams into AI-DLC memberships and roles. Repository permissions remain separate from lifecycle approval authority.
