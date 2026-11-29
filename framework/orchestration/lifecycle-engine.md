# Lifecycle Engine
States: NOT_STARTED, READY, IN_PROGRESS, READY_FOR_REVIEW, BLOCKED, COMPLETED, SKIPPED_BY_POLICY, FAILED. COMPLETED requires its gate to PASS. SKIPPED_BY_POLICY requires explicit profile/policy basis and rationale. Reevaluate on artifact/evidence/approval/policy/agent-result changes.


## Human decision authority
An approval click does not directly force a state change. Record the authorized decision, then re-evaluate the gate. Transition only when all mandatory conditions are satisfied.
