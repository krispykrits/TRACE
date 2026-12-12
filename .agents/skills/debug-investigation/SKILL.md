---
name: debug-investigation
description: Diagnose a TRACE investigation that is stuck, failed, timed out, lacks a report or returned an unexpected assessment. Use an investigation ID to correlate the API, worker and persisted attempt.
---

# Trace one investigation

1. Record the investigation ID, environment, UTC window and deployed revision if available. Use authorized [status and report reads](../../../docs/api.md) or supplied redacted records. Do not submit another job to discover its status.
2. Use the [correlated events](../../../docs/operations.md#release-and-recovery) to match `api.request`, `worker.job.started` and `worker.job.finished`. Group phases and calls by `attempt_id`. Reconcile `call_id`, outcome and duration with the persisted attempt and check for a worker restart or a change in image digest.
3. Locate the first divergence. For queued jobs check worker availability and grants. For running jobs compare the lease with workflow and tool deadlines. For a missing report check current authorization, worker mode, validation and review status. Separate evidence-only completion from an accepted assessment.
4. For `outcome_unknown` or an uncertain provider dispatch, preserve the attempt and spending reservation. Require reconciliation before any replay. Never edit queue state or release a reservation as a debugging shortcut.
5. Return a redacted timeline, confirmed facts, likely cause with uncertainty and the next safe check. Reproduce locally with synthetic inputs where possible. Identify missing evidence when a diagnosis cannot be supported.
