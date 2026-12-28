// Pure policy. Only existing preference labels and bounded grammar hints cross
// the API. The course outline never authorizes a lesson or changes placement.
import { adaptiveCurriculum } from './adaptiveCurriculum.js'
import { skillProfile } from './skillProfile.js'
import { learningMemoryPayload } from './chatEvidence.js'
import { getDueReviews } from './learnerModel.js'

const openings = new Set([
  'What do you like to eat for breakfast?',
  'OK. Write two sentences about your family. Use "and" or "but".',
])

const spanishTopics = {
  name: 'es:introduce_self', wellbeing: 'es:ask_wellbeing', origin: 'es:ask_origin',
  likes: 'es:express_preferences', wants: 'es:express_needs', goodbye: 'es:full_conversation',
}

const REQUEST = /^(?:ask me one question for my level|make the next exercise a little harder)[.!]?$/i

export function chatPlan(model, { courseId, level, topic, preferences = {}, text = '', assisted = false,
  previous = '', now = Date.now() }) {
  const profile = skillProfile(model, courseId, now)
  const path = adaptiveCurriculum(profile, courseId, level)
  const english = courseId === 'en'
  const hints = english ? learningMemoryPayload(model, now) : []
  const practice = english && REQUEST.test(text.trim())
  const pause = assisted || practice || /[?？]\s*$/.test(text) || /^\s*¿/.test(text)
  // One delayed retrieval at most. Keep strategy information when withholding a prompt.
  const review = pause ? undefined : hints.find(x => x.due && x.status === 'recurring') || hints.find(x => x.due)
  const memory = hints.map(x => x === review ? x : { ...x, due: false, bases: [] })
  const due = model?.languageItems && ['en', 'es'].includes(courseId)
    ? getDueReviews(model, now, { courseId }) : []
  const lapsed = due.some(id => model.languageItems[id].lapsed === true)
  const topicNeedsHelp = courseId === 'es' && Object.hasOwn(spanishTopics, topic) &&
    profile.some(row => row.capability === spanishTopics[topic] && row.status === 'needs_support')
  const scaffold = topicNeedsHelp || path?.support === 'scaffold' || assisted ||
    (preferences.pace === 'slow_clear' && preferences.goal === 'confidence')
  const depth = preferences.explanation_depth
  const explanation = depth === 'very_simple' || depth === 'detailed' ? depth : scaffold ? 'detailed' : 'normal'
  let prompt = null
  let action = review ? 'review' : 'continue'
  if (practice && path && !assisted) {
    // A chat question is an invitation to try, never a scored diagnostic.
    action = path.action
    prompt = path.prompt
    const setting = { work: 'at work', travel: 'on a trip', school: 'in class' }
    if (path.level === 'A2' && Object.hasOwn(setting, preferences.goal)) {
      prompt = path.prompt.replace('yesterday', 'yesterday ' + setting[preferences.goal])
    }
    if (lapsed && !scaffold && path.action !== 'teach') {
      action = 'review'
      prompt = 'Think of a word you found difficult last time. Can you use it in a new sentence?'
    } else if (scaffold) {
      prompt += ' Start with one short sentence.'
    } else if (path.support === 'extend') {
      prompt += ' Then consider the opposite point of view.'
    }
    if (previous === prompt) prompt = null
  }
  return { action, prompt, memory, preferences: { ...preferences, explanation_depth: explanation } }
}

// Never replace a correction, safety response, translation, retrieval or remote output.
export function applyChatPlan(plan, response) {
  if (!plan.prompt || !openings.has(response.reply) || response.provider !== 'local' || response.isFallback || response.correction ||
      response.analysis?.retrieval || response.mode !== 'chat') return response
  return { ...response, reply: plan.prompt, suggestion: null, word_to_use: null, focus: null,
    learning_action: { type: 'answer_question', prompt: plan.prompt } }
}
