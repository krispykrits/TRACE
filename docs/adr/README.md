# Decision history

These records describe decisions at the time they were made. See the [current architecture](../architecture.md) and [delivery plan](../planning/capstone-project-plan.md) for implementation and sequencing. The operator CLI was retired in [PR #104](https://github.com/krispykrits/TRACE/pull/104). Azure superseded AWS. The [Container Apps design](../architecture.md#azure-hosting) supersedes the AKS hosting choice in ADR 0015. The earlier deployment evidence remains historical. PostgreSQL now serves both hosted and offline runs.

The links preserve the [original decision records](https://github.com/krispykrits/TRACE/tree/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr) at the last revision before consolidation. The two decisions referenced directly by evaluation inputs remain alongside this index.

| Decision | Subject |
| --- | --- |
| [0001](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0001-repository-runtime-and-local-tooling.md) | Repository, runtime and local tooling |
| [0004](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0004-synchronous-synthetic-order-workflow.md) | Synchronous in-process Order–Payment synthetic workflow |
| [0005](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0005-sqlite-local-postgresql-rds-cloud.md) | SQLite for Local MVP and PostgreSQL on RDS for Cloud MVP |
| [0006](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0006-pgvector-cloud-retrieval-storage.md) | pgvector on PostgreSQL for cloud retrieval storage |
| [0007](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0007-synthetic-evidence-identity-and-isolation.md) | Stable synthetic evidence identity and evaluator isolation |
| [0008](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0008-local-corpus-generations-and-source-policy.md) | Local corpus generations and current source policy |
| [0009](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0009-local-exact-knowledge-retrieval.md) | Pinned local embedding and exact knowledge retrieval |
| [0010](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0010-capability-packages-and-adapter-boundaries.md) | Capability packages and explicit adapter composition |
| [0011](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0011-read-only-tool-execution.md) | Read-only tools with bounded local worker execution |
| [0012](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0012-model-provider-contract-and-bounded-call.md) | Model provider, Azure connector and deterministic admission |
| [0013](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0013-assessment-validation-and-support-review.md) | Assessment validation and independent support review |
| [0014](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0014-durable-investigation-budgets.md) | Durable shared investigation budgets |
| [0015](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0015-azure-aks-cloud-deployment.md) | Azure, containers and AKS for the Cloud MVP |
| [0016](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0016-bounded-investigation-and-private-publication.md) | Bounded investigation and private publication |
| [0017](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0017-dotnet-testbed-and-json-first-evidence.md) | .NET monitored testbed and JSON-first evidence ingestion |
| [0018](0018-flexible-ml-and-ranked-response-options.md) | Flexible ML selection and ranked incident-response options |
| [0019](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0019-local-cli-and-saved-report-access.md) | Local CLI and current-authority saved report access |
| [0020](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0020-investigator-evaluation-and-artifact-isolation.md) | Actual investigator evaluation and isolated saved artifacts |
| [0021](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/adr/0021-interactive-platform-and-repository-boundaries.md) | Interactive platform and repository boundaries |
| [0022](0022-sprint-06-readiness-and-sprint-07-diagnostics.md) | Separate S6 local readiness from S7 diagnostic acceptance |

The [original charter](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/charter.md), [planning records](https://github.com/krispykrits/TRACE/tree/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/planning), [migration inventory](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/planning/s7-file-inventory.md) and [previous architecture guides](https://github.com/krispykrits/TRACE/tree/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/architecture) are retained at that revision. External archival work remains tracked by [#89](https://github.com/krispykrits/TRACE/issues/89) and [#98](https://github.com/krispykrits/TRACE/issues/98).
