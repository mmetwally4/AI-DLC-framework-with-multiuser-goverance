# Human-in-the-Loop Policy
Human gates exist where organizational accountability, business context, risk acceptance or authority cannot be delegated.

## Gate model
1. Agent produces reviewable artifact and evidence.
2. Orchestrator validates prerequisite artifacts and deterministic checks.
3. Approval request records subject, required role(s), rationale, evidence links and escalation metadata.
4. Human may Approve, Request Changes, Reject, or Suspend.
5. Decision is stored as evidence and lifecycle state is reevaluated.

## Separation of duties
The producing agent cannot approve its own output. Review agents may recommend PASS/FAIL but cannot impersonate a designated approver.

## Notifications
Adapters may use Control Tower inbox, Teams, email, ALM or ITSM. Delivery is not approval; the approval record is authoritative.


## v0.8 Control Tower approval authority
Human approval must be captured by the governed approval interface, not inferred from an agent asserting approval. Agents request decisions and stop. Control Tower checks project membership and role permissions, records the decision, and asks the Orchestrator to re-evaluate the gate.
