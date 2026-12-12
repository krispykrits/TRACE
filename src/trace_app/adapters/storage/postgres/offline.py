"""Offline synthetic captures. Hosted ingestion requires the full source binding."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

import psycopg
from psycopg.rows import dict_row

from trace_app.adapters.storage.postgres.connection import connect
from trace_app.adapters.storage.postgres.evidence import (
    PostgresEvidenceStore,
    decode_snapshot,
)
from trace_app.adapters.storage.postgres.jobs import PostgresJobs, _job
from trace_app.evidence.models import EVIDENCE_SCHEMA_VERSION
from trace_app.investigation.models import (
    EvidenceSnapshot,
    Investigation,
    StoreAccessError,
    StoreConflictError,
    StoreDependencyError,
    StoreInputError,
    StoreSchemaError,
    StoreStateError,
)
from trace_app.knowledge.models import canonical


class OfflineInvestigationStore(PostgresJobs):
    """Use the PostgreSQL queue and a trusted synthetic source in an isolated schema."""

    def __init__(
        self,
        dsn: str,
        *,
        principal: tuple[str, str] | None = None,
        max_records: int = 1000,
        read_only: bool = False,
    ) -> None:
        super().__init__(dsn, principal=principal)
        self.max_records = max_records
        try:
            self._db: Any = connect(
                dsn, autocommit=True, row_factory=dict_row, connect_timeout=5
            )
            if self._db.info.dbname != "trace_test" or not (
                self._db.execute("SELECT current_schema() AS name").fetchone()["name"]
                or ""
            ).startswith("trace_fixture_"):
                self._db.close()
                raise StoreInputError("Expected an isolated synthetic schema.")
            if read_only:
                self._db.execute("SET default_transaction_read_only = on")
        except psycopg.Error as error:
            raise StoreDependencyError("Offline storage unavailable.") from error

    def __enter__(self) -> OfflineInvestigationStore:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        self._db.close()

    def claim_next(
        self,
        *,
        at: datetime,
        lease_seconds: int,
        investigation_id: str | None = None,
        access_scope: str | None = None,
    ) -> Investigation | None:
        return self.claim(
            lease_seconds=lease_seconds,
            investigation_id=investigation_id,
            access_scope=access_scope,
        )

    def get_investigation(
        self, investigation_id: str, *, access_scope: str
    ) -> Investigation:
        try:
            row = self._db.execute(
                """
                SELECT j.* FROM trace_jobs j JOIN trace_principal_grants g
                ON (j.submitted_tenant,j.submitted_object)=(g.tenant_id,g.object_id)
                WHERE j.investigation_id=%s AND j.access_scope=%s AND j.access_scope=g.access_scope
                AND j.environment=g.environment AND j.service=ANY(g.services) AND 'read'=ANY(g.actions)
                """,
                (investigation_id, access_scope),
            ).fetchone()
        except psycopg.Error as error:
            raise StoreDependencyError("Offline job unavailable.") from error
        if row is None:
            raise StoreAccessError("Investigation is not accessible.")
        return _job(row)

    def ingest_snapshot(
        self,
        investigation_id: str,
        snapshot: EvidenceSnapshot,
        *,
        access_scope: str,
        at: datetime,
    ) -> int:
        body = canonical(PostgresEvidenceStore._data(snapshot))
        if len(snapshot.entries) > self.max_records or len(body.encode()) > 1_000_000:
            raise StoreInputError("Offline capture exceeds bounds.")
        fingerprint = hashlib.sha256(body.encode()).hexdigest()
        with self._db.transaction():
            job = self.get_investigation(investigation_id, access_scope=access_scope)
            if (job.request.window_start, job.request.window_end) != (
                snapshot.window_start,
                snapshot.window_end,
            ):
                raise StoreInputError(
                    "Capture window does not match the investigation."
                )
            if any(
                e.record.environment != job.request.environment
                or e.record.access_classification != "synthetic_public"
                for e in snapshot.entries
            ):
                raise StoreInputError(
                    "Only authorized synthetic data can enter this source."
                )
            row = self._db.execute(
                "SELECT status FROM trace_jobs WHERE investigation_id=%s FOR UPDATE",
                (investigation_id,),
            ).fetchone()
            if not row or row["status"] not in ("queued", "running"):
                raise StoreStateError("Investigation is not active.")
            saved = self._db.execute(
                "INSERT INTO trace_snapshots VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING investigation_id",
                (investigation_id, EVIDENCE_SCHEMA_VERSION, fingerprint, body),
            ).fetchone()
            if saved:
                return len(snapshot.entries)
            existing = self._db.execute(
                "SELECT fingerprint FROM trace_snapshots WHERE investigation_id=%s",
                (investigation_id,),
            ).fetchone()
            if not existing or existing["fingerprint"] != fingerprint:
                raise StoreConflictError("Conflicting source capture.")
            return 0

    def get_snapshot(
        self, investigation_id: str, *, access_scope: str
    ) -> EvidenceSnapshot:
        self.get_investigation(investigation_id, access_scope=access_scope)
        try:
            row = self._db.execute(
                "SELECT * FROM trace_snapshots WHERE investigation_id=%s",
                (investigation_id,),
            ).fetchone()
            if row is None:
                raise StoreAccessError("Evidence snapshot is absent.")
            if row["schema_version"] != EVIDENCE_SCHEMA_VERSION:
                raise StoreSchemaError("Evidence schema version is unsupported.")
            body = row["body"].encode()
            if (
                len(body) > 1_000_000
                or hashlib.sha256(body).hexdigest() != row["fingerprint"]
            ):
                raise ValueError("Invalid snapshot.")
            snapshot = decode_snapshot(json.loads(body))
            if len(snapshot.entries) > self.max_records:
                raise ValueError("Snapshot exceeds record bound.")
            return snapshot
        except (
            psycopg.Error,
            AttributeError,
            ValueError,
            KeyError,
            TypeError,
        ) as error:
            raise StoreDependencyError("Invalid stored evidence.") from error
