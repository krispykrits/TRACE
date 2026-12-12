# Assessment and citation validation

The [workflow](../../src/trace_app/investigation/workflow.py) passes the admitted evidence context, citation resolver and current support reader to the [validator](../../src/trace_app/investigation/assessment_validation.py). The model may propose an assessment and a bounded next check. It cannot authorize a tool, review a claim or grant permission to act.

## Versioned schema

`investigation.assessment_schema.AssessmentReport` parses `assessment.v2`. The existing `CandidateReport` version `1` remains unchanged for #14 and historical scoring. All fields are required; unknown fields, excessive bytes/text/counts, duplicate claim/reference IDs and inconsistent supported/abstained states are rejected before acceptance.

| Field | Contract |
| --- | --- |
| `schema_version` | Exactly `assessment.v2`; the provider response must declare this response-schema ID |
| `assessment_status` | `supported` or `abstained`; execution failures have a separate validation outcome |
| `observations` | Claims with unique `claim_id`, nonempty statement and bounded cited IDs |
| `primary_hypothesis` | Claim/service/cause plus `contradicting_citations` and `causal_basis`; required for supported candidates, null for abstention |
| `alternative_hypotheses` | At most 20 competing hypotheses with the same closed fields |
| `uncertainty` | Required qualitative text; no confidence/causal-probability field |
| `missing_evidence` | Bounded explanations, required when the supplied source inventory has gaps |
| `source_gaps` | Exact disclosed inventory/knowledge/omission IDs from the supplied context |
| `abstention_reason` | Required for abstention, null for supported candidates; independent outcome review checks its justification |
| `next_check` | Fixed read-only tool, validated arguments and nonempty rationale; evidence windows cannot exceed the supplied window |
| `timeline_evidence_ids` | The supplied deterministic ordering of admitted evidence IDs; models cannot reorder or omit them |

The report is bounded to 65,536 serialized bytes, 100 claims, 2,000 characters per text field and 32 references per claim/contradiction list. These are implementation ceilings, not owner-defined quality targets. Supporting and contradicting references must be separate. Primary causal basis requires `mechanism`; `temporal_only`, `score_only` and `context_only` cannot become a supported primary diagnosis. Declaring a mechanism does not prove it: independent support review still applies. Alternatives can retain weaker bases as possibilities to check.

## Review and publication

| Outcome | Meaning |
| --- | --- |
| `accepted` | Schema/current citations/gaps/bounds pass; every claim and outcome has agreed trusted supported review |
| `review_required` | IDs are valid, but at least one support decision is unreviewed, indeterminate or disputed |
| `rejected` | Malformed report, invalid/denied/mismatched reference, policy violation or an unsupported claim |
| `execution_failed` | Tool/storage/review dependency failure; this is never completed abstention |

Citation checks bind the admitted text, source identity, revision, service and time window. Each claim needs a separate support judgment under the [review rubric](development-evaluation.md#citation-support-review-rubric). Missing or indeterminate reviews stay visible. An abstention describes insufficient evidence. A failed execution gives no diagnostic verdict.

An active job may reuse the validated review packet after rechecking its grants and sources. Saved report reads revalidate current permissions, source revisions and required support decisions. The [historical contract](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/architecture/validated-assessments.md) records the original schema projection and review details.
