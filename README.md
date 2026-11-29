# AI-DLC Framework — Governed Multi-User AI-DLC

This version upgrades the structural POC into a substantially specified framework core.

## Included
- 12 domain agents with mission, responsibilities, context, workflow, decision/escalation rules, quality bar and completion protocol.
- 32 reusable skills, including business process modeling, UI and diagram design, and specialized implementation during Code.
- Core operating principles, common agent contract, human-in-the-loop, traceability, evidence and context policies.
- 6 workflow profiles: enterprise feature, small feature, bug fix, modernization/rebuild, strangler modernization and POC/experiment.
- Rich ADR/PDR templates.
- Kiro projection of core steering, agents and skills.
- Existing Control Tower with light/dark UI, approvals, decisions and traceability views.

## Test locally
1. Run `start.bat`.
2. Initialize a project in the Control Tower.
3. Open `projects/<project-id>` in Kiro.
4. Ask: `Read .kiro/steering/ai-dlc-core.md and the relevant AI-DLC agents/skills. Start the Business Intent stage for a Contacts Management application. Do not jump to implementation.`

Prototype limitation: live Kiro↔Control Tower synchronization, executable gate engine, RBAC and real notification adapters are not implemented yet.

## Built-in documentation
The Help & Framework Guide now documents the framework architecture, structure, core policies, workflow profiles, agents, skills, project artifacts, ADR/PDR governance, human approvals, traceability/evidence, Control Tower/IDE split, initialization, an end-to-end example and prototype-to-enterprise evolution with diagrams.

## External workspaces

Run Control Tower on loopback. In **New Project**, leave the parent folder blank to use the framework's default, or enter an existing absolute parent path outside the framework. Control Tower creates a project subfolder there.

Use **Import Project** with an existing workspace that contains `ai-dlc/lifecycle/lifecycle-state.json`. Import registers the folder in place and displays its lifecycle history. In **Project Settings**, **Start Re-review** opens a new Business Intent review while retaining the imported documents and approval history.

**Update Framework Files** refreshes the selected IDE adapter for v0.8.0, v0.8.1, v0.8.2, v0.9.0, v0.10.0, and v0.10.1 workspaces. Existing generated files are backed up under `.ai-dlc-upgrade-*` in the workspace. Use **Remove from Control Tower** to unregister an external workspace and retain its files.

## v0.9.0 release

At Code, select implementation skills per component from the approved Detailed Design. The Backend API skill covers REST and GraphQL, and separate skills cover event-driven, mobile, web, and desktop components. The Control Tower Help guide explains when to apply them. The release includes the existing workspace import and review, design context, architecture and design gates, individual ADR reviews, planning holds, and traceability capabilities.

## Enterprise Foundations

A Platform Administrator publishes versioned Markdown standards from **Policies & Guardrails → Enterprise Foundations**. A Project Administrator pins applicable versions in **Project Settings → Applicable Enterprise Standards**. Publishing a new version keeps older pins intact. A Platform Administrator is required to replace a mandatory pin.

The project manifest is `ai-dlc/standards/enterprise.json`. All supported IDE adapters project the framework policy library and shared discovery instructions. Mandatory pins name the stages that require evidence. At those stages, agents provide a versioned Markdown evidence record according to the common agent contract. Existing completed stages keep their history. The gate checks document integrity and evidence presence. Reviewers and configured tools evaluate the content of the standard.

## Modernization impact and design

To opt in to Phase 1 UI/UX Design Context, open **Project Settings → Open Design Context** and enable it. Control Tower prepares `ai-dlc/design/ui/branding.md` if no baseline exists. Register workspace-relative sources or HTTPS references without embedded credentials, query parameters, or fragments. The source index records scope, version, provenance, and availability. Readable local Markdown can be normalized manually. External and binary sources are recorded as references.

The shared discovery entry point is `ai-dlc/design/ui/context.json`. Keep optional structured tokens in `ai-dlc/design/ui/design-tokens.json`. The enterprise scope records the provenance of a source. The central enterprise catalog, pinned approvals, and baseline-specific review status are planned for a later phase.

In Strangler Modernization, stage 02 identifies affected business workflows and stakeholders. Stage 03, Technical Reverse Engineering, records technical impacts and dependencies in `ai-dlc/architecture/impact-analysis.md`. Requirements and Architecture / HLD use that analysis when defining scope and migration boundaries.

For a project with a UI, copy `ai-dlc/framework-guidance/templates/ui-branding-template.md` to `ai-dlc/design/ui/branding.md` and fill in the approved colors, typography, and assets. The UI Design skill uses that guide. Architecture / HLD uses Architecture Diagrams to create editable draw.io views. Detailed Design uses Detailed Design Diagrams for sequence, class, or ER views as needed.

## v0.7
First-class orchestration layer; enterprise policy library; Policies & Guardrails Control Tower page; persistent Orchestrator presentation on Lifecycle; retry, rollback, security, quality and post-deployment handoff policies.


## v0.7 — Guided Start and Local Workspace Synchronization

### Start Here
The Control Tower now includes a Start Here page explaining which project folder to open in Kiro, a copyable bootstrap prompt, expected behavior and anti-patterns.

### Business / solution boundary
The Product Agent and core steering now explicitly distinguish product/business outcomes from implementation choices. PDRs capture significant product choices; ADRs capture architecture-significant implementation choices.

### Local synchronization model
For this local POC, `projects/<id>/ai-dlc/lifecycle/lifecycle-state.json` is the workspace source observed by Control Tower. The server rereads and normalizes it on project requests. The UI automatically refreshes every five seconds and also provides a manual Refresh Project State button.

When an agent marks the current stage `in-review`, Control Tower exposes a pending human gate. `in-review` is intentionally not treated as `completed`.

This is a local filesystem bridge, not the final enterprise orchestration architecture. The target remains agent event/API → Orchestrator validation → authoritative lifecycle transition → Control Tower.


## v0.8 additions
- Local simulated sign-in and editable test users
- Global and project-scoped RBAC
- Project membership and access filtering
- Control Tower human approval decisions with APR records
- Orchestrator-governed lifecycle transition after approval
- Lifecycle applicability: Required / N/A / Waived semantics
- Greenfield workflow defaults reverse-engineering stages to N/A
- Audit log, project reset and project deletion
- Fraud Case Management demonstration guide
- Documented future Enterprise IdP / GitHub identity mapping boundary

### Demo identities
Use **Platform Admin** to edit simulated users and roles. Use **Mohammad** as the default Product Owner / project creator. New projects also assign Alice (Architect), Bob (Security Architect), Carol (Developer), and David (Release Manager) for easy role-switch demonstrations.


## VS Code + GitHub Copilot edition (v0.8 adapter extension)

In Control Tower, select **VS Code + GitHub Copilot** when creating a project. Open `projects/<project-id>/` in VS Code and follow `VSCODE-COPILOT-START.md`. Alternatively run:

```bash
python ai_dlc.py init ./my-project --ide vscode-copilot
```

The adapter projects framework agent contracts into `.github/agents/`, skills into `.github/skills/`, shared instructions into `.github/copilot-instructions.md`, and a startup prompt into `.github/prompts/`. The original Kiro adapter remains available; choose `both` to generate both.

**Important:** This is a project scaffolding/instructions adapter, not a fully automated Copilot orchestration integration. It preserves the v0.8 prototype's local state, RBAC, approval and synchronization limitations. Test with your installed VS Code/Copilot extension version.


## VS Code + OpenAI Codex adapter

Choose **VS Code + OpenAI Codex** in the Control Tower project creation form, or use:

```bash
python ai_dlc.py init ./my-codex-project --ide vscode-codex
```

Open the generated project in VS Code with the official Codex extension. Read `VSCODE-CODEX-START.md`. The adapter creates `AGENTS.md`, `.agents/skills/`, and `ai-dlc/framework-guidance/`. For both VS Code assistants choose `vscode-both`; for Kiro plus both assistants choose `all`. The adapter does not implement automated Codex-to-Control-Tower synchronization.

## VS Code + Claude adapter

Choose **VS Code + Claude** when creating a project in Control Tower, or run:

```bash
python ai_dlc.py init ./my-claude-project --ide vscode-claude
```

Open the generated folder in VS Code with Anthropic's Claude Code extension. Follow `VSCODE-CLAUDE-START.md`. The adapter supplies `CLAUDE.md`, project skills under `.claude/skills/`, and shared AI-DLC policy guidance. Human approvals go through Control Tower.
