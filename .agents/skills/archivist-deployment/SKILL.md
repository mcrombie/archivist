---
name: archivist-deployment
description: Prepare, diagnose, or carry out an authorized Archivist Render deployment using its Blueprint, build commands, public exposure settings, and corpus identity checks. Use for release or hosting work, not ordinary local development or automatic corpus activation.
---

# Deploy Archivist with a known release identity

Connect the intended source release to the actual hosted configuration and private corpus.
Keep source publication, service deployment, and corpus activation distinct in the report.

Start with the [deployment guide](../../../docs/guides/public_deployment.md),
[render.yaml](../../../render.yaml), and relevant [standing rules](../../../AGENTS.md).
Use the [edition update guide](../../../docs/guides/published_first_edition_update.md) only when
the task includes changing or investigating the corpus. Dated records establish their stated
checkpoints, not the service's present state.

1. Establish the authorized scope from the request and existing session: diagnosis, source
   publication, configuration changes, deployment, or corpus activation. Complete the local
   preparation and checks first. Reuse applicable authorization; if a required operation falls
   outside it, make the proposed action concrete before asking for the missing permission.
2. Check the intended commit, linked branch, working-tree state, and service settings. Inspect
   ordinary service auto-deploy settings and Blueprint Auto Sync separately: changes to
   render.yaml can trigger a Blueprint deployment even with autoDeployTrigger set to off.
   A different merge SHA is not evidence of stale code; inspect its ancestry and contents.
3. Compare build/start commands and pinned versions with the current Blueprint. The service
   needs the repository root to access backend, frontend, and fixtures. Its backend lockfile
   does not trigger Render's root-level uv detection; follow the guide's explicit installation
   and backend environment startup commands. Keep those commands in their existing owners,
   not copied into this skill.
4. Apply the authorized release using the available authenticated tools or guide the owner
   through the concrete remaining dashboard steps. Inspect the actual deployment trigger,
   status, and logs; do not infer success from a push. Avoid duplicate deployments when a
   Blueprint sync has already started the intended release.
5. When live verification is in scope, distinguish the public diagnostics: /api/live checks
   process liveness, /api/health checks readiness, and /api/version identifies the release and
   corpus. Verify the returned identities against the intended release. These observations
   do not establish answer quality; a paid question requires the authorization defined in
   AGENTS.md. Preserve private disk contents and the usage ledger during source-only releases.

Record what was prepared, published, deployed, and actually verified, along with the remaining
uncertainty. Keep keys and private source text out of logs, commits, screenshots, and reports.
Use the existing runbook for rollback or corpus operations rather than improvising disk changes.
