# TRACE architecture

TRACE runs one Python application as an HTTP API and a persistent worker. Both use the same image and separate workload identities. PostgreSQL owns the queue, evidence, attempts, model reservations and saved reports. The [platform repository](https://github.com/krispykrits/trace-platform) owns Azure resources, Kubernetes manifests and release workflows.

## From request to report

1. The [API](api.md) validates an Entra token and looks up the caller's current database grant. A transaction associates the submission key and request with an investigation ID. The API returns immediately.
2. The [worker](../src/trace_app/investigation/worker.py) claims a queued job with a lease. A concurrent worker skips locked jobs. An expired running attempt ends as `outcome_unknown` to avoid repeating a possible paid call.
3. The [hosted processor](../src/trace_app/adapters/hosted.py) verifies the submitting identity and requested window against the configured source. It saves a snapshot narrowed to authorized services, environment and time.
4. The [workflow](../src/trace_app/investigation/workflow.py) records each phase and retains the evidence. Its [investigation harness](../src/trace_app/investigation/harness.py) queries logs, metrics and deployments, orders observations, searches knowledge and resolves citations. Missing sources and truncation remain visible. Hosted search scores authorized passages from the source package. Optional embedding comparisons run separately.
5. Evidence-only mode ends with the evidence bundle. Azure mode admits bounded context under the [provider policy](architecture/model-provider.md), calls the configured model and validates its [assessment](architecture/validated-assessments.md).
6. The worker publishes the result against the active attempt. [Report access](../src/trace_app/investigation/reports.py) rechecks source permissions, revisions, sensitivity and required review decisions. The API can return a partial timeline or a proposal requiring review.

## Where to make changes

| Responsibility | Location |
| --- | --- |
| Evidence records, bounded queries and timeline ordering | [evidence](../src/trace_app/evidence) |
| Authorized retrieval, chunks and quoted context | [knowledge](../src/trace_app/knowledge) |
| Submission, execution, assessments and reports | [investigation](../src/trace_app/investigation) |
| HTTP, Entra, Azure, storage, sources and tools | [adapters](../src/trace_app/adapters) |
| Synthetic scenarios and offline demonstrations | [scripts](../scripts) |
| Development corpus, scoring and retained results | [corpus](../corpus) and [evaluation](../evaluation) |

The core depends on standard-library code and capability contracts. Concrete adapters implement those contracts. [Offline runs](development.md#postgresql-integration) use the same PostgreSQL jobs, execution ledger and report storage in disposable schemas. Synthetic fixtures, evaluation labels and tests stay outside the runtime package.

## Delivery boundaries

The current source is a synthetic capture in PostgreSQL. The [browser client](../tools/investigation-client/README.md) is a development tool. The .NET Order and Payment testbed, JSON import, Azure Monitor source, product web UI, evaluated ML contribution and ranked responses remain planned.

[Capstone plan](planning/capstone-project-plan.md) · [Decision history](adr/README.md) · [Roadmap and open work](https://github.com/krispykrits/TRACE/issues/9)
