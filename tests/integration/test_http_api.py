"""Exercise HTTP authorization and persistence with real signed tokens."""

from __future__ import annotations

import io
import json
import logging
import time
import unittest
from typing import Any
from unittest.mock import Mock, patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from scripts.postgres import database
from trace_app.adapters.auth.entra import EntraAuthenticator
from trace_app.adapters.http.api import create_app
from trace_app.adapters.storage.postgres.jobs import PostgresJobs
from trace_app.investigation.models import StoreDependencyError
from trace_app.investigation.provider import ModelErrorCode, ModelProviderError
from trace_app.investigation.submission import (
    InvestigationGrant,
    InvestigationSubmission,
)
from trace_app.runtime.logging import configure_logging

TENANT = "00000000-0000-0000-0000-000000000001"
AUDIENCE = "00000000-0000-0000-0000-000000000002"
OBJECT = "00000000-0000-0000-0000-000000000003"
ISSUER = f"https://login.microsoftonline.com/{TENANT}/v2.0"


class Grants:
    grant = InvestigationGrant(
        "scope:a",
        "test",
        frozenset({"orders"}),
        frozenset({"submit", "read", "cancel"}),
    )

    def grant_for(self, tenant_id: str, object_id: str) -> InvestigationGrant:
        return self.grant


class HTTPAPITests(unittest.TestCase):
    def test_authentication_authorization_and_lifecycle(self) -> None:
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        key: dict[str, Any] = json.loads(
            jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key())
        )
        key.update(kid="key-1", use="sig", issuer=ISSUER)
        auth = EntraAuthenticator(
            TENANT, AUDIENCE, "investigate", fetch_keys=lambda _: {"keys": [key]}
        )
        now = int(time.time())
        claims = {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "tid": TENANT,
            "oid": OBJECT,
            "ver": "2.0",
            "scp": "investigate",
            "iat": now,
            "nbf": now - 1,
            "exp": now + 60,
        }
        token = jwt.encode(
            claims, private_key, algorithm="RS256", headers={"kid": "key-1"}
        )
        headers = {"Authorization": f"Bearer {token}"}
        request = {
            "submission_key": "key",
            "service": "orders",
            "environment": "test",
            "window_start": "2026-01-01T00:00:00Z",
            "window_end": "2026-01-01T00:01:00Z",
        }
        with database(scope="scope:a") as dsn:
            grants = Grants()

            class Report:
                denied = False

                def read(self) -> dict[str, str]:
                    if self.denied:
                        raise ModelProviderError(ModelErrorCode.POLICY)
                    return {"report": "authorized"}

            report = Report()
            wake = Mock(side_effect=StoreDependencyError("notification"))
            app = create_app(
                lambda _: InvestigationSubmission(
                    PostgresJobs(dsn, principal=(TENANT, OBJECT))
                ),
                auth,
                grants,
                lambda _principal, _job, _scope: report,
                wake=wake,
            )
            logs = io.StringIO()
            configure_logging(stream=logs, hosted=True)
            self.addCleanup(logging.getLogger("trace_app").handlers.clear)
            with TestClient(app) as client:
                self.assertEqual(
                    client.post("/investigations", json=request).status_code, 401
                )
                self.assertEqual(
                    client.post(
                        "/investigations",
                        json=request,
                        headers={"Authorization": "Bearer invalid"},
                    ).status_code,
                    401,
                )
                wake.assert_not_called()
                self.assertEqual(
                    client.post(
                        "/investigations", json=request, headers=headers
                    ).status_code,
                    503,
                )
                wake.side_effect = None
                submitted = client.post(
                    "/investigations", json=request, headers=headers
                )
                self.assertEqual(submitted.status_code, 202)
                self.assertEqual(wake.call_count, 2)
                job_id = submitted.json()["investigation_id"]
                event = json.loads(logs.getvalue().splitlines()[-1])
                self.assertEqual(event["request_id"], submitted.headers["X-Request-ID"])
                self.assertEqual(
                    (event["operation"], event["http_status"], event["correlation_id"]),
                    ("submit", 202, "worker-" + job_id),
                )
                self.assertEqual(
                    client.get(
                        "/investigations/private-id?value=private-query",
                        headers=headers,
                    ).status_code,
                    404,
                )
                denied = json.loads(logs.getvalue().splitlines()[-1])
                self.assertNotIn("investigation_id", denied)
                for private in (token, "private-id", "private-query", "submission_key"):
                    self.assertNotIn(private, logs.getvalue())
                self.assertEqual(
                    client.get(
                        f"/investigations/{job_id}/report", headers=headers
                    ).json(),
                    {"report": "authorized"},
                )
                with patch.object(
                    report, "read", side_effect=RuntimeError("private evidence")
                ):
                    failure = client.get(
                        f"/investigations/{job_id}/report", headers=headers
                    )
                self.assertEqual(failure.status_code, 500)
                self.assertNotIn("private evidence", logs.getvalue() + failure.text)
                report.denied = True
                self.assertEqual(
                    client.get(
                        f"/investigations/{job_id}/report", headers=headers
                    ).status_code,
                    404,
                )
                self.assertEqual(
                    client.post(
                        "/investigations", json=request, headers=headers
                    ).json()["investigation_id"],
                    job_id,
                )
                self.assertEqual(
                    client.get(
                        f"/investigations/{job_id}", headers=headers
                    ).status_code,
                    200,
                )
                grants.grant = InvestigationGrant(
                    "scope:a", "test", frozenset({"orders"}), frozenset({"read"})
                )
                self.assertEqual(
                    client.post(
                        f"/investigations/{job_id}/cancel", headers=headers
                    ).status_code,
                    404,
                )
                grants.grant = InvestigationGrant(
                    "scope:a",
                    "test",
                    frozenset({"orders"}),
                    frozenset({"read", "cancel"}),
                )
                self.assertEqual(
                    client.post(
                        f"/investigations/{job_id}/cancel", headers=headers
                    ).json()["status"],
                    "cancelled",
                )
                grants.grant = InvestigationGrant(
                    "scope:other", "test", frozenset({"orders"}), frozenset({"read"})
                )
                self.assertEqual(
                    client.get(
                        f"/investigations/{job_id}", headers=headers
                    ).status_code,
                    404,
                )
