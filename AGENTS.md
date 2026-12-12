# Working on TRACE

Check the [project board](https://github.com/users/krispykrits/projects/2/views/4), scoped issue and [architecture](docs/architecture.md) before changing behavior. GitHub owns acceptance criteria and progress. The [capstone plan](docs/planning/capstone-project-plan.md) owns study and release requirements.

## Development workflows

Read only the workflow relevant to the request. Run commands from the repository root.

- [Implement a story](.agents/skills/implement-story/SKILL.md) from issue to verified PR.
- [Review code](.agents/skills/review-code/SKILL.md) for regressions, duplication and boundary violations.
- [Debug an investigation](.agents/skills/debug-investigation/SKILL.md) using job state and correlated logs.
- [Evaluate the investigator](.agents/skills/evaluate-investigator/SKILL.md) with reproducible offline runs and explicit limits.

## Shared rules

- Check the Git root, branch and working tree. Preserve unrelated work. Use a feature branch and the existing scoped PR when available. Leave merging and deployment to the owner unless explicitly instructed.
- Keep one modular Python application with API and worker entry points. Keep core logic independent of adapters, SDKs and fixtures. Use typed modules and explicit failure states. Prefer existing components and the smallest complete change.
- Follow the [security guide](docs/security.md). Preserve source identity, permissions, uncertainty, review and abstention. Keep prompts, responses, secrets and held-out answers out of logs and runtime fixtures.
- Keep investigations read-only. Review and selection never authorize execution. Preserve deadlines and shared spending across restarts. Paid calls and cloud changes require explicit authorization. Keep infrastructure in [trace-platform](https://github.com/krispykrits/trace-platform) and review Terraform plans before applying.
- Use the [development checks](docs/development.md#quality-checks) and report failures or skips. Keep evidence bytes, hashes and reproduction revisions intact. Verify destination access and reproduction before retiring retained evidence.
