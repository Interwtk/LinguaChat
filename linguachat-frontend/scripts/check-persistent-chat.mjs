import assert from 'node:assert/strict'
import { bindLocalLease, prepareLearnerNamespace } from '../src/auth/localLease.js'
import { loadLearnerModel, saveLearnerModel } from '../src/learning/engine/learnerModel.js'
import {
  classifyChatTurn, recordChatTurn, learningMemoryPayload, forgetChatRule, mergeChatEvidence,
} from '../src/learning/engine/chatEvidence.js'
import { spanishCue, spanishDepth } from '../src/learning/engine/spanishChatSupport.js'
import { safeAnalysis } from '../src/services/chatAnalysis.js'

class Store extends Map {
  get length() { return this.size }
  key(i) { return Array.from(this.keys())[i] ?? null }
  getItem(k) { return this.get(k) ?? null }
  setItem(k, v) { this.set(k, String(v)) }
  removeItem(k) { this.delete(k) }
}
globalThis.localStorage = new Store()
globalThis.sessionStorage = new Store()
function activate(user, generation) {
  localStorage.setItem('lc2-auth-owner-id', user)
  localStorage.setItem('lc2-auth-generation', generation)
  prepareLearnerNamespace(localStorage)
  bindLocalLease(localStorage)
  return loadLearnerModel()
}
const t = Date.UTC(2026, 5, 15)
const day = 86400000
const error = rule => ({ findings: [{ rule, confidence: 'high' }] })
let model = activate('A', 1)
function turn(at, analysis, message = '', previous = null, assisted = false) {
  const c = classifyChatTurn({ turnId: String(at), at, analysis, message, previous, assisted, model })
  recordChatTurn(model, c)
  return c.kind
}
turn(t, error('article'))
turn(t + 1, error('past_marker'))
turn(t + 2, error('__proto__'))
assert.equal(saveLearnerModel(model, { verified: true }), true)
const stale = model
model = activate('B', 2)
assert.deepEqual(learningMemoryPayload(model, t + 2 * day), [])
assert.equal(saveLearnerModel(stale, { verified: true }), false)
model = activate('A', 3)
const review = t + 2 * day
assert.equal(learningMemoryPayload(model, review).length, 2)
const offer = { retrieval: { rule: 'article', base: 'orange', expected: 'an' } }
turn(review, offer)
assert(!learningMemoryPayload(model, review + 2).some(x => x.due))
assert(learningMemoryPayload(model, review + 11 * 60000).some(x => x.due))
for (const reply of ['ok', 'I have an idea', 'man orange', 'an orangery', 'a man']) {
  assert.equal(turn(review + 15, {}, reply, offer), 'insufficient')
}
assert.equal(turn(review + 20, {}, 'An orange, please.', offer), 'retrieval')
assert.equal(learningMemoryPayload(model, review + 30).find(x => x.rule === 'article').status, 'improving')
turn(review + day, error('article'))
assert.equal(learningMemoryPayload(model, review + 2 * day).find(x => x.rule === 'article').status, 'recurring')
turn(review + 3 * day, offer)
forgetChatRule(model, 'article', review + 3 * day + 10)
assert.equal(turn(review + 3 * day + 20, {}, 'an', offer), 'insufficient')
assert.deepEqual(learningMemoryPayload(model, t + 91 * day), [])
turn(t + 92 * day, error('third_person'))
const merged = mergeChatEvidence(model.chatEvidence, stale.chatEvidence, model.chatForgotten, stale.chatForgotten)
assert.deepEqual(merged.chatEvidence.map(x => x.rule), ['third_person'])

function cue(type, at, assisted = false) {
  const verdict = type.endsWith('_checked') ? 'no_issue_detected' : 'error'
  const analysis = safeAnalysis({ course: 'es', engine: 'es_local_rules', verdict, findings: [{ type }] })
  return { role: 'lingua', cue: spanishCue({ analysis, provider: 'local-es', target_language: { base: 'es' },
    correction: verdict === 'error' ? 'synthetic correction' : null }, 'wants', assisted, at) }
}
const first = cue('es_verb_agreement', t)
const second = cue('es_verb_agreement', t + day)
const history = JSON.parse(JSON.stringify([first, second]))
const depth = (list, topic = 'wants', preference = 'normal') => spanishDepth(list, topic, preference, t + 2 * day)
assert.equal(depth(history), 'detailed')
assert.equal(depth([first, first]), 'normal')
assert.equal(depth([first, cue('es_verb_agreement', t + day, true)]), 'normal')
assert.equal(depth(history, 'likes'), 'normal')
assert.equal(depth(history, 'wants', 'very_simple'), 'very_simple')
assert.equal(depth([...history, cue('es_agreement_checked', t + day + 1)]), 'normal')
assert.equal(spanishDepth(history, 'wants', 'normal', t + 32 * day), 'normal')
assert(!JSON.stringify(history).includes('synthetic'))
const errors = [cue('es_gender_article', t), cue('es_gender_article', t + day)]
assert.equal(depth(errors), 'detailed')
assert.equal(depth([...errors, cue('es_article_checked', t + day + 1)]), 'normal')
console.log('Persistent chat EN/ES, separate leases, expiry, deletion and adaptive support passed.')
