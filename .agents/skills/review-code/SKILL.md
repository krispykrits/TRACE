---
name: review-code
description: Review a TRACE branch, pull request or proposed change for correctness, unnecessary complexity, duplication and architecture regressions. Use for reviews and pre-merge audits.
---

# Review a TRACE change

1. Read the issue and compare the PR head with its merge base. Include callers, deleted paths, configuration, migrations and affected tests. Check the final diff against the current target branch.
2. Follow one success path and one realistic failure path. For job changes check submission retries, concurrent claims, cancellation, lease expiry and attempts to publish an obsolete result. For model calls check the shared reservation, deadline and ambiguous outcomes.
3. Check [boundaries](../../../docs/architecture.md) and [permissions](../../../docs/security.md). Look for SDK imports in core logic, evaluator data in runtime artifacts, unchecked source or transmission access, leaked content and claims without support.
4. Flag duplicate validation, unused factories, obsolete compatibility paths or speculative dependencies only when there is evidence. Check entry points, CI, offline scoring and retained reproduction commands before recommending deletion.
5. Run the narrowest [check](../../../docs/development.md#quality-checks) that could confirm a suspected regression. Report findings in severity order with file, line, trigger, impact and smallest correction. If none remain, say so and state coverage gaps. Keep a review read-only unless changes were requested.
