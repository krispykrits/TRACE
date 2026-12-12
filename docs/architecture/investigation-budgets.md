# Investigation budgets

The [execution policy](../../src/trace_app/investigation/execution.py) bounds the full investigation and individual calls. The hosted worker reads its policy from the source profile at startup. The [PostgreSQL ledger](../../src/trace_app/adapters/storage/postgres/execution.py) binds each call to its active attempt and current grant. The local evaluation harness uses SQLite.

| Setting | Finite default | Supported ceiling |
| --- | ---: | ---: |
| `deadline_ms` | 120,000 | 600,000 |
| `max_model_calls` / `max_tool_calls` | 3 / 20 | 100 each |
| `max_retries` / `max_corrections` | 0 / 0 | 10 each |
| `model_timeout_ms` / `tool_timeout_ms` | 30,000 / 5,000 | 600,000 / 10,000 |
| `max_input_tokens` / `max_output_tokens` per model call | 10,000 / 1,024 | 263,168 / 100,000 |
| `max_total_tokens` | 40,000 | 10,000,000 |
| `max_model_response_bytes` / `max_tool_result_bytes` | 65,536 each | 1,000,000 each |

The configured profile may narrow the ceilings. The tool session also has its own duration bound. The approved comparison protocol has a separate [40-call allowance](../planning/local-mvp-tool-budget-adjustment-2026-10-16.md).

## Usage, reservations and estimates

The monthly application cap is $20. The hosted budget, recorded usage, reserved amounts and external Azure invoice have different meanings. The PostgreSQL accounting view reports decimal USD amounts and leaves actual billing unknown.

`ModelPricing` contains an explicit safe version plus positive integer input/output rates in nanodollars per token. Each complete provider-reported usage pair yields `estimated_cost_nusd`; either missing dimension leaves it null. `reserved_or_estimated_charge_nusd` is the local reservation/estimate, not an invoice. Records carry `currency=USD`, `cost_kind=estimate`, `usage_basis=provider_reported` and `pricing_version`. Cached-input discounts are omitted from the existing conservative Azure snapshot. Price/version changes require an explicit reviewed configuration change and cannot reset an existing run's accounting.

A pending or uncertain attempt retains its reservation. Reconcile the original request and journal before considering any further dispatch. See [operations](../operations.md) and the [provider policy](model-provider.md).
