# TASKS — the queue

One task, one owner, one active review/ref. Read the [canonical master](../docs/project/LINGUACHAT-MASTER.md) and [ordered plan](../TASKS.md); this is the single writer lock. Ids are PERMANENT: never renumber or reuse.
Move a whole task block between sections when its state changes.

## Ownership, so two agents cannot collide

Reuse an existing reviewed PR and record its owner and ref here. Do not create a new branch by default or write functional changes to main without specific owner approval. Check live SHA and stop if another writer is active. Ellie and subagents are paused until owner reactivation. Record each change in master §8. Do not reactivate archived automation.

---

## IN_PROGRESS

- [LC-SEC-002] Harden account, provider and browser boundaries for 1.0
  owner:  Codex
  branch: main
  PR:     #140 (source codex/security-boundaries-1 at 15a3f61, unchanged)
  base:   22dad9ff93828f471c0c565b9f010783fa2666cc (owner requested local main, see master §8)
  focus:  recover #140 and tutor patch, verify course isolation, cost controls and offline model routing
  scope:  browser privacy, course-scoped written setup, runtime feedback and gated release evidence
  done:   reviewed PR, two clean cycles on the same revision and no production changes

## TODO — ordered; take the first unclaimed one you are allowed to do

_(No new claim while LC-SEC-002 remains in review. Next work is ordered in ../TASKS.md; claim one approved task only after handoff, preserving permanent IDs.)_

## BLOCKED

- [LC-CLOUD-001] Complete cloud acceptance after the client preference PR
  owner:  unclaimed
  branch: none
  blocked-on: owner approval for isolated data validation
  why:    #123 is merged. The client mapping alone does not prove RLS or sync safety.
  done:   follow section 12 of docs/architecture/supabase-beta-plan.md in the existing project only after approval. Record the approved project identity without secrets. Prove reproducible migration, anonymous and cross-account denial, restore and rollback at every stage, offline merge and idempotency, account switches and logout, initial import without loss, bytes per user and growth budgets, security and performance advisors, 390px and 1440px journeys and two complete clean cycles.

- [LC-PROD-002] Explicit A1 availability decision gate
  owner:  unclaimed
  branch: none
  issue:  #101
  blocked-on: explicit owner approval to open A1
  why:    LC-PED-002 proved the final Pre-A1+A1 learning gate and LC-I18N-006 has now
          honestly localized A1 arcs 6–7's auxiliary copy, but neither is itself
          authorization to expose A1 to learners.
  done:   if and only if the owner explicitly approves opening A1, make the smallest
          A1-only availability change and re-prove affected navigation/availability
          surfaces plus full QA and two exact-head clean cycles. Without explicit
          approval, keep A1 `available:false` and make no availability change.

## DONE

- [LC-AUTH-001] Real email/password Supabase Auth integration — PR #130; merged to main as 38ab2f3151261d8f706d6edb7869505264d04da8. Public browser client only; signup/login/logout/session restore/confirmation/reset integration and its regression fixes landed without service-role/private credentials. This does not by itself prove live SMTP, two-user RLS, offline sync or production readiness.
- [LC-OPS-027] Reconcile owner-authorized LinguaChat-only public Supabase/Auth contract — PR #128; merged. Coordination/guards now permit only the LinguaChat public browser client via VITE_SUPABASE_URL + VITE_SUPABASE_ANON_KEY while preserving Pre-A1, A1–C2 availability, provider, secrets and no-voice/media boundaries.

- [LC-I18N-006] Localize A1 arcs 6–7 + integrated A2–C2 curriculum auxiliary copy — PR #108; removed English-placeholder auxiliary instructional copy (titles, goals, scene text, instructions, model explanations, comprehension options, praise/retry feedback) left over from the A1–C2 Curriculum Foundry integration phase, across A1 arcs 6–7 (`ep34`-`ep38`) and integrated A2/B1/B2/C1/C2 in es/pt/fr/it/de/ja/ar. A semantic scan (not just `check:i18n` structure) confirmed zero remaining English-identical values in the six target groups across all seven locales, other than the documented `*Duration` per-locale convention and one coincidental true match (`b1Ep5CompOptWrong2` = "No." in both es/it). Real Chromium browser proof at 390px/1440px in es/ja/ar via a temporary, uncommitted QA harness using the sanctioned `forLearner:false` tooling opt-out (36/36 runs clean: correct lang/dir/RTL, no overflow, no raw keys, no console errors); harness and transient `playwright` dependency fully removed before merge. Locale bundle budget raised 310→370 kB with measured justification (genuine ja/ar prose costs more bytes than the placeholder it replaced). Two consecutive clean full QA cycles (`check:i18n`, `check:all`, build, backend compileall/pytest 468) on the exact final head. No curriculum logic, evaluator behavior, level availability, providers or frozen visuals touched; A1/A2–C2 stay `available:false`; Pre-A1 untouched.
- [LC-OPS-021] Continuous recovery + live Evidence hardening — PR #100; eliminated stale PR-body Evidence races, reduced watchdog fallback to 5 minutes, separated review from implementation writer concurrency, preserved durable task→checkpoint branch identity across claim release, resumed released TODO checkpoints from branch+Draft PR proof, prevented no-checkpoint hot loops, and replaced the unreliable GITHUB_TOKEN Draft→Ready second-cycle trigger with an explicitly dispatched exact-head QA cycle. Final head passed two consecutive complete clean cycles before merge.
- [LC-PED-002] Final all-arcs learning acceptance gate before A1 can open — PR #91; final integrated/hardened Pre-A1+A1 head re-proven end to end: 298 per-arc journeys across 13 arcs, a 7-proof/38-episode longitudinal Pre-A1→A1-exit new-learner journey (delayed recall, transfer, prerequisite reuse across the Pre-A1/A1 boundary, scaffold fading, assisted-vs-independent evidence, no false mastery, no duplicate replay reward), 41/41 arc-6/7 evaluator cases, and real es/ja/ar browser proof at 390px/1440px for arcs 6-7 (RTL correct, target-English stays lang=en/LTR, Chatto not mirrored, no overflow/raw keys/console errors). Also fixed a stale `check-cloud-automation.mjs` assertion left behind by an unrelated main commit (LC-OPS-019) so the suite could run clean. Two consecutive clean full non-draft QA cycles required before merge; A1 stays `available:false` — this gate does not itself open A1.
- [LC-DOC-002] Sync agent/operator contracts with the integrated A1–C2 baseline — PR #90; `CLAUDE.md` Curriculum state, `.ai/TRANSLATIONS.md` coverage table (1726→5205 base keys) and `check-a1-blueprint.mjs`'s printed conclusion aligned with the real integrated-runtime state; no curriculum/evaluator/availability/provider/visual changes.
- [LC-OPS-017] Refresh coordination after A1–C2 Foundry completion — PR #84; bookkeeping only, no runtime/curriculum/i18n/provider/visual changes; makes LC-PED-002 the next serial gate while keeping A1 unavailable.
- [LC-DOC-001] Reconcile README and historical repository debris with the real product — PR #34.
- [LC-BE-001] Remove the Pydantic V1 validator deprecation safely — PR #33; migrated to `field_validator`, behavior preserved, 444 pytest.
- [LC-SEC-001] Audit and safely resolve frontend dependency vulnerabilities — PR #32; safe compatible upgrades, `npm audit` 0, no forced audit fix.
- [LC-QA-001] Extend `check:i18n` into a real source linter — PR #31.
- [LC-I18N-002] Stop advertising unsupported languages as supported — PR #30.
- [LC-PED-001] Stress-test completed teaching arcs — PR #26; 253 distinct journeys across 11 runtime arcs plus real es/ja/ar browser proof.
- [LC-PROD-001] Make placement/profile/Home honest about currently playable curriculum — PR #25.
- [LC-I18N-005] Detect preferred device language before login without geo guessing — PR #24.
- [LC-I18N-004] Localize welcome/placement/profile and plural-aware counts — PR #22.
- [LC-OPS-010] Resilience + evidence-first product contract — PR #20.
- [LC-I18N-003] One canonical `user_language` — PR #19.
- [LC-I18N-001] Eight-language phase-A audit — PR #18.
- [LC-OPS-009] Cloud autonomy repair — PR #17.
- [LC-CURR-005d] A1 arc 5 proof against blueprint — PR #15.
- [LC-CURR-005c] A1 arc 5 locale copy — PR #14.
- [LC-CURR-005b] A1 arc 5 backend/evaluator parity — PR #12.
- [LC-CURR-005a] A1 arc 5 content/resolver skeleton — PR #11.
- [LC-OPS-007] Dead runs leave resumable work behind.
- [LC-OPS-006] Writer-lane parity and shared lock.
- [LC-OPS-005] Bot allowlist and i18n routing.
- [LC-OPS-004] Stale-claim healing.
- [LC-OPS-002] Claude workflows enabled with OIDC/App token path.
- [LC-OPS-003] Safe chaining and single-next-task dispatch.
- [LC-OPS-001] Autonomous-operations infrastructure — PR #1.
- [LC-CURR-004] A1 arc 4 `finding_your_way`.
- [LC-CURR-003] A1 arc 3 `people_around_you`.
- [LC-CURR-002] A1 arc 2 `daily_rhythm`.
- [LC-CURR-001] A1 arc 1 `work_and_study`.
- [LC-UI-001] Visual architecture restored and frozen — Hoy/Chats/Palabras/Tú, navigation and personalization.
