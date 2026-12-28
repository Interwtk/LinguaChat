import assert from 'node:assert/strict'
import { chatPlan, applyChatPlan } from '../src/learning/engine/chatPlan.js'
import { createLearnerModel } from '../src/learning/engine/learnerModel.js'
import { adaptiveCurriculum } from '../src/learning/engine/adaptiveCurriculum.js'

const now = Date.UTC(2026, 10, 12)
const day = 86400000
const model = createLearnerModel()
const text = 'Ask me one question for my level.'
const plan = (extra = {}) => chatPlan(model, { courseId: 'en', level: 'A2', text, now, ...extra })
const first = plan({ preferences: { goal: 'travel' } })
assert.equal(first.action, 'diagnose')
assert.match(first.prompt, /on a trip/)
assert.equal(plan({ previous: plan().prompt }).prompt, null)
assert.equal(plan({ level: 'Pre-A1' }).prompt, null)
assert.equal(plan({ text: 'I like the beach.' }).prompt, null)
const base = { reply: 'What do you like to eat for breakfast?', provider: 'local', mode: 'chat' }
assert.equal(applyChatPlan(first, base).reply, first.prompt)
for (const change of [{ provider: 'safety' }, { provider: 'guided' }, { provider: 'remote' },
  { correction: 'keep' }, { reply: base.reply + ' Care note' }, { analysis: { retrieval: {} } }]) {
  const response = { ...base, ...change }
  assert.equal(applyChatPlan(first, response), response)
}
model.languageItems['es:el_libro'] = { status: 'learning', nextReviewAt: new Date(now - day).toISOString(), lapsed: true }
assert.equal(plan().action, 'diagnose')
model.languageItems.book = { ...model.languageItems['es:el_libro'] }
assert.equal(plan().action, 'review')
const capability = adaptiveCurriculum([], 'en', 'A2').capability
model.teachingHistory = [1, 2].map(d => ({ id: 'turn' + d, session: 'session' + d,
  capability, format: 'free_reply', at: now - day * d, independent: true, success: false }))
assert.equal(plan().action, 'teach')
assert.equal(plan().preferences.explanation_depth, 'detailed')
assert.equal(plan({ preferences: { explanation_depth: 'very_simple' } }).preferences.explanation_depth, 'very_simple')
assert.equal(plan({ courseId: 'es' }).preferences.explanation_depth, 'normal')
model.chatEvidence = ['article', 'past_marker'].map(rule => ({
  id: rule, at: now - 4 * day, kind: 'error', rule, provenance: 'free_chat',
}))
assert.equal(plan({ text: 'I like music.' }).memory.filter(x => x.due).length, 1)
for (const input of [{ text: 'Why?' }, { assisted: true }, { courseId: 'es' }]) {
  assert(!plan(input).memory.some(x => x.due))
}
assert.deepEqual(plan({ courseId: 'es' }).memory, [])
console.log('Chat policy: account-local evidence, course isolation, protected replies and spacing passed.')
const es = { courseId: 'es', level: 'ES-Pre-A1', topic: 'likes' }
model.teachingHistory.forEach(x => { x.capability = 'es:express_preferences' })
assert.equal(plan(es).preferences.explanation_depth, 'detailed')
assert.equal(plan({ ...es, topic: 'name' }).preferences.explanation_depth, 'normal')
assert.equal(plan(es).prompt, null)
