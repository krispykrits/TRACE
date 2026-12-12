# Capstone delivery plan

[Roadmap](https://github.com/krispykrits/TRACE/issues/9) · [Project status](https://github.com/users/krispykrits/projects/2/views/4) · [Milestones](https://github.com/krispykrits/TRACE/milestones)

Sprint numbers group provisional scope. The [original plan](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/planning/capstone-project-plan.md) preserves the full requirements, alternatives and evidence checklist. The [application architecture](../architecture.md) describes the current implementation. PR [#104](https://github.com/krispykrits/TRACE/pull/104) retired the operator CLI. Use the HTTP API for investigations and Python modules for offline comparisons.

## Releases and acceptance

| Stage | Evidence required |
| --- | --- |
| S1–S6 local readiness | Synthetic investigations, complete authorized timelines, protected assessments, security and recovery checks, offline comparisons and owner handoff. See [#68](https://github.com/krispykrits/TRACE/issues/68). |
| S7 redesign | Verify component ownership, independent builds, offline reproduction, API and worker boundaries, shared dispatch and recovery under [#100](https://github.com/krispykrits/TRACE/issues/100). |
| Local diagnostic acceptance | After the owner reviews the redesign, [#87](https://github.com/krispykrits/TRACE/issues/87) supplies authorized Azure comparisons and [#65](https://github.com/krispykrits/TRACE/issues/65) records the owner’s claim review and explicit quality decision. |
| S8–S9 Cloud MVP | Versioned release, persistent state, scoped identities, monitoring, hosted incident investigation, tested recovery, cost controls and teardown under [#60](https://github.com/krispykrits/TRACE/issues/60). Diagnostic acceptance is required before hosted acceptance. |
| S10–S18 full capstone | Evaluated ML, a five-arm study, interactive investigation and ranked responses, separate approval and remediation, operational hardening and defense. |

## S6 readiness and S7 diagnostic handoff

[ADR 0022](../adr/0022-sprint-06-readiness-and-sprint-07-diagnostics.md) separates demonstrated mechanics from diagnostic quality. Keep the [approved protocol](local-mvp-acceptance.md), [owner decisions](local-mvp-owner-decisions-2026-10-16.md) and [40-call revision](local-mvp-tool-budget-adjustment-2026-10-16.md) bound to their original artifacts.

The three comparison arms are a model given only the brief, a deterministic evidence bundle, and retrieval with tools and a model. Verify current source permissions, provider configuration, spending, run limits, human review and owner approval before paid execution. Record failed, indeterminate and missing outcomes. A deployment or connector smoke test cannot establish diagnosis quality.

## Delivery sequence

- **S7–S9** · [#56](https://github.com/krispykrits/TRACE/issues/56) packages TRACE. [#57](https://github.com/krispykrits/TRACE/issues/57) owns PostgreSQL migration and [#58](https://github.com/krispykrits/TRACE/issues/58) owns the API and worker. [#108](https://github.com/krispykrits/TRACE/issues/108) covers reproducible infrastructure. [#59](https://github.com/krispykrits/TRACE/issues/59) covers telemetry. [#89](https://github.com/krispykrits/TRACE/issues/89) and [#98](https://github.com/krispykrits/TRACE/issues/98) track documentation and private artifact storage.
- **Monitored services** · Build independent .NET Order and Payment services, export instrumented JSON and record controlled failures. Import with provenance before introducing bounded live Azure queries. [#70](https://github.com/krispykrits/TRACE/issues/70) through [#76](https://github.com/krispykrits/TRACE/issues/76) cover the testbed and owner-led comparison.
- **S10–S12** · Expand all six incident families. Measure baselines, evaluate an appropriate ML contribution and improve retrieval and tool use against measured gaps. Retain negative results and the evidence-only path.
- **S13** · Compare model only, retrieval, tools, retrieval with tools, and retrieval with tools and ML. Use common briefs and budgets. Record quality, reliability, latency, usage, cost and failures. Preserve related groups and hold out final-test data.
- **S14–S15** · Deliver the [web workflow](https://github.com/krispykrits/TRACE/issues/97) before pilot use. Rank applicable rollback, corrective change, mitigation, investigation and observation or escalation options. Mark the recommendation and explain evidence, uncertainty, benefits, risks, prerequisites, verification and recovery. See [ADR 0018](../adr/0018-flexible-ml-and-ranked-response-options.md).
- **S16–S18** · Freeze inputs, thresholds, corpus, configuration and analysis before opening final-test data. Report unseen variants separately from unseen families. Reproduce results, document limitations and prepare the demonstration and defense.

## Independent Operational Pilot

Obtain permitted representative recordings before replay or read-only shadow use. Compare time to useful evidence, quality and reliability against the operator’s normal workflow and a deterministic bundle. Predeclare utility, access, retention, support and feedback requirements. Keep controlled testbed evidence separate.

## Response and production-remediation gate

Recommendation, review, selection and execution approval are separate decisions. Code changes require reviewed PRs, tests and a release. Operational actions require a separately authorized executor with scoped credentials, an approved target and catalog action, state checks, finite limits, reconciliation and recovery. Demonstrate staging first, then verify the actual resource and health outcome on an authorized production workload. An unavailable target or missing permission remains a blocker. See the [original remediation criteria](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/planning/production-remediation-scope.md).
