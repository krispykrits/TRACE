# Local development

## Setup and first run

Use Linux or WSL, CPython 3.12, GNU Make and uv 0.12.17. Run these commands from the repository root. Start [test PostgreSQL](#postgresql-integration) and export its connection string first. The demos use synthetic data and need no Azure credentials.

```sh
make sync
out=$(mktemp -d)
uv run --locked python -m scripts.demo_integration --output "$out/bundle.json"
uv run --locked python -m scripts.demo_investigator --output "$out/investigation.json"
```

The integration demo builds a timeline and resolves citations. The investigator demo exercises scripted model and review outcomes. Use a fresh output directory each time. See [evaluation](../evaluation/README.md) for scoring and historical reproduction.

## Quality checks

```sh
make check lint format-check type-check architecture-check test integration package-check
```

This checks syntax, Ruff, mypy, import boundaries, unit and contract behavior, integration workflows and a wheel installed outside the checkout. Only integration tests and offline runs require `TRACE_TEST_POSTGRES_DSN`. Live model checks are separate and can incur charges.

## PostgreSQL integration

The suite **drops and recreates tables** in `trace_test`. Use a disposable PostgreSQL 16 instance. The tests also create a temporary role. Never point them at a shared database.

```sh
docker run --rm -d --name trace-test -p 127.0.0.1:55432:5432 \
  -e POSTGRES_USER=trace_test -e POSTGRES_PASSWORD=trace_test \
  -e POSTGRES_DB=trace_test -e TZ=UTC postgres:16
docker exec trace-test pg_isready -h 127.0.0.1 -U trace_test -d trace_test
```

Repeat the readiness check until it reports that the database accepts connections. If startup fails, inspect `docker logs trace-test`. Once ready, set the connection string in the shell used for demos, evaluation or integration tests.

```sh
export TRACE_TEST_POSTGRES_DSN=postgresql://trace_test:trace_test@127.0.0.1:55432/trace_test
```

Each offline run creates and drops a private schema. Run `make integration` to exercise concurrent claims, cancellation, stale attempts, shared budgets and protected report access. Stop the disposable database with `docker stop trace-test` when finished.

## Hosted application

The [environment example](../.env.example) lists process settings. The application reads the environment directly. It does not load `.env`. The API and worker require PostgreSQL with verified TLS, separate user-assigned managed identities and a configured source. The database test above is self-contained.

See [operations](operations.md) for entry points and the [temporary browser client](../tools/investigation-client/README.md) for access to an authorized deployment. Confirm the worker mode before submitting a job.
