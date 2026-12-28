import assert from 'node:assert/strict'
import { skillProfile, skillDimensions } from '../src/learning/engine/skillProfile.js'
import { createLearnerModel, recordCanDoAttempt, recordDelayedRetrievalEvidence, migrateLearnerModel } from '../src/learning/engine/learnerModel.js'
import { observeTeaching } from '../src/learning/engine/teachingPolicy.js'

const t = Date.UTC(2026, 2, 1), day = 86400000
const m = createLearnerModel()
const rows = (offset, course = 'en') => skillProfile(m, course, t + offset * day)
assert.deepEqual(rows(0), [])
assert.deepEqual(skillDimensions(m), { written: 'unobserved', listening: 'unobserved', speaking: 'unobserved', reading: 'unobserved' })
function probe(d, success, opts = {}) {
  observeTeaching(m, { capability: 'introduction', format: 'free_reply', channel: 'reading',
    at: t + d * day, id: 'turn-' + d, session: 'private-' + d, success, independent: true, ...opts })
}
probe(0, true, { assisted: true })
probe(0.1, true, { retried: true })
probe(0.2, true, { channel: 'listening' })
probe(0.3, null)
probe(0.4, true, { capability: 'bad:unknown' })
assert.deepEqual(rows(0.5), [])
probe(1, false)
probe(1.1, true)
probe(2, false)
assert.equal(rows(1.2)[0].independentDays, 1)
assert.equal(rows(2)[0].action, 'scaffold')
assert.equal(rows(2)[0].recentMisses, 2)
probe(3, true)
probe(4, true)
assert.equal(rows(3)[0].action, 'practice')
assert.equal(rows(4)[0].action, 'extend')
assert.equal(rows(4)[0].confidence, 'repeated')
assert.equal(rows(18)[0].action, 'retrieve')
assert.deepEqual(rows(95), [])
assert.deepEqual(rows(4, 'es'), [])
for (const d of [5, 6]) probe(d, false, { channel: 'listening', listening: { independent: true, firstListenSuccess: false } })
assert.deepEqual(skillDimensions(m, 'en', t + 6 * day), {
  written: 'retained', listening: 'needs_support', speaking: 'unobserved', reading: 'unobserved',
})
assert.equal(rows(6)[0].action, 'scaffold')
const id = 'es:introduce_self'
recordCanDoAttempt(m, id, { success: true, independent: false, atMs: t })
assert.equal(rows(0, 'es')[0].confidence, 'none')
for (const d of [1, 2, 3]) {
  const options = { success: true, independent: true, atMs: t + d * day, sessionId: 'secret-' + d }
  recordDelayedRetrievalEvidence(m, [id], options)
  recordCanDoAttempt(m, id, options)
}
const saved = JSON.stringify(m)
const restored = migrateLearnerModel(JSON.parse(saved))
assert.deepEqual(skillProfile(restored, 'es', t + 3 * day), rows(3, 'es'))
assert.equal(rows(3, 'es')[0].status, 'retained')
assert.equal(rows(3, 'es')[0].independentDays, 2)
assert.deepEqual(rows(3, '__proto__'), [])
assert.doesNotMatch(JSON.stringify([...rows(6), ...rows(3, 'es')]), /secret|private|level|session/)
assert.equal(JSON.stringify(m), saved)
console.log('Skill profile EN/ES: evidence, reversal, expiry, independent dimensions, privacy and reload passed.')
