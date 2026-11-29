# Retry & Remediation Policy
Default: max 3 automated remediation attempts; max 2 unchanged identical failures; no threshold weakening; no test removal to obtain PASS; security suppression requires approved waiver where permitted. Exhaustion => BLOCKED + human review.

## Local Code and test transitions

At Code, record implementation evidence and a local smoke-test handoff at
`ai-dlc/evidence/code/smoke-test.md`. Include the implementation revision, how
to start the feature locally, the main behavior to exercise, and expected results
linked to approved design. Report Code as `in-review` and stop. A Developer
checks the running feature and records what they verified in Control Tower.
Approval advances to Unit / Component Test when applicable. Code Review remains
a separate source review. Repeat the smoke test and human review after a repair
returns the project to Code.

For `unit-component-test` and `integration-contract-test`, run the planned tests using
the IDE or test runner. Write the result to
`ai-dlc/evidence/testing/<stage-id>-result.json`. Use the current
`testRuns[stageId].attempt` from lifecycle state (default 1), the actual command and
its integer exit code. Include a stable failure signature for a failed run and
retain the runner output as evidence. For example:

```json
{
  "attempt": 1,
  "command": "python -m unittest discover -s tests",
  "exitCode": 1,
  "failureSignature": "test_order_total: expected 42, got 40"
}
```

Store supporting output for that same run under
`ai-dlc/evidence/testing/<stage-id>/attempt-0001/`, replacing `0001` with the
current attempt padded to at least four digits. Use text logs or a test report
such as JUnit XML. Omit credentials and sensitive data from the evidence. When
Control Tower consumes a valid result, it snapshots the report as
`recorded-result.json` in that attempt folder. Keep each attempt's supporting
files there so the Stage Documents view can show the result and evidence
together, including earlier failed attempts.

Refresh Control Tower and reread lifecycle state before continuing. A passing
result advances without human approval. A failed run returns to Code while the
repair budget allows. Diagnose the failure and make a scoped fix, then follow
the lifecycle back to the failing test. Intervening applicable stages must run
again because they evaluated an earlier implementation. Control Tower interprets
the result file and selects the next stage. The IDE agent performs the work.

When the budget is exhausted, a Project Administrator can request a fresh run
from Control Tower. Escalate missing environments or external dependencies
instead of inventing results.
