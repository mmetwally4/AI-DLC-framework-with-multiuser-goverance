---
name: detailed-design-diagrams
description: Choose and create UML sequence and class diagrams or ER diagrams when they clarify detailed design.
---

# Detailed Design Diagrams

## Choose the view

| Design question | Diagram |
|---|---|
| How do participants interact in a particular scenario? | UML sequence |
| What are the important types, responsibilities, and relationships? | UML class |
| How are persistent data entities related and constrained? | ER |

Use the views needed for the design and reuse any existing governed diagram that already answers the question.

## Procedure

1. Trace each view to requirements, contracts, or design decisions. Use the same names and identifiers as the approved design.
2. In a sequence view, show message direction and ordering. Include error, retry, or alternative paths where they affect the design.
3. In a class view, show meaningful associations, ownership, and multiplicity. Omit implementation detail that obscures the design.
4. In an ER view, show keys, relationship cardinality and optionality, and material constraints. Check against the project's canonical data model when one applies.
5. Use the project's diagram format, such as draw.io or an existing text-diagram tool. Verify rendered layout and label clarity. Apply the Architecture Diagrams skill's connector checks where relevant.

## Outputs and validation

Save editable diagram sources under `ai-dlc/design/diagrams/` and link them from `ai-dlc/design/design.md` and the relevant contracts. Validate each view against its source design. Record unavailable rendering or unresolved discrepancies for review.
