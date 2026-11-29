# AI-DLC v0.8.1 — Codex pilot enhancements

## Changes
- Start Here instructions explicitly cover VS Code + Codex, Copilot and Kiro; multiline formatting fixed.
- Requirements functional specifications under `ai-dlc/specifications/functional/` appear in Human Approvals review.
- Requirements approval requires the Product Owner role and a functional specification file.
- Review decisions record SHA-256 digests of the reviewed artifacts and reject stale review submissions.
- Traceability page shows agent-authored JSON activity records from `ai-dlc/evidence/agent-activity/` and authoritative Control Tower approval records.
- Workspace file updates cannot mark human-gated stages completed without a Control Tower decision.

## How to retest
1. Extract and start `start.bat`; create a fresh **VS Code + OpenAI Codex** project.
2. Copy the revised Start Here prompt into Codex with the project root open.
3. Complete Business Intent, mark it `in-review` and approve in Control Tower as Product Owner.
4. Have Codex write `ai-dlc/specifications/functional/functional-specification.md`, mark Requirements `in-review` and stop.
5. Refresh Control Tower > Human Approvals; inspect the actual specification and approve/request changes.
6. Inspect Control Tower > Traceability for approval and any agent-authored activity records.

## Limits
- Activity records are self-reported by the IDE agent; there is no verified live Codex chat/session capture, and no automatic VS Code API integration.
- This is a local sandbox with simulated identity, not production-grade authentication or immutable audit storage.
- File digests bind the approval to the content reviewed at decision time, but this demo does not yet automatically revoke an approval if files change later.
- Approval is stage-scoped and does not implement independent deterministic prerequisite evaluation for every lifecycle stage.
