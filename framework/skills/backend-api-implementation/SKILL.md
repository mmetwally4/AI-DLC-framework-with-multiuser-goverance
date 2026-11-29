---
name: backend-api-implementation
description: Implement approved REST and GraphQL API contracts, including BFF endpoints, for the Code stage.
---

# Backend API Implementation

Start from the approved API contract, its security model and the project’s compatibility policy. Keep channel-specific composition in the BFF and domain rules in the component that owns them. Implement authorization at the operation and resource boundaries. Test denied access, invalid input and known dependency failures.

## REST

Match documented routes, methods, media types, response schemas and status codes. Preserve the contract for pagination, error bodies and idempotency. Exercise the actual handler with representative requests and verify requests and responses against the approved OpenAPI contract where tooling is available.

## GraphQL

Match the approved schema, including nullability and mutation inputs. Enforce object and field authorization at the relevant resolver or service boundary. Follow the approved pagination and query-cost rules. Batch repetitive data access where appropriate. Verify the schema and representative operations, including partial errors and unauthorized fields.

Record the contract revision and the checks actually run. Escalate a contract deviation before changing the published interface.
