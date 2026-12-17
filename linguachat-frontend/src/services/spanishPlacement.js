// Comprehension samples are drawn only from the open Spanish course. They
// guide practice, never grant completion or unlock a CEFR band.
export const SAMPLE_SIZE = 6

export function spanishQuestions(episodes) {
  const items = []
  for (const episode of episodes) {
    const { runtime, id } = episode
    if (runtime?.courseId !== 'es' || runtime.auxLanguage !== 'en') continue
    const step = episode.steps.find(s => s.type === 'comprehension')
    if (!step?.target || step.options.filter(o => o.correct).length !== 1) continue
    const options = step.options.map(o => ({ label: runtime.copy[o.key], correct: Boolean(o.correct) }))
    const instruction = runtime.copy[step.instructionKey]
    if (instruction && options.every(o => o.label)) items.push({ id, instruction, target: step.target, options })
  }
  if (new Set(items.map(x => x.id)).size < SAMPLE_SIZE) throw Error('Spanish sample unavailable')
  return items
}

export function nextSpanishQuestion(items, answers) {
  if (answers.length >= SAMPLE_SIZE) return null
  const seen = new Set(answers.map(a => a.id))
  const last = answers.at(-1)
  // Start near introductions, then branch by the course progression. If
  // already at an end, choose the nearest unused item.
  const direction = !last || last.correct ? 1 : -1
  const goal = last ? items.findIndex(x => x.id === last.id) + direction * 2 : 2
  return items.map((item, index) => ({ item, index }))
    .filter(x => !seen.has(x.item.id))
    .sort((a, b) => Math.abs(a.index - goal) - Math.abs(b.index - goal) || direction * (b.index - a.index))[0]?.item
}

export function spanishResult(items, answers) {
  if (answers.length !== SAMPLE_SIZE || answers.some((a, i) =>
    nextSpanishQuestion(items, answers.slice(0, i))?.id !== a.id || typeof a.correct !== 'boolean')) {
    throw Error('Incomplete Spanish sample')
  }
  const correctCount = answers.filter(a => a.correct).length
  const missed = new Set(answers.filter(a => !a.correct).map(a => a.id))
  return {
    courseId: 'es', currentCourseLevelId: 'es_pre_a1', currentCourseLabelKey: 'courseSpanishLevel',
    level: 'Pre-A1', correctCount, sampleSize: answers.length, score: Math.round(100 * correctCount / answers.length),
    practiceId: (items.find(q => missed.has(q.id)) || items.at(-1)).id,
    completedAt: new Date().toISOString(),
  }
}
