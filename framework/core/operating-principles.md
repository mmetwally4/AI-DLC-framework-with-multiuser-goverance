# AI-DLC Core Operating Principles
1. **Intent before implementation.** Every change remains traceable to an explicit business/product outcome.
2. **Clarify before assuming.** Material ambiguity becomes a question, assumption, risk, or human decision.
3. **Evidence over assertion.** Completion requires required artifacts/evidence and passing gates.
4. **Humans own designated decisions.** Agents recommend; they never manufacture human approval.
5. **Deterministic controls are authoritative.** Agents may remediate failures but may not weaken thresholds.
6. **Decisions are explicit.** Architecture/product-significant choices use ADR/PDR governance.
7. **Reuse before reinvention.** Search standards, decisions, patterns, code and reusable assets first.
8. **Least necessary change.** Prefer bounded, reversible changes and deliberate compatibility.
9. **Continuous traceability.** Intent → requirement → decision → design → task → code → evidence → release.
10. **Harness independence.** Kiro, Codex, Copilot or another harness consumes the framework; none owns it.
11. **Security, privacy, resilience, observability and cost are design concerns**, not end-stage checks.
12. **Stop safely.** Insufficient authority/evidence/context/policy returns BLOCKED or NEEDS_HUMAN_DECISION.
