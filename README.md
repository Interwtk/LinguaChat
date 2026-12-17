# LinguaChat

LinguaChat is a mobile-first adaptive language-learning product centered on guided conversation and structured practice. **Lingua teaches; Chatto accompanies.**

## Start here
- [Canonical master / current owner decisions and handoff](docs/project/LINGUACHAT-MASTER.md)
- [Agent instructions](AGENTS.md) · [Current state](STATE.md) · [Task plan](TASKS.md) · [Roadmap](ROADMAP.md)
- [Technical and pedagogical safeguards](CLAUDE.md) · [Codex Cloud setup](docs/project/CODEX-CLOUD.md)

Read the **live** main and existing [PR #140](https://github.com/Interwtk/LinguaChat/pull/140) before acting; candidate work is not integrated or deployed. Historical snapshots and other open PRs are not orders to resume. The master must be updated after every modification/block.

## Product and status
- English and Spanish are the initial learning targets. English has 171 integrated episodes across Pre-A1–C2; Pre-A1 (17) is frozen/available, A1–C2 contain runtime arcs and stay closed. Spanish Pre-A1 (12) and initial A1 (6) are present; A1 is closed. Spanish has English support initially. Verify the live registry for exact availability; content existence and test success do not certify mastery or authorize release.
- Eight auxiliary locales (en, es, pt, fr, it, de, ja, ar); device locale detection, stored explicit preference, manual selector only in Configuración as current approved target behavior. Preserve selected course. The old entry selector and global support expansion are separate tasks, not proof of implementation.
- Local deterministic tutor, curriculum, adaptive teaching/interest logic, practice, local progress, public-browser Supabase Auth and device TTS are implemented at various verified scope levels. Cloud rollout, real signing/revocation, paid providers, payments, advanced audio/calls, production release and pedagogy with real learners remain gated.
- Navigation: Hoy · Chats · Palabras · Tú. No unapproved redesign. QA uses local/fake providers with zero additional spend; deployments from main remain locked.

## Repository
- `linguachat-frontend/`: React/Vite, courses, learner model, i18n, public-client auth.
- `linguachat-backend/`: FastAPI tutor, evaluator and provider boundaries.
- `docs/`: master, research, contracts, release and legal drafts.
- `.ai/TASKS.md`: sole writer lock. Archived Claude workflows are not active.

## Development and QA
Use `bash scripts/codex-setup.sh` then `bash scripts/codex-qa.sh` twice on the same exact revision, plus focused tests and real affected-flow proof. No paid calls, live data or deployment without explicit authorization. Record test counts/skips/environments and exact hashes; human review is mandatory. See the master for priorities and update rules.
