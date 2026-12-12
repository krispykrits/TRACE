"""One disposable PostgreSQL schema per synthetic run, including subprocesses."""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from trace_app.investigation.provider import ModelPricing

ROOT = Path(__file__).resolve().parents[1]
PRINCIPAL = (
    "00000000-0000-0000-0000-000000000001",
    "00000000-0000-0000-0000-000000000003",
)
FIXTURE_PRICING = ModelPricing("offline-simulation-price.v1", 1, 1)


@contextmanager
def database(
    *,
    scope: str = "local:synthetic",
    pricing: ModelPricing = FIXTURE_PRICING,
    limit: int = 20_000_000_000,
    initial: int = 0,
) -> Iterator[str]:
    """Never infer a development database from the deployed worker settings."""
    base = os.environ.get("TRACE_TEST_POSTGRES_DSN")
    if not base or os.environ.get("TRACE_POSTGRES_AUTH", "password") != "password":
        raise RuntimeError(
            "Set TRACE_TEST_POSTGRES_DSN to a disposable trace_test database."
        )
    name = "trace_fixture_" + uuid4().hex
    dsn = make_conninfo(base, options=f"-c search_path={name}")
    with psycopg.connect(dsn, autocommit=True) as conn:
        if conn.info.dbname != "trace_test":
            raise RuntimeError(
                "Synthetic fixtures require a disposable trace_test database."
            )
        schema = sql.Identifier(name)
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
        try:
            with conn.transaction():
                conn.execute(
                    (
                        ROOT / "src/trace_app/adapters/storage/postgres/schema.sql"
                    ).read_text()
                )
                conn.execute((ROOT / "scripts/corpus.sql").read_text())
                conn.execute(
                    "INSERT INTO trace_principal_grants VALUES (%s,%s,%s,'test',%s,%s)",
                    (
                        *PRINCIPAL,
                        scope,
                        ["order", "orders", "payment", "notification", "customer"],
                        ["submit", "read", "cancel"],
                    ),
                )
                conn.execute(
                    "INSERT INTO trace_model_budget (id,limit_nusd,pricing,input_rate,output_rate) VALUES (1,%s,%s,%s,%s)",
                    (
                        limit,
                        pricing.version,
                        pricing.input_nusd_per_token,
                        pricing.output_nusd_per_token,
                    ),
                )
                conn.execute(
                    "INSERT INTO trace_model_months SELECT to_char(clock_timestamp() AT TIME ZONE 'UTC','YYYY-MM'), %s",
                    (initial,),
                )
            yield dsn
        finally:
            conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))
