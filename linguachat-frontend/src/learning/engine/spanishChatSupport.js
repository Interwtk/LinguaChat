// Spanish chat already persists the last 30 messages in the account/course
// lease. Attach a small cue there instead of keeping a second transcript.
// Only the requested depth leaves the device. This is not curriculum evidence.
const WINDOW = 30 * 86400000
const TOPICS = ['name', 'wellbeing', 'origin', 'likes', 'wants', 'goodbye']

export function spanishCue(reply, topic, assisted, at = Date.now()) {
  if (assisted || reply?.provider !== 'local-es' || !TOPICS.includes(topic) ||
      reply.analysis?.proposed || reply.target_language?.base !== 'es') return null
  const code = reply.analysis?.spanishCue
  if (code === 'es_article_checked') return { at, topic, kind: 'article_checked' }
  if (code === 'es_agreement_checked') return { at, topic, kind: 'agreement_checked' }
  if (!reply.correction || reply.analysis?.verdict !== 'error') return null
  if (code === 'es_verb_agreement') return { at, topic, kind: 'agreement_error' }
  if (code === 'es_gender_article') return { at, topic, kind: 'article_error' }
  return null
}

export function spanishDepth(messages, topic, preference, now = Date.now()) {
  if (preference === 'very_simple' || preference === 'detailed') return preference
  if (!TOPICS.includes(topic)) return 'normal'
  const agreement = new Set(), articles = new Set()
  for (const entry of messages.slice(-30)) {
    const cue = entry?.cue
    if (entry?.role !== 'lingua' || cue?.topic !== topic || !Number.isSafeInteger(cue.at) ||
        cue.at <= now - WINDOW || cue.at > now) continue
    if (cue.kind === 'agreement_checked') agreement.clear()
    if (cue.kind === 'agreement_error') agreement.add(cue.at)
    if (cue.kind === 'article_checked') articles.clear()
    if (cue.kind === 'article_error') articles.add(cue.at)
  }
  return agreement.size >= 2 || articles.size >= 2 ? 'detailed' : 'normal'
}
