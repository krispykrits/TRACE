# Investigation evaluation

The [offline runner](../../evaluation/investigator.py) sends observed development captures through the local investigation workflow. Each case runs in its own process. The assessor uses a scripted model. Ground truth stays in the evaluator. Use the [evaluation commands](../../evaluation/README.md) for fresh runs and rescoring.

## Scores and denominators

| Measurement | Denominator |
| --- | --- |
| Mechanical outcome | All scheduled attempts, including the six boundary cases |
| Cause and service accuracy | All answerable cases, including failures |
| Abstention | Cases that require abstention, with missing evidence and a reason |
| Citation validity | Emitted claim references with their source revision and authorized mapping |
| Timeline completeness | Every applicable planned attempt, measured against the captured observations |
| Unsupported claims | Determinate human judgments only. Report indeterminate and missing reviews separately. |

The [protocol](../../evaluation/investigator_protocol_v1.json) defines the four incident cases and six boundary probes. A proposal with valid citation IDs can still lack supporting evidence. The [review rubric](development-evaluation.md#citation-support-review-rubric) applies independently. The [recorded review](../../evaluation/reports/investigator_offline_v1_human_review_v1/README.md) found ten indeterminate claims and no determinate support rate.

Keep the exact implementation, protocol, artifact and review hashes. Preserve earlier outputs and use a new directory for each run. See the [historical scoring contract](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/architecture/investigator-evaluation.md) for previous schemas and the original CLI implementation.
