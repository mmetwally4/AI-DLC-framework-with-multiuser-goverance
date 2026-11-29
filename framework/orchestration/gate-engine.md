# Gate Engine
Deterministically evaluates artifact existence, evidence PASS/freshness, traceability, approvals, thresholds, exceptions and retry budget. Results: PASS, BLOCKED, FAILED, NEEDS_HUMAN_DECISION. Agents may explain/remediate but do not calculate away authoritative failures.

## Build and SAST connector prerequisites

Control Tower stores connector bindings per project and per delivery stage (12–24). Each binding identifies its transport, provider, API base URL or MCP server identifier, target, trigger operation, result operation, credential reference, and responsible owner. Build & Artifact and SAST & Code Quality require connector results by default. Project administrators can require a connector result for other delivery stages. Previously completed stages retain their lifecycle status. A workspace status report cannot satisfy a required connector gate.

The current implementation stores and validates configuration. A connected runner still needs to trigger the operation, correlate its run ID with the project and source revision or artifact digest, and return a verified result. A configured stage remains blocked until there is an authoritative completion path.

## Connector failure handling design

- Retry transient failures within the configured stage budget. Compare normalized failures by operation, error code, and stable reason.
- Stop after the second identical failure or immediately for a blocking condition such as access denied, missing credentials, or invalid configuration. Show the owner, failed operation, diagnostic reference, and sanitized error in Control Tower.
- Send optional notifications through a configured service. Notify once per blocked incident and link to the stage. Include no credentials or sensitive logs.
- For a code defect, reopen Code and supersede affected downstream evidence. If the defect exposes a coverage gap, reopen Delivery Planning for review of the revised test cases before returning to Code. A repair to credentials or infrastructure can rerun the affected stage directly.
