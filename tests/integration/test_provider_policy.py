"""PostgreSQL ledger and spawned Azure-transport adapter workflows."""

from __future__ import annotations

import functools
import io
import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from unittest.mock import patch

import psycopg

from scripts.postgres import PRINCIPAL, database
from tests.fixtures.provider_policy import (
    NOW,
    SETTINGS,
    TEST_AUTH_VALUE,
    Authority,
    Clock,
    ProcessHttpConnection,
    call,
    record,
)
from trace_app.adapters.models.azure import AzureResponsesTransport
from trace_app.adapters.models.process import ProcessModelProvider
from trace_app.adapters.storage.postgres.jobs import PostgresJobs
from trace_app.adapters.storage.postgres.model_journal import (
    ConnectorJournal,
    PostgresModelJournal,
)
from trace_app.investigation.models import InvestigationRequest
from trace_app.investigation.provider import (
    AdmissionGuard,
    ModelErrorCode,
    ModelPricing,
    ModelProviderError,
    ModelUsage,
)
from trace_app.investigation.provider_policy import (
    EvidenceField,
    PolicyModelProvider,
    PromptTemplate,
    ProviderScope,
    Sensitivity,
)
from trace_app.runtime.logging import configure_logging


def active_call(dsn: str, key: str) -> dict[str, object]:
    jobs = PostgresJobs(dsn, principal=PRINCIPAL)
    jobs.submit(
        InvestigationRequest(
            key,
            "order",
            "test",
            "local:synthetic",
            "2026-01-01T00:00:00Z",
            "2026-01-01T00:01:00Z",
            max_attempts=1,
        ),
        at=datetime.now(UTC),
    )
    job = jobs.claim(lease_seconds=60)
    assert job is not None
    return {
        "request_id": key,
        "scope_id": job.investigation_id,
        "attempt_id": job.active_attempt_id,
        "outcome": "structured_response_received",
    }


class ProviderJournalTests(unittest.TestCase):
    def test_atomic_reservations_missing_usage_and_month_boundary(self) -> None:
        pricing = ModelPricing("unit-price.v1", 1, 1)
        with database(pricing=pricing, limit=100, initial=10) as dsn:
            first = PostgresModelJournal(dsn, pricing, monthly_limit_nusd=100)
            second = PostgresModelJournal(dsn, pricing, monthly_limit_nusd=100)
            one, two = active_call(dsn, "one"), active_call(dsn, "two")
            first.begin(one, (), 30, 30, NOW)
            with self.assertRaises(ModelProviderError) as failure:
                second.begin(two, (), 20, 20, NOW)
            self.assertEqual(failure.exception.code, ModelErrorCode.BUDGET)
            first.finish(one, ModelUsage(), True, NOW)
            # A different caller clock must not reset the shared UTC month.
            with self.assertRaises(ModelProviderError):
                second.begin(two, (), 20, 20, NOW + 40 * 86400)
            with psycopg.connect(dsn) as connection:
                entry = json.loads(
                    connection.execute(
                        "SELECT metadata FROM trace_model_attempts WHERE request_id='one'"
                    ).fetchall()[0][0]
                )
            self.assertIsNone(entry["estimated_cost_usd"])
            self.assertEqual(entry["budgeted_usd"], "0.000000060")

    def test_known_usage_reconciles_reserved_estimate_and_zero_dispatch_refunds(
        self,
    ) -> None:
        pricing = ModelPricing("unit.v1", 1, 2, 1, 1, 1, 2)
        with database(pricing=pricing, limit=100) as dsn:
            journal = PostgresModelJournal(dsn, pricing, monthly_limit_nusd=100)
            one, two, three = (active_call(dsn, k) for k in ("one", "two", "three"))
            journal.begin(one, (), 20, 20, NOW)
            journal.finish(one, ModelUsage(10, 10, 0, 0), True, NOW)
            journal.begin(two, (), 20, 20, NOW)
            journal.finish(two, ModelUsage(), False, NOW)
            journal.begin(three, (), 20, 20, NOW)

    def test_timeout_and_crashed_pending_attempt_block_same_scope_replay(self) -> None:
        for outcome in (
            "reserved",
            ModelErrorCode.TIMEOUT.value,
            ModelErrorCode.DEPENDENCY.value,
        ):
            pricing = ModelPricing("unit.v1", 1, 1)
            with database(pricing=pricing, limit=1000) as dsn:
                journal = PostgresModelJournal(dsn, pricing, monthly_limit_nusd=1000)
                one = active_call(dsn, "one")
                journal.begin(one, (), 10, 10, NOW)
                if outcome != "reserved":
                    journal.finish(one | {"outcome": outcome}, ModelUsage(), True, NOW)
                with self.assertRaises(ModelProviderError) as failure:
                    journal.begin(one | {"request_id": "two"}, (), 10, 10, NOW)
                self.assertEqual(failure.exception.code, ModelErrorCode.BUDGET)

    def test_missing_month_or_changed_price_blocks_reservations(self) -> None:
        pricing = ModelPricing("unit.v1", 1, 1)
        with database(pricing=pricing, limit=100) as dsn:
            call = active_call(dsn, "one")
            with self.assertRaises(ModelProviderError):
                PostgresModelJournal(
                    dsn, ModelPricing("changed.v1", 2, 2), monthly_limit_nusd=100
                ).begin(call, (), 1, 1, NOW)
            with psycopg.connect(dsn) as conn:
                conn.execute("DELETE FROM trace_model_months")
            with self.assertRaises(ModelProviderError):
                PostgresModelJournal(dsn, pricing, monthly_limit_nusd=100).begin(
                    call, (), 1, 1, NOW
                )


class AzurePolicyProcessTests(unittest.TestCase):
    def test_spawned_transport_enforces_policy_and_postgres_provenance(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            stream = io.StringIO()
            configure_logging(stream=stream, correlation_id="policy-integration")
            clock = Clock()
            guard = AdmissionGuard(b"nonfunctional-process-capability!" * 2, clock)
            transport = AzureResponsesTransport(
                SETTINGS,
                TEST_AUTH_VALUE,
                guard,
                connection_factory=cast(
                    Any, functools.partial(ProcessHttpConnection, capture=root / "http")
                ),
            )
            process = ProcessModelProvider(
                SETTINGS.configuration(),
                SETTINGS.capabilities(),
                transport,
                credential_present=True,
                admission_guard=guard,
            )
            authority = Authority()
            authority.records["evidence-1"] = record(
                fields=(
                    EvidenceField(
                        "observation",
                        "safe event for person@example.invalid " + TEST_AUTH_VALUE,
                        Sensitivity.INTERNAL,
                        True,
                    ),
                )
            )
            pricing = ModelPricing("fixture.v1", 1, 1)
            dsn = self.enterContext(database(pricing=pricing, limit=1_000_000))
            journal = ConnectorJournal(dsn, pricing, monthly_limit_nusd=1_000_000)
            scope = ProviderScope("fixture-user", "azure-connector-live")
            self.enterContext(patch("tests.fixtures.provider_policy.SCOPE", scope))
            policy = PolicyModelProvider(
                SETTINGS.configuration(),
                process,
                authority,
                journal,
                guard,
                scope,
                {
                    "fixture-prompt-v1": PromptTemplate(
                        "Return a JSON health object.", "health.v1"
                    )
                },
                known_secrets=(TEST_AUTH_VALUE,),
                read_clock=clock,
            )
            result = policy.generate(call())
            self.assertEqual(result.structured_response(scope), {"status": "ok"})
            sent = json.loads((root / "http").read_text())
            self.assertEqual(sent["body"]["model"], "fixture-deployment")
            self.assertNotIn(TEST_AUTH_VALUE, json.dumps(sent) + stream.getvalue())
            self.assertNotIn(
                "person@example.invalid", json.dumps(sent) + stream.getvalue()
            )
            audit = [
                json.loads(row)
                for row in stream.getvalue().splitlines()
                if json.loads(row)["event"] == "models.policy.completed"
            ][0]
            self.assertEqual(audit["usage"]["input_tokens"], 23)
            self.assertEqual(audit["usage"]["output_tokens"], 24)
            with psycopg.connect(dsn) as connection:
                saved = connection.execute(
                    "SELECT metadata FROM trace_model_attempts"
                ).fetchall()[0][0]
                provenance = connection.execute(
                    "SELECT provenance FROM trace_model_redactions"
                ).fetchall()
            self.assertEqual(len(provenance), 2)
            self.assertNotIn(TEST_AUTH_VALUE, saved + repr(provenance))
            self.assertNotIn("person@example.invalid", saved + repr(provenance))
            with self.assertRaises(ModelProviderError):
                process.generate(
                    replace_request_without_receipt(result._result.request)
                )
            self.assertEqual(len((root / "http").read_text().splitlines()), 1)


def replace_request_without_receipt(request: Any) -> Any:
    from dataclasses import replace

    return replace(request, admission=None)
