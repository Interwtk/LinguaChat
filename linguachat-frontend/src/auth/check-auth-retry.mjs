#!/usr/bin/env node
/*
 * check-auth-retry — a 401 from our API, with the token switch on, renews the
 * session once and retries once; otherwise it asks the app to return to sign-in,
 * once. Never a loop, never a second renewal in parallel, never the learner's
 * data. Switch off: one plain request, exactly as before. No network.
 */
import assert from 'node:assert/strict'
import {
  authorizedFetch, noteSession, onSignInRequired, registerSessionRefresher, resetSessionTokenForTests,
} from './sessionToken.js'

const ON = { VITE_AUTH_SEND_TOKEN: 'true' }
const OFF = {}
let passed = 0
const failures = []

async function scenario(name, run) {
  resetSessionTokenForTests()
  try { await run(); passed++; console.log(`  ok  ${name}`) } catch (error) { failures.push(name); console.log(`  FAIL ${name}\n       ${error.message.split('\n')[0]}`) }
}

// A fake API: answers by token, records every call.
function api(answerFor) {
  const calls = []
  const fetchImpl = async (url, init = {}) => {
    const token = (init.headers?.Authorization || '').replace(/^Bearer /, '') || null
    calls.push({ url, token, body: init.body })
    return { status: answerFor(token, calls.length) }
  }
  return { calls, fetchImpl }
}
const signIns = () => { const seen = { count: 0 }; onSignInRequired(() => { seen.count++ }); return seen }
const session = (token) => ({ access_token: token })

console.log('check-auth-retry')

await scenario('switch off: a 401 is returned as it is — one request, no token, no renewal, no sign-in', async () => {
  noteSession(session('tok-a'))
  let renewals = 0
  registerSessionRefresher(async () => { renewals++; return session('tok-a2') })
  const seen = signIns()
  const { calls, fetchImpl } = api(() => 401)
  const answer = await authorizedFetch('/api/chat', { method: 'POST', body: '{}' }, { env: OFF, fetchImpl })
  assert.equal(answer.status, 401)
  assert.equal(calls.length, 1)
  assert.equal(calls[0].token, null)
  assert.equal(renewals, 0)
  assert.equal(seen.count, 0)
})

await scenario('switch on: a good token passes in one request', async () => {
  noteSession(session('tok-a'))
  const { calls, fetchImpl } = api(() => 200)
  assert.equal((await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })).status, 200)
  assert.deepEqual(calls.map(c => c.token), ['tok-a'])
})

await scenario('an expired token is renewed once and the request sent again with the new one', async () => {
  noteSession(session('tok-old'))
  registerSessionRefresher(async () => session('tok-new'))
  const seen = signIns()
  const { calls, fetchImpl } = api(token => token === 'tok-new' ? 200 : 401)
  const answer = await authorizedFetch('/api/chat', { method: 'POST', body: '{"message":"hi"}' }, { env: ON, fetchImpl })
  assert.equal(answer.status, 200)
  assert.deepEqual(calls.map(c => c.token), ['tok-old', 'tok-new'])
  assert.equal(calls[1].body, '{"message":"hi"}', 'the same message is sent, nothing lost')
  assert.equal(seen.count, 0)
})

await scenario('still 401 after a renewal: back to sign-in, no third request (no loop)', async () => {
  noteSession(session('tok-a'))
  registerSessionRefresher(async () => session('tok-b'))
  const seen = signIns()
  const { calls, fetchImpl } = api(() => 401)
  assert.equal((await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })).status, 401)
  assert.equal(calls.length, 2)
  assert.equal(seen.count, 1)
})

await scenario('renewals that keep giving new tokens the server refuses: still one retry, one renewal', async () => {
  noteSession(session('tok-0'))
  let renewals = 0
  registerSessionRefresher(async () => { renewals++; return session(`tok-${renewals}`) })
  const seen = signIns()
  const { calls, fetchImpl } = api(() => 401)
  let clock = 1
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl, now: () => (clock += 120_000) })
  assert.equal(calls.length, 2, 'the request is sent at most twice')
  assert.equal(renewals, 1, 'the session is renewed at most once per request')
  assert.equal(seen.count, 1)
})

await scenario('a session that cannot be renewed: back to sign-in after one request', async () => {
  noteSession(session('tok-a'))
  registerSessionRefresher(async () => null)
  const seen = signIns()
  const { calls, fetchImpl } = api(() => 401)
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  assert.equal(calls.length, 1)
  assert.equal(seen.count, 1)
})

await scenario('a renewal that throws counts as failed and never reaches the caller', async () => {
  noteSession(session('tok-a'))
  registerSessionRefresher(async () => { throw new Error('network') })
  const seen = signIns()
  const { fetchImpl } = api(() => 401)
  assert.equal((await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })).status, 401)
  assert.equal(seen.count, 1)
})

await scenario('a renewal that returns the same token is not a renewal', async () => {
  noteSession(session('tok-a'))
  registerSessionRefresher(async () => session('tok-a'))
  const seen = signIns()
  const { calls, fetchImpl } = api(() => 401)
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  assert.equal(calls.length, 1)
  assert.equal(seen.count, 1)
})

await scenario('no renewal registered: back to sign-in', async () => {
  noteSession(session('tok-a'))
  const seen = signIns()
  const { fetchImpl } = api(() => 401)
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  assert.equal(seen.count, 1)
})

await scenario('three requests failing together share ONE renewal, and each is retried once', async () => {
  noteSession(session('tok-old'))
  let renewals = 0
  let release
  const gate = new Promise(resolve => { release = resolve })
  registerSessionRefresher(async () => { renewals++; await gate; return session('tok-new') })
  const { calls, fetchImpl } = api(token => token === 'tok-new' ? 200 : 401)
  const pending = [1, 2, 3].map(() => authorizedFetch('/api/chat', {}, { env: ON, fetchImpl }))
  await new Promise(resolve => setTimeout(resolve, 0))
  release()
  const answers = await Promise.all(pending)
  assert.deepEqual(answers.map(a => a.status), [200, 200, 200])
  assert.equal(renewals, 1)
  assert.equal(calls.length, 6)
})

await scenario('after a failed renewal, more 401s do not renew again during the cool-down', async () => {
  noteSession(session('tok-a'))
  let renewals = 0
  registerSessionRefresher(async () => { renewals++; return null })
  const seen = signIns()
  const { fetchImpl } = api(() => 401)
  let clock = 1_000_000
  for (let i = 0; i < 5; i++) { await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl, now: () => clock }); clock += 1000 }
  assert.equal(renewals, 1)
  assert.equal(seen.count, 1, 'sign-in is requested once, not five times')
  clock += 60_000
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl, now: () => clock })
  assert.equal(renewals, 2, 'after the cool-down one new attempt is allowed')
})

await scenario('other errors (403, 500) are returned untouched, with no renewal', async () => {
  noteSession(session('tok-a'))
  let renewals = 0
  registerSessionRefresher(async () => { renewals++; return session('tok-b') })
  for (const status of [403, 500]) {
    const { calls, fetchImpl } = api(() => status)
    assert.equal((await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })).status, status)
    assert.equal(calls.length, 1)
  }
  assert.equal(renewals, 0)
})

await scenario('account switch: after A → B only B\'s token is sent; sign-out sends none', async () => {
  const { calls, fetchImpl } = api(() => 200)
  noteSession(session('tok-a'))
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  noteSession(null)
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  noteSession(session('tok-b'))
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  assert.deepEqual(calls.map(c => c.token), ['tok-a', null, 'tok-b'])
})

await scenario('a new session after sign-in may ask for sign-in again later (once per session)', async () => {
  registerSessionRefresher(async () => null)
  const seen = signIns()
  const { fetchImpl } = api(() => 401)
  noteSession(session('tok-a'))
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl, now: () => 1 })
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl, now: () => 2 })
  assert.equal(seen.count, 1)
  noteSession(session('tok-b'))
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl, now: () => 100_000 })
  assert.equal(seen.count, 2)
})

await scenario('a listener that throws does not stop the others', async () => {
  noteSession(session('tok-a'))
  onSignInRequired(() => { throw new Error('boom') })
  const seen = signIns()
  const { fetchImpl } = api(() => 401)
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  assert.equal(seen.count, 1)
})

await scenario('the app returns to sign-in with the standard message and erases no learner data', async () => {
  const { readFileSync } = await import('node:fs')
  const app = readFileSync(new URL('../context/AppContext.jsx', import.meta.url), 'utf8')
  const start = app.indexOf('useEffect(() => onSignInRequired(')
  assert.ok(start > 0, 'AppContext listens for onSignInRequired')
  const block = app.slice(start, app.indexOf('), [getAuthService, applyProviderSession])', start))
  assert.match(block, /setAuthProviderError\('session_restore_failed'\)/)
  assert.match(block, /applyProviderSession\(null, 'SIGNED_OUT'\)/)
  assert.ok(block.indexOf('noteSession(null)') >= 0)
  assert.ok(block.indexOf('applyProviderSession(') < block.indexOf('.signOut()'))
  assert.doesNotMatch(block, /\.finally\(/)
  assert.match(app, /event !== 'SIGNED_OUT' && !authIsolationBlockedRef.current/)
  assert.doesNotMatch(block, /removeItem|clear\(|deleteLearner|resetProgress|localStorage/)
  const adapter = readFileSync(new URL('./emailPassword.js', import.meta.url), 'utf8')
  assert.match(adapter, /registerSessionRefresher\(async \(\) => \{\s*const result = await client\.auth\.refreshSession\(\)/)
})

const account = (id, token) => ({ user: { id }, ...session(token) })

await scenario('a late 401 cannot replay the first account’s message under the second account', async () => {
  noteSession(account('a', 'tok-a'))
  const seen = signIns()
  let renewals = 0
  registerSessionRefresher(async () => { renewals++; return account('b', 'tok-b2') })
  const { calls, fetchImpl } = api(() => { noteSession(account('b', 'tok-b')); return 401 })
  const result = await authorizedFetch('/api/chat', { method: 'POST', body: 'message A' }, { env: ON, fetchImpl })
  assert.equal(result.status, 401)
  assert.deepEqual([calls.length, renewals, seen.count], [1, 0, 0])
})

for (const next of [null, account('b', 'tok-b')]) {
  await scenario(`a late renewal cannot restore the old account after ${next ? 'switch' : 'logout'}`, async () => {
    noteSession(account('a', 'tok-a'))
    const seen = signIns()
    let release
    registerSessionRefresher(() => new Promise(resolve => { release = resolve }))
    const { calls, fetchImpl } = api(() => 401)
    const pending = authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
    await new Promise(resolve => setTimeout(resolve, 0))
    noteSession(next)
    release(account('a', 'tok-a2'))
    await pending
    assert.deepEqual([calls.length, seen.count], [1, 0])
    const probe = api(() => 200)
    await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl: probe.fetchImpl })
    assert.equal(probe.calls[0].token, next?.access_token ?? null)
  })
}

await scenario('a renewal returning a different principal never receives the pending body', async () => {
  noteSession(account('a', 'tok-a'))
  registerSessionRefresher(async () => account('b', 'tok-b'))
  const { calls, fetchImpl } = api(() => 401)
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  assert.equal(calls.length, 1)
})

await scenario('a retry that ends after logout cannot sign out a new session, even for the same user', async () => {
  noteSession(account('a', 'tok-a'))
  const seen = signIns()
  registerSessionRefresher(async () => account('a', 'tok-a2'))
  const { calls, fetchImpl } = api((_, n) => {
    if (n === 2) { noteSession(null); noteSession(account('a', 'tok-a3')) }
    return 401
  })
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  assert.deepEqual([calls.length, seen.count], [2, 0])
})

await scenario('only the four same-origin API targets receive session requests', async () => {
  noteSession(account('a', 'first'))
  const { calls, fetchImpl } = api(() => 200)
  const targets = ['https://elsewhere.invalid/api/chat', '//other.invalid/api/chat', '/api/chat?extra',
    '/api/chat/../chat', '/api/learning/evaluate', '/api/chat#more', 'http://127.0.0.1:8000/chat']
  for (const url of targets) {
    await assert.rejects(authorizedFetch(url, {}, { env: ON, fetchImpl }), /API destination/)
  }
  assert.equal(calls.length, 0)
})

await scenario('both attempts refuse redirects, ambient credentials and caches', async () => {
  noteSession(account('a', 'first'))
  registerSessionRefresher(async () => account('a', 'second'))
  const seen = []
  const fetchImpl = async (_, init) => {
    seen.push([init.redirect, init.cache, init.credentials, init.mode, init.headers.Authorization])
    return { status: seen.length === 1 ? 401 : 200 }
  }
  await authorizedFetch('/api/chat/forget', { redirect: 'follow' }, { env: ON, fetchImpl })
  assert.deepEqual(seen, ['first', 'second'].map(id => ['error', 'no-store', 'omit', 'same-origin', 'Bearer ' + id]))
})

for (const retry of [false, true]) {
  await scenario('discard a late success on ' + (retry ? 'retry' : 'initial response'), async () => {
    noteSession(account('a', 'first'))
    registerSessionRefresher(async () => account('a', 'second'))
    const { fetchImpl } = api((_, n) => {
      if (retry && n === 1) return 401
      noteSession(null)
      noteSession(account('b', 'third'))
      return 200
    })
    await assert.rejects(authorizedFetch('/api/premium/status', {}, { env: ON, fetchImpl }), /Session changed/)
  })
}

await scenario('do not deliver JSON that finished after the active account changed', async () => {
  noteSession(account('a', 'first'))
  const fetchImpl = async () => ({
    ok: true, status: 200,
    async json() {
      noteSession(account('b', 'next'))
      return { privateResult: true }
    },
  })
  const answer = await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  await assert.rejects(answer.json(), /Session changed/)
})

await scenario('a refused fresh token cools down across routes for exactly 30 seconds', async () => {
  let renewals = 0
  noteSession(account('a', 'original'))
  registerSessionRefresher(async () => account('a', 'updated' + (++renewals)))
  const seen = signIns()
  const { calls, fetchImpl } = api(() => 401)
  const run = (path, clock) => authorizedFetch(path, {}, { env: ON, fetchImpl, now: () => clock })
  await run('/api/chat', 10)
  await run('/api/premium/status', 30009)
  assert.deepEqual([renewals, calls.length, seen.count], [1, 3, 1])
  await run('/api/chat/forget', 30010)
  assert.deepEqual([renewals, calls.length], [2, 5])
})

await scenario('a logged-out caller cannot renew a previous session after 401', async () => {
  let renewals = 0
  noteSession(account('a', 'original'))
  noteSession(null)
  registerSessionRefresher(async () => { renewals++; return account('a', 'stale') })
  const { calls, fetchImpl } = api(() => 401)
  await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
  assert.deepEqual([renewals, calls.length, calls[0].token], [0, 1, null])
})

await scenario('all four routes share one renewal and never refresh on 429 or 503', async () => {
  let renewals = 0
  noteSession(account('a', 'original'))
  registerSessionRefresher(async () => account('a', 'updated' + (++renewals)))
  const paths = ['/api/chat', '/api/chat/forget', '/api/practice/extra/authorize', '/api/premium/status']
  const { calls, fetchImpl } = api(token => token === 'original' ? 401 : 200)
  const results = await Promise.all(paths.map(url => authorizedFetch(url, {}, { env: ON, fetchImpl })))
  assert.deepEqual(results.map(r => r.status), [200, 200, 200, 200])
  assert.equal(calls.length, 8)
  for (const status of [429, 503]) {
    const limited = api(() => status)
    await authorizedFetch(paths[0], {}, { env: ON, fetchImpl: limited.fetchImpl })
    assert.equal(limited.calls.length, 1)
  }
  assert.equal(renewals, 1)
})

for (const next of [null, account('b', 'second')]) {
  await scenario('late initial SDK read cannot restore A after ' + (next ? 'switch' : 'logout'), async () => {
    const { createEmailPasswordAuth } = await import('./emailPassword.js')
    let release, event
    const auth = createEmailPasswordAuth({ auth: {
      signUp() {}, signInWithPassword() {},
      getSession: () => new Promise(resolve => { release = resolve }),
      onAuthStateChange(listener) { event = listener },
    } }, { origin: 'https://app.example.test' })
    auth.onAuthStateChange(() => {})
    const pending = auth.getSession()
    event(next ? 'SIGNED_IN' : 'SIGNED_OUT', next)
    release({ data: { session: account('a', 'original') }, error: null })
    assert.equal(await pending, null)
    const { calls, fetchImpl } = api(() => 200)
    await authorizedFetch('/api/chat', {}, { env: ON, fetchImpl })
    assert.equal(calls[0].token, next?.access_token ?? null)
  })
}

await scenario('temporary authority outages keep the current account and refresh budget', async () => {
  noteSession(account('a', 'first'))
  let renewals = 0
  registerSessionRefresher(async () => { renewals++; return account('a', 'second') })
  const seen = signIns()
  const { calls, fetchImpl } = api((token, n) => [503, 503, 200, 401, 503, 200][n - 1])
  for (const status of [503, 503, 200, 503, 200]) {
    const result = await authorizedFetch('/api/premium/status', {}, { env: ON, fetchImpl })
    assert.equal(result.status, status)
  }
  assert.equal(renewals, 1)
  assert.equal(seen.count, 0)
  assert.deepEqual(calls.map(c => c.token), ['first', 'first', 'first', 'first', 'second', 'second'])
})

// Compile the real API adapter and token module together. Only a synthetic
// request is allowed, including for the build with the opt-in flag set.
for (const enabled of [false, true]) {
  await scenario(`Vite API adapter with token switch ${enabled ? 'on' : 'off'}`, async () => {
    const { build } = await import('vite')
    const { fileURLToPath } = await import('node:url')
    const entry = fileURLToPath(new URL('check-auth-retry.mjs', import.meta.url)).replaceAll('\\', '/')
    const bundle = await build({
      configFile: false, envFile: false, logLevel: 'error',
      define: { 'import.meta.env.VITE_AUTH_SEND_TOKEN': JSON.stringify(String(enabled)) },
      plugins: [{
        name: 'auth-fixture',
        load(id) {
          if (id === entry) return "export { premiumStatus, sendChatMessage } from '../services/api.js'; export { noteSession, registerSessionRefresher } from './sessionToken.js'"
        },
      }],
      build: { write: false, lib: { entry, formats: ['es'] } },
    })
    const code = [bundle].flat()[0].output.find(chunk => chunk.isEntry).code
    const adapter = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'))
    const originalFetch = globalThis.fetch
    const seen = []
    try {
      globalThis.fetch = async (_, init) => {
        seen.push(init.headers?.Authorization ?? null)
        return { status: 401, ok: false }
      }
      adapter.noteSession(account('a', 'first'))
      adapter.registerSessionRefresher(async () => account('a', 'second'))
      await adapter.premiumStatus()
      assert.deepEqual(seen, enabled ? ['Bearer first', 'Bearer second'] : [null])
      adapter.noteSession(account('a', 'third'))
      let sent
      globalThis.fetch = async (_, init) => {
        sent = JSON.parse(init.body)
        return { status: 200, ok: true, headers: new Headers(), json: async () => ({ reply: 'OK' }) }
      }
      for (const targetLanguage of ['es', { base: 'en' }]) {
        sent = null
        await adapter.sendChatMessage({
          message: 'Hi', targetLanguage, learningMemory: [{ rule: 'article' }],
          rememberedLike: 'test@example.test', topicContext: { topic: 'music', private: 'hidden' },
          history: Array.from({ length: 12 }, (_, i) => ({ role: 'user', text: String(i), profile: 'hidden' })),
        })
        assert.equal(sent.history.length, 8)
        assert.equal(sent.history[0].text, '4')
        assert.equal(Boolean(sent.learning_memory), targetLanguage !== 'es')
        assert.deepEqual(sent.optional_context, { topic: 'music' })
        assert.ok(!JSON.stringify(sent).includes('hidden'))
      }
      sent = null
      await adapter.sendChatMessage({
        message: 'Hello', level: 'Pre-A1',
        targetLanguage: { base: 'en', profile: 'hidden' }, nativeLanguage: { code: 'es', account: 'hidden' },
        preferences: { goal: 'Travel', style: { profile: 'hidden' }, email: 'hidden', topics: ['hidden'] },
        tutorPreferences: { tone: 'friendly', goal: 'hidden@example.test', user: 'hidden', interests: ['hidden'] },
        history: [{ role: 'system', text: 'hidden' }, { role: 'user', text: 'Hello', correction: { private: 'hidden' } }],
        learningMemory: [{ rule: 'article', due: true, raw: 'hidden', bases: ['go', { id: 'hidden' }] }],
        scenario: { id: 'example', step: 0, attempt: 1, role: 'hidden' },
      })
      assert.equal(sent.level, 'A1')
      assert.deepEqual(sent.preferences, { goal: 'Travel' })
      assert.deepEqual(sent.tutor_preferences, { tone: 'friendly' })
      assert.deepEqual(sent.learning_memory, [{ rule: 'article', due: true, bases: ['go'] }])
      assert.deepEqual(sent.history, [{ role: 'user', text: 'Hello' }])
      assert.ok(!JSON.stringify(sent).includes('hidden'))
      sent = null
      await adapter.sendChatMessage({ message: 'Hi', rememberedLike: 'music', topicContext: { topic: 'gaming', topic_facet: 'game worlds' } })
      assert.deepEqual(sent.optional_context, { remembered_like: 'music', topic: 'gaming', topic_facet: 'game worlds' })
    } finally {
      globalThis.fetch = originalFetch
    }
  })
}

console.log(`check-auth-retry — ${passed} passed, ${failures.length} failed`)
if (failures.length) process.exit(1)
