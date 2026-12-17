#!/usr/bin/env node
/*
 * check-a1-model-answers — no A1 step may reject the answer it shows as a model,
 * and a step that names a number accepts that number only.
 *
 * Found by the phase 6 review (docs/curriculum/en-a1-defects-phase6.md, D1 and D2):
 * one model answer of 52 was rejected, and "Five." passed "say 20" while earning
 * the 11–100 item. The existing journeys feed one fixed answer per evaluator kind,
 * so neither defect could show there. A1 stays closed.
 */
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { evaluateEpisodeResponse } from '../src/learning/engine/hybridEvaluation.js'
import { evaluateFree, numberWords, writtenIntent, evaluateWrittenStep, agreesWithSubject } from '../src/learning/engine/responseEvaluation.js'

const episodes = new Map()
const collect = (module) => { for (const value of Object.values(module)) for (const e of (Array.isArray(value) ? value : [value])) if (e?.id && Array.isArray(e.steps)) episodes.set(e.id, e) }
for (const n of [1, 2, 3, 4, 5]) collect(await import(`../src/learning/episodes/a1Arc${n}.js`))
for (const n of [6, 7]) collect(await import(`../src/learning/episodes/a1Arc${n}Content.js`))

let passed = 0
const check = (name, run) => { run(); passed++ }
const resolve = (s) => String(s).replace(/\{(\w+)\}/g, (_, k) => ({ name: 'Ana', partner: 'Maya', place: 'Lima' })[k] || 'Ana')
const ctxOf = (step) => ({
  independent: true, quantityForm: step.quantityForm, targetCount: step.count, exactNumber: step.exactNumber, numberRange: step.numberRange,
  repairKind: step.repairKind, meaningWord: step.meaningWord, timeForm: step.timeForm, placeName: step.placeName, relationHint: step.relationHint,
  abilityForm: step.abilityForm, arrangeStage: step.arrangeStage, canDoId: step.canDoId, name: 'Ana', partner: 'Maya',
})

// Verify the same effective rubric used by keyboard and button submission.
const KNOWN_OPEN = {}

let models = 0
for (const ep of episodes.values()) {
  ep.steps.forEach((step, i) => {
    if (step.type !== 'free_reply' || !step.evalKind || !step.suggestionEn) return
    models++
    const key = `${ep.id}:${i}`
    check(`${key} accepts its own model`, () => {
      const verdict = evaluateFree(writtenIntent(step), resolve(step.suggestionEn), { ...ctxOf(step), canDoId: ep.canDoId })
      if (KNOWN_OPEN[key]) assert.equal(verdict.completedObjective, false, `${key} is fixed: remove it from KNOWN_OPEN`)
      else assert.ok(verdict.completedObjective, `${key} rejects "${step.suggestionEn}" (${verdict.errorType})`)
    })
  })
}

check('numbers in words up to one hundred', () => {
  assert.equal(numberWords(20), 'twenty'); assert.equal(numberWords(45), 'forty-five'); assert.equal(numberWords(100), 'one hundred'); assert.equal(numberWords(0), '')
})
const say = (text, step) => evaluateFree('use_quantity', text, { quantityForm: 'bare', independent: true, exactNumber: step.exactNumber, numberRange: step.numberRange })
check('a named number accepts that number and credits 11–100', () => {
  for (const text of ['Twenty.', '20', 'twenty']) { const v = say(text, { exactNumber: 20, numberRange: [11, 100] }); assert.ok(v.completedObjective && v.targetEvidence, text) }
  const v = say('Forty-five.', { exactNumber: 45, numberRange: [11, 100] })
  assert.ok(v.completedObjective && v.targetEvidence)
})
check('a named number refuses another number and shows the right one', () => {
  for (const text of ['Two.', 'Five.', 'Fourteen.', 'Fifty-four.']) {
    const v = say(text, { exactNumber: 45, numberRange: [11, 100] })
    assert.equal(v.completedObjective, false, text); assert.equal(v.errorType, 'wrong_number')
    assert.equal(v.naturalVersion, 'Forty-five.')
  }
})
check('a range step does not credit 11–100 for a small number', () => {
  const v = say('Five.', { numberRange: [11, 100] })
  assert.equal(v.targetEvidence, false)
})
check('Pre-A1 behaviour is unchanged without the new fields', () => {
  const v = evaluateFree('use_quantity', 'Eleven.', { quantityForm: 'bare', independent: true })
  assert.ok(v.completedObjective); assert.equal(v.targetEvidence, false)
  assert.ok(evaluateFree('use_quantity', 'Three.', { quantityForm: 'bare', independent: true }).targetEvidence)
})
check('the wellbeing step accepts its own answer and its variants', () => {
  // a bare "Fine." is nudged to the full form on purpose: the shared evaluator teaches "I'm …"
  for (const text of ['I’m good, thanks.', 'Good, thanks!', 'Fine, thanks.', "I'm fine, thank you."]) {
    assert.ok(evaluateFree('answer_wellbeing', text, { independent: true }).completedObjective, text)
  }
})
check('a question is still required unless all role-play cues support answering', () => {
  const changed = [...episodes.values()].flatMap(ep => ep.steps.map((step, i) =>
    ({ step, key: ep.id + ':' + i }))).filter(({ step }) => step.evalKind !== writtenIntent(step))
  assert.deepEqual(changed.map(entry => entry.key), ['see_you_on_friday:2'])
  const { step } = changed[0]
  assert.equal(writtenIntent(step), 'answer_wellbeing')
  assert.equal(evaluateFree('ask_wellbeing', 'I am good, thanks.').completedObjective, false)
  for (const change of [{ itemIds: [] }, { format: 'recall' }, { promptEn: 'Hi!' }, { suggestionEn: 'How are you?' }]) {
    assert.equal(writtenIntent({ ...step, evalKind: 'ask_wellbeing', ...change }), 'ask_wellbeing')
  }
})

for (const [kind, right, wrong] of [
  ['state_life_fact', ["I'm a doctor.", 'I’m a nurse.', 'I am an engineer.', "I'm retired.", "I don't work.", 'I am studying.'], ['I am a book.', 'He is a doctor.']],
  ['introduce_person', ['This is Ana.', 'This is my friend Alex.', 'Meet María.', 'Here is Max.'], ['This is a book.', 'This is the station.', 'Here is a pen.', 'This is.']],
  ['state_person_fact', ['Mia is my classmate.', 'Ben is my classmate.', 'Ana is a student.'], ['He is.', 'I am a student.', 'It is my friend.']],
  ['ask_location', ["Where’s Lima?", 'Where is the station?', 'Excuse me, where are the keys?'], ['Where are you from?', 'Where is Mia from?', 'Excuse me, where is?', 'Where is the?']],
]) {
  for (const [expected, examples] of [[true, right], [false, wrong]]) for (const text of examples) {
    check(kind, () => assert.equal(evaluateFree(kind, text, { independent: true }).completedObjective, expected, text))
  }
}
check('feedback does not echo common literal translations as model English', () => {
  assert.equal(evaluateFree('state_life_fact', 'I work in home.').naturalVersion, 'I work at home.')
  assert.equal(evaluateFree('state_life_fact', 'I study in the university.').naturalVersion, 'I study at university.')
  assert.equal(evaluateFree('ask_life_fact', 'Do you work in home?').naturalVersion, 'Do you work at home?')
})
const shared = JSON.parse(readFileSync(new URL('./fixtures/written-intents.json', import.meta.url), 'utf8'))
for (const [kind, text, expected] of shared) {
  check('API parity ' + kind, () => {
    const result = evaluateFree(kind, text, { independent: true })
    assert.equal(result.completedObjective, expected, text)
    assert.equal(result.retryRequired, !expected, text)
  })
}
// Exercise the actual async router as well as the synchronous preview.
const steps = [...episodes.values()].flatMap(episode => episode.steps.map(step => ({ episode, step })))
let escalations = 0
async function grade(entry, learnerResponse) {
  assert.ok(entry, 'expected a real A1 exchange')
  const { step, episode } = entry
  const preview = evaluateWrittenStep(step, learnerResponse, ctxOf(step))
  const verdict = await evaluateEpisodeResponse({ ...ctxOf(step), step, episode, learnerResponse, learnerName: 'Ana',
    remote: async () => { escalations++; return null } })
  assert.equal(verdict.completedObjective, preview.completedObjective)
  assert.equal(verdict.source, 'deterministic')
  assert.equal(verdict.completedObjective, true)
  return verdict
}
const reply = steps.find(({ step }) => writtenIntent(step) !== step.evalKind)
assert.equal(writtenIntent(reply.step), 'answer_wellbeing')
await grade(reply, 'I’m good, thanks.')
const find = key => steps.find(({ step }) => step.instructionKey === key)
for (const [instruction, answer] of [
  ['ep26GreetInstruction', 'Hi!'], ['ep26GreetInstruction', 'Good to see you too!'],
  ['ep38GreetInstruction', 'Hello again.'], ['ep38LikeInstruction', 'Sounds good!'],
  ['ep32PreferInstruction', 'The apple.'], ['ep32PreferInstruction', 'This one.'],
  ['ep34PositiveInstruction', 'Yes, I can.'], ['ep34NegativeInstruction', 'Sorry, I can’t.'],
  ['ep36AbilityInstruction', 'Yes, I can come.'],
]) {
  const verdict = await grade(find(instruction), answer)
  assert.equal(verdict.targetEvidence, false)
  assert.equal(verdict.masteryEvidence.independent, false)
  assert.equal(verdict.contextualReply, true)
  passed++
}
assert.equal(escalations, 0)
check('short answers do not waive another task or polarity', () => {
  for (const [key, answer] of [['ep34NegativeInstruction', 'Yes, I can.'], ['ep34PositiveInstruction', "No, I can't."]]) {
    assert.equal(evaluateWrittenStep(find(key).step, answer).completedObjective, false)
  }
  assert.ok(!evaluateWrittenStep({ type: 'free_reply', evalKind: 'introduction', promptEn: 'What is your name?' }, 'Hi!').completedObjective)
  const { step } = find('ep31BlankInstruction')
  assert.equal(agreesWithSubject(step, 'is'), false)
  assert.equal(agreesWithSubject(step, 'are'), true)
  assert.equal(agreesWithSubject({ ...step, after: ' it?', expects: 'is' }, 'is'), true)
})
assert.ok(models >= 50, `measured ${models} model answers`)
console.log(`check-a1-model-answers: ${passed} passed, 0 failed (${models} model answers, ${Object.keys(KNOWN_OPEN).length} known and open: ${Object.keys(KNOWN_OPEN).join(', ')})`)
