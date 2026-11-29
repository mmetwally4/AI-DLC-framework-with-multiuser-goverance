---
name: architecture-diagrams
description: Create and validate editable draw.io architecture views with clear boundaries and connectors that avoid other connectors and shapes.
---

# Architecture Diagrams

## When to invoke

Use during Architecture / HLD for context, components, integration, deployment, or migration views that aid an architecture decision.

## Procedure

1. Pick one question and one level of detail per view. For modernization, label existing, temporary, and target components and show the migration boundary.
2. Arrange boxes on a grid in flow order. Group related components by boundary and reserve routing lanes before adding edges.
3. Use orthogonal connectors and explicit attachment points. Route around unrelated boxes, container labels, and other connectors. Separate parallel edges and reposition labels that obscure other elements.
4. Reposition components or split dense views into overview and focused pages until the arrows are free of crossings and box intersections. Boundary edges and intentional junctions should be clearly marked.
5. Open or render every page at its intended review size. Check paths, arrowheads, relationship labels, clipping, and readability. Record any validation step that could not be performed.

## Outputs and validation

Save editable `.drawio` files under `ai-dlc/architecture/diagrams/` and link them from the HLD. Include a preview when the available tools can export one. A diagram with unintended crossings, obscured elements, or an unverified layout is pending visual review.

[Draw.io connector routing guide](https://www.drawio.com/docs/manual/connectors/connectors-auto-route/)
