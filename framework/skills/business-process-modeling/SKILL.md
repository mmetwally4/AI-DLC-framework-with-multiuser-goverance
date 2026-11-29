---
name: business-process-modeling
description: Model business actors and goals with UML use cases and model responsibilities and handoffs with swimlane flows during discovery or Requirements.
---

# Business Process Modeling

Use approved Business Intent and observed discovery evidence. In Business Reverse Engineering, identify the current behavior and its sources. In Requirements, confirm the intended behavior and distinguish proposed changes from observations.

- **UML use-case view.** Draw the business system boundary, actors and their goals. Link each use case to its requirement ID. Write its trigger, preconditions, main outcome, alternate and denied paths, and business rules. Capture who may act on whose record and under what conditions.
- **Swimlane flow.** Use lanes for accountable people, teams, or systems. Show who starts the process, makes each decision, owns each handoff, and closes the work. Label transition conditions, wait states, deadlines, rework, and exception outcomes. Use different views for materially different workflows when they would otherwise obscure responsibilities.
- **Business data.** Identify business entities and the owner and meaning of each material field. Record required, optional, and conditionally required fields by action, validation rules, and who may view or change them. Refer to the canonical model when one is applicable. Leave physical storage design to Detailed Design.

Save editable diagram sources and PNG previews under `ai-dlc/specifications/business/diagrams/`. Link the diagrams and the actor permissions, business data, and process rules from the functional specification. Render each diagram and check that labels and handoffs are readable. Use a relative Markdown image reference for PNG previews.

Ask the business owner specific questions for unresolved behavior. Capture significant decisions as PDRs, and link each decision to the affected use case, rules, and acceptance criteria. Leave unresolved decisions visible for Requirements review.
