"""Controlled tools, evidence selection and model steps for one investigation."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from trace_app.evidence.models import _parse_utc
from trace_app.evidence.queries import EvidenceQuery
from trace_app.investigation.assessment_context import (
    AssessmentBoundaryError,
    AssessmentContext,
    ToolCitationResolver,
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
    EvidencePackage,
    build_evidence_package,
)
from trace_app.investigation.execution import (
    ExecutionRejected,
    ExecutionSession,
)
from trace_app.investigation.models import Investigation
from trace_app.investigation.provider import (
    ModelCallBounds,
)
from trace_app.investigation.provider_policy import (
    EvidenceSelection,
    InvestigationFrame,
    PolicyModelProvider,
    ProtectedModelResponse,
    ProviderCall,
    ProviderScope,
)
from trace_app.investigation.tools import (
    CitationArguments,
    EvidenceArguments,
    KnowledgeArguments,
    ToolSession,
)
from trace_app.knowledge.models import canonical, digest

WORKFLOW_PROMPT = "investigation-assessment.v1"


@dataclass(frozen=True, slots=True)
class WorkflowOptions:
    next_check: bool = False
    correction: bool = False
    evidence_only: bool = False

    def __post_init__(self) -> None:
        if any(
            type(value) is not bool
            for value in (self.next_check, self.correction, self.evidence_only)
        ):
            raise ValueError("Workflow options require explicit booleans.")
        if self.evidence_only and (self.next_check or self.correction):
            raise ValueError("Evidence-only investigations cannot request model steps.")

    def should_correct(self, validation: AssessmentValidation) -> bool:
        return (
            self.correction
            and validation.outcome == "rejected"
            and validation.reason
            not in ("access_denied", "citation_denied", "invalid_review")
        )


def source_content(package: EvidencePackage) -> dict[str, tuple[str, str]]:
    """Exact local projections; independent authorities must resolve current originals."""
    if package.data is None:
        return {}
    data = package.data
    result = {
        event["evidence_id"]: (
            event["record"]["source_revision"],
            canonical({key: event[key] for key in ("kind", "record", "payload")}),
        )
        for event in data["timeline"]["events"]
    }
    context = data["knowledge"]["context"]["data"]
    result.update(
        {
            p["citation_id"]: (
                context["citations"][p["citation_id"]]["metadata"]["source_revision"],
                canonical(
                    {"passage": p, "citation": context["citations"][p["citation_id"]]}
                ),
            )
            for p in context["passages"]
        }
    )
    return result


def select_context(
    package: EvidencePackage,
    scope: ProviderScope,
    history: tuple[ProtectedModelResponse, ...] = (),
) -> tuple[EvidencePackage, tuple[EvidenceSelection, ...]]:
    """Keep bounded representatives; disclose every model-context omission locally."""
    data = json.loads(canonical(package.data))
    events = data["timeline"]["events"]
    chosen: set[str] = set()
    for kind, count in (("log", 2), ("metric", 1), ("deployment", 1)):
        chosen.update(
            e["evidence_id"] for e in [e for e in events if e["kind"] == kind][-count:]
        )
    passages = data["knowledge"]["context"]["data"]["passages"]
    knowledge_ids = [p["citation_id"] for p in passages[:2]]
    retained = {v.citation_id for prior in history for v in prior.citation_views(scope)}
    data["model_context_omissions"] = {
        "evidence": [
            e["evidence_id"]
            for e in events
            if e["evidence_id"] not in chosen | retained
        ],
        "knowledge": [
            p["citation_id"] for p in passages[2:] if p["citation_id"] not in retained
        ],
    }
    prepared = EvidencePackage(
        package.status,
        data,
        digest(canonical(data)),
        scope.investigation_id,
        package.audits,
        None,
    )
    content = source_content(prepared)
    ids = [
        e["evidence_id"] for e in events if e["evidence_id"] in chosen
    ] + knowledge_ids
    selections = tuple(
        EvidenceSelection(identity, content[identity][0], ("content",))
        for identity in ids
    )
    return prepared, selections


def merge_packages(
    previous: EvidencePackage, current: EvidencePackage
) -> EvidencePackage:
    """Retain history mappings, with finite whole quotes and changed sources rejected."""
    if previous.data is None or current.data is None:
        raise AssessmentBoundaryError("invalid_context")
    if previous.data["timeline"] != current.data["timeline"]:
        raise AssessmentBoundaryError("citation_mismatch")
    data = json.loads(canonical(current.data))
    old = previous.data["knowledge"]["context"]["data"]
    new = data["knowledge"]["context"]["data"]
    passages = {p["citation_id"]: p for p in new["passages"]}
    citations = dict(new["citations"])
    for p in old["passages"]:
        identity = p["citation_id"]
        mapping = old["citations"][identity]
        if identity in passages and (
            passages[identity] != p or citations[identity] != mapping
        ):
            raise AssessmentBoundaryError("citation_mismatch")
        passages[identity], citations[identity] = p, mapping
    if len(passages) > 10:
        raise AssessmentBoundaryError("invalid_context")
    new.update(passages=list(passages.values()), citations=citations)
    knowledge = data["knowledge"]["context"]
    knowledge["used_bytes"] = len(canonical(new).encode())
    knowledge["budget"] = {"max_bytes": 16_384, "max_passages": 10}
    if knowledge["used_bytes"] > 16_384:
        raise AssessmentBoundaryError("invalid_context")
    knowledge["incomplete"] |= previous.data["knowledge"]["context"]["incomplete"]
    knowledge["omitted"] += previous.data["knowledge"]["context"]["omitted"]
    data["references"]["knowledge"] = sorted(citations)
    data["missing_knowledge"] = not passages
    data["incomplete"] |= previous.data["incomplete"]
    return EvidencePackage(
        "partial" if data["incomplete"] else "complete",
        data,
        digest(canonical(data)),
        current.investigation_id,
        previous.audits + current.audits,
        None,
    )


@dataclass(frozen=True, slots=True)
class InvestigationHarness:
    tools: ToolSession
    provider: PolicyModelProvider | None
    execution: ExecutionSession
    scope: ProviderScope
    options: WorkflowOptions

    def __post_init__(self) -> None:
        tools, execution, scope = self.tools, self.execution, self.scope
        provider, options = self.provider, self.options
        required_calls = (
            0 if options.evidence_only else 1 + options.next_check + options.correction
        )
        if (
            tools.execution is not execution
            or tools.investigation_id != scope.investigation_id
            or execution.identity.investigation_id != scope.investigation_id
            or execution.identity.access_scope != tools.scope.evidence.access_scope
            or provider is not None
            and (provider.execution is not execution or provider.scope != scope)
            or required_calls > execution.policy.max_model_calls
            or options.correction
            and execution.policy.max_corrections < 1
        ):
            raise ValueError(
                "Workflow requires matching scope and one shared execution policy."
            )

    def validator(
        self, package: EvidencePackage, reviews: SupportReviewReader
    ) -> AssessmentValidator:
        context = AssessmentContext.from_package(package, self.scope)
        return AssessmentValidator(
            context, ToolCitationResolver(self.tools, context), reviews
        )

    def follow_up(
        self, package: EvidencePackage, response: ProtectedModelResponse, query: str
    ) -> str:
        if not self.options.next_check:
            raise AssessmentBoundaryError("policy_rejected")
        report = AssessmentReport.from_dict(response.structured_response(self.scope))
        self._check_proposal(report, package, response)
        call = report.next_check
        result = self.tools.invoke(call.name, call.to_arguments())
        if result.payload.status not in ("ok", "empty", "partial"):
            raise ExecutionRejected(result.payload.status)
        if isinstance(call.arguments, KnowledgeArguments):
            return call.arguments.request.query
        return query

    def gather(self, query: EvidenceQuery, knowledge_query: str) -> EvidencePackage:
        package = build_evidence_package(
            self.tools,
            investigation_id=self.scope.investigation_id,
            query=query,
            knowledge_query=knowledge_query,
        )
        if package.status == "failed":
            detail = package.failure or {}
            logging.getLogger("trace_app.worker").warning(
                "evidence_failed investigation_id=%s tool=%s status=%s reason=%s",
                self.scope.investigation_id,
                detail.get("tool"),
                detail.get("status"),
                detail.get("reason"),
                extra={"event": "workflow.evidence.failed"},
            )
            raise AssessmentBoundaryError("execution_failure")
        return package

    def generate(
        self,
        package: EvidencePackage,
        selections: tuple[EvidenceSelection, ...],
        job: Investigation,
        phase: str,
        *,
        history: tuple[ProtectedModelResponse, ...] = (),
        reason: str | None = None,
    ) -> ProtectedModelResponse:
        assert self.provider is not None and package.data is not None
        self.execution.checkpoint()
        admitted = {s.evidence_id for s in selections}
        for prior in history:
            admitted.update(v.citation_id for v in prior.citation_views(self.scope))
        frame = InvestigationFrame(
            job.request.service,
            job.request.environment,
            job.request.window_start,
            job.request.window_end,
            tuple(
                e["evidence_id"]
                for e in package.data["timeline"]["events"]
                if e["evidence_id"] in admitted
            ),
            AssessmentContext.from_package(package, self.scope).gaps(),
            phase,
            reason,
        )
        return self.provider.generate(
            ProviderCall(
                WORKFLOW_PROMPT,
                selections,
                ModelCallBounds(
                    self.execution.policy.model_timeout_ms,
                    self.execution.policy.max_model_response_bytes,
                    self.execution.policy.max_output_tokens,
                ),
                history,
                "correction" if phase == "correction" else "initial",
                frame,
            )
        )

    def _check_proposal(
        self,
        report: AssessmentReport,
        package: EvidencePackage,
        response: ProtectedModelResponse,
    ) -> None:
        assert package.data is not None
        admitted = {v.citation_id for v in response.citation_views(self.scope)}
        if (
            not set(report.references()) <= admitted
            or report.source_gaps
            != AssessmentContext.from_package(package, self.scope).gaps()
            or report.candidate.timeline_evidence_ids
            != tuple(
                e["evidence_id"]
                for e in package.data["timeline"]["events"]
                if e["evidence_id"] in admitted
            )
        ):
            raise AssessmentBoundaryError("citation_not_admitted")
        arguments = report.next_check.arguments
        if isinstance(arguments, CitationArguments):
            citations = package.data["knowledge"]["context"]["data"]["citations"]
            if not any(
                key in admitted
                and ref["corpus_generation_id"] == arguments.generation_id
                and ref["chunk_id"] == arguments.chunk_id
                for key, ref in citations.items()
            ):
                raise AssessmentBoundaryError("citation_not_admitted")
        if isinstance(arguments, EvidenceArguments):
            if (
                arguments.evidence_id is not None
                and arguments.evidence_id not in admitted
            ):
                raise AssessmentBoundaryError("citation_not_admitted")
            proposed = arguments.query
            window = package.data["timeline"]["query"]
            if not (
                _parse_utc(window["window_start"])
                <= _parse_utc(proposed.window_start)
                <= _parse_utc(proposed.window_end)
                <= _parse_utc(window["window_end"])
            ):
                raise AssessmentBoundaryError("next_check_outside_window")
