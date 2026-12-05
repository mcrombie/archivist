---
name: archivist-change-verification
description: Review an Archivist change for commit readiness or choose verification for a significant migration. Check repository completeness, public/development boundaries, and preserved evidence using the maintained project rules; do not turn every small edit into a full audit.
---

# Verify an Archivist change

Determine whether the intended change is complete, reviewable, and supported by appropriate
checks. A readiness review does not itself stage, commit, push, or deploy changes.

Use [AGENTS.md](../../../AGENTS.md) for standing requirements, especially
[offline verification](../../../AGENTS.md#offline-verification), and the
[project map](../../../docs/architecture/project_structure.md#a-task-to-file-map) for ownership.
Read the applicable instructions rather than maintaining a second command list in this skill.

1. Establish the intended outcome and capture the working-tree state. Distinguish the task's
   changes from existing user work. Inspect the complete intended diff, including untracked
   files and ignored resources that a local run might rely on. Preserve the real staging index
   unless staging is authorized; an isolated temporary index can support a migration review.
2. For moved modules, follow imports, entry points, tests, resource paths, and deployment
   commands. Check that a clean checkout contains what it needs. Keep private runtime material
   at the locations owned by [config/paths.py](../../../backend/src/archivist/config/paths.py).
3. Check relevant boundaries: public request/disclosure restrictions versus development tools;
   Complete versus Progressive delivery; saved turn settings versus future choices. For
   evaluation-related changes, distinguish current filesystem paths from historical Git paths
   and recorded source identities. Consult the [evaluation contract](../../../EVAL_CONTRACT.md)
   when that scope applies; preserve sealed artifacts and canonical prompts.
4. Choose checks proportional to the change. For comments, syntax and executable-equivalence
   checks can establish that code behavior is unchanged. For behavior changes, use focused
   observable regressions; for a broad backend/frontend change, follow the complete offline
   sequence in AGENTS.md. Keep the backend suite and frontend build sequential because API
   tests can serve assets that the build replaces. A Windows sandbox failure is not an
   application test failure; report it accurately and retry within available permissions.
5. Reconcile affected current guides and links while preserving historical records. Check
   whitespace and the intended file inventory. Do not reopen finished refactoring solely to
   make the tree more uniform. If publication is requested, account for deployment automation
   using the [deployment guide](../../../docs/guides/public_deployment.md).

Report actionable findings before optional improvements, name the checks actually run, and
state unresolved limits. Recommend a coherent commit boundary. Offline success does not prove
production readiness, current corpus identity, or paid answer quality.
