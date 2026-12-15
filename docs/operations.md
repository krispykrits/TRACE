# Operating TRACE

## Before starting

Use the [platform workload guide](https://github.com/krispykrits/trace-platform/tree/main/azure/container-apps) for Container Apps settings and the [role grants](https://github.com/krispykrits/trace-platform/blob/main/azure/postgres/permissions.sql) for separate API and worker identities. Only the worker needs model inference permission.

- For a new database, use the [current schema](../src/trace_app/adapters/storage/postgres/schema.sql). For an existing database, review its actual columns, backup and applicable [migrations](../src/trace_app/adapters/storage/postgres/migrations) before changing it. Historical migrations assume specific earlier schemas. Never replay them blindly against a fresh schema.
- Supply UTC request windows. The adapter converts PostgreSQL timestamps from the session time zone to UTC. Configure verified TLS and Entra authentication. Each workload receives its own `TRACE_POSTGRES_DSN`.
- Set `TRACE_SOURCE_ID` to an existing authorized package in `trace_source_packages`. Check the source principal, grants, environment, services, expiry, capture window and execution policy. The API checks `trace_principal_grants` on each request.
- For Azure mode, confirm the configured model, the shared `trace_model_budget` row, the current UTC month in `trace_model_months` and any outstanding reservations. Missing spending history blocks dispatch. Never assume an opening balance of zero.

## Model configuration

For an existing installation, apply [migration 003](../src/trace_app/adapters/storage/postgres/migrations/003_model_pricing.sql) before promoting an Azure worker. Preserve the current monthly balance and reservations. Configure the budget row with the verified model ID, version, deployment type, maximum input size and all four USD-per-million rates. The reservation ceilings must cover those rates. Match the worker's `AZURE_OPENAI_MODEL_ID`, `AZURE_OPENAI_MODEL_VERSION` and `AZURE_OPENAI_DEPLOYMENT_TYPE` to the row. The deployment name is separate from the model ID.

The source profile's `execution_policy.deadline_ms` also bounds the tool session. For the planned 180-second profile, set it to `180000` and restart the worker after the approved change. A change in model identity or rates requires a matching worker configuration. Missing or mismatched pricing blocks dispatch.

## Processes and access

Use [process settings](../.env.example) from the deployment environment. The API entry point is `uvicorn trace_app.adapters.http.api:app_factory --factory --host 0.0.0.0 --port 8000`. The worker entry point is `python -m trace_app.adapters.hosted`.

The worker runs in `azure` mode unless configured for `evidence-only`. Confirm the running configuration before submission. A client setting cannot disable model calls. A missing `TRACE_WAKE_QUEUE_URL` selects continuous polling for the previous host and is unsafe with zero replicas.

From the allowed workstation, get the hostname and check HTTPS.

```sh
export TRACE_API_HOST=$(az containerapp show -g rg-trace-apps-dev-wus3 -n trace-api --query properties.configuration.ingress.fqdn -o tsv)
curl -fsS "https://$TRACE_API_HOST/healthz"
```

Liveness alone does not confirm job processing. Verify a request without a token returns 401 on an investigation route and confirm another network is denied. Use the [test client](../tools/investigation-client/README.md) with an approved capture to check [submission through report retrieval](api.md).

## Release and recovery

The [publisher](../.github/workflows/publish-image.yml) checks the merged PR, publishes to ACR and requests deployment by digest. The [platform workflow](https://github.com/krispykrits/trace-platform/blob/main/.github/workflows/deploy.yml) verifies the candidate and waits for the development environment approval before rolling out both workloads.

| Symptom | First check |
| --- | --- |
| Job stays queued | Check the notification queue, scale rule, worker revision, database, source profile and submitter grant. After a submission timeout or 503, retry the identical body and key. |
| Job fails or times out | Find the investigation ID in the worker logs. Compare the failing phase, tool duration, lease and execution deadline. |
| `outcome_unknown` | Preserve the attempt and reservation. Reconcile dispatch and provider usage before deciding whether another request is safe. |
| Report unavailable | Check status, current grants, source revision and review bindings. Use the protected API for inspection. |
| Release regression | Stop promotion, check schema compatibility, select a previously approved digest in the platform workflow and verify both deployments. Preserve job and spending records. |

After the Container Apps cutover, use the shared North Central US Log Analytics workspace `rdi-dev-f5ea75-logs`. Keep the TRACE app filter and substitute the approved investigation ID. Workspace readers can see logs from both projects.

```kusto
ContainerAppConsoleLogs
| where TimeGenerated > ago(30m) and ContainerAppName in ("trace-api", "trace-worker")
| extend entry = parse_json(Log)
| where entry.investigation_id == "<investigation-id>"
| project TimeGenerated, ContainerAppName, RevisionName, entry.event, entry.attempt_id, entry.image_digest
| order by TimeGenerated asc
```

Match `api.request` to `worker.job.started` by investigation ID. Group `workflow.phase` and `execution.call` by `attempt_id`. The `call_id` joins the execution ledger and the model journal's `request_id`. A dispatch event alone cannot confirm receipt. Missing usage or cost stays unknown. Check `worker.job.finished` against persisted status.

If the process stops before acknowledging a wake signal, the message becomes visible again after 240 seconds. Confirm that the job lease is shorter than this interval. A new signal can also drain older queued work. On termination it drains the current attempt. After `worker.lease.expired` or `worker.outcome.unknown`, check the job and model reservation before any new submission.

Avoid sharing raw logs or private artifacts. Hosted restore, rollback, telemetry and teardown evidence are tracked in [#59](https://github.com/krispykrits/TRACE/issues/59), [#60](https://github.com/krispykrits/TRACE/issues/60) and [#108](https://github.com/krispykrits/TRACE/issues/108).
