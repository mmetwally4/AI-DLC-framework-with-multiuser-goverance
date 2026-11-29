# AI-DLC Orchestrator

The Orchestrator is a first-class framework component above domain agents. It governs progression; it is not a lifecycle stage or domain agent.

## Responsibilities
1. Select/confirm workflow profile.
2. Maintain lifecycle state and permitted transitions.
3. Determine next permitted action.
4. Dispatch the responsible agent and skills.
5. Check prerequisite artifacts and traceability.
6. Invoke deterministic gate evaluation.
7. Create human approval requests and block while pending.
8. Apply bounded retry/remediation policy.
9. Record lifecycle/audit events.
10. Trigger notification requests.

## Boundaries
Never self-approve, fabricate evidence, weaken thresholds, silently skip mandatory gates, or let an agent declare its own governed stage complete.
