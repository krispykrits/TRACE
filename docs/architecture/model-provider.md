# Azure model access

The [hosted worker](../../src/trace_app/adapters/hosted.py) uses its own user-assigned managed identity. The API never calls the model. Use [the environment example](../../.env.example) and [operating guide](../operations.md) for deployment settings. Separate opt-in local connector checks use private files.

## Owner-approved transmission policy — 2026-10-13

The owner supplied this policy. It grants no access or transmission permission for a named operational source.

| Data type | Approved TRACE policy |
| --- | --- |
| Synthetic incident evidence | Allow fixture logs, metrics, traces, deployments and runbooks. Exclude evaluation answer keys. |
| Operational metadata | Allow scoped timestamps, error codes, latency, deployment versions and necessary correlation identifiers. Review identifiers for sensitivity. |
| Logs, traces and stack traces | Allow selected excerpts after removing secrets, personal information and unnecessary request/response bodies. |
| Internal runbooks, configuration and source code | Allow relevant excerpts when the source owner authorizes sending them to Azure. Repository access alone does not establish transmission permission. |
| Customer or employee data | Block by default: names, emails, customer records and identifying payloads. Any exception needs an approved purpose and handling policy. |
| Secrets and credentials | Never put passwords, API keys, tokens, cookies, private keys or credential-bearing URLs into model context. Provider credentials belong in transport authentication. |
| Evaluation ground truth | Never include expected root causes, hidden labels or reference answers in investigation prompts—even for synthetic cases. |

## Required production enforcement — 2026-10-13

The owner requires these controls before every provider request, including later tool results, under `trace-provider-data-policy.v1`:

1. Check source access **and** permission to transmit the content.
2. Select bounded evidence, redact sensitive fields and reject unresolved policy violations.
3. Preserve citation IDs and record redaction provenance locally.
4. Log content-free metadata—policy version, evidence IDs, model/deployment, usage and outcome—without raw prompts or responses.
5. Treat retrieved text as untrusted evidence and protect generated responses according to the sensitivity of their inputs.

[Provider policy](../../src/trace_app/investigation/provider_policy.py) resolves selected fields against a trusted scope and current grants. It blocks unknown or unreviewed fields, evaluator data and customer or employee data. A pattern match cannot replace source-owner review. Original input sensitivity follows redacted content and generated responses through history, storage and export.

## Spending controls

Hosted execution checks the [PostgreSQL journal](../../src/trace_app/adapters/storage/postgres/model_journal.py) and the current UTC month. An explicitly authorized live connector check uses the same budget via `TRACE_POSTGRES_DSN`. Offline simulations use a disposable test budget. Never combine or reset balances based on an assumption about external spending.

The hosted worker uses the model-specific rate card in `trace_model_budget`; the model ID, version, deployment type and input bound must match its configuration. Input allowance is admitted UTF-8 byte length plus a conservative 1,024-token framing allowance; output uses the native cap. The rate card supplies conservative budget ceilings and separate token-category prices. A usage-based estimate requires input, output, cache-read and cache-write counts; missing breakdowns retain the conservative reservation. Estimates are not billed costs. Review prices when configuring a model; for example, see [Microsoft's published Luna pricing](https://azure.microsoft.com/en-us/blog/gpt-6-astra-sol-and-luna-for-production-agents-in-microsoft-foundry/).

See [execution limits](investigation-budgets.md) for admission and uncertain outcomes. The [original connector evidence](https://github.com/krispykrits/TRACE/blob/17068aa3c3ba3343a53c0b5a8b3ae5ff4aa436ba/docs/architecture/model-provider.md#reproduction-and-live-evidence) covers a synthetic connector check. It establishes no end-to-end diagnosis result.
