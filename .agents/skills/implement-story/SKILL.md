---
name: implement-story
description: Implement a TRACE GitHub story, enabler or scoped fix through a verified pull request. Use when asked to start, resume or finish a TRACE issue.
---

# Implement a TRACE story

1. Read the current issue, dependencies, board status and linked PRs. Compare each acceptance criterion with the current code and tests. Identify delivered work, the smallest remaining behavior and any owner decision that blocks it.
2. Check the working tree. Reuse the scoped branch or start `feat/<issue>-<short-name>` from the current base. Keep unrelated edits out of the diff. Put status in GitHub.
3. Trace the affected [application boundary](../../../docs/architecture.md). Keep use cases in the core and wire external systems through existing adapters. Update the [API contract](../../../docs/api.md) for changed routes. Justify any dependency and update the lockfile with its declaration.
4. Exercise the changed behavior and its failure path. Reuse existing tests and fixtures. Run the [CI checks](../../../docs/development.md#quality-checks) before a code PR. Use a [disposable database](../../../docs/development.md#postgresql-integration) for queue or storage changes. For documentation edits check links, examples and consistency with code.
5. Inspect the full diff against the current base. Open or update the PR with a short criterion-to-evidence summary and any remaining work. Verify the GitHub Development link. Use a closing keyword only for fully delivered issues. Keep partial work open.
