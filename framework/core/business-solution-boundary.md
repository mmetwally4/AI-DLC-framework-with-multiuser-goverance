# Business-to-Solution Boundary

## Purpose
Prevent premature solutioning during Business Intent and Product Decision work.

## Rule
Capture the required outcome, capability, constraint and accountable product decision at the earliest stage. Defer implementation mechanisms to the lifecycle responsibility that owns them.

| Question | Business/Product | Requirements | Architecture/Design |
|---|---|---|---|
| Who uses it and why? | Own | Refine | Consume |
| Private vs shared data? | Decide product behavior | Specify access rules | Design enforcement |
| Must data survive sessions/devices? | State outcome | Specify behavior/NFR | Select persistence |
| Must users authenticate? | State business/access need | Specify auth requirements | Select identity mechanism |
| AWS/Azure/GCP? | Only if imposed constraint | Record constraint | Select/justify |
| PostgreSQL/DynamoDB/etc.? | No | Define data needs | Select/justify |
| React/.NET/Python? | No | Only imposed constraint | Select/justify |

PDRs govern product/business choices. ADRs govern architecture-significant implementation choices.
