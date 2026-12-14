/*
 * The sign-in token, for the backend — sent only when the owner turns it on.
 *
 * OFF unless VITE_AUTH_SEND_TOKEN=true. Off, nothing changes: no request carries
 * a token, exactly as before. The switch exists so the frontend half of server-
 * side verification (proposal/backend-jwt-verify) can ship first and be turned on
 * in Preview together with the backend, never one without the other: a backend
 * that requires a token from a frontend that sends none answers 401 to everyone.
 *
 * The token lives in memory only, follows the provider's session events (sign-in,
 * refresh, sign-out) and is never written to storage, logged or put in a URL. It
 * goes in one header to our own API, nowhere else.
 *
 * A 401 from our API (switch on only): the session is renewed ONCE — one renewal
 * shared by every request that hit the 401 at the same time, and none again for
 * a while after a renewal that failed — and the request is sent again ONCE. If
 * the answer is still 401, or the session cannot be renewed, the app is told to
 * return to sign-in (once per session). Nothing here touches the learner's data:
 * progress stays on the device, under the account, for the next sign-in.
 */
const HAS_VITE_ENV = typeof import.meta.env === 'object' && import.meta.env !== null
const PRIVATE_PATHS = new Set(['/api/chat', '/api/chat/forget', '/api/premium/status', '/api/practice/extra/authorize'])
const RENEWAL_COOLDOWN_MS = 30_000

let current = null
let principal = null
let generation = 0
let revision = 0

// Opaque sequence for asynchronous SDK reads. Never expose the credential.
export function sessionRevision() {
  return revision
}
let refresher = null
let renewal = null          // the renewal in flight, shared
let lastFailedRenewal = -Infinity
let notified = false        // sign-in already requested for this session
const listeners = new Set()

/* Called by the auth adapter with every session it sees; null signs out. */
export function noteSession(session) {
  revision++
  const token = session && typeof session.access_token === 'string' ? session.access_token : null
  const next = token && token.length <= 8192 ? token : null
  const id = next ? session?.user?.id ?? null : null
  // An old request must never replay its body, restore a token or trigger
  // sign-out across an account boundary (including logout then login as A).
  if (!next || !current || id !== principal || (!id && next !== current)) {
    generation++
    renewal = null
    lastFailedRenewal = -Infinity
    notified = false
  }
  principal = id
  if (next && next !== current) notified = false
  current = next
}

export function sendsToken(env = HAS_VITE_ENV ? import.meta.env : {}) {
  return env?.VITE_AUTH_SEND_TOKEN === 'true'
}

/* Headers for a request to LinguaChat's own API: empty while the switch is off. */
export function authHeaders(env) {
  return sendsToken(env) && current ? { Authorization: `Bearer ${current}` } : {}
}

/* The auth adapter registers how to renew the session: async () => session | null. */
export function registerSessionRefresher(fn) {
  refresher = typeof fn === 'function' ? fn : null
}

/* The app listens for "sign in again"; returns the unsubscribe function. */
export function onSignInRequired(listener) {
  if (typeof listener !== 'function') return () => {}
  listeners.add(listener)
  return () => listeners.delete(listener)
}

function requestSignIn() {
  if (notified) return
  notified = true
  for (const listener of [...listeners]) {
    try { listener() } catch { /* one listener cannot stop the others */ }
  }
}

async function renewOnce(now, started) {
  if (renewal) return renewal
  if (!refresher || now - lastFailedRenewal < RENEWAL_COOLDOWN_MS) return false
  const before = current
  const task = (async () => {
    try {
      const session = await refresher()
      if (generation !== started) return false
      if (session && (session.user?.id ?? null) !== principal) {
        lastFailedRenewal = now
        return false
      }
      // A provider event may already have rotated the same account's token.
      // Never replace that newer event with a late refresh result.
      if (session && current === before) {
        const token = session.access_token
        if (typeof token === 'string' && token && token.length <= 8192 && token !== before) {
          revision++
          current = token
          notified = false
        }
      }
      const renewed = Boolean(current && current !== before)
      if (!renewed) lastFailedRenewal = now
      return renewed
    } catch {
      if (generation === started) lastFailedRenewal = now
      return false
    }
  })()
  renewal = task
  try { return await task } finally { if (renewal === task) renewal = null }
}

/*
 * fetch() for LinguaChat's own API routes that may require sign-in. Switch off:
 * exactly one plain request, as before. Switch on: the token, and the bounded
 * 401 handling described above. Network errors are not caught here.
 */
export async function authorizedFetch(url, init = {}, { env, fetchImpl = globalThis.fetch, now = Date.now } = {}) {
  if (!sendsToken(env)) return fetchImpl(url, init)
  if (!PRIVATE_PATHS.has(url)) throw new Error('Untrusted API destination')
  const started = generation
  const sent = current
  const send = async () => {
    const headers = {}
    if (init.headers?.['Content-Type']) headers['Content-Type'] = init.headers['Content-Type']
    const response = await fetchImpl(url, {
      ...init, mode: 'same-origin', credentials: 'omit', redirect: 'error', cache: 'no-store',
      headers: { ...headers, ...authHeaders(env) },
    })
    if (generation !== started && response.status !== 401) throw new Error('Session changed')
    if (typeof response.json !== 'function') return response
    // Fetch resolves at the headers. A logout can still happen while JSON arrives.
    return {
      ok: response.ok, status: response.status, headers: response.headers,
      async json() {
        const data = await response.json()
        if (generation !== started) throw new Error('Session changed')
        return data
      },
    }
  }
  const answer = await send()
  if (answer.status !== 401 || !sent || generation !== started) return answer
  const renewed = (current && current !== sent) || await renewOnce(now(), started)
  if (generation !== started) return answer
  if (renewed) {
    const retried = current
    const again = await send()
    if (again.status !== 401 || generation !== started || retried !== current) return again
    // A successful SDK renewal followed by another 401 is still a failure.
    lastFailedRenewal = now()
    requestSignIn()
    return again
  }
  requestSignIn()
  return answer
}

/* Tests only: forget every module-level state. */
export function resetSessionTokenForTests() {
  revision++
  generation++
  principal = null
  current = null
  refresher = null
  renewal = null
  lastFailedRenewal = -Infinity
  notified = false
  listeners.clear()
}
