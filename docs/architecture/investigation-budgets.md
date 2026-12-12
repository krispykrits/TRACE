# Investigation budgets

The [execution policy](../../src/trace_app/investigation/execution.py) bounds the full investigation and individual calls. The hosted worker reads its policy from the source profile at startup. The [PostgreSQL ledger](../../src/trace_app/adapters/storage/postgres/execution.py) binds each call to its active attempt and current grant. Offline runs use this ledger in an isolated test schema.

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

Hosted pricing is configured in `trace_model_budget` for the selected model, version, deployment type and input limit. The worker rejects missing, mismatched or unsafe rates. Its budget ceiling is separate from the configured input, cached-input, cache-write and output prices used for estimates. If Azure omits the cache breakdown, the estimate remains unknown and the conservative reservation is retained. Actual Azure billing is not imported. Rate changes require a reviewed configuration update and worker restart; prior attempt records retain their rate snapshots.

A pending or uncertain attempt retains its reservation. Reconcile the original request and journal before considering any further dispatch. See [operations](../operations.md) and the [provider policy](model-provider.md).
