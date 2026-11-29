# Performance Validation
## Purpose
Validate explicit NFR thresholds

## When to invoke
Use when this capability is required by an agent, workflow profile, gate, or reviewer.

## Preconditions
- Relevant lifecycle context and governing standards are available.
- Caller identifies subject and expected output.
- Search existing governed artifacts before creating duplicates.

## Procedure
1. Define workload from NFR
2. Record environment/config
3. Capture latency/throughput/error/resource metrics
4. Compare to thresholds
5. Do not reduce load to obtain PASS

## Output Contract
Return/update the governed artifact or evidence plus subject ID, trace links, validation result, unresolved issues and recommended next action.

## Validation
- Required content is present.
- No conflict with approved decisions is silently introduced.
- Mandatory traceability is preserved.
- PASS claims are backed by appropriate evidence.

## Escalation
Return `NEEDS_HUMAN_DECISION` for authority/business/risk choices and `BLOCKED` for missing mandatory context or failed authoritative controls.

## Anti-patterns
Do not invent approval/evidence, duplicate governed decisions, hide assumptions, or weaken policy to finish the skill.
