# Investigation API

The [IP-restricted FastAPI service](../src/trace_app/adapters/http/api.py) returns JSON. Investigation routes require an Entra delegated bearer token for the configured tenant, API audience and scope, plus a current database grant for the action, service and environment.

| Method | Path | Success |
| --- | --- | --- |
| GET | `/healthz` | `200` with `{"status":"alive"}`. Checks process liveness only. |
| POST | `/investigations` | `202` with the job, including `investigation_id` and `status`. |
| GET | `/investigations/{id}` | `200` with current job and assessment status. |
| POST | `/investigations/{id}/cancel` | `200` for a queued, running or already cancelled job. |
| GET | `/investigations/{id}/report` | `200` with the authorized saved view, which may contain only evidence. |

Investigation responses include a server-generated `X-Request-ID`. Use it to find the corresponding `api.request` event. Each retry gets a new request ID, even when it returns the same job.

## Submit an investigation

Send `Content-Type: application/json`. This example uses the synthetic Order capture. Use a window inside the configured source. A worker in Azure mode can make paid requests.

```json
{
  "submission_key": "order-example-001",
  "service": "order",
  "environment": "test",
  "window_start": "2026-01-01T00:00:17Z",
  "window_end": "2026-01-01T00:00:24Z"
}
```

All five strings are required. Use UTC timestamps ending in `Z`, in chronological order, at most 24 hours apart. Reuse the same key and request when retrying within an access scope. Changing the request under that key returns `409`.

## Read a result

Poll the job ID until it leaves `queued` or `running`. Inspect `failure_code` on failure. Cancellation stops further publication by the attempt. A request already sent to a provider may still complete remotely.

For a completed job, read the report and check `validation_outcome` and `assessment_status`. A timeline may be available without an assessment. A proposal marked `review_required` still needs support review. The saved format currently uses the legacy labels `investigation-cli.v2` and `local-investigator.v1` even when read over HTTP.

| HTTP status | Meaning |
| --- | --- |
| 400 / 422 | Invalid investigation parameters or request shape. |
| 401 / 403 | Authentication failed or the principal lacks a required grant. |
| 404 | Investigation or protected report unavailable to this caller. |
| 409 | Submission key conflict or a job that can no longer be cancelled. |
| 503 | Storage, worker notification or report access unavailable. Submission may already be committed. Retry the identical request with its original key. |
