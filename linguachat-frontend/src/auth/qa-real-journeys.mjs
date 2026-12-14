#!/usr/bin/env node
/*
 * qa-real-journeys — the provider half of the real sign-in QA, ready to run.
 *
 * NOT YET RUN. The owner decided (phase 7) to test in the EXISTING LinguaChat
 * project, not a separate one. So this talks to the auth REST API of that one
 * project, and only through test accounts that say so: both addresses must carry
 * the `+lcqa` tag, which no real learner's address has. It creates those two
 * accounts if missing, never touches any other, never deletes, never changes a
 * setting, and uses only the public key. It proves what the simulated check cannot: wrong and right passwords, a tampered
 * token refused, a session recovered by refresh, sign-out revoking it, the same
 * answer for known and unknown recovery addresses, two accounts with two ids.
 * The browser half (isolation, courses, deletion) stays in
 * docs/release/2026-11-auth-journeys.md.
 *
 * Every journey ends PASS, FAIL or BLOCKED, and every expected journey appears
 * in the report even when an earlier step stopped it (BLOCKED, with the reason).
 * A status code alone never passes a journey: the answer must say what the
 * journey expects (a created account, an existing one, a privacy-preserving
 * recovery answer). A rate limit is BLOCKED, never PASS. Only an all-PASS run
 * exits 0.
 *
 * Required environment (see docs/release/2026-11-auth-qa.env.example):
 *   QA_AUTH_URL, QA_AUTH_ANON_KEY     the LinguaChat project's PUBLIC values
 *   QA_AUTH_AUTHORIZED_HOST           must equal the host of QA_AUTH_URL
 *   QA_AUTH_CONFIRM_LINGUACHAT_PROJECT=yes  the owner confirms this is LinguaChat's
 *                                     project (never another organisation's) and authorizes the run
 *   QA_AUTH_EMAIL_A, QA_AUTH_EMAIL_B  the owner's test aliases, each with `+lcqa`
 *   QA_AUTH_PASSWORD                  a throwaway password for those aliases
 * The server half (QA_API_URL and friends) is DISABLED: it needs the backend to
 * verify sign-in, which is not deployed. Setting QA_API_URL is refused unless
 * QA_API_ENABLE=yes, which only a separate written authorization may set:
 *   QA_API_URL, QA_API_AUTHORIZED_HOST the Preview, and the host it must be
 *   QA_API_PRODUCTION_HOST            refused if QA_API_URL is this host
 *   QA_VERCEL_BYPASS                  the owner's automation bypass for a protected Preview
 *
 * `--self-test` proves the refusals and the verdicts with a fake provider and no
 * network; it runs in check:all. Passwords and tokens are never printed or
 * written. Accounts are not deleted (that needs a private key): the owner
 * removes them in the dashboard.
 */
import assert from 'node:assert/strict'
import { writeFileSync } from 'node:fs'

const OTHER_ORGANISATION = new RegExp(['evo', 'labs'].join(''), 'i')

export const PASS = 'PASS'
export const FAIL = 'FAIL'
export const BLOCKED = 'BLOCKED'

// Journeys the provider half must always report, in this order.
export const EXPECTED_JOURNEYS = [
  'J1 sign-up A', 'J1 sign-up B', 'J2 wrong password refused', 'J2 right password',
  'J1 declaration on the account', 'tampered token refused', 'J8 session recovered by refresh',
  'J4 two accounts, two ids', 'sign-out accepted', 'sign-out revoked the session', 'J3 recovery answers alike',
]

export function refusal(env) {
  for (const name of ['QA_AUTH_URL', 'QA_AUTH_ANON_KEY', 'QA_AUTH_AUTHORIZED_HOST', 'QA_AUTH_EMAIL_A', 'QA_AUTH_EMAIL_B', 'QA_AUTH_PASSWORD']) {
    if (!env[name]) return `missing ${name}`
  }
  if (env.QA_AUTH_CONFIRM_LINGUACHAT_PROJECT !== 'yes') return 'QA_AUTH_CONFIRM_LINGUACHAT_PROJECT must be "yes"'
  for (const name of ['QA_AUTH_EMAIL_A', 'QA_AUTH_EMAIL_B']) {
    // a test account says so in its own address: no real learner is ever used
    if (!/^[^@\s]+\+lcqa[^@\s]*@[^@\s]+\.[^@\s]+$/i.test(env[name])) return `${name} must be a test alias containing +lcqa`
  }
  if (env.QA_AUTH_EMAIL_A.toLowerCase() === env.QA_AUTH_EMAIL_B.toLowerCase()) return 'accounts A and B must differ'
  // the owner's other organisation is never used for LinguaChat (CLAUDE.md); its name is built, not written
  if ([env.QA_AUTH_URL, env.QA_AUTH_EMAIL_A, env.QA_AUTH_EMAIL_B].some(v => OTHER_ORGANISATION.test(v))) return 'that is not LinguaChat\'s project'
  let url
  try { url = new URL(env.QA_AUTH_URL) } catch { return 'QA_AUTH_URL is not a URL' }
  if (url.protocol !== 'https:' && url.hostname !== '127.0.0.1' && url.hostname !== 'localhost') return 'plain http only on this machine'
  if (url.hostname !== env.QA_AUTH_AUTHORIZED_HOST) return 'QA_AUTH_URL is not the authorized host'
  try {
    const claims = JSON.parse(Buffer.from(env.QA_AUTH_ANON_KEY.split('.')[1] || '', 'base64url').toString('utf8'))
    if (claims.role && claims.role !== 'anon') return 'that is not a public key'
  } catch { /* new-format publishable keys are not JWTs */ }
  if (/^sb_secret_/i.test(env.QA_AUTH_ANON_KEY)) return 'that is not a public key'
  if (env.QA_API_URL) {
    if (env.QA_API_ENABLE !== 'yes') return 'QA_API_URL is disabled until the backend verifies sign-in (separate authorization)'
    let api
    try { api = new URL(env.QA_API_URL) } catch { return 'QA_API_URL is not a URL' }
    if (api.protocol !== 'https:' && api.hostname !== '127.0.0.1' && api.hostname !== 'localhost') return 'plain http only on this machine'
    if (api.hostname !== env.QA_API_AUTHORIZED_HOST) return 'QA_API_URL is not the authorized API host'
    if (env.QA_API_PRODUCTION_HOST && api.hostname === env.QA_API_PRODUCTION_HOST) return 'QA_API_URL is the production host'
  }
  return null
}

// --- verdicts: what an answer means, not only its status code -------------------

const errorCode = (body) => String(body?.error_code || body?.code || body?.error || '').toLowerCase()
const errorText = (body) => String(body?.msg || body?.message || body?.error_description || '').toLowerCase()
const RATE_LIMITED = (status, body) => status === 429 || /rate_limit|over_.*_limit/.test(errorCode(body))

/** Sign-up: a new account, or one that already exists (a re-run). Anything else fails. */
export function signupVerdict(status, body) {
  if (RATE_LIMITED(status, body)) return { status: BLOCKED, detail: `rate limited (${status})` }
  if (status >= 200 && status < 300) {
    const user = body?.user || body
    if (!user?.id) return { status: FAIL, detail: `status ${status} without an account` }
    // privacy-protected answer for an address that is already registered
    if (Array.isArray(user.identities) && user.identities.length === 0) return { status: PASS, detail: 'already registered (protected answer)' }
    return { status: PASS, detail: `created (${status})` }
  }
  if ((status === 400 || status === 422) &&
      (errorCode(body) === 'user_already_exists' || errorCode(body) === 'email_exists' || /already (been )?registered/.test(errorText(body)))) {
    return { status: PASS, detail: `already registered (${status})` }
  }
  return { status: FAIL, detail: `status ${status}${errorCode(body) ? ` ${errorCode(body)}` : ''}` }
}

/**
 * Recovery for a registered and an unknown address. PASS only when both are
 * accepted alike (2xx): the answer neither fails nor reveals which address exists.
 */
export function recoveryVerdict(known, unknown) {
  const pair = `${known.status} / ${unknown.status}`
  if (RATE_LIMITED(known.status, known.body) || RATE_LIMITED(unknown.status, unknown.body)) return { status: BLOCKED, detail: `rate limited: ${pair}` }
  const okKnown = known.status >= 200 && known.status < 300
  const okUnknown = unknown.status >= 200 && unknown.status < 300
  if (okKnown && okUnknown) return { status: PASS, detail: pair }
  if (!okKnown && !okUnknown && known.status === unknown.status) return { status: FAIL, detail: `both refused alike, recovery does not work: ${pair}` }
  return { status: FAIL, detail: `answers differ, the address can be guessed: ${pair}` }
}

/** A sign-in that could not happen: rate limit is BLOCKED, anything else FAIL. */
export function loginFailure(status, body) {
  return RATE_LIMITED(status, body) ? { status: BLOCKED, detail: `rate limited (${status})` } : { status: FAIL, detail: `could not sign in: status ${status}` }
}

// --- the run ----------------------------------------------------------------------

async function readJson(res) {
  try { return await res.json() } catch { return {} }
}

export async function run(env, { fetchImpl = fetch, write = writeFileSync, log = console.log } = {}) {
  const base = env.QA_AUTH_URL.replace(/\/$/, '')
  const headers = { apikey: env.QA_AUTH_ANON_KEY, 'Content-Type': 'application/json' }
  const call = (path, init = {}) => fetchImpl(`${base}/auth/v1${path}`, { ...init, headers: { ...headers, ...init.headers } })
  const results = []
  const record = (journey, status, detail = '') => {
    results.push({ journey, status, ok: status === PASS, detail })
    log(`${status} ${journey}${detail ? ` — ${detail}` : ''}`)
  }
  const check = (journey, ok, detail = '') => record(journey, ok ? PASS : FAIL, detail)
  const login = (email, password) => call('/token?grant_type=password', { method: 'POST', body: JSON.stringify({ email, password }) })

  for (const [label, email] of [['A', env.QA_AUTH_EMAIL_A], ['B', env.QA_AUTH_EMAIL_B]]) {
    const res = await call('/signup', { method: 'POST', body: JSON.stringify({ email, password: env.QA_AUTH_PASSWORD, data: { age_declaration: '18_plus' } }) })
    const verdict = signupVerdict(res.status, await readJson(res))
    record(`J1 sign-up ${label}`, verdict.status, verdict.detail)
  }
  const wrong = await login(env.QA_AUTH_EMAIL_A, `${env.QA_AUTH_PASSWORD}-wrong`)
  const wrongBody = await readJson(wrong)
  if (RATE_LIMITED(wrong.status, wrongBody)) record('J2 wrong password refused', BLOCKED, `rate limited (${wrong.status})`)
  else check('J2 wrong password refused', wrong.status === 400 || wrong.status === 401, `status ${wrong.status}`)
  const right = await login(env.QA_AUTH_EMAIL_A, env.QA_AUTH_PASSWORD)
  if (!right.ok) {
    const why = loginFailure(right.status, await readJson(right))
    record('J2 right password', why.status, `${why.detail}: confirm both e-mails, then run again`)
  } else {
    const a = await readJson(right)
    check('J2 right password', Boolean(a.access_token))
    if (a.access_token) {
      const who = (token) => call('/user', { headers: { Authorization: `Bearer ${token}` } })
      const me = await who(a.access_token)
      const user = me.ok ? await readJson(me) : {}
      check('J1 declaration on the account', user.user_metadata?.age_declaration === '18_plus')
      const forged = await who(`${a.access_token.slice(0, -4)}AAAA`)
      check('tampered token refused', forged.status === 401 || forged.status === 403, `status ${forged.status}`)
      const refreshed = await call('/token?grant_type=refresh_token', { method: 'POST', body: JSON.stringify({ refresh_token: a.refresh_token }) })
      const next = refreshed.ok ? await readJson(refreshed) : {}
      check('J8 session recovered by refresh', Boolean(next.access_token), `status ${refreshed.status}`)
      const b = await login(env.QA_AUTH_EMAIL_B, env.QA_AUTH_PASSWORD)
      if (b.ok) {
        const data = await readJson(b)
        check('J4 two accounts, two ids', Boolean(data.user?.id && user.id && data.user.id !== user.id),
          data.user?.id && data.user.id === user.id ? 'same id for A and B' : '')
      } else {
        const why = loginFailure(b.status, await readJson(b))
        record('J4 two accounts, two ids', why.status, `account B: ${why.detail}`)
      }
      const out = await call('/logout', { method: 'POST', headers: { Authorization: `Bearer ${next.access_token || a.access_token}` } })
      check('sign-out accepted', out.ok, `status ${out.status}`)
      const again = await call('/token?grant_type=refresh_token', { method: 'POST', body: JSON.stringify({ refresh_token: next.refresh_token || a.refresh_token }) })
      check('sign-out revoked the session', !again.ok && again.status !== 429, `status ${again.status}`)
    }
  }
  const known = await call('/recover', { method: 'POST', body: JSON.stringify({ email: env.QA_AUTH_EMAIL_A }) })
  const unknown = await call('/recover', { method: 'POST', body: JSON.stringify({ email: `nobody-${Date.now()}@example.test` }) })
  const recovery = recoveryVerdict({ status: known.status, body: await readJson(known) }, { status: unknown.status, body: await readJson(unknown) })
  record('J3 recovery answers alike', recovery.status, recovery.detail)

  // nothing disappears: a journey an earlier step stopped is reported as BLOCKED
  for (const journey of EXPECTED_JOURNEYS) {
    if (!results.some(r => r.journey === journey)) record(journey, BLOCKED, 'not reached: an earlier step failed')
  }

  if (env.QA_API_URL && env.QA_API_ENABLE === 'yes') await apiJourneys(env, login, record, check, fetchImpl)

  write('auth-qa-result.json', JSON.stringify({ host: new URL(base).hostname, at: new Date().toISOString(), results }, null, 2))
  const passed = results.filter(r => r.status === PASS).length
  const failed = results.filter(r => r.status === FAIL).length
  const blocked = results.filter(r => r.status === BLOCKED).length
  log(`qa-real-journeys: ${passed} passed, ${failed} failed, ${blocked} blocked. Then run the browser journeys of docs/release/2026-11-auth-journeys.md`)
  return { code: failed || blocked ? 1 : 0, results }
}

/*
 * The server half, only when QA_API_URL names the Preview of a build where the
 * backend verifies sign-in (docs/architecture/jwt-integration-review.md), and
 * only with QA_API_ENABLE=yes. A Preview behind Vercel Authentication needs the
 * owner's automation bypass value in QA_VERCEL_BYPASS; it is sent as a header
 * and never printed.
 */
async function apiJourneys(env, login, record, check, fetchImpl) {
  const api = env.QA_API_URL.replace(/\/$/, '')
  const headers = (token) => ({ 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(env.QA_VERCEL_BYPASS ? { 'x-vercel-protection-bypass': env.QA_VERCEL_BYPASS } : {}) })
  const chat = (token, body) => fetchImpl(`${api}/api/chat`, { method: 'POST', headers: headers(token), body: JSON.stringify({ message: 'Hello', ...body }) })
  const forget = (token, ids) => fetchImpl(`${api}/api/chat/forget`, { method: 'POST', headers: headers(token), body: JSON.stringify({ session_ids: ids }) })
  const a = await login(env.QA_AUTH_EMAIL_A, env.QA_AUTH_PASSWORD)
  const b = await login(env.QA_AUTH_EMAIL_B, env.QA_AUTH_PASSWORD)
  if (!a.ok || !b.ok) { record('API: two signed-in accounts', BLOCKED, 'could not sign in again'); return }
  const tokenA = (await readJson(a)).access_token
  const tokenB = (await readJson(b)).access_token
  const none = await chat(null, {})
  check('API refuses a request with no token', none.status === 401, `status ${none.status}`)
  const forged = await chat(`${tokenA.slice(0, -4)}AAAA`, {})
  check('API refuses a tampered token', forged.status === 401, `status ${forged.status}`)
  const session = `session-qa-${Date.now()}-0000000000000000`
  const own = await chat(tokenA, { session_id: session, user_id: 'someone-else' })
  check('API serves A with A\'s token, whatever user_id says', own.status === 200, `status ${own.status}`)
  const theirs = await forget(tokenB, [session])
  const theirsBody = theirs.ok ? await readJson(theirs) : {}
  check('B cannot reach A\'s conversation with the same id', theirs.ok && theirsBody.forgotten === 0, `forgotten ${theirsBody.forgotten}`)
  const mine = await forget(tokenA, [session])
  const mineBody = mine.ok ? await readJson(mine) : {}
  // serverless instances do not share memory: 0 here can be another instance, not a refusal
  check('A may end A\'s own conversation', mine.ok, `forgotten ${mineBody.forgotten} (0 can mean another instance)`)
}

// --- self-test: refusals and verdicts, with a fake provider and no network ----------

function fakeProvider(script) {
  // script: (method, path, body) => [status, json]; every call is answered locally
  const calls = []
  const fetchImpl = async (url, init = {}) => {
    const { pathname, search } = new URL(url)
    const body = init.body ? JSON.parse(init.body) : null
    calls.push({ method: init.method || 'GET', path: pathname + search, body })
    const [status, json] = script(init.method || 'GET', pathname.replace(/^\/auth\/v1/, '') + search, body, init.headers || {})
    return { status, ok: status >= 200 && status < 300, json: async () => json }
  }
  return { fetchImpl, calls }
}

// A provider that behaves well: both accounts exist after sign-up, A's password works.
function healthy(overrides = {}) {
  const users = { a: { id: 'id-a', user_metadata: { age_declaration: '18_plus' }, identities: [{}] }, b: { id: 'id-b', identities: [{}] } }
  return (method, path, body, headers) => {
    for (const [match, answer] of Object.entries(overrides)) if (path.startsWith(match.split(' ')[1]) && method === match.split(' ')[0]) {
      const out = answer(body, headers); if (out) return out
    }
    if (path === '/signup') return [200, body.email.includes('-a@') ? users.a : users.b]
    if (path === '/token?grant_type=password') {
      if (body.password.endsWith('-wrong')) return [400, { error_code: 'invalid_credentials' }]
      return [200, { access_token: body.email.includes('-a@') ? 'tok-a-xxxx' : 'tok-b-xxxx', refresh_token: 'r1', user: body.email.includes('-a@') ? users.a : users.b }]
    }
    if (path === '/user') return headers.Authorization === 'Bearer tok-a-xxxx' ? [200, users.a] : [401, { error_code: 'bad_jwt' }]
    if (path === '/token?grant_type=refresh_token') return body.refresh_token === 'r1' ? [200, { access_token: 'tok-a-xxxx', refresh_token: 'r2' }] : [400, { error_code: 'refresh_token_not_found' }]
    if (path === '/logout') return [204, {}]
    if (path === '/recover') return [200, {}]
    return [404, {}]
  }
}

async function selfTest() {
  let n = 0
  const ok = (fn) => { fn(); n++ }
  const good = {
    QA_AUTH_URL: 'https://abc-test.example.test', QA_AUTH_ANON_KEY: 'public', QA_AUTH_AUTHORIZED_HOST: 'abc-test.example.test',
    QA_AUTH_CONFIRM_LINGUACHAT_PROJECT: 'yes', QA_AUTH_EMAIL_A: 'owner+lcqa-a@example.test', QA_AUTH_EMAIL_B: 'owner+lcqa-b@example.test', QA_AUTH_PASSWORD: 'x',
  }
  const jwt = (role) => `h.${Buffer.from(JSON.stringify({ role })).toString('base64url')}.s`
  const privateRole = ['service', 'role'].join('_')
  // refusals
  ok(() => assert.equal(refusal(good), null))
  ok(() => assert.match(refusal({}), /missing/))
  ok(() => assert.match(refusal({ ...good, QA_AUTH_CONFIRM_LINGUACHAT_PROJECT: 'no' }), /must be/))
  ok(() => assert.match(refusal({ ...good, QA_AUTH_EMAIL_A: 'student@example.test' }), /\+lcqa/))
  ok(() => assert.match(refusal({ ...good, QA_AUTH_EMAIL_B: good.QA_AUTH_EMAIL_A }), /must differ/))
  const other = `${['evo', 'labs'].join('')}-1.example.test`
  ok(() => assert.match(refusal({ ...good, QA_AUTH_URL: `https://${other}`, QA_AUTH_AUTHORIZED_HOST: other }), /not LinguaChat/))
  ok(() => assert.match(refusal({ ...good, QA_AUTH_AUTHORIZED_HOST: 'other.example.test' }), /authorized host/))
  ok(() => assert.match(refusal({ ...good, QA_AUTH_URL: 'http://abc-test.example.test' }), /plain http/))
  ok(() => assert.match(refusal({ ...good, QA_AUTH_ANON_KEY: jwt(privateRole) }), /public key/))
  ok(() => assert.equal(refusal({ ...good, QA_AUTH_ANON_KEY: jwt('anon') }), null))
  ok(() => assert.match(refusal({ ...good, QA_AUTH_ANON_KEY: 'sb_secret_x' }), /public key/))
  const api = { ...good, QA_API_URL: 'https://linguachat-git-beta.example.test', QA_API_AUTHORIZED_HOST: 'linguachat-git-beta.example.test' }
  ok(() => assert.match(refusal(api), /disabled/), 'QA_API_URL stays disabled by default')
  ok(() => assert.equal(refusal({ ...api, QA_API_ENABLE: 'yes' }), null))
  ok(() => assert.match(refusal({ ...api, QA_API_ENABLE: 'yes', QA_API_AUTHORIZED_HOST: 'other.example.test' }), /authorized API host/))
  ok(() => assert.match(refusal({ ...api, QA_API_ENABLE: 'yes', QA_API_PRODUCTION_HOST: 'linguachat-git-beta.example.test' }), /production host/))

  // J1: the status code alone never passes a sign-up
  ok(() => assert.equal(signupVerdict(422, { code: 422, error_code: 'weak_password', msg: 'Password should be at least 6 characters' }).status, FAIL))
  ok(() => assert.equal(signupVerdict(400, { error_code: 'validation_failed', msg: 'Unable to validate email address: invalid format' }).status, FAIL))
  ok(() => assert.equal(signupVerdict(422, { error_code: 'signup_disabled' }).status, FAIL))
  ok(() => assert.equal(signupVerdict(400, {}).status, FAIL))
  ok(() => assert.equal(signupVerdict(422, { error_code: 'user_already_exists', msg: 'User already registered' }).status, PASS))
  ok(() => assert.equal(signupVerdict(200, { id: 'u1', identities: [] }).status, PASS))
  ok(() => assert.equal(signupVerdict(200, {}).status, FAIL))
  ok(() => assert.equal(signupVerdict(429, { error_code: 'over_email_send_rate_limit' }).status, BLOCKED))
  ok(() => assert.equal(signupVerdict(500, {}).status, FAIL))

  // J3: two equal answers pass only when both are accepted
  ok(() => assert.equal(recoveryVerdict({ status: 200 }, { status: 200 }).status, PASS))
  ok(() => assert.equal(recoveryVerdict({ status: 500 }, { status: 500 }).status, FAIL))
  ok(() => assert.equal(recoveryVerdict({ status: 400, body: { error_code: 'validation_failed' } }, { status: 400 }).status, FAIL))
  ok(() => assert.equal(recoveryVerdict({ status: 429 }, { status: 429 }).status, BLOCKED))
  ok(() => assert.equal(recoveryVerdict({ status: 200 }, { status: 429 }).status, BLOCKED))
  ok(() => assert.match(recoveryVerdict({ status: 200 }, { status: 404 }).detail, /guessed/))

  const silent = () => {}
  const noWrite = () => {}
  const statusOf = (results, journey) => results.find(r => r.journey === journey)?.status

  // a healthy provider: every journey PASS, every expected journey reported, nothing on the network
  {
    const { fetchImpl, calls } = fakeProvider(healthy())
    const { code, results } = await run(good, { fetchImpl, write: noWrite, log: silent })
    ok(() => assert.equal(code, 0))
    ok(() => assert.deepEqual(results.map(r => r.journey), EXPECTED_JOURNEYS))
    ok(() => assert.ok(results.every(r => r.status === PASS)))
    ok(() => assert.ok(calls.every(c => c.path.startsWith('/auth/v1/'))))
  }
  // J1: a weak-password 422 is a FAIL, and the run fails
  {
    const { fetchImpl } = fakeProvider(healthy({ 'POST /signup': () => [422, { error_code: 'weak_password' }] }))
    const { code, results } = await run(good, { fetchImpl, write: noWrite, log: silent })
    ok(() => assert.equal(statusOf(results, 'J1 sign-up A'), FAIL))
    ok(() => assert.equal(code, 1))
  }
  // J3: two identical errors are a FAIL, two rate limits are BLOCKED; neither exits 0
  {
    const { fetchImpl } = fakeProvider(healthy({ 'POST /recover': () => [500, {}] }))
    const { code, results } = await run(good, { fetchImpl, write: noWrite, log: silent })
    ok(() => assert.equal(statusOf(results, 'J3 recovery answers alike'), FAIL))
    ok(() => assert.equal(code, 1))
    const limited = fakeProvider(healthy({ 'POST /recover': () => [429, { error_code: 'over_email_send_rate_limit' }] }))
    const second = await run(good, { fetchImpl: limited.fetchImpl, write: noWrite, log: silent })
    ok(() => assert.equal(statusOf(second.results, 'J3 recovery answers alike'), BLOCKED))
    ok(() => assert.equal(second.code, 1))
  }
  // J4: B cannot sign in → J4 is reported as FAIL, never missing
  {
    const { fetchImpl } = fakeProvider(healthy({ 'POST /token?grant_type=password': (body) => body.email.includes('-b@') && !body.password.endsWith('-wrong') ? [400, { error_code: 'email_not_confirmed' }] : null }))
    const { code, results } = await run(good, { fetchImpl, write: noWrite, log: silent })
    ok(() => assert.equal(statusOf(results, 'J4 two accounts, two ids'), FAIL))
    ok(() => assert.equal(code, 1))
  }
  // J4: B rate limited → BLOCKED
  {
    const { fetchImpl } = fakeProvider(healthy({ 'POST /token?grant_type=password': (body) => body.email.includes('-b@') ? [429, {}] : null }))
    const { results } = await run(good, { fetchImpl, write: noWrite, log: silent })
    ok(() => assert.equal(statusOf(results, 'J4 two accounts, two ids'), BLOCKED))
  }
  // A cannot sign in → J2 FAIL and every later journey BLOCKED, all present
  {
    const { fetchImpl } = fakeProvider(healthy({ 'POST /token?grant_type=password': () => [400, { error_code: 'email_not_confirmed' }] }))
    const { code, results } = await run(good, { fetchImpl, write: noWrite, log: silent })
    ok(() => assert.equal(statusOf(results, 'J2 right password'), FAIL))
    ok(() => assert.deepEqual(new Set(results.map(r => r.journey)), new Set(EXPECTED_JOURNEYS)))
    for (const j of ['J4 two accounts, two ids', 'J8 session recovered by refresh', 'sign-out revoked the session']) {
      ok(() => assert.equal(statusOf(results, j), BLOCKED))
    }
    ok(() => assert.equal(code, 1))
  }
  // A and B answered with the same id → J4 FAIL
  {
    const { fetchImpl } = fakeProvider(healthy({ 'POST /token?grant_type=password': (body) => body.password.endsWith('-wrong') ? null : [200, { access_token: 'tok-a-xxxx', refresh_token: 'r1', user: { id: 'id-a' } }] }))
    const { results } = await run(good, { fetchImpl, write: noWrite, log: silent })
    ok(() => assert.equal(statusOf(results, 'J4 two accounts, two ids'), FAIL))
  }
  // QA_API_URL without QA_API_ENABLE: no API call even if run() is reached
  {
    const { fetchImpl, calls } = fakeProvider(healthy())
    await run({ ...good, QA_API_URL: 'https://api.example.test', QA_API_AUTHORIZED_HOST: 'api.example.test' }, { fetchImpl, write: noWrite, log: silent })
    ok(() => assert.ok(calls.every(c => c.path.startsWith('/auth/v1/'))))
  }
  console.log(`qa-real-journeys --self-test: ${n} passed, 0 failed (refusals and verdicts with a fake provider; the real journeys have NOT run)`)
}

if (process.argv.includes('--self-test')) await selfTest()
else {
  const stop = refusal(process.env)
  if (stop) { console.error(`refused: ${stop}`); process.exit(2) }
  const { code } = await run(process.env)
  process.exit(code)
}
