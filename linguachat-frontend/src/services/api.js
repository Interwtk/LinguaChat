import { translate } from '../i18n/translations.js'
import { safeAnalysis } from './chatAnalysis.js'
import { authorizedFetch as fetchWithSession } from '../auth/sessionToken.js'

// Vite can omit the retry implementation from builds without backend auth.
// Resolve fetch at call time so local test adapters continue to work.
const authorizedFetch = typeof import.meta.env !== 'undefined' && import.meta.env.VITE_AUTH_SEND_TOKEN === 'true'
  ? fetchWithSession
  : (url, init) => globalThis.fetch(url, init)

// `|| {}`: the checks import this module under plain Node, where there is no env
const ENV = import.meta.env || {}
const API_URL = ENV.VITE_API_URL || (ENV.DEV && ENV.VITE_AUTH_SEND_TOKEN !== 'true' ? 'http://127.0.0.1:8000' : '/api')
const VALID_MODES = new Set(['chat', 'translation', 'correction'])

/*
 * When the tutor service cannot be reached, Lingua says so and checks nothing.
 * The old offline fallback answered in Spanish for every learner and called
 * unchecked sentences "correct": no claim about the learner's English may be
 * made without an evaluation behind it. The notice is in the learner's language.
 */
const OFFLINE_REPLY = "I can't reach my tutor service right now, so I can't check that sentence. Please try again in a moment."

function randomDelay(min = 1200, max = 2200) {
  return new Promise(r => setTimeout(r, min + Math.random() * (max - min)))
}

/* ─── Public API ─── */
export function normalizeChatResponse(payload) {
  const data = typeof payload === 'string' ? { reply: payload } : (payload || {})
  const inferredMode = data.translation
    ? 'translation'
    : data.correction
      ? 'correction'
      : 'chat'
  const normalizedMode = VALID_MODES.has(data.mode) ? data.mode : inferredMode
  const translatedReply = data.translation
    ? `${data.message || "Here's that in English:"} ${data.translation}`
    : null

  return {
    reply: String(data.reply ?? data.response ?? translatedReply ?? data.message ?? 'Tell me more.'),
    correction: data.correction ?? null,
    explanation: data.explanation ?? data.why ?? null,
    suggestion: data.suggestion ?? null,
    mode: normalizedMode,
    learning_action: data.learning_action && data.learning_action.prompt
      ? {
          type: data.learning_action.type || 'answer_question',
          prompt: String(data.learning_action.prompt),
          options: Array.isArray(data.learning_action.options) ? data.learning_action.options : null,
          expected: data.learning_action.expected ?? null,
        }
      : null,
    focus: data.focus ?? null,
    word_to_use: data.word_to_use ?? null,
    detected_language: data.detected_language ?? null,
    target_language: data.target_language ?? null,
    mission_feedback: data.mission_feedback ?? null,
    analysis: safeAnalysis(data.analysis, data.evaluation),
    scenario: safeScenario(data.analysis?.scenario),
  }
}

/* The guided state the server handed back: closed values, echoed on the next turn. */
const TURN_CLASSES = new Set(['valid', 'error', 'question', 'not_understood', 'safety'])
export function safeScenario(raw) {
  if (!raw || !/^[a-z0-9_]{1,40}$/.test(String(raw.id || ''))) return null
  const count = (value) => (Number.isInteger(value) && value >= 0 && value <= 20 ? value : 0)
  return { id: raw.id, step: count(raw.step), attempt: count(raw.attempt), done: raw.done === true, turnClass: TURN_CLASSES.has(raw.turn_class) ? raw.turn_class : null }
}

/* The open situations of a course, or an empty list when the server can't be reached. */
export async function listScenarios({ target, aux }, { timeoutMs = 5000 } = {}) {
  try {
    const query = new URLSearchParams({ target, aux })
    const res = await fetch(`${API_URL}/chat/scenarios?${query}`, { signal: AbortSignal.timeout(timeoutMs) })
    const payload = res.ok ? await res.json() : null
    return Array.isArray(payload?.scenarios) ? payload.scenarios : []
  } catch { return [] }
}

// Build narrow network DTOs even when a caller hands us a full settings
// object. No user, account, token, or arbitrary nested preference fields.
const privateHint = /@|https?:|\d{7}|bearer\s|sk-|password|_token|api_key|sb_secret_|eyJ[\w-]+\./i
const shortLabel = value => typeof value === 'string' && value.length <= 80 && !privateHint.test(value)
const labels = (source, keys) => Object.fromEntries(keys.filter(k => shortLabel(source?.[k])).map(k => [k, source[k]]))
function languageHint(value) {
  if (!value) return null
  if (typeof value === 'string') return shortLabel(value) ? value : null
  return labels(value, ['base', 'code', 'name'])
}
function memoryHints(list) {
  return list.slice(0, 8).filter(item => typeof item?.rule === 'string' && /^[a-z][a-z0-9_]{0,47}$/.test(item.rule))
    .map(item => ({
      ...labels(item, ['rule', 'status', 'preferred_strategy']), due: item.due === true,
      ...(Array.isArray(item.bases) ? { bases: item.bases.filter(w => typeof w === 'string' && /^[a-z]{1,32}$/.test(w)).slice(0, 12) } : {}),
    }))
}
function recentTurns(history) {
  if (!Array.isArray(history)) return []
  return history.slice(-8).flatMap(item => {
    const text = item?.text || item?.content
    if (!['user', 'assistant', 'lingua'].includes(item?.role) || typeof text !== 'string') return []
    return [{ role: item.role, text: text.slice(0, 4000),
      ...(typeof item.correction === 'string' ? { correction: item.correction.slice(0, 4000) } : {}) }]
  })
}

function chatHints(like, rawTopic) {
  const rememberedLike = typeof like === 'string' ? like.trim() : ''
  const topicContext = /^[a-z][a-z0-9_]{0,31}$/.test(rawTopic?.topic || '') && typeof rawTopic.topic === 'string'
    ? { topic: rawTopic.topic, ...(typeof rawTopic.topic_facet === 'string' && /^[a-z][a-z ]{0,39}$/.test(rawTopic.topic_facet)
      ? { topic_facet: rawTopic.topic_facet } : {}) } : null
  return {
    ...(rememberedLike && rememberedLike.length <= 40 && !/@|https?:|\d{7}|bearer\s|sk-|password|_token|api_key/i.test(rememberedLike)
      ? { remembered_like: rememberedLike } : {}),
    ...(topicContext || {}),
  }
}

export async function sendChatMessage({
  message,
  level,
  mode,
  history,
  sessionId,
  preferences,
  nativeLanguage = null,
  interfaceLanguage = null,
  targetLanguage = null,
  missionContext = null,
  tutorPreferences = null,
  activeCompanion = 'lingua',
  // At most one short thing the learner mentioned before ("music"). Never the
  // profile, never the history, never anything the model has inferred.
  rememberedLike = null,
  /*
   * The ONE topic this conversation is about, already chosen locally:
   * { topic: 'gaming', topic_facet: 'game worlds' }. The provider is not asked
   * which of the learner's interests to use, is not told how many there are, and
   * is not told why this one won — the selection happened before the request.
   */
  topicContext = null,
  /*
   * P3: what this device remembers across days about rules Lingua corrected
   * (chatEvidence.learningMemoryPayload): rule ids, a status, verbs already
   * practised. Never sentences; the server validates and ignores the rest.
   */
  learningMemory = null,
  /*
   * P5: how the learner produced this message — 'suggestion_sent' when they
   * sent a suggestion Lingua offered. It can only lower what the turn is worth.
   */
  assistance = 'none',
  // The guided step this message answers: { id, step, attempt }, as the server gave it.
  scenario = null,
}) {
  try {
    /*
     * How the learner likes to be taught travels; WHAT they like to talk about
     * does not. The interests used to ride along in full — twenty ids in every
     * request, for a prompt that can only use one — so they are stripped here and
     * replaced by the single chosen topic below.
     */
    const { interests: _droppedInterests, ...settings } = tutorPreferences || {}
    const teachingPreferences = labels(settings, ['tone', 'correction_style', 'pace', 'explanation_depth', 'goal', 'learner_style'])
    const practice = labels(preferences, ['goal', 'style', 'tutor_personality', 'practice_intent', 'detected_level', 'correction_style'])
    const target = String(targetLanguage?.base || targetLanguage?.code || targetLanguage || 'en').split('-')[0].toLowerCase()
    const optionalContext = chatHints(rememberedLike, topicContext)
    const res = await authorizedFetch(`${API_URL}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message,
        // The English partner's lowest supported register is A1. Keep
        // the actual diagnostic and the guided course separate from it.
        level: level === 'Pre-A1' ? 'A1' : level,
        mode,
        history: recentTurns(history),
        session_id: sessionId,
        preferences: practice,
        native_language: languageHint(nativeLanguage),
        interface_language: languageHint(interfaceLanguage),
        target_language: languageHint(targetLanguage),
        mission_context: missionContext,
        tutor_preferences: tutorPreferences ? teachingPreferences : null,
        active_companion: activeCompanion,
        ...(target === 'en' && Array.isArray(learningMemory) && learningMemory.length ? { learning_memory: memoryHints(learningMemory) } : {}),
        ...(assistance && assistance !== 'none' ? { assistance } : {}),
        ...(scenario ? { scenario: { id: scenario.id, step: scenario.step, attempt: scenario.attempt } } : {}),
        ...(Object.keys(optionalContext).length ? { optional_context: optionalContext } : {}),
      }),
      signal: AbortSignal.timeout(8000),
    })

    const payload = await res.json().catch(() => null)
    if (!res.ok) throw new Error(payload?.reply || `Backend error ${res.status}`)
    const provider = res.headers.get('X-LinguaChat-Provider') || 'unknown'

    return {
      ...normalizeChatResponse(payload),
      provider,
      isFallback: false,
      connectionMessage: null,
    }
  } catch {
    await randomDelay(450, 850)
    return {
      ...normalizeChatResponse({ reply: OFFLINE_REPLY, mode: 'chat' }),
      isFallback: true,
      connectionMessage: translate(interfaceLanguage?.base || nativeLanguage?.base || 'en', 'chatOfflineNotice'),
    }
  }
}

/*
 * Premium (inactive until payments are authorized). The server decides; these
 * only ask. Any failure reads as "not available" / "not granted": fail closed.
 * The one thing a browser keeps is the server's signed pass (an opaque string
 * in the account's namespace), never a flag of its own.
 */
export const PREMIUM_PASS_KEY = 'lc2-premium-pass'

export async function premiumStatus({ timeoutMs = 4000 } = {}) {
  try {
    const res = await authorizedFetch(`${API_URL}/premium/status`, { signal: AbortSignal.timeout(timeoutMs) })
    const body = res.ok ? await res.json() : null
    return { available: body?.available === true, perDay: Number(body?.extra_blocks_per_day) || 0 }
  } catch {
    return { available: false, perDay: 0 }
  }
}

export async function authorizeExtraBlock({ passToken, course }, { timeoutMs = 6000 } = {}) {
  try {
    const res = await authorizedFetch(`${API_URL}/practice/extra/authorize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pass_token: typeof passToken === 'string' ? passToken : null, course }),
      signal: AbortSignal.timeout(timeoutMs),
    })
    const body = res.ok ? await res.json() : null
    if (body?.granted === true && Number.isInteger(body.block)) return { granted: true, block: body.block, blocksLeft: Number(body.blocks_left) || 0 }
    return { granted: false, reason: ['free', 'expired', 'limit', 'not_available'].includes(body?.reason) ? body.reason : 'offline' }
  } catch {
    return { granted: false, reason: 'offline' }
  }
}

/*
 * Ask the server to erase what it remembers of these conversations now (the
 * last turns of each practice chat; it also forgets them by itself 24 hours
 * after the last message). True only when the server confirmed.
 */
export async function forgetServerConversations(sessionIds, { timeoutMs = 6000 } = {}) {
  const ids = (sessionIds || []).filter(id => typeof id === 'string' && id.trim()).slice(0, 4)
  if (!ids.length) return true
  try {
    const res = await authorizedFetch(`${API_URL}/chat/forget`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_ids: ids }),
      signal: AbortSignal.timeout(timeoutMs),
    })
    return res.ok
  } catch {
    return false
  }
}

/*
 * Remote evaluator for LinguaLoop free replies (Level 2 of the hybrid pipeline).
 *
 * Isolated from /chat: posts to /learning/evaluate and returns the parsed JSON,
 * or null on ANY problem (network error, timeout, non-2xx, unparseable body).
 * A null makes the hybrid router fall back to the local verdict, so a missing or
 * broken backend never blocks an episode. Honours an external AbortSignal (e.g.
 * the learner navigated away or advanced) in addition to its own timeout.
 */
export async function evaluateLearningResponse(payload, { signal, timeoutMs = 6000 } = {}) {
  const controller = new AbortController()
  const onAbort = () => controller.abort()
  const timer = setTimeout(onAbort, timeoutMs)
  if (signal) {
    if (signal.aborted) { clearTimeout(timer); return null }
    signal.addEventListener('abort', onAbort)
  }
  try {
    const res = await fetch(`${API_URL}/learning/evaluate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: controller.signal,
    })
    if (!res.ok) return null
    return await res.json().catch(() => null)
  } catch {
    return null
  } finally {
    clearTimeout(timer)
    if (signal) signal.removeEventListener('abort', onAbort)
  }
}
