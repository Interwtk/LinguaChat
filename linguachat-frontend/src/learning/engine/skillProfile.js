// Read-only recommendations. Neither the learner record nor course access is
// changed. Confidence describes coverage of observations, never proficiency.
import { LEVEL_CAN_DO_INTENT_MAPS } from '../curriculum/levelMaps.js'
import { ES_SKELETON } from '../courses/es/skeleton.js'
import { ES_A1_SKELETON } from '../courses/es/a1Skeleton.js'
import { teachingHistory } from './teachingPolicy.js'

const DAY = 86400000
const capabilities = {
  en: new Set(LEVEL_CAN_DO_INTENT_MAPS.flatMap(m => Object.keys(m.canDoIntent))),
  es: new Set([...ES_SKELETON, ...ES_A1_SKELETON].map(e => e.canDoId)),
}
// A shared intent is ambiguous without its subtype. Do not guess its owner.
const intents = new Map()
for (const { canDoIntent } of LEVEL_CAN_DO_INTENT_MAPS) {
  for (const [capability, value] of Object.entries(canDoIntent)) {
    const intent = typeof value === 'string' ? value : value?.intent
    if (!intent) continue
    intents.set(intent, intents.has(intent) ? null : capability)
  }
}
const actions = { needs_support: 'scaffold', review_due: 'retrieve', practicing: 'practice', retained: 'extend' }
const priority = Object.keys(actions)
const dimensions = () => ({ written: 'unobserved', listening: 'unobserved', speaking: 'unobserved', reading: 'unobserved' })

function summarize(events, now) {
  const days = new Map()
  for (const { at, success } of events.sort((a, b) => a.at - b.at || Number(a.success) - Number(b.success))) {
    const day = Math.floor(at / DAY)
    if (!days.has(day)) days.set(day, { at, success })
  }
  const recent = [...days.values()].slice(-6).map(e => e.success)
  const independentDays = recent.length
  const recentMisses = recent.filter(x => !x).length
  const age = now - [...days.values()].at(-1).at
  const retained = independentDays >= 2 && recent.slice(-2).every(Boolean)
  const status = age >= (retained ? 14 : 3) * DAY ? 'review_due'
    : independentDays >= 2 && recent.slice(-2).every(x => !x) ? 'needs_support'
    : retained ? 'retained' : 'practicing'
  return { status, independentDays, recentMisses,
    confidence: independentDays >= 3 ? 'repeated' : independentDays ? 'limited' : 'none' }
}

export function skillProfile(model, courseId = 'en', atMs = Date.now()) {
  if (!Object.hasOwn(capabilities, courseId) || !Number.isFinite(atMs)) return []
  const allowed = capabilities[courseId]
  const groups = new Map()
  const current = at => Number.isFinite(at) && at <= atMs && at > atMs - 90 * DAY
  function add(capability, at, success, dimension = null) {
    if (!current(at)) return
    if (!groups.has(capability)) groups.set(capability, [])
    groups.get(capability).push({ at, success, dimension })
  }
  const seen = new Set(), sessions = new Set()
  for (const x of teachingHistory(model?.teachingHistory)) {
    if (!current(x.at) || !x.session || !x.id || x.independent !== true || x.assisted || x.retried ||
        typeof x.success !== 'boolean' || seen.has(x.id)) continue
    const id = courseId === 'en' && intents.has(x.capability) ? intents.get(x.capability) : x.capability
    if (!allowed.has(id)) continue
    // The channel names how a prompt was presented. It never demonstrates
    // speaking or reading. A written reply to audio alone cannot prove listening.
    const audio = x.channel === 'listening' || x.listening
    if (audio && (x.listening?.independent !== true || typeof x.listening.firstListenSuccess !== 'boolean')) continue
    const session = JSON.stringify([id, x.session, audio ? 'listening' : 'written'])
    if (sessions.has(session)) continue
    sessions.add(session)
    seen.add(x.id)
    add(id, x.at, audio ? x.listening.firstListenSuccess : x.success, audio ? 'listening' : 'written')
  }
  for (const id of allowed) {
    const c = model?.canDo?.[id]
    if (!c || !Number.isSafeInteger(c.attempts) || c.attempts < 1) continue
    // Aggregate counters have no reliable day or channel. Use them only as
    // a practice signal, never multiply them by the most recent timestamp.
    if (Number.isSafeInteger(c.independentSuccesses) && c.independentSuccesses > 0 &&
        c.independentSuccesses <= c.attempts && c.independentPracticeSessionId) {
      add(id, Date.parse(c.independentPracticedAt), true)
      if (Array.isArray(c.delayedRetrievalAt) && Array.isArray(c.delayedRetrievalSessions)) {
        const distinct = new Set([c.independentPracticeSessionId])
        for (const [i, date] of c.delayedRetrievalAt.slice(0, 10).entries()) {
          const session = c.delayedRetrievalSessions[i]
          if (typeof session !== 'string' || !session || distinct.has(session) || !current(Date.parse(date))) continue
          distinct.add(session)
          add(id, Date.parse(date), true)
        }
      }
    }
    if (!groups.has(id) && current(Date.parse(c.lastPracticedAt))) groups.set(id, [])
  }
  const rows = []
  for (const [capability, events] of groups) {
    const bySkill = dimensions()
    for (const key of ['written', 'listening']) {
      const own = events.filter(e => e.dimension === key)
      if (own.length) bySkill[key] = summarize(own, atMs).status
    }
    const summary = events.length ? summarize(events, atMs)
      : { status: 'practicing', confidence: 'none', independentDays: 0, recentMisses: 0 }
    // Two unrelated channels with one success each do not establish retention.
    if (summary.status === 'retained' && !Object.values(bySkill).includes('retained') &&
        new Set(events.filter(x => !x.dimension).map(x => Math.floor(x.at / DAY))).size < 2) summary.status = 'practicing'
    if (Object.values(bySkill).includes('needs_support')) summary.status = 'needs_support'
    rows.push({ capability, ...summary, action: actions[summary.status], dimensions: bySkill })
  }
  return rows.sort((a, b) => priority.indexOf(a.status) - priority.indexOf(b.status) ||
    b.recentMisses - a.recentMisses || a.capability.localeCompare(b.capability))
}

// Most urgent observed need per channel, not a global assessment.
export function skillDimensions(model, courseId = 'en', atMs = Date.now()) {
  const result = dimensions()
  for (const row of skillProfile(model, courseId, atMs)) {
    for (const [key, status] of Object.entries(row.dimensions)) {
      if (status !== 'unobserved' && (result[key] === 'unobserved' ||
          priority.indexOf(status) < priority.indexOf(result[key]))) result[key] = status
    }
  }
  return result
}
