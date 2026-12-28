import assert from 'node:assert/strict'
import { adaptiveCurriculum } from '../src/learning/engine/adaptiveCurriculum.js'
import { LEVEL_CAN_DO_INTENT_MAPS } from '../src/learning/curriculum/levelMaps.js'
import { ES_A1_SKELETON } from '../src/learning/courses/es/a1Skeleton.js'

const goals = new Set()
for (const course of ['en', 'es']) {
  for (const level of ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']) {
    const plan = profile => adaptiveCurriculum(profile, course, level)
    const first = plan([])
    assert.equal(first.action, 'diagnose')
    assert.deepEqual(first, adaptiveCurriculum(null, course, level.toLowerCase()))
    const held = Object.freeze({ capability: first.capability, status: 'retained' })
    const next = plan([held])
    assert.equal(next.action, 'diagnose')
    const later = { capability: next.capability, status: 'retained' }
    assert.deepEqual(plan([later]), first)
    assert.deepEqual(plan([{ ...held, status: '__proto__' }]), first)
    const other = adaptiveCurriculum([], course === 'en' ? 'es' : 'en', level)
    assert.deepEqual(plan([{ capability: other.capability, status: 'needs_support' }]), first)
    for (const goal of [first, next]) {
      assert.ok(goal.prompt && goal.available === false)
      assert.ok(!goals.has(goal.capability))
      goals.add(goal.capability)
      if (course === 'en') {
        const map = LEVEL_CAN_DO_INTENT_MAPS.find(x => x.levelId === level.toLowerCase())
        assert.ok(Object.hasOwn(map.canDoIntent, goal.capability))
      } else if (level === 'A1') {
        assert.ok(ES_A1_SKELETON.some(ep => ep.canDoId === goal.capability))
      } else assert.ok(goal.capability.startsWith('es:' + level.toLowerCase() + ':'))
    }
    for (const [status, action, support] of [
      ['needs_support', 'teach', 'scaffold'], ['review_due', 'review', 'standard'],
      ['practicing', 'continue', 'standard'], ['retained', 'continue', 'extend'],
    ]) {
      const result = plan(Object.freeze([{ ...later, status }, held]))
      assert.equal(result.capability, next.capability)
      assert.equal(result.action, action)
      assert.equal(result.support, support)
      assert.equal(result.available, false)
    }
  }
}
for (const [course, level] of [['fr', 'A1'], ['en', 'pre_a1'], ['es', 'constructor'], ['en', null]]) {
  assert.equal(adaptiveCurriculum([], course, level), null)
}
console.log('12 course/level paths, 24 advisory goals, prerequisite and course isolation checks passed')
