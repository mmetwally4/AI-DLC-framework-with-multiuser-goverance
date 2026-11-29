---
name: ui-design
description: Design application screens and states using approved project branding, accessibility requirements, and reusable UI components.
---

# UI Design

## When to invoke

Use during Detailed Design when a feature changes a user-facing interface.

## Inputs

Use approved functional requirements, target users, existing screens, accessibility requirements, and the project baseline at `ai-dlc/design/ui/branding.md`. Discover applicability and source metadata through `ai-dlc/design/ui/context.json` when present. Reference the registered source IDs and distinguish explicit rules from interpretations awaiting confirmation. When a project has a design system, reference its version and use its components and tokens. Record missing context and material conflicts for the appropriate owner before treating a constraint as decided.

## Procedure

1. Map user tasks and acceptance criteria to screens and interactions.
2. Define responsive behavior, navigation, keyboard order, and applicable loading, empty, error, and success states.
3. Apply semantic color tokens for background, surface, text, primary actions, focus, and status. Check contrast against the applicable project accessibility standard. Include text or icons where color alone would convey meaning.
4. Reuse existing components and approved fonts, logos, and assets. Document any proposed variation for review.
5. Specify enough detail to build and verify the design. Include mockups when they help resolve a design decision.

## Outputs and validation

Write the screen and interaction specification under `ai-dlc/design/ui/` and link it from `ai-dlc/design/design.md`. Link designs to requirement IDs and the branding guide. Check the main flow and relevant states at the target viewport sizes. Record measured accessibility results and outstanding decisions.

If no guide exists, use `ai-dlc/framework-guidance/templates/ui-branding-template.md` to capture project-approved branding in `ai-dlc/design/ui/branding.md`.
