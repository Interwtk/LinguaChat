import { Suspense, lazy, useEffect, useRef, useState } from 'react'
import { useApp } from '../../context/AppContext'
import { LinguaAvatar } from '../ui/LinguaAvatar'
import { ListeningTurn } from '../chat/ListeningTurn.jsx'
import { sendChatMessage } from '../../services/api'
import { captureLearnerAccess } from '../../auth/localLease.js'
import { chatPlan } from '../../learning/engine/chatPlan.js'
import { loadLearnerModel } from '../../learning/engine/learnerModel.js'
import { spanishCue, spanishDepth } from '../../learning/engine/spanishChatSupport.js'
import { getCourse } from '../../learning/courses/registry.js'

/*
 * Practice conversation for a course other than English (today: Spanish).
 *
 * The server answers with the course's rule-based partner (ai/es_tutor.py)
 * behind the same safety layer as every chat: Spanish lines, English
 * explanations, a correction only when it can name the error, and an honest
 * "I didn't follow" plus a guided question when it cannot. Practising here is
 * not mastery evidence, so nothing is filed in the learner model; the
 * conversation lives in its own course-scoped key and its own server session,
 * apart from the English chat.
 */
const ScenarioPractice = lazy(() => import('../chat/ScenarioPractice.jsx').then(m => ({ default: m.ScenarioPractice })))

const MAX_KEPT = 30
const storageKey = (courseId) => `lc2-course-chat-${courseId}`

function loadMessages(courseId, access) {
  try {
    const raw = access.getItem(storageKey(courseId))
    const list = raw ? JSON.parse(raw) : []
    return Array.isArray(list) ? list.filter(m => m && typeof m.text === 'string' && (m.role === 'user' || m.role === 'lingua')).slice(-MAX_KEPT) : []
  } catch { return [] }
}

function saveMessages(courseId, list, access) {
  try { access.setItem(storageKey(courseId), JSON.stringify(list.slice(-MAX_KEPT))) } catch { /* the conversation still works for this visit */ }
}

const OPENING = { es: '¡Hola! Me llamo Lingua. ¿Cómo te llamas?' }

// Local examples only. The server gets the student's chosen message, not the catalogue.
const likes = {
  music: 'Me gusta la música.', travel: 'Me gusta viajar.', games: 'Me gustan los videojuegos.',
  movies: 'Me gusta el cine.', food: 'Me gusta la comida italiana.', sports: 'Me gusta el deporte.',
  technology: 'Me gusta la tecnología.', culture: 'Me gusta el arte.', school: 'Me gusta estudiar.',
  work: 'Me gusta mi trabajo.', family: 'Me gusta pasear con mi familia.', history: 'Me gusta la historia.',
  animals: 'Me gustan los animales.', nature: 'Me gusta la naturaleza.', business: 'Me gustan los negocios.',
  photography: 'Me gusta la fotografía.', architecture: 'Me gusta la arquitectura.', cars: 'Me gustan los autos.',
  cooking: 'Me gusta cocinar.', science: 'Me gusta la ciencia.',
}

export function CourseChat(props) {
  const { authUser, sessionId, activeCourse } = useApp()
  return <Conversation key={JSON.stringify([authUser?.id, sessionId, activeCourse])} {...props} />
}

function Conversation({ onExit }) {
  const [access] = useState(() => captureLearnerAccess())
  const [revoked, setRevoked] = useState(false)
  const pending = useRef(false)
  const { conversationTopic, tutorPreferences, useAnotherConversationTopic } = useApp()
  useEffect(() => {
    function check() { if (!access.valid()) setRevoked(true) }
    window.addEventListener('storage', check)
    check()
    return () => window.removeEventListener('storage', check)
  }, [access])
  const { t, activeCourse, nativeLanguageInfo, interfaceLanguageInfo, sessionId } = useApp()
  const course = getCourse(activeCourse)
  const lang = course?.targetLanguage || 'es'
  const [messages, setMessages] = useState(() => {
    const stored = loadMessages(activeCourse, access)
    return stored.length ? stored : [{ id: 'opening', role: 'lingua', text: OPENING[lang] || OPENING.es, focus: 'name' }]
  })
  const [draft, setDraft] = useState('')
  const [assisted, setAssisted] = useState(false)
  const [sending, setSending] = useState(false)
  const [scenariosOpen, setScenariosOpen] = useState(false)
  const endRef = useRef(null)
  useEffect(() => { if (access.valid()) saveMessages(activeCourse, messages, access); try { endRef.current?.scrollIntoView({ block: 'end' }) } catch { /* noop */ } }, [messages, activeCourse, access])

  const lastLingua = [...messages].reverse().find(m => m.role === 'lingua')
  const topic = conversationTopic?.interestId
  const example = lastLingua?.focus === 'likes' && !lastLingua.safety && !lastLingua.offline &&
    tutorPreferences?.interests?.includes(topic) && Object.hasOwn(likes, topic) ? likes[topic] : null
  if (revoked || !access.valid()) return null
  async function send(e) {
    e?.preventDefault()
    const text = draft.trim()
    if (!text || sending || pending.current || !access.valid()) return
    pending.current = true
    const mine = { id: `u-${Date.now()}`, role: 'user', text }
    const next = [...messages, mine]
    setMessages(next); setDraft(''); setSending(true)
    const history = next.slice(-9, -1).map(m => ({ role: m.role === 'lingua' ? 'assistant' : 'user', text: m.text }))
    // Spanish has its own evidence and never inherits English placement.
    const plan = chatPlan(loadLearnerModel(), { courseId: activeCourse, level: course?.episodeLevel, topic: lastLingua?.focus,
      text, assisted, preferences: tutorPreferences })
    const reply = await sendChatMessage({
      message: text, history, sessionId: `${sessionId}:${activeCourse}`,
      nativeLanguage: nativeLanguageInfo, interfaceLanguage: interfaceLanguageInfo,
      targetLanguage: { code: lang, base: lang, name: lang },
      tutorPreferences: lang === 'es' ? {
        explanation_depth: spanishDepth(messages, lastLingua?.focus, plan.preferences.explanation_depth),
      } : null,
      topicContext: lastLingua?.focus ? { topic: lastLingua.focus } : null,
      assistance: assisted ? 'suggestion_sent' : 'none',
    })
    pending.current = false
    if (!access.valid()) return
    setAssisted(false); setSending(false)
    const copied = [lastLingua?.correction, lastLingua?.suggestion].includes(text)
    const cue = lang === 'es' && spanishCue(reply, lastLingua?.focus, assisted || copied)
    setMessages(list => !access.valid() ? list : [...list.slice(1 - MAX_KEPT), {
      id: `l-${Date.now()}`, role: 'lingua', text: reply.reply, focus: reply.focus || (lastLingua?.focus === 'goodbye' && !reply.isFallback && reply.provider !== 'safety' ? 'name' : lastLingua?.focus) || null,
      correction: reply.correction, explanation: reply.explanation, suggestion: reply.suggestion,
      ...(cue ? { cue } : {}),
      offline: Boolean(reply.isFallback),
      // a safety reply is written in the learner's own language, not the target one
      safety: reply.provider === 'safety',
    }])
  }

  if (scenariosOpen) {
    return <Suspense fallback={null}><ScenarioPractice courseId={activeCourse} targetLanguage={lang} onExit={() => setScenariosOpen(false)} /></Suspense>
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 md:px-6 py-6" style={{ background: 'var(--bg)' }}>
      <div style={{ width: '100%', maxWidth: 680, margin: '0 auto' }}>
        <div className="rounded-2xl px-4 py-3 mb-4 flex items-center justify-between gap-3" style={{ background: 'var(--surface)', border: '1px solid var(--border)' }}>
          <div style={{ minWidth: 0 }}>
            <p style={{ fontSize: 10, fontWeight: 800, textTransform: 'uppercase', letterSpacing: '0.1em', color: 'var(--accent)' }}>{t('courseChatTitle')}</p>
            <p style={{ fontSize: 12, color: 'var(--muted)', lineHeight: 1.45 }}>{t('courseChatNoticeLocal')}</p>
            <p style={{ fontSize: 11, color: 'var(--muted)', lineHeight: 1.45, marginTop: 3 }}>{t('chatSafetyNote')}</p>
          </div>
          <button type="button" onClick={onExit} className="tool-chip flex-shrink-0">{t('backToToday')}</button>
        </div>
        <button type="button" onClick={() => setScenariosOpen(true)} className="tool-chip mb-4">{t('scenarioTitle')}</button>

        <ol className="flex flex-col gap-3 mb-4" aria-live="polite">
          {messages.map(m => (
            <li key={m.id} className={m.role === 'user' ? 'flex justify-end' : 'flex gap-2'}>
              {m.role === 'lingua' && <LinguaAvatar size={30} online className="mt-0.5" />}
              <div style={{ maxWidth: '86%' }}>
                <div className={m.role === 'user' ? 'bubble-user' : 'bubble-lingua'}>
                  <span lang={m.offline || m.safety ? undefined : lang} dir={m.offline || m.safety ? undefined : 'ltr'}>{m.text}</span>
                </div>
                {m.role === 'lingua' && !m.offline && !m.safety && <ListeningTurn textShown lang={lang} turnId={`course-chat:${m.id}`} text={m.text} />}
                {m.role === 'lingua' && (m.correction || m.explanation) && (
                  <div className="correction-card mt-2">
                    {m.correction && <span className="correction-natural" lang={lang} dir="ltr">{m.correction}</span>}
                    {m.explanation && <p className="correction-why" style={{ marginTop: 4 }}>{m.explanation}</p>}
                  </div>
                )}
                {m.role === 'lingua' && m.suggestion && m === lastLingua && (
                  <button type="button" className="tool-chip mt-2" onClick={() => { setDraft(m.suggestion); setAssisted(true) }}>
                    {t('ep1UseSuggestion')}: <span lang={lang} dir="ltr">{m.suggestion}</span>
                  </button>
                )}
              </div>
            </li>
          ))}
        </ol>
        {example && !sending && (
          <div className="flex flex-wrap gap-2 mb-3">
            <button type="button" className="tool-chip" onClick={() => { setDraft(example); setAssisted(true) }}>
              {t('ep1UseSuggestion')}: <span lang="es" dir="ltr">{example}</span>
            </button>
            <button type="button" className="tool-chip" onClick={useAnotherConversationTopic}>{t('memoryUseAnotherTopic')}</button>
          </div>
        )}
        <div ref={endRef} />
        <form onSubmit={send} className="flex gap-2 rounded-2xl p-2" style={{ background: 'var(--surface)', border: '1px solid var(--border)' }}>
          <input maxLength={4000} value={draft} onChange={e => setDraft(e.target.value)} lang={lang} dir="ltr" aria-label={t('courseChatTitle')} placeholder={t('ep1TypeReply')}
            disabled={sending} className="chat-input flex-1 bg-transparent text-sm" style={{ color: 'var(--ink)', border: 'none', outline: 'none', padding: '7px 4px', minWidth: 0 }} />
          <button type="submit" disabled={!draft.trim() || sending} className="rounded-xl px-4 py-2 text-sm font-bold text-white" style={{ background: draft.trim() && !sending ? 'var(--info)' : 'var(--border)' }}>{t('ep1Send')}</button>
        </form>
      </div>
    </div>
  )
}
