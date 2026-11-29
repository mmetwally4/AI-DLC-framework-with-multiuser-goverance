# PDR Management
## Purpose
Govern significant product/business decisions

## When to invoke
Use when this capability is required by an agent, workflow profile, gate, or reviewer.

## Preconditions
- Relevant lifecycle context and governing standards are available.
- Caller identifies subject and expected output.
- Search existing governed artifacts before creating duplicates.

## Procedure
1. Check materiality and business ownership
2. Search existing PDRs
3. Document alternatives/value/risk
4. Link impacted requirements
5. Request accountable business approval
6. Track supersession

## Output Contract
Record the named decision owner and `ownerType` (`human` or `agent`) in front matter. An agent may own a proposal. A business decision still requires the designated human approval.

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
