# Approval Authority

Agents may prepare artifacts and request review but cannot authoritatively record human approval. In v0.8, governed human decisions are made through Control Tower.

Decision flow: Agent -> ready for review -> Orchestrator gate -> Control Tower approval request -> authorized human decision -> approval record -> Orchestrator gate re-evaluation -> lifecycle transition.

The human supplies the decision; the Orchestrator determines whether all conditions permit progression.
