"""One prescribed read-only investigation; model text cannot select its authority."""

from __future__ import annotations

import json
import logging
import math
import time
import uuid
import weakref
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Protocol

from trace_app.evidence.queries import EvidenceQuery
from trace_app.investigation.assessment import ReportInputError
from trace_app.investigation.assessment_context import (
    AssessmentBoundaryError,
)
from trace_app.investigation.assessment_schema import (
    AssessmentReport,
)
from trace_app.investigation.assessment_validation import (
    AssessmentValidation,
    AssessmentValidator,
    SupportReviewReader,
)
from trace_app.investigation.bundle import (
    BUNDLE_VERSION,
    EvidencePackage,
)
from trace_app.investigation.diagnostics import safe_traceback
from trace_app.investigation.execution import (
    ExecutionIdentity,
    ExecutionRejected,
    ExecutionSession,
)
from trace_app.investigation.harness import (
    WORKFLOW_PROMPT as WORKFLOW_PROMPT,
)
from trace_app.investigation.harness import (
    InvestigationHarness,
    merge_packages,
    select_context,
    source_content,
)
from trace_app.investigation.harness import (
    WorkflowOptions as WorkflowOptions,
)
from trace_app.investigation.models import Investigation, StoreStateError
from trace_app.investigation.provider import (
    ModelErrorCode,
    ModelProviderError,
)
from trace_app.investigation.provider_policy import (
    AuthorizedEvidence,
    EvidenceAuthority,
    EvidenceSelection,
    PolicyModelProvider,
    ProtectedModelResponse,
    ProviderScope,
    Sensitivity,
    SourceAccessPolicy,
    SourceKind,
)
from trace_app.investigation.tools import (
    ToolSession,
)
from trace_app.knowledge.models import canonical

WORKFLOW_VERSION = "bounded-investigator.v1"
ARTIFACT_VERSION = "investigation-result.v2"
WORKFLOW_TRANSITIONS = {
    "started": {"gathering"},
    "gathering": {"model", "evidence_only"},
    "model": {"checking", "validating"},
    "checking": {"regathering"},
    "regathering": {"refining"},
    "refining": {"validating"},
    "validating": {"correcting", "publishing"},
    "correcting": {"validating"},
    "publishing": set(),
    "evidence_only": set(),
    "failed": set(),
}
_ISSUED: weakref.WeakSet[WorkflowPublication] = weakref.WeakSet()


@dataclass(frozen=True, slots=True, weakref_slot=True, eq=False)
class WorkflowPublication:
    identity: ExecutionIdentity
    artifact_id: str
    outcome: str
    assessment_status: str
    sensitivity: str
    _body_json: str = field(repr=False)
    _metadata_json: str = field(repr=False)

    def metadata(self) -> dict[str, Any]:
        return json.loads(self._metadata_json)

    def is_issued(self) -> bool:
        return self in _ISSUED

    def storage_body(self) -> str:
        """Private storage-port payload, never telemetry or an inspection API."""
        if not self.is_issued():
            raise StoreStateError("Workflow publication is not issued.")
        return self._body_json


class WorkflowStore(Protocol):
    def close(self) -> None: ...
    def get_investigation(self, identity: ExecutionIdentity) -> Investigation: ...
    def start(self, identity: ExecutionIdentity, *, at: datetime) -> None: ...
    def phase(
        self, identity: ExecutionIdentity, name: str, *, at: datetime
    ) -> None: ...
    def retain(
        self,
        identity: ExecutionIdentity,
        package: EvidencePackage,
        *,
        at: datetime,
        access_binding: dict[str, object] | None = None,
    ) -> str: ...
    def publish(self, publication: WorkflowPublication, *, at: datetime) -> None: ...
    def fail(self, identity: ExecutionIdentity, code: str, *, at: datetime) -> str: ...


@dataclass(frozen=True, slots=True)
class WorkflowResult:
    _owner: BoundedInvestigation = field(repr=False)
    _package: EvidencePackage | None = field(repr=False)
    _publication: WorkflowPublication | None = field(repr=False)
    _response: ProtectedModelResponse | None = field(repr=False)
    _validator: AssessmentValidator | None = field(repr=False)
    _tasks_json: str = field(repr=False)
    execution_status: str
    validation_outcome: str
    failure_code: str | None
    artifact_ids: tuple[str, ...]

    def metadata(self) -> dict[str, object]:
        return {
            "workflow_version": WORKFLOW_VERSION,
            "investigation_id": self._owner.execution.identity.investigation_id,
            "attempt_id": self._owner.execution.identity.attempt_id,
            "correlation_id": self._owner.execution.identity.correlation_id,
            "execution_status": self.execution_status,
            "validation_outcome": self.validation_outcome,
            "failure_code": self.failure_code,
            "artifact_ids": list(self.artifact_ids),
            "evidence_available": self._package is not None
            and self._package.data is not None,
            "mutation_authority": False,
        }

    def read(self, scope: ProviderScope) -> dict[str, Any]:
        """Local delivery, with fresh source/review grants and no resumed tool dispatch."""
        if scope != self._owner.scope:
            raise AssessmentBoundaryError("access_denied")
        if self._package is not None:
            self._owner.check_source_access(self._package)
        if self._response is not None:
            self._response.structured_response(scope)
        if self.validation_outcome == "accepted":
            try:
                support = (
                    self._validator.recheck_support(scope, json.loads(self._tasks_json))
                    if self._validator
                    else "unreviewed"
                )
            except Exception:
                raise AssessmentBoundaryError("execution_failure") from None
            if support != "supported":
                raise AssessmentBoundaryError("support_not_accepted")
        # Recheck after reviews, since the reader may have revoked source permission.
        if self._package is not None:
            self._owner.check_source_access(self._package)
        if self._response is not None:
            self._response.structured_response(scope)
        return {
            **self.metadata(),
            "sensitivity": self._publication.sensitivity
            if self._publication
            else "unknown",
            "evidence": self._package.to_dict() if self._package is not None else None,
            "assessment": json.loads(self._publication.storage_body())
            if self._publication
            else None,
        }


class BoundedInvestigation:
    def __init__(
        self,
        store: WorkflowStore,
        tools: ToolSession,
        provider: PolicyModelProvider | None,
        authority: EvidenceAuthority,
        reviews: SupportReviewReader,
        execution: ExecutionSession,
        scope: ProviderScope,
        *,
        options: WorkflowOptions = WorkflowOptions(),
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.harness = InvestigationHarness(tools, provider, execution, scope, options)
        self.store = store
        self.authority, self.reviews, self.execution, self.scope = (
            authority,
            reviews,
            execution,
            scope,
        )
        self._clock = clock

    def _at(self) -> datetime:
        return datetime.fromtimestamp(self._clock(), timezone.utc)

    def close(self) -> None:
        try:
            self.store.close()
        finally:
            self.execution.close()

    def check_source_access(self, package: EvidencePackage) -> None:
        sources = source_content(package)
        try:
            resolve_many = getattr(self.authority, "resolve_many", None)
            records = (
                resolve_many(self.scope, tuple(sources))
                if callable(resolve_many)
                else {
                    identity: self.authority.resolve(self.scope, identity)
                    for identity in sources
                }
            )
        except Exception:
            raise AssessmentBoundaryError("execution_failure") from None
        for identity, (revision, content) in sources.items():
            record = records.get(identity)
            if (
                not isinstance(record, AuthorizedEvidence)
                or record.evidence_id != identity
                or record.revision != revision
                or record.access_allowed is not True
                or record.identifiers_reviewed is not True
                or not math.isfinite(record.expires_at)
                or record.expires_at <= self._clock()
                or record.kind == SourceKind.EVALUATOR
                or not any(
                    f.name == "content" and f.value == content for f in record.fields
                )
            ):
                raise AssessmentBoundaryError("access_denied")

    def _phase(self, phase: str) -> None:
        self.execution.checkpoint()
        self.store.phase(self.execution.identity, phase, at=self._at())
        logging.getLogger("trace_app.workflow").info(
            "Investigation phase entered.",
            extra={
                "event": "workflow.phase",
                "phase": phase,
                "workflow_version": WORKFLOW_VERSION,
                "investigation_id": self.scope.investigation_id,
                "attempt_id": self.execution.identity.attempt_id,
                "correlation_id": self.execution.identity.correlation_id,
            },
        )

    def run(self) -> WorkflowResult:
        package: EvidencePackage | None = None
        response: ProtectedModelResponse | None = None
        validator: AssessmentValidator | None = None
        publication: WorkflowPublication | None = None
        artifacts: list[str] = []
        tasks: list[dict[str, Any]] = []
        validation = AssessmentValidation(
            "not_performed", None, "unchecked", "unchecked"
        )
        started = False
        status, failure = "failed", None
        failure_error: BaseException | None = None
        try:
            job = self.store.get_investigation(self.execution.identity)
            if (
                job.request.service
                not in self.harness.tools.scope.evidence.allowed_services
                or job.request.environment
                != self.harness.tools.scope.evidence.environment
            ):
                raise AssessmentBoundaryError("scope_mismatch")
            self.execution.checkpoint()
            self.store.start(self.execution.identity, at=self._at())
            started = True
            self._phase("gathering")
            query = EvidenceQuery(job.request.window_start, job.request.window_end, 20)
            knowledge_query = (
                f"{job.request.service} incident errors latency deployments"
            )
            package = self.harness.gather(query, knowledge_query)
            artifacts.append(self._retain(package))
            self.check_source_access(package)
            if self.harness.options.evidence_only:
                self.execution.stop("completed")
                self.store.phase(
                    self.execution.identity, "evidence_only", at=self._at()
                )
                status = "completed"
            else:
                if self.harness.provider is None:
                    raise ModelProviderError(ModelErrorCode.MODEL_UNAVAILABLE)
                package, selections = select_context(package, self.scope)
                self._phase("model")
                response = self.harness.generate(package, selections, job, "draft")
                if self.harness.options.next_check:
                    self._phase("checking")
                    knowledge_query = self.harness.follow_up(
                        package, response, knowledge_query
                    )
                    self._phase("regathering")
                    package = merge_packages(
                        package, self.harness.gather(query, knowledge_query)
                    )
                    artifacts.append(self._retain(package))
                    package, selections = select_context(
                        package, self.scope, (response,)
                    )
                    self._phase("refining")
                    response = self.harness.generate(
                        package, selections, job, "after_check", history=(response,)
                    )
                self._phase("validating")
                validator = self.harness.validator(package, self.reviews)
                validation = validator.validate(
                    response, self.scope, _prepare_packet=True
                )
                if self.harness.options.should_correct(validation):
                    self._phase("correcting")
                    response = self.harness.generate(
                        package,
                        selections,
                        job,
                        "correction",
                        history=(response,),
                        reason=validation.reason,
                    )
                    self._phase("validating")
                    validation = validator.validate(
                        response, self.scope, _prepare_packet=True
                    )
                if (
                    validation.outcome not in ("accepted", "review_required")
                    or validation.assessment is None
                ):
                    if validation.reason in (
                        "expired",
                        "cancelled",
                        "budget_exhausted",
                    ):
                        raise ExecutionRejected(validation.reason)
                    raise AssessmentBoundaryError(
                        validation.reason or "execution_failure"
                    )
                if (
                    validation.outcome == "review_required"
                    and validation._review_packet_json is not None
                    and self.harness.tools.revalidate_scope()
                ):
                    self.check_source_access(package)
                    packet = json.loads(validation._review_packet_json)
                else:
                    packet = validation.assessment.review_packet(self.scope)
                tasks = packet["tasks"]
                body = (
                    validation.assessment.read(self.scope)
                    if validation.outcome == "accepted"
                    else packet
                )
                if package.data is None:
                    raise AssessmentBoundaryError("execution_failure")
                body["captured_timeline"] = package.data["timeline"]
                body["model_context_omissions"] = package.data.get(
                    "model_context_omissions", {}
                )
                self._phase("publishing")
                self.check_source_access(package)
                report = AssessmentReport.from_dict(body["report"])
                evidence_binding = self._binding(package)
                metadata = {
                    **validation.metadata(),
                    **response.metadata(),
                    "workflow_version": WORKFLOW_VERSION,
                    "artifact_version": ARTIFACT_VERSION,
                    "bundle_version": BUNDLE_VERSION,
                    "artifact_id": uuid.uuid4().hex,
                    "citation_ids": list(report.references()),
                    "response_access": response.storage_binding(self.scope),
                    "evidence_access": evidence_binding,
                    "review_tasks": [
                        {"binding_id": t["binding_id"], "claim_id": t["claim_id"]}
                        for t in tasks
                    ],
                    "evidence_artifact_ids": list(artifacts),
                    "mutation_authority": False,
                }
                publication = WorkflowPublication(
                    self.execution.identity,
                    str(metadata["artifact_id"]),
                    validation.outcome,
                    report.candidate.assessment_status
                    if validation.outcome == "accepted"
                    else "pending",
                    max(
                        response.sensitivity,
                        Sensitivity[str(evidence_binding["sensitivity"]).upper()],
                    ).name.lower(),
                    canonical(body),
                    canonical(metadata),
                )
                _ISSUED.add(publication)
                self.execution.stop("completed")
                self.store.publish(publication, at=self._at())
                artifacts.append(publication.artifact_id)
                status = "completed"
        except KeyboardInterrupt as error:
            failure_error = error
            failure = "cancelled"
        except ModelProviderError as error:
            failure_error = error
            failure = error.code.value
        except ExecutionRejected as error:
            failure_error = error
            failure = (
                error.outcome
                if error.outcome
                in (
                    "cancelled",
                    "expired",
                    "timeout",
                    "budget_exhausted",
                    "audit_unavailable",
                )
                else "execution_stopped"
            )
        except ReportInputError as error:
            failure_error = error
            failure = "malformed_assessment"
        except AssessmentBoundaryError as error:
            failure_error = error
            failure = error.code
        except StoreStateError as error:
            failure_error = error
            failure = "attempt_not_active"
        except Exception as error:
            failure_error = error
            failure = "dependency_failure"
        if failure_error is not None:
            logging.getLogger("trace_app.worker").error(
                "workflow_failed investigation_id=%s failure_code=%s\n%s",
                self.scope.investigation_id,
                failure,
                safe_traceback(failure_error),
                extra={"event": "workflow.failed"},
            )
        if failure is not None:
            publication = None
            if started:
                try:
                    status = self.store.fail(
                        self.execution.identity, failure, at=self._at()
                    )
                except Exception:
                    failure = "audit_unavailable"
                try:
                    self.execution.stop(
                        "cancelled" if status == "cancelled" else "failed"
                    )
                except ExecutionRejected:
                    pass
        logging.getLogger("trace_app.workflow").info(
            "Investigation workflow finished.",
            extra={
                "event": "workflow.finished",
                "execution_configuration_id": self.execution.policy.configuration_id,
                "evidence_status": package.status if package else None,
                "timeline_truncated": package.data["timeline"]["truncated"]
                if package and package.data
                else None,
                "knowledge_omitted": len(
                    package.data["knowledge"]["context"]["omitted"]
                )
                if package and package.data
                else None,
                "workflow_version": WORKFLOW_VERSION,
                "investigation_id": self.scope.investigation_id,
                "attempt_id": self.execution.identity.attempt_id,
                "correlation_id": self.execution.identity.correlation_id,
                "execution_status": status,
                "validation_outcome": validation.outcome,
                "failure_code": failure,
            },
        )
        return WorkflowResult(
            self,
            package,
            publication,
            response,
            validator,
            canonical(tasks),
            status,
            validation.outcome,
            failure,
            tuple(artifacts),
        )

    def _binding(self, package: EvidencePackage) -> dict[str, object]:
        content = source_content(package)
        return SourceAccessPolicy(self.authority, self.scope, clock=self._clock).bind(
            tuple(
                EvidenceSelection(identity, revision, ("content",))
                for identity, (revision, _) in content.items()
            ),
            expected_content={
                identity: value for identity, (_, value) in content.items()
            },
        )

    def _retain(self, package: EvidencePackage) -> str:
        # Retain failed/denied evidence privately too, but never disclose an unbound artifact.
        try:
            binding = self._binding(package)
            binding["configuration"] = (
                self.harness.provider.configuration_metadata()
                if self.harness.provider
                else {"provider": "none", "mode": "evidence_only"}
            )
        except Exception:
            binding = None
        return self.store.retain(
            self.execution.identity, package, at=self._at(), access_binding=binding
        )
