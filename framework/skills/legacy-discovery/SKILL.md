# Legacy Discovery
## Purpose
Extract current-state knowledge without preserving accidental implementation

## When to invoke
Use when this capability is required by an agent, workflow profile, gate, or reviewer.

## Preconditions
- Relevant lifecycle context and governing standards are available.
- Caller identifies subject and expected output.
- Search existing governed artifacts before creating duplicates.

## Procedure
1. Evidence inventory
2. Observed vs inferred behavior
3. Code/data/interface mapping
4. Contradiction log
5. Knowledge gaps
6. Target-neutral business rules

For Strangler Modernization, perform technical impact analysis during stage 03,
Technical Reverse Engineering. For each proposed replacement slice, record the
existing components, upstream and downstream dependencies, consumers, contracts,
data ownership, coexistence constraints, and operational risks. Include evidence,
affected behaviors, open questions, and safe cutover or rollback assumptions in
`ai-dlc/architecture/impact-analysis.md`. Use stage 02 business discovery to
identify affected workflows and stakeholders. Carry confirmed findings into
Requirements and use the impact analysis when selecting HLD migration boundaries.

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
