# Unit & Component Testing
## Purpose
Produce focused deterministic verification

## When to invoke
Use when this capability is required by an agent, workflow profile, gate, or reviewer.

## Preconditions
- Relevant lifecycle context and governing standards are available.
- Caller identifies subject and expected output.
- Search existing governed artifacts before creating duplicates.

## Procedure
1. Derive tests from behavior/acceptance criteria
2. Happy/error/boundary cases
3. Avoid implementation-only assertions
4. Stable deterministic tests
5. Record results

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
