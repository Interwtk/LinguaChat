import { useEffect, useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { captureLearnerAccess } from '../../auth/localLease.js'
import { getCourse } from '../../learning/courses/registry.js'
import { nextSpanishQuestion, SAMPLE_SIZE, spanishQuestions, spanishResult } from '../../services/spanishPlacement.js'
import { CourseSwitcher } from '../today/CourseSwitcher'

const primary = 'w-full rounded-2xl py-3 font-bold text-white'
const accent = { background: 'var(--accent)' }
const card = { maxWidth: 540, width: '100%', margin: '0 auto', color: 'var(--ink)' }

export function SpanishPlacement({ result }) {
  const { completePlacement, t, setAuthStep } = useApp()
  const [access] = useState(() => captureLearnerAccess())
  const [quiz, setQuiz] = useState(null)
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  const [answers, setAnswers] = useState([])
  const [selected, setSelected] = useState(null)
  const prompt = useRef(null)
  const ticket = useRef(0)
  const item = quiz && nextSpanishQuestion(quiz.items, answers)
  useEffect(() => { prompt.current?.focus() }, [item?.id])
  async function start() {
    const attempt = ++ticket.current
    setBusy(true)
    setFailed(false)
    try {
      const { ES_EPISODES } = await getCourse('es').loadContent()
      if (attempt === ticket.current && access.valid()) {
        setQuiz({ items: spanishQuestions(ES_EPISODES), episodes: ES_EPISODES })
      }
    } catch {
      if (attempt === ticket.current && access.valid()) setFailed(true)
    } finally {
      if (attempt === ticket.current) setBusy(false)
    }
  }

  useEffect(() => {
    if (result) start()
    return () => { ticket.current++ }
  }, [result])

  function advance() {
    if (!access.valid() || selected == null) return
    const next = [...answers, { id: item.id, correct: item.options[selected].correct }]
    if (next.length === SAMPLE_SIZE) {
      if (!completePlacement(spanishResult(quiz.items, next), access)) setFailed(true)
      return
    }
    setSelected(null)
    setAnswers(next)
  }

  if (!access.valid()) return <p role="alert">{t('authGenericError')}</p>
  const practice = result && quiz?.episodes.find(e => e.id === result.practiceId)
  return (
    <div className="flex-1 overflow-y-auto px-5 py-8" style={card}>
      {!quiz && !result && <CourseSwitcher compact />}
      <h2 className="font-bold text-xl mb-3">{t('courseSpanishLevel')}</h2>
      {failed && <p role="alert">{t('authGenericError')}</p>}
      {result && <>
        <p className="mb-4">{t('placementShortTest')} · {result.correctCount} / {result.sampleSize}</p>
        {practice && <WritingPractice episode={practice} />}
        <button type="button" className={primary} style={accent} onClick={() => access.valid() && setAuthStep('setup-choice')}>{t('ep1Continue')}</button>
      </>}
      {!quiz && (!result || failed) && <div className="my-5">
        {!result && <p className="mb-4">{t('placementAdaptiveText')}</p>}
        <button className={primary} style={accent} disabled={busy} type="button" onClick={start}>
          {failed ? t('screenLoadRetry') : t('placementAdaptiveStart')}
        </button>
      </div>}
      {item && !result && <section aria-labelledby="sample-question" key={item.id}>
        <h3 tabIndex={-1} ref={prompt} id="sample-question" className="font-semibold" lang="en" dir="ltr">
          {t('questionOf')} {answers.length + 1} {t('of')} {SAMPLE_SIZE} · {item.instruction}
        </h3>
        <p className="text-xl my-5 font-bold" lang="es" dir="ltr">{item.target}</p>
        <div className="grid gap-3" lang="en" dir="ltr">
          {item.options.map((o, i) => (
            <button type="button" key={o.label} aria-pressed={selected === i} disabled={selected !== null}
              className="rounded-2xl p-4 text-left" style={{ background: 'var(--surface)', border: selected === i ? '2px solid var(--accent)' : '1px solid var(--border)' }}
              onClick={() => setSelected(prev => prev ?? i)}>{o.label}</button>
          ))}
        </div>
        <p role="status" className="my-4">{selected !== null && (item.options[selected].correct
          ? t('ep1Correct') : <>{t('sessionChoiceRetry')} <span lang="en" dir="ltr">{item.options.find(o => o.correct).label}</span></>)}</p>
        {selected !== null && <button type="button" className={primary} style={accent} onClick={advance}>{t('ep1Continue')}</button>}
      </section>}
    </div>
  )
}

// A short optional retrieval attempt on the earliest missed objective. The
// answer and feedback live only in this component, never in placement storage.
function WritingPractice({ episode }) {
  const { t } = useApp()
  const [draft, setDraft] = useState('')
  const [feedback, setFeedback] = useState(null)
  const { runtime } = episode
  const step = episode.steps.find(s => s.type === 'free_reply' && s.suggestionEn)
  if (!step) return null
  const sample = text => text?.replaceAll('{name}', 'Alex')
  function check(event) {
    event.preventDefault()
    if (!draft.trim()) return
    const verdict = runtime.evaluate(step.evalKind, draft.trim(), { ...step.courseContext, name: 'Alex', independent: true })
    setFeedback(verdict.completedObjective ? t('ep1Correct') : sample(step.suggestionEn))
  }
  return <form onSubmit={check} className="p-4 mb-6 rounded-2xl" style={{ background: 'var(--surface)' }}>
    <p className="font-bold mb-2">{t('practiceNext')}</p>
    <p lang="es" dir="ltr" className="text-lg">{sample(step.promptEn || step.sceneEn)}</p>
    <label className="block my-3" lang="en" dir="ltr">{sample(runtime.copy[step.instructionKey])}
      <input className="block w-full p-3 mt-2 rounded-xl" style={{ background: 'var(--bg)' }} value={draft}
        maxLength={240} lang="es" dir="ltr" autoComplete="off" placeholder={t('ep1TypeReply')}
        onChange={e => { setDraft(e.target.value); setFeedback(null) }} />
    </label>
    <button type="submit" className="tool-chip" disabled={!draft.trim()}>{t('ep1Send')}</button>
    <p role="status" dir="auto" className="mt-2">{feedback}</p>
  </form>
}
