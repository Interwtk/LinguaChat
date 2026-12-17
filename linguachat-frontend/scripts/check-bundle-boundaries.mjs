/*
 * check-bundle-boundaries — the code-splitting contract, asserted on the real
 * build output in dist/.
 *
 * The entry chunk is what every learner downloads before seeing anything, so it
 * is budgeted. Screens they may never open, the practice/episode engine and the
 * seven non-English interface locales must live in their own chunks.
 *
 * P2: it builds what it measures. It used to read whatever dist/ happened to
 * hold and SKIP when there was none — and CI runs check:all before
 * `npm run build`, so the budget was never enforced there (the entry had
 * drifted to 877 kB over an 850 kB budget unnoticed). Now it runs its own
 * production build into a temporary directory, every time, unless an
 * explicit `--dist <dir>` names a build to inspect instead.
 */
import assert from 'node:assert/strict'
import { readdirSync, readFileSync, statSync, existsSync, mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { fileURLToPath } from 'node:url'
import { dirname, resolve, join } from 'node:path'

const here = dirname(fileURLToPath(import.meta.url))
const FRONTEND = resolve(here, '..')
const distArg = process.argv.indexOf('--dist')
let OUT
if (distArg > 0) {
  OUT = resolve(process.argv[distArg + 1] || '')
} else {
  OUT = mkdtempSync(join(tmpdir(), 'lc-bundle-'))
  const { build } = await import('vite')
  await build({ root: FRONTEND, logLevel: 'error', build: { outDir: OUT, emptyOutDir: true } })
  process.on('exit', () => { try { rmSync(OUT, { recursive: true, force: true }) } catch { /* temp dir */ } })
}
const DIST = join(OUT, 'assets')
assert.ok(existsSync(DIST), `no build output at ${DIST}`)

// Budgets in kB. The entry sat at 645 kB before splitting; 500 kB is Vite's own
// warning threshold and the number we must stay under.
/*
 * 500 kB held through A1's seven arcs. `LC-INT-001` wiring A2's 23 episodes in
 * took the entry to 512.2 kB — measured, not guessed — entirely from the arc
 * *metadata* (`preA1Skeleton.generated.js`) and A2's 521 new interface/praise
 * keys landing in `src/i18n/translations.js`'s base dictionary, both of which
 * belong in the entry on purpose per this file's own §5 (Home needs to know
 * what's next; the base dictionary is the English fallback for every locale).
 * `check-curriculum-loading.mjs`'s own two-part budget (app code vs curriculum
 * data, checked separately per-episode) already accounts for exactly this
 * growth and stays green; this flat total is what needed to move, the same
 * reason `LOCALE_MAX_KB` below has already moved three times.
 *
 * 550 kB held for A2; `LC-INT-001` wiring B1's 23 episodes in the same way
 * took the entry to 565.9 kB — measured, not guessed — from B1's own arc
 * metadata in `preA1Skeleton.generated.js` and its 456 new interface/praise
 * keys landing in the base dictionary, the identical, expected growth shape
 * A2's own note above describes. 600 kB leaves headroom for the same
 * de-minimis growth without another edit.
 *
 * 600 kB held for B1; `LC-INT-001` wiring B2's 22 episodes in the same way
 * took the entry to 641.8 kB — measured, not guessed — from B2's own arc
 * metadata in `preA1Skeleton.generated.js` and its 551-key merge (i18n keys
 * + vocabulary glosses) landing in the base dictionary, the identical,
 * expected growth shape A2/B1's own notes above describe. 700 kB leaves
 * headroom for the same de-minimis growth without another edit.
 *
 * 700 kB held for B2; `LC-INT-001` wiring C1's 36 episodes in the same way
 * took the entry to 738.85 kB — measured, not guessed — from C1's own arc
 * metadata in `preA1Skeleton.generated.js` and its 964-key merge (i18n keys
 * + vocabulary glosses) landing in the base dictionary, the identical,
 * expected growth shape A2/B1/B2's own notes above describe.
 * `check-curriculum-loading.mjs`'s own finer-grained budget confirms this is
 * the expected shape, not a leak: app code actually DROPPED to 192.6 kB
 * (well under its own 290 kB cap) and curriculum data is 3.7 kB/episode
 * (well under its own 5.5 kB/episode cap) — both real, measured headroom,
 * so no lazy-loading change was needed before this budget could move. 800 kB
 * leaves headroom for the same de-minimis growth without another edit.
 *
 * 800 kB held for C1; `LC-INT-001` wiring C2's 29 episodes in the same way
 * (plus, this checkpoint, backfilling a real pre-existing gap — B2's and
 * C1's own evaluator praise/retry copy, 170 keys, had never been merged at
 * all until now, see that commit's own message) took the entry to 804.1 kB —
 * measured, not guessed. `check-curriculum-loading.mjs`'s own finer-grained
 * budget again confirms this is the expected shape, not a leak: app code is
 * 170.5 kB (well under its own 290 kB cap) and curriculum data is
 * 4.5 kB/episode (well under its own 5.5 kB/episode cap) — both real,
 * measured headroom, so no lazy-loading change was needed before this
 * budget could move. C2 is the terminal level of this curriculum, so no
 * further per-level growth of this shape is expected after it; 850 kB
 * leaves headroom for the remaining, smaller de-minimis growth (the real
 * translation PRs #81 will eventually bring) without another edit.
 */
const ENTRY_BUDGET_KB = 850
/*
 * A locale's own chunk. Sixty was calibrated when the product had one level's
 * worth of strings; A1 arc 1 added seventy-five keys in eight languages and the
 * byte-heavy ones (Japanese, Arabic) went past it. Translation volume growing with
 * the curriculum is the system working, so the number moves — and the guard below
 * gains the assertion that actually matters: a locale chunk carries its own
 * interface text, never another locale's, and never a step's prose.
 */
/*
 * 80 kB held from arc 1 to arc 3 and arc 4's eighty-eight new keys took Japanese to
 * 84.4 kB and Arabic to 86.2 kB — both encode most characters in three bytes, so a
 * locale's size tracks curriculum volume rather than anything going wrong. The
 * number moves for the reason the comment above already gives; what does NOT move is
 * the structural guard underneath it, which is the assertion that would actually
 * catch a leak: a locale chunk carries its own interface text, never another
 * locale's, and never a step's prose.
 */
/*
 * 95 kB held until LC-I18N-004, which closed the placement flow being Spanish-only
 * for every other interface language: 18 questions x 4 fields, 5 level plans x 7
 * fields and the plural-aware count categories added ~113 real keys per locale
 * that simply did not exist before (they were hardcoded Spanish shared by every
 * learner, not translated content). That took Arabic to 101.5 kB and Japanese to
 * 97.2 kB. Measured, not guessed; the number moves for the same reason as above.
 */
/*
 * 110 kB held until `LC-INT-001` merged A2's 521 new keys (draft English,
 * identical across all seven gated locales pending a later translation PR —
 * see that merge's own commit) into every locale file. That took Arabic to
 * 139.1 kB and Japanese to 134.5 kB — both still three-byte-heavy scripts, the
 * same reason this number has already moved twice.
 *
 * 150 kB held for A2; `LC-INT-001` merging B1's 456 new keys the same way
 * (draft English, identical across all seven gated locales pending a later
 * translation PR — see that merge's own commit) took Arabic to 173.7 kB and
 * Japanese to 168.9 kB — both still three-byte-heavy scripts, the same reason
 * this number keeps moving. Measured, not guessed; 190 kB leaves headroom for
 * the same de-minimis growth.
 *
 * 190 kB held for B1; `LC-INT-001` merging B2's 551 new keys the same way
 * (draft English placeholder, mechanically generated from `levels/b2/**`
 * content and identical across all seven gated locales pending a later
 * translation PR — see that merge's own commit) took Arabic to 203.0 kB and
 * Japanese to 198.2 kB — both still three-byte-heavy scripts, the same
 * reason this number keeps moving. Measured, not guessed; 230 kB leaves
 * headroom for the same de-minimis growth.
 *
 * 230 kB held for B2; `LC-INT-001` merging C1's 964 new keys the same way
 * (draft English placeholder, mechanically generated from `levels/c1/**`
 * content and identical across all seven gated locales pending a later
 * translation PR — see that merge's own commit) took Arabic to 254.86 kB and
 * Japanese to 250.08 kB — both still three-byte-heavy scripts, the same
 * reason this number keeps moving. Measured, not guessed; 280 kB leaves
 * headroom for the same de-minimis growth.
 *
 * 280 kB held for C1; `LC-INT-001` merging C2's 558 new keys the same way
 * (draft English placeholder, mechanically generated from `levels/c2/**`
 * content and identical across all seven gated locales pending a later
 * translation PR — see that merge's own commit) took Arabic to 287.90 kB and
 * Japanese to 283.12 kB — both still three-byte-heavy scripts, the same
 * reason this number keeps moving. Measured, not guessed; 310 kB leaves
 * headroom for the same de-minimis growth. (C2 is the terminal level of
 * this curriculum, so no further per-level growth of this kind is expected
 * after it, though the eventual real-translation PRs for #81 will still
 * change these numbers again.)
 *
 * 310 kB held until `LC-I18N-006` (issue #81) actually replaced the
 * byte-identical-to-English placeholder values across A1 arcs 6-7 and the
 * integrated A2-C2 surface with genuine translations. Real Japanese/Arabic
 * prose costs more per character than the ASCII placeholder it replaced
 * (still the three-byte-heavy-script reason every note above already
 * gives), so this is the same growth shape landing for real instead of as
 * a placeholder — not a leak. Measured on the final translated head: Arabic
 * 341.52 kB, Japanese 328.53 kB (the other five locales stayed under
 * 310 kB — es 296.67, pt 294.72, it 295.76, fr 306.92, de 308.69). 370 kB
 * leaves headroom for the same de-minimis growth without another edit;
 * no further curriculum level exists after C2, so the only expected future
 * driver of this number is native-copy quality passes, not new content
 * volume.
 */
const LOCALE_MAX_KB = 370

const files = readdirSync(DIST).filter(f => f.endsWith('.js'))
const sizeKb = (f) => statSync(join(DIST, f)).size / 1024
const find = (re) => files.filter(f => re.test(f))

let n = 0
const ok = () => { n++ }

// 1) the page loads one entry chunk and it is under budget
//    Read from index.html: the `index-` prefix stopped identifying the entry
//    when a content chunk built from `episodes/index.js` took the same shape.
const html = readFileSync(join(OUT, 'index.html'), 'utf8')
const policy = html.match(/<meta http-equiv="Content-Security-Policy" content="([^"]+)"/i)
assert.ok(policy && policy.index < html.indexOf('<script'), 'connect policy must precede scripts')
// Vite escapes single quotes in double-quoted attributes. Decode only its
// apostrophe entity and still require the full, anchored directive.
assert.match(policy[1].replaceAll('&#39;', "'"), /^connect-src 'self'( https:\/\/[a-z0-9]{20}\.[a-z]+\.co)?$/)
const scripts = [...html.matchAll(/<script[^>]+src="\/assets\/([^"]+\.js)"/g)].map(m => m[1])
assert.equal(scripts.length, 1, `the page should load one entry chunk, it loads ${scripts.length}`)
const entries = scripts
assert.ok(files.includes(entries[0]), `index.html loads ${entries[0]}, which is not in the build`)
const entryKb = sizeKb(entries[0])
assert.ok(entryKb < ENTRY_BUDGET_KB,
  `entry chunk is ${entryKb.toFixed(1)} kB, over the ${ENTRY_BUDGET_KB} kB budget`)
ok()

// 2) every non-English interface locale is its own chunk, none in the entry
const LOCALES = ['es', 'pt', 'fr', 'it', 'de', 'ja', 'ar']
const entrySource = readFileSync(join(DIST, entries[0]), 'utf8')
for (const loc of LOCALES) {
  const chunk = find(new RegExp(`^${loc}-.*\\.js$`))
  assert.equal(chunk.length, 1, `locale ${loc} should be exactly one chunk, found ${chunk.length}`)
  assert.ok(sizeKb(chunk[0]) < LOCALE_MAX_KB, `locale ${loc} chunk unexpectedly large`)
}
ok()

// 2b) the closed levels' English (B1–C2) is its own chunk, not the entry's (P2)
{
  const chunk = find(/^closedLevelsEn-.*\.js$/)
  assert.equal(chunk.length, 1, 'the closed levels’ English should be exactly one chunk')
  // the words, not the keys: the skeleton legitimately names the keys
  for (const probe of ['One Thing After Another', 'Recognize implied meaning']) {
    assert.ok(!entrySource.includes(probe), `closed-level copy "${probe}" is back in the entry`)
    assert.ok(readFileSync(join(DIST, chunk[0]), 'utf8').includes(probe), `closed-level chunk lacks "${probe}"`)
  }
}
ok()

// 3) a locale's strings must NOT be inlined into the entry. Probe with strings
//    that only exist in a translated dictionary.
const LOCALE_PROBES = [
  ['es', 'Comenzar sesión'],
  ['de', 'Einheit starten'],
  ['ja', 'セッションを始める'],
  ['ar', 'ابدأ الجلسة'],
]
for (const [loc, probe] of LOCALE_PROBES) {
  assert.ok(!entrySource.includes(probe), `entry chunk contains ${loc} strings (${probe})`)
  const chunk = find(new RegExp(`^${loc}-.*\\.js$`))[0]
  assert.ok(readFileSync(join(DIST, chunk), 'utf8').includes(probe), `${loc} chunk is missing its own strings`)
  /*
   * AND A LOCALE CHUNK IS NOT A PLACE FOR EPISODE PROSE. A hint may legitimately
   * quote a short target sentence ("try: I work at home"), which is why the probes
   * are step PROMPTS: if one of those appeared here, the curriculum would have
   * leaked into all eight language chunks.
   */
  const localeSource = readFileSync(join(DIST, chunk), 'utf8')
  for (const prose of ['So — what do you do?', 'Ana says:', 'I have some books for you']) {
    assert.ok(!localeSource.includes(prose), `the ${loc} chunk carries episode prose (${prose})`)
  }
}
ok()

// 4) secondary screens and the practice surface are split out
for (const name of ['ChatsView', 'ConversationRoom', 'EpisodeShell', 'SessionRunner', 'MemoryGarden', 'ConversationArchive', 'LanguageIdentity', 'Pricing', 'AuthFlow', 'SetupFlow']) {
  assert.equal(find(new RegExp(`^${name}-.*\\.js$`)).length, 1, `${name} should be its own chunk`)
}
ok()

/*
 * 5) The episode UI and the evaluators ride with the PLAYER, not with the list.
 *
 * The arc *metadata* (ids, prerequisites, titles) does stay in the entry on
 * purpose: Home describes today's session, so it has to know which episode is
 * next. What must not be there is the machinery — the response evaluators, the
 * hybrid router and the episode/session UI — which is the bulk of the weight.
 *
 * This used to look for it in the ConversationRoom chunk, when the practice
 * screen and the player were the same chunk. They are not any more: a learner
 * who opens the practice list and stays there loads neither the machinery nor the
 * level's content. So the rule keeps its ban on the entry and adds the listing.
 */
const player = readFileSync(join(DIST, find(/^EpisodeShell-.*\.js$/)[0]), 'utf8')
const listing = readFileSync(join(DIST, find(/^ConversationRoom-.*\.js$/)[0]), 'utf8')
for (const probe of ['acceptedVariant', 'masteryEvidence']) {
  assert.ok(player.includes(probe), `evaluator (${probe}) should ship with the episode player`)
  assert.ok(!entrySource.includes(probe), `evaluator (${probe}) must not ship in the entry chunk`)
  assert.ok(!listing.includes(probe), `evaluator (${probe}) must not ship with the practice listing`)
}
// the interactive episode UI belongs to the player too
assert.ok(player.includes('aria-pressed'), 'episode UI should ship with the episode player')
ok()

// 6) no check script or test helper ever reaches the bundle
for (const f of files) {
  const src = readFileSync(join(DIST, f), 'utf8')
  assert.ok(!src.includes('check-daily-session'), `${f} contains check-script code`)
  assert.ok(!src.includes('node:assert'), `${f} contains node-only test code`)
}
ok()

// 6b) the development-only visual bench (bench/) never reaches a build (P2):
//     not in any chunk, not in the page, not reachable from product source,
//     and its config refuses to build at all.
{
  for (const f of readdirSync(OUT, { recursive: true }).map(String)) {
    assert.ok(!/(^|[\\/])bench[\\/]/.test(f) && !/fakeAppContext/.test(f), `bench file in the build: ${f}`)
    if (!/\.(js|html|css)$/.test(f)) continue
    const src = readFileSync(join(OUT, f), 'utf8')
    assert.ok(!src.includes('LC_VISUAL_BENCH') && !src.includes('bench-synthetic-context') && !src.includes('/bench/main.jsx'),
      `${f} carries visual-bench code`)
  }
  const walk = dir => readdirSync(dir, { withFileTypes: true }).flatMap(e =>
    e.isDirectory() ? walk(join(dir, e.name)) : /\.(jsx?|mjs)$/.test(e.name) ? [join(dir, e.name)] : [])
  for (const f of walk(join(FRONTEND, 'src'))) {
    // static, side-effect and dynamic imports alike
    assert.ok(!/(?:from\s+|import\s*\(?\s*)['"][^'"]*\/bench\//.test(readFileSync(f, 'utf8')), `${f} imports the visual bench`)
  }
  assert.ok(!/bench/.test(readFileSync(join(FRONTEND, 'vite.config.js'), 'utf8')), 'the product build config mentions the bench')
  assert.ok(/command !== 'serve'\) throw/.test(readFileSync(join(FRONTEND, 'bench/vite.bench.config.mjs'), 'utf8')),
    'the bench config must refuse to build')
}
ok()

// 6c) the prepared, inactive A1 readiness evaluator (prepared/, P4) never ships:
//     no chunk carries it and no product source imports it.
{
  for (const f of readdirSync(OUT, { recursive: true }).map(String)) {
    if (!/\.(js|html|css)$/.test(f)) continue
    const src = readFileSync(join(OUT, f), 'utf8')
    assert.ok(!src.includes('a1.v0-uncalibrated') && !src.includes('deriveA1Readiness') && !src.includes('pending_calibration'),
      `${f} carries the prepared A1 readiness evaluator`)
  }
  const walk = dir => readdirSync(dir, { withFileTypes: true }).flatMap(e =>
    e.isDirectory() ? walk(join(dir, e.name)) : /\.(jsx?|mjs)$/.test(e.name) ? [join(dir, e.name)] : [])
  for (const f of walk(join(FRONTEND, 'src'))) {
    assert.ok(!/(?:from\s+|import\s*\(?\s*)['"][^'"]*\/prepared\//.test(readFileSync(f, 'utf8')), `${f} imports prepared/`)
  }
}
ok()

// 7) Chatto ships only in web-sized renditions — never the 1254px masters
const images = readdirSync(DIST).filter(f => /\.(png|webp|jpg)$/.test(f))
const chatto = images.filter(f => /chatto/.test(f))
assert.ok(chatto.length > 0, 'expected Chatto renditions in the build')
for (const img of chatto) {
  assert.ok(/-(128|256|384)-/.test(img), `unexpected Chatto asset in build: ${img}`)
  assert.ok(statSync(join(DIST, img)).size < 200 * 1024, `Chatto asset too large: ${img}`)
}
ok()

if (process.env.GITHUB_ACTIONS === 'true' || process.env.LC_QA_CHROME === '1') {
  const { checkInbox } = await import('./check-inbox-browser.mjs')
  await checkInbox(FRONTEND)
}

const totalKb = files.reduce((sum, f) => sum + sizeKb(f), 0)
console.log(`check-bundle-boundaries — OK  (${n} boundary groups; entry ${entryKb.toFixed(1)} kB, ${files.length} JS chunks, ${totalKb.toFixed(1)} kB total)`)
