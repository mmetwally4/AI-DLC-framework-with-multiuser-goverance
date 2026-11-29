# ADR Management
## Purpose
Govern architecture-significant decisions

## When to invoke
Use when this capability is required by an agent, workflow profile, gate, or reviewer.

## Preconditions
- Relevant lifecycle context and governing standards are available.
- Caller identifies subject and expected output.
- Search existing governed artifacts before creating duplicates.

## Procedure
1. Search existing ADRs and governing standards
2. Apply significance test
3. Generate viable alternatives where appropriate
4. Record context, decision, rationale, consequences and trace links
5. Manage status and supersession lifecycle
6. Require designated approval; never self-approve

## Output Contract
Record the named decision owner and `ownerType` (`human` or `agent`) in front matter. If the agent owns the proposal, use the actual agent name and `ownerType: agent`. If ownership is assigned to a human, record that person and `ownerType: human`. The reviewer is recorded separately through the approval flow.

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
