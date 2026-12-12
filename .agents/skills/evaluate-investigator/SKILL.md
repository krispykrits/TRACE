---
name: evaluate-investigator
description: Run, rescore or interpret TRACE investigator evaluations and related retrieval or tool regressions. Use for offline comparisons, historical reproduction and questions about diagnostic readiness.
---

# Evaluate the investigator

1. Identify the question, implementation revision, protocol and allowed inputs. Record local modifications. Keep evaluator labels, fault schedules, reviews and held-out cases outside the investigator.
2. For a new run, use the [offline commands](../../../evaluation/README.md#investigation) in a fresh directory. Run and rescore on the same revision. For [historical evidence](../../../evaluation/README.md#reproduction-and-storage), use the recorded checkout and original bytes. Stop on hash disagreement and report the mismatch.
3. Read `manifest.json` and `scores.json`. Check scheduled versus attempted cases, failures, provider calls, actual reviews and each `gate`. Apply the [metric denominators](../../../docs/architecture/investigator-evaluation.md#scores-and-denominators). Keep failed attempts in scope. Separate valid citations from human judgments of support.
4. For retrieval regressions, compare [lexical results](../../../evaluation/README.md#retrieval) at the same K and report no-relevant queries separately. For tool changes, run `uv run --locked python -m evaluation.tool_evaluation --output "$out/tools.json"` in a fresh output directory and rescore with `--rescore "$out/tools.json"`.
5. Report revision, cohort, counts, failures, measured changes and unresolved gates. Distinguish scripted contract results, diagnostic quality and owner acceptance. Never infer authorization for paid runs or invent missing thresholds.
