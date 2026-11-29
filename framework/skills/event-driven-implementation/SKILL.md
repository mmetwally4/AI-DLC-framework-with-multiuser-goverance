---
name: event-driven-implementation
description: Implement producers and consumers against approved asynchronous contracts during Code.
---

# Event-Driven Implementation

Use the approved event schema, version and delivery guarantees. Preserve correlation, causation and identity fields. Decide with the design owner where events become durable and how processing is acknowledged. When a state change and event publication must agree, follow the approved transaction or outbox design.

Apply the contract for duplicate delivery, reordering, retryable versus permanent failures, and replay. Keep retries bounded and preserve evidence for failed messages. Exercise the producer and consumer against representative payloads and verify duplicate processing, compatibility, and failure recovery where applicable.
