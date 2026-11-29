# Identity & Authorization

AI-DLC separates four concerns:
1. **Authentication** — who are you?
2. **Project membership** — which projects may you access?
3. **Authorization** — which lifecycle actions may you perform in that project?
4. **Governance policy** — under which conditions may an authorized action progress the lifecycle?

## v0.8 Local Identity Simulation
The local POC uses editable simulated users and project-scoped roles. It is intentionally not production authentication.

## Production target
Enterprise IdP and GitHub users/teams can feed identity mapping, while AI-DLC remains authoritative for project governance roles. GitHub repository administration does not automatically grant AI-DLC security, architecture or release approval authority.
