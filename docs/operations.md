# Operating TRACE

## Before starting

Use the [platform workload guide](https://github.com/krispykrits/trace-platform/tree/main/kubernetes/trace) for AKS settings and the [role grants](https://github.com/krispykrits/trace-platform/blob/main/azure/postgres/permissions.sql) for separate API and worker identities. Only the worker needs model inference permission.

- For a new database, use the [current schema](../src/trace_app/adapters/storage/postgres/schema.sql). For an existing database, review its actual columns, backup and applicable [migrations](../src/trace_app/adapters/storage/postgres/migrations) before changing it. Historical migrations assume specific earlier schemas. Never replay them blindly against a fresh schema.
- Supply UTC request windows. The adapter converts PostgreSQL timestamps from the session time zone to UTC. Configure verified TLS and Entra authentication. Each workload receives its own `TRACE_POSTGRES_DSN`.
- Set `TRACE_SOURCE_ID` to an existing authorized package in `trace_source_packages`. Check the source principal, grants, environment, services, expiry, capture window and execution policy. The API checks `trace_principal_grants` on each request.
- For Azure mode, confirm the configured model, the shared `trace_model_budget` row, the current UTC month in `trace_model_months` and any outstanding reservations. Missing spending history blocks dispatch. Never assume an opening balance of zero.

## Model configuration

For an existing installation, apply [migration 003](../src/trace_app/adapters/storage/postgres/migrations/003_model_pricing.sql) before promoting an Azure worker. Preserve the current monthly balance and reservations. Configure the budget row with the verified model ID, version, deployment type, maximum input size and all four USD-per-million rates. The reservation ceilings must cover those rates. Match the worker's `AZURE_OPENAI_MODEL_ID`, `AZURE_OPENAI_MODEL_VERSION` and `AZURE_OPENAI_DEPLOYMENT_TYPE` to the row. The deployment name is separate from the model ID.

The source profile's `execution_policy.deadline_ms` also bounds the tool session. For the planned 180-second profile, set it to `180000` and restart the worker after the approved change. A change in model identity or rates requires a matching worker configuration. Missing or mismatched pricing blocks dispatch.

## Processes and access

Use [process settings](../.env.example) from the deployment environment. The API entry point is `uvicorn trace_app.adapters.http.api:app_factory --factory --host 0.0.0.0 --port 8000`. The worker entry point is `python -m trace_app.adapters.hosted`.

The AKS manifest selects `azure`. To run without model calls, explicitly configure the worker for `evidence-only` and verify its running configuration before submitting any work. Changing a setting on the client has no effect on the worker.

With authorized cluster access, check the rollout and forward the internal API to localhost.

```sh
kubectl -n trace rollout status deployment/trace-api --timeout=5m
kubectl -n trace rollout status deployment/trace-worker --timeout=5m
kubectl -n trace port-forward svc/trace-api 18080:80
```

In another terminal, run `curl -fsS http://127.0.0.1:18080/healthz`. A successful liveness response alone says nothing about the queue, grants or model. Use the [test client](../tools/investigation-client/README.md) with an approved capture to check [submission through report retrieval](api.md).

## Release and recovery

The [publisher](../.github/workflows/publish-image.yml) checks the merged PR, publishes to ACR and requests deployment by digest. The [platform workflow](https://github.com/krispykrits/trace-platform/blob/main/.github/workflows/deploy.yml) verifies the candidate and waits for the development environment approval before rolling out both workloads.

| Symptom | First check |
| --- | --- |
| Job stays queued | Check the worker rollout, current database access, source profile and submitter grant. |
| Job fails or times out | Find the investigation ID in the worker logs. Compare the failing phase, tool duration, lease and execution deadline. |
| `outcome_unknown` | Preserve the attempt and reservation. Reconcile dispatch and provider usage before deciding whether another request is safe. |
| Report unavailable | Check status, current grants, source revision and review bindings. Use the protected API for inspection. |
| Release regression | Stop promotion, check schema compatibility, select a previously approved digest in the platform workflow and verify both deployments. Preserve job and spending records. |

To trace one job with authorized cluster access, set `ID` to its investigation ID. Query both workloads and compare `image_digest` during rollouts.

```sh
kubectl -n trace logs -l 'app in (trace-api,trace-worker)' --since=30m --tail=-1 |
  jq -Rrc --arg id "$ID" 'fromjson? | select(.investigation_id == $id)'
```

Match `api.request` to `worker.job.started` by investigation ID. Group `workflow.phase` and `execution.call` by `attempt_id`. The `call_id` joins the execution ledger and the model journal's `request_id`. A dispatch event alone cannot confirm receipt. Missing usage or cost stays unknown. Check `worker.job.finished` against persisted status.

On a queue outage the worker retries polling with a capped delay. On termination it drains the current attempt. After `worker.lease.expired` or `worker.outcome.unknown`, check the job and model reservation before any new submission.

Avoid sharing raw logs or private artifacts. Hosted restore, rollback, telemetry and teardown evidence are tracked in [#59](https://github.com/krispykrits/TRACE/issues/59), [#60](https://github.com/krispykrits/TRACE/issues/60) and [#108](https://github.com/krispykrits/TRACE/issues/108).
