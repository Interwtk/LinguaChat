#!/usr/bin/env node
/*
 * check-es-teacher-cases — 591 answers written by a reviewer who had not read the
 * evaluator (an AI acting as a Spanish teacher: NOT a native human review).
 *
 * First run, before any change: 17 valid answers corrected as errors, 29 errors
 * accepted, and the lesson's own model sentence "¿Te gusta la música?" rewritten
 * as "¿Té gusta…?". These cases drove fixes, so they are regression now; they
 * say nothing about new answers.
 *
 * Fails on any false correction outside the accepted list and on any accent note
 * that changes the pronoun "te". Errors still accepted are counted, and may not grow.
 */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { evaluateSpanish } from '../src/learning/courses/es/evaluator.js'

const cases = JSON.parse(readFileSync(new URL('./fixtures/es-teacher-cases.json', import.meta.url), 'utf8'))

// A teacher could go either way, or the lesson asks for more: kept as a nudge.
const ACCEPTED_NUDGES = new Set(['No cacho.', '¿Qué significa bibloteca?', '¿Qué significa esa palabra?', 'Uno.', 'Seis aguas, por favor.'])
const MAX_MISSED = 12

const outcome = (r) => (r.completedObjective ? 'ok' : r.notEvaluable || !r.errorType ? 'ne' : 'err')
const tally = { valid: { ok: 0, err: 0, ne: 0 }, error: { ok: 0, err: 0, ne: 0 } }
const falseCorrections = []
const missed = []
// Only indices from the versioned, synthetic fixture. Do not emit answer
// strings, student history or samples from any sealed evaluation.
const review = { acceptedErrors: [], unresolvedValid: [], unresolvedErrors: [] }
for (const [index, c] of cases.entries()) {
  const r = evaluateSpanish(c.kind, c.text, { name: 'Alex', ...(c.ctx || {}) })
  const got = outcome(r)
  tally[c.want === 'ok' ? 'valid' : 'error'][got]++
  if (got === 'ne') review[c.want === 'ok' ? 'unresolvedValid' : 'unresolvedErrors'].push(index)
  if (got === 'ok' && c.want === 'err') review.acceptedErrors.push(index)
  if (c.want === 'ok' && got === 'err' && !ACCEPTED_NUDGES.has(c.text)) falseCorrections.push(`${c.kind}: ${c.text} (${r.errorType})`)
  if (c.want === 'err' && got === 'ok') missed.push(`${c.kind}: ${c.text}`)
  assert.ok(!/\bTé gusta|\bté gusta|¿Té /.test(r.spellingNote || ''), `accent note changed the pronoun: ${c.text}`)
}
// Contrasts beyond the original public fixture. Evaluate the task, not
// only whether a string could be Spanish in some other conversation.
for (const [kind, ctx, yes, no] of [
  ['es_ask_wellbeing', {}, '¿Cómo está usted?', '¿Cómo estás usted?'],
  ['es_reciprocal', { lessonPrompt: '¿Cómo estás?' }, 'Muy bien, ¿y vos?', '¿Y vos?'],
  ['es_say_origin', {}, 'Vengo de Chile.', 'Vengo de la Chile.'],
  ['es_repair', { repairKind: 'slow_down' }, '¿Puedes hablar más despacio?', 'Hablar más lento, por favor.'],
  ['es_need', { targetThing: 'ayuda' }, 'Necesito tu ayuda.', 'Necesito ayudar, por favor.'],
  ['es_need', { targetThing: 'libro' }, 'Necesito un libro.', 'Necesito libro, por favor.'],
  ['es_quantity', { targetThing: 'botella', targetCount: 3 }, 'Tres botellas de agua.', 'Tres botellas agua.'],
  ['es_polite_request', { targetThing: 'te' }, 'Un té, por favor.', 'Un café, por favor.'],
  ['es_anything_else', {}, 'Por ahora no.', 'Nada otro, gracias.'],
]) {
  assert.equal(evaluateSpanish(kind, yes, ctx).completedObjective, true, kind)
  assert.equal(evaluateSpanish(kind, no, ctx).completedObjective, false, kind)
}
assert.equal(evaluateSpanish('es_polite_request', 'Un té, por favor.').completedObjective, true)
assert.equal(evaluateSpanish('es_quantity', 'Tres, por favor.', { targetThing: 'libro', targetCount: 3 }).targetEvidence, false)
// Retain the historical context-free score above. Also exercise every
// reciprocal item against the actual two-part lesson prompts.
const { ES_EPISODES } = await import('../src/learning/courses/es/preA1Content.js')
const turns = ES_EPISODES.flatMap(e => e.steps.filter(s => s.evalKind === 'es_reciprocal'))
assert.ok(turns.length >= 2)
let contextual = 0
for (const form of ['tú', 'vos', 'usted']) {
  assert.ok(evaluateSpanish('es_reciprocal', '¿Y ' + form + '?').completedObjective)
}
for (const step of turns) {
  const lessonPrompt = step.promptEn || step.sceneEn
  for (const form of ['tú', 'vos', 'usted']) {
    const second = '¿Y ' + form + '?'
    assert.equal(evaluateSpanish(step.evalKind, second, { lessonPrompt }).errorType, 'es_missing_feeling')
    assert.ok(evaluateSpanish(step.evalKind, 'Bien, gracias. ' + second, { lessonPrompt }).completedObjective)
  }
  for (const c of cases.filter(c => c.kind === step.evalKind)) {
    const result = evaluateSpanish(c.kind, c.text, { ...c.ctx, lessonPrompt })
    assert.equal(result.completedObjective, c.want === 'ok')
    contextual++
  }
}
console.log('Spanish two-part exchange decisions', contextual)
const asked = evaluateSpanish('es_ask_like', '¿Te gusta la música?', { targetThing: 'musica' })
assert.equal(asked.spellingNote, null, 'the model sentence needs no accent note')
assert.match(evaluateSpanish('es_express_like', 'Me gusta el te', { targetThing: 'te' }).spellingNote || 'Me gusta el té', /el té/, 'the drink keeps its accent')

if (falseCorrections.length) console.error(falseCorrections.join('\n'))
if (process.argv.includes('--missed')) console.log(missed.join('\n'))
assert.equal(falseCorrections.length, 0, 'valid Spanish must not be corrected')
assert.ok(missed.length <= MAX_MISSED, `errors accepted as correct: ${missed.length} (max ${MAX_MISSED})`)
console.log('Spanish public regression indices', JSON.stringify(review))
console.log(`check-es-teacher-cases: ${cases.length} cases · valid accepted ${tally.valid.ok}/${tally.valid.ok + tally.valid.err + tally.valid.ne} · nudged ${tally.valid.err} · not evaluable ${tally.valid.ne} · errors caught ${tally.error.err}/${tally.error.ok + tally.error.err + tally.error.ne} · errors accepted ${missed.length}`)
