"""Persistent investigation consumption with fail-closed attempt handling."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from typing import Protocol

from trace_app.investigation.diagnostics import safe_traceback
from trace_app.investigation.models import (
    Investigation,
    StoreDependencyError,
    StoreStateError,
)

_LOG = logging.getLogger("trace_app.worker")


class WorkQueue(Protocol):
    def claim(self, *, lease_seconds: int) -> Investigation | None: ...
    def finish_attempt(self, job: Investigation, *, fallback: str) -> Investigation: ...


class InvestigationWorker:
    """Run an explicitly composed investigation processor for each claimed job.

    The processor must atomically publish a terminal result using the active
    attempt. A return without publication is treated as a failure.
    """

    def __init__(
        self,
        queue: WorkQueue,
        process: Callable[[Investigation], None],
        *,
        lease_seconds: int,
        poll_seconds: float = 1.0,
    ) -> None:
        if type(lease_seconds) is not int or not 1 <= lease_seconds <= 3600:
            raise ValueError("Invalid lease duration.")
        if type(poll_seconds) not in (float, int) or not 0.1 <= poll_seconds <= 60:
            raise ValueError("Invalid poll interval.")
        self._queue, self._process = queue, process
        self._lease_seconds, self._poll_seconds = lease_seconds, float(poll_seconds)

    def run_once(self) -> bool:
        job = self._queue.claim(lease_seconds=self._lease_seconds)
        if job is None:
            return False
        started = time.monotonic()
        trace = {
            "investigation_id": job.investigation_id,
            "attempt_id": job.active_attempt_id,
            "correlation_id": "worker-" + job.investigation_id,
        }
        _LOG.info(
            "job_started investigation_id=%s attempt=%s",
            job.investigation_id,
            job.active_attempt_id,
            extra={
                "event": "worker.job.started",
                **trace,
                "queue_wait_ms": job.queue_wait_ms,
            },
        )
        fallback = "executor_incomplete"
        try:
            self._process(job)
        except Exception as error:
            fallback = "executor_failed"
            _LOG.error(
                "processor_error investigation_id=%s failure_code=%s error_type=%s\n%s",
                job.investigation_id,
                fallback,
                type(error).__name__,
                safe_traceback(error),
                extra={"event": "worker.processor.error", **trace},
            )
        try:
            # The database decides the outcome even if the processor failed after commit.
            result = self._queue.finish_attempt(job, fallback=fallback)
        except StoreStateError:
            _LOG.warning(
                "Attempt lost its lease.", extra={"event": "worker.lease.lost", **trace}
            )
        except StoreDependencyError:
            _LOG.error(
                "Attempt outcome unavailable.",
                extra={"event": "worker.outcome.unknown", **trace},
            )
            raise
        else:
            _LOG.log(
                logging.ERROR
                if result.status in ("failed", "expired")
                else logging.INFO,
                "job_%s investigation_id=%s failure_code=%s",
                result.status,
                job.investigation_id,
                result.failure_code,
                extra={
                    "event": "worker.job.finished",
                    **trace,
                    "execution_status": result.status,
                    "failure_code": result.failure_code,
                    "duration_ms": round((time.monotonic() - started) * 1000),
                },
            )
        return True

    def run(self, stop: threading.Event) -> None:
        _LOG.info("worker_started", extra={"event": "worker.started"})
        failures = 0
        while not stop.is_set():
            try:
                claimed = self.run_once()
            except StoreDependencyError:
                # Retry polling only. A committed lease is never redispatched.
                failures += 1
                delay = min(30.0, self._poll_seconds * 2 ** min(failures - 1, 9))
                _LOG.warning(
                    "Queue unavailable.",
                    extra={
                        "event": "worker.queue.unavailable",
                        "retry_seconds": delay,
                        "failures": failures,
                    },
                )
                stop.wait(delay)
                continue
            if failures:
                _LOG.info(
                    "Queue recovered.",
                    extra={"event": "worker.queue.recovered", "failures": failures},
                )
                failures = 0
            if not claimed:
                stop.wait(self._poll_seconds)
        _LOG.info("Worker drained.", extra={"event": "worker.stopped"})
