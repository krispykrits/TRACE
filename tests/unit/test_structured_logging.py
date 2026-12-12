"""Deterministic tests for structured logging and redaction."""

from __future__ import annotations

import io
import json
import logging
import unittest
from datetime import datetime

from trace_app.runtime.logging import configure_logging


class StructuredLoggingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.output = io.StringIO()
        self.correlation_id = configure_logging(
            level="INFO",
            secret_values=("fixture-secret-123",),
            stream=self.output,
            correlation_id="investigation-42",
        )

    def tearDown(self) -> None:
        logging.getLogger("trace_app").handlers.clear()

    def test_emits_parseable_correlated_json_with_required_fields(self) -> None:
        logging.getLogger("trace_app.evidence").info(
            "Evidence query completed.",
            extra={
                "event": "evidence.query.completed",
                "tool_attempt_id": "tool-attempt-7",
                "source_version": "fixture-v1",
            },
        )

        record = json.loads(self.output.getvalue())
        self.assertEqual(record["level"], "INFO")
        self.assertEqual(record["component"], "evidence")
        self.assertEqual(record["correlation_id"], self.correlation_id)
        self.assertEqual(record["event"], "evidence.query.completed")
        self.assertEqual(record["tool_attempt_id"], "tool-attempt-7")
        self.assertEqual(record["source_version"], "fixture-v1")
        datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))

    def test_hosted_log_keeps_usage_unknown_and_drops_untrusted_fields(self) -> None:
        configure_logging(stream=self.output, hosted=True)
        logger = logging.getLogger("trace_app.execution")
        try:
            raise RuntimeError("private error")
        except RuntimeError:
            logger.exception(
                "private message",
                extra={
                    "event": "execution.call",
                    "kind": "model",
                    "outcome": "timeout",
                    "usage": {
                        "availability": "unavailable",
                        "input_tokens": None,
                        "prompt": "private prompt",
                    },
                    "evidence_ids": ["private reference"],
                    "configuration": {"credential": "private secret"},
                    "provider_operation_id": "private provider text",
                    "response": "private response",
                },
            )
        logger.info("private event without approved fields")
        self.assertNotIn("private", self.output.getvalue())
        event = json.loads(self.output.getvalue())
        self.assertEqual(
            event["usage"], {"availability": "unavailable", "input_tokens": None}
        )
        self.assertIsNone(event["estimated_cost_nusd"])
        self.assertEqual(len(event["provider_operation_sha256"]), 64)

    def test_redacts_secret_fields_values_and_exception_text(self) -> None:
        logger = logging.getLogger("trace_app.provider")
        try:
            raise RuntimeError("provider rejected fixture-secret-123")
        except RuntimeError:
            logger.exception(
                "Request failed for fixture-secret-123",
                extra={
                    "authorization": "Bearer fixture-secret-123",
                    "nested": {"api_key": "fixture-secret-123"},
                },
            )

        output = self.output.getvalue()
        self.assertNotIn("fixture-secret-123", output)
        record = json.loads(output)
        self.assertIn("[REDACTED]", record["message"])
        self.assertEqual(record["authorization"], "[REDACTED]")
        self.assertEqual(record["nested"]["api_key"], "[REDACTED]")
        self.assertIn("[REDACTED]", record["exception"])

    def test_token_metrics_are_numeric_and_credential_tokens_remain_redacted(
        self,
    ) -> None:
        logging.getLogger("trace_app.models").info(
            "Provider usage.",
            extra={
                "usage": {
                    "input_tokens": 23,
                    "output_tokens": None,
                    "total_tokens": 23,
                },
                "untrusted": {
                    "input_tokens": "fixture-secret-123",
                    "output_tokens": True,
                },
                "access_token": "fixture-secret-123",
            },
        )
        record = json.loads(self.output.getvalue())
        self.assertEqual(
            record["usage"],
            {"input_tokens": 23, "output_tokens": None, "total_tokens": 23},
        )
        self.assertEqual(
            record["untrusted"],
            {"input_tokens": "[REDACTED]", "output_tokens": "[REDACTED]"},
        )
        self.assertEqual(record["access_token"], "[REDACTED]")


if __name__ == "__main__":
    unittest.main()
