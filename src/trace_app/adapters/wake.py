"""Wake a scale-to-zero worker. Only PostgreSQL can select and authorize work."""

import logging
import os
import threading

from azure.core.exceptions import AzureError
from azure.storage.queue import QueueClient

from trace_app.adapters.identity import runtime_credential
from trace_app.investigation.models import StoreDependencyError
from trace_app.investigation.worker import InvestigationWorker

_LOG = logging.getLogger("trace_app.worker")


def wake_queue() -> QueueClient | None:
    url = os.environ.get("TRACE_WAKE_QUEUE_URL")
    if url is None:
        return None
    return QueueClient.from_queue_url(
        url,
        credential=runtime_credential(),
        retry_total=1,
        connection_timeout=5,
        read_timeout=5,
    )


def notify(queue: QueueClient) -> None:
    # An idempotent submission can repeat this signal after a failed send.
    try:
        queue.send_message("wake")
    except AzureError:
        raise StoreDependencyError("Worker notification unavailable.") from None


def consume(
    queue: QueueClient, worker: InvestigationWorker, stop: threading.Event
) -> None:
    _LOG.info("Worker started.", extra={"event": "worker.started"})
    while not stop.is_set():
        try:
            # Leave the signal recoverable beyond the 190s lease if this process dies.
            message = queue.receive_message(visibility_timeout=240)
            if message is None:
                stop.wait(5)
                continue
            while not stop.is_set():
                if not worker.run_once():
                    queue.delete_message(message)
                    break
        except (AzureError, StoreDependencyError):
            _LOG.warning(
                "Queue unavailable.", extra={"event": "worker.queue.unavailable"}
            )
            stop.wait(10)
    _LOG.info("Worker drained.", extra={"event": "worker.stopped"})
