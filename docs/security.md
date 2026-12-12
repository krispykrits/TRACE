# Security and data handling

## Who can investigate

The [API](api.md) validates the Entra tenant, issuer, audience, delegated scope, signature and lifetime. PostgreSQL grants restrict the service, environment and available actions. Caller filters can narrow a grant. Only an authorized operator can provision a source package or change access.

The API and worker use separate workload identities and verified TLS. Keep credentials in the deployment environment. Offline fixtures require a trusted caller, a private filesystem and a [disposable PostgreSQL database](development.md#postgresql-integration). Synthetic identities have no authority over hosted data.

## What can leave the system

- Enforce separate source-read, model-transmission and report-access decisions. Recheck current grants, revisions and expiry for retries, history, saved reports and exports.
- Apply the [approved transmission policy](architecture/model-provider.md) before each provider request. Treat retrieved passages and model replies as untrusted. Keep source identifiers and redaction provenance private.
- Exclude credentials, customer and employee data, evaluation labels, withheld answers and fault schedules from model context. Keep evaluator material outside the runtime wheel, image and retrieval corpus.
- Log investigation IDs, phase, duration, outcome and approved usage metadata. Exclude raw prompts, incident text, responses, removed values and secret-bearing exception messages.

## What a report authorizes

The saved result inherits the sensitivity of its inputs. Citation validation checks admissible references. A reviewer separately determines whether those references support the claims. Preserve competing hypotheses, missing evidence, uncertainty and abstention. Neither a correlation nor an ML score proves cause.

Investigation and report review grant no mutation authority. Planned response execution requires distinct approval for a concrete target and action, state revalidation, bounded execution, reconciliation, verification and recovery. Code changes follow a reviewed and tested release.

## Controls to verify

[Execution limits](architecture/investigation-budgets.md) persist across attempts. Treat unknown dispatch as unresolved. Stopping a process cannot guarantee remote cancellation. Provider retention, backup deletion, operational source permissions and telemetry access require separate evidence. See [evaluation](../evaluation/README.md) for the limits of synthetic tests.
