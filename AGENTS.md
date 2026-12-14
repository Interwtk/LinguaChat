# LinguaChat · Codex

Codex is the primary development agent. Work from the GitHub checkout. Read
[CLAUDE.md](CLAUDE.md), [the master, §0](docs/project/LINGUACHAT-MASTER.md),
[the development decision](MANUAL_CHATGPT_DEVELOPMENT.md) and the relevant
`.ai/STATE.md`, `.ai/TASKS.md` and `.ai/HANDOFF.md` before changing code.
Preserve the product, security, evidence and review rules in CLAUDE.md. Its
Claude scheduler and automatic handoff describe a retired workflow. Do not run,
restore or authenticate those workers. Paused YAML is a historical test fixture.

## Working agreement

- One writer and at most one IN_PROGRESS task. Check dependencies with
  `.github/scripts/next-task.mjs`. Keep handoff and evidence with the change.
  Use a short-lived branch and reviewed PR for normal functional work.
  The owner's one-time migration to main grants no standing push permission.
  Never rewrite public history or discard P3. Keep curriculum and translation PRs separate.
- Lingua teaches. Chatto accompanies. Keep the four navigation destinations,
  frozen Pre-A1, existing language/age behavior and closed A1–C2 gates.
  Preserve the research, pedagogy and accessibility checks in CLAUDE.md.
- Budget is zero. Use local or fake providers and synthetic accounts. No live AI,
  paid services, production data, real email, payments, migrations, credentials,
  service roles or direct database connections. Keep the public client limited
  to authorized auth/cloud modules. The optional public-key verifier is dormant.
  Do not turn on JWT, change protected settings or deploy without specific approval.
- Keep `vercel.json` deploymentEnabled.main false until explicitly released.
  Never commit private evaluations, personal details, reports with raw samples,
  backups, generated output, environment files, tokens or local scratch files.
  Stage explicit paths. Review the index before any authorized push.

## Setup and proof

Use [CODEX-CLOUD.md](docs/project/CODEX-CLOUD.md). Linux setup is
`bash scripts/codex-setup.sh`. Run `bash scripts/codex-qa.sh` twice on the
same unchanged revision after a fix. Run cycles sequentially. Some tests
temporarily materialize archived workflow fixtures. Do not stage them.
Retain each command's exit code and distinguish skips and unmeasured private sets.
Inspect the diff, reproduce the problem, add a regression, and verify the real
affected path with local providers. For UI verify mobile 390 px and desktop
1440 px and affected themes, language direction and keyboard use.
Report counts for check:all, build, compileall, pytest and focused checks in
the PR's `## Evidence` section. Manual review is required. A green test does
not authorize deployment, beta access or feature activation.
