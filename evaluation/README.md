# Evaluating TRACE

Run from the repository root with [test PostgreSQL](../docs/development.md#postgresql-integration) running and `TRACE_TEST_POSTGRES_DSN` exported. The commands below use synthetic inputs without contacting Azure. Keep evaluation labels, fault schedules, reviewer decisions and held-out answers outside application inputs, the search corpus and the runtime image.

## Investigation

```sh
out=$(mktemp -d)
uv run --locked python -m evaluation.investigator run --output "$out/investigator"
uv run --locked python -m evaluation.investigator rescore --run-dir "$out/investigator"
```

The [ten-case suite](investigator_protocol_v1.json) exercises the application directly with a scripted model. Check [metrics and denominators](../docs/architecture/investigator-evaluation.md#scores-and-denominators) and account for failures. The [historical human review](reports/investigator_offline_v1_human_review_v1/README.md) recorded ten indeterminate claims.

For the three-arm offline comparison, use `python -m evaluation.local_mvp_comparison run --output <new-directory>` with the locked environment. Use `rescore --run-dir <directory>` on that same revision. The [retained comparison](reports/local_mvp_comparison_offline_v3/README.md) completed 36 scripted attempts. No Azure diagnosis or human support rate was measured.

The [planning command](local_mvp.py) writes a private plan with `uv run --locked python -m evaluation.local_mvp --output <new-directory>`. Exit 1 indicates missing prerequisites. It cannot approve a paid run. [#87](https://github.com/krispykrits/TRACE/issues/87) and [#65](https://github.com/krispykrits/TRACE/issues/65) track actual comparisons and owner review.

## Retrieval

```sh
out=$(mktemp -d)
uv run --locked python -m evaluation.retrieval_quality --modes lexical --output "$out/retrieval.json"
uv run --locked python -m evaluation.retrieval_quality --rescore "$out/retrieval.json"
```

The [development suite](retrieval/queries_v4.json) covers 100 queries across 15 related families. The [frozen lexical report](reports/retrieval_passage_acceptance_v4.json) passed the [thresholds](retrieval/acceptance_v3.json). All 16 requests without a relevant passage still returned candidates. The [review history](retrieval/judgment-revisions.md) records the owner’s blanket endorsement. Semantic and hybrid exploration require the optional dependencies and a pinned, cached model.

## Reproduction and storage

A fresh run binds the current source. Historical rescoring requires the recorded checkout and the original artifact bytes. Use a separate checkout for old versions and point the scorer at the retained run. Never regenerate a manifest to force a match.

| Evidence | Implementation revision |
| --- | --- |
| [Passage retrieval v4](reports/retrieval_passage_acceptance_v4.json) | [43582e3](https://github.com/krispykrits/TRACE/tree/43582e3f084ff645b1227bc139d4d441b99fd220) |
| [First investigator](reports/investigator_offline_v1/manifest.json) | [578fa6c](https://github.com/krispykrits/TRACE/tree/578fa6c137c51a278eb354ab1857d08330f02c21) |
| [Three-arm comparison v3](reports/local_mvp_comparison_offline_v3/manifest.json) | [897caec](https://github.com/krispykrits/TRACE/tree/897caecdd1a54e14f0d7f9bbf46ef0423e5abb22) |

The [scoring rubric](../docs/architecture/development-evaluation.md), [acceptance protocol](../docs/planning/local-mvp-acceptance.md), [owner decisions](../docs/planning/local-mvp-owner-decisions-2026-10-16.md) and [tool budget revision](../docs/planning/local-mvp-tool-budget-adjustment-2026-10-16.md) participate in the planner’s input hashes. Preserve them with their evidence.

Keep ordinary generated output outside Git. [#98](https://github.com/krispykrits/TRACE/issues/98) tracks private storage. Before retiring a retained copy, verify destination access, version, file hashes and reproducible rescoring. The [capstone plan](../docs/planning/capstone-project-plan.md) defines the independent study and operational requirements.
