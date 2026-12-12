---
name: debug-investigation
description: Diagnose a TRACE investigation that is stuck, failed, timed out, lacks a report or returned an unexpected assessment. Use an investigation ID to correlate the API, worker and persisted attempt.
---

# Trace one investigation

1. Record the investigation ID, environment, UTC window and deployed revision if available. Use authorized [status and report reads](../../../docs/api.md) or supplied redacted records. Do not submit another job to discover its status.
2. Find `job_started investigation_id=<id>` and the attempt number in the [worker logs](../../../docs/operations.md#release-and-recovery). Match `tool_finished correlation_id=worker-<id>` by time and attempt window. The correlation ID alone cannot distinguish retries. Compare outcomes and durations with the final `job_completed` or `job_failed` and the persisted failure code.
3. Locate the first divergence. For queued jobs check worker availability and grants. For running jobs compare the lease with workflow and tool deadlines. For a missing report check current authorization, worker mode, validation and review status. Separate evidence-only completion from an accepted assessment.
4. For `outcome_unknown` or an uncertain provider dispatch, preserve the attempt and spending reservation. Require reconciliation before any replay. Never edit queue state or release a reservation as a debugging shortcut.
5. Return a redacted timeline, confirmed facts, likely cause with uncertainty and the next safe check. Reproduce locally with synthetic inputs where possible. Identify missing evidence when a diagnosis cannot be supported.
