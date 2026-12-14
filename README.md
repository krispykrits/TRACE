# TRACE

**Telemetry & Root-Cause Analysis Copilot for Engineers** is an Applied AI capstone for investigating service incidents. An engineer submits a service, environment and time window. TRACE assembles a timeline from authorized evidence, retrieves relevant runbooks and can request a cited assessment from Azure AI Foundry.

## How it works

```mermaid
flowchart TD
    Client["Investigation client"] -->|Entra token| API["FastAPI"]
    API -->|Submit, inspect or cancel| DB[("PostgreSQL")]
    API -->|Wake| Queue["Azure Storage Queue"]
    Queue --> Worker["Investigation worker"]
    Worker -->|Claim jobs and read evidence| DB
    Worker --> Retrieval["Runbook search and read-only tools"]
    Retrieval --> Worker
    Worker -->|Approved context| Model["Azure AI Foundry"]
    Model -->|Proposed assessment| Worker
    Worker -->|Save timeline and validated output| DB
    DB -->|Protected report| API
```

The deployment target is two Azure Container Apps sharing one Python image. Both can scale to zero. The current source contains synthetic incidents. Investigation is read-only. A completed job can still require human review.

[Local setup](docs/development.md) · [API](docs/api.md) · [Architecture](docs/architecture.md) · [Operations](docs/operations.md) · [Security](docs/security.md) · [Evaluation](evaluation/README.md)

[Project board](https://github.com/users/krispykrits/projects/2/views/4) · [Roadmap](https://github.com/krispykrits/TRACE/issues/9) · [Platform repository](https://github.com/krispykrits/trace-platform)
