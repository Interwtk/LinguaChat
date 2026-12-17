import React from 'react'
import { createRoot } from 'react-dom/client'
import { translate, loadLocale } from '../src/i18n/translations.js'
import { SetupFlow } from '../src/components/setup/SetupFlow.jsx'
import { CourseChat } from '../src/components/today/CourseChat.jsx'
import { ChatsView } from '../src/components/chats/ChatsView.jsx'
import { NotesSheet } from '../src/components/layout/NotesSheet.jsx'
import { lazyScreen } from '../src/components/ui/LazyBoundary.jsx'
import '../src/index.css'

const spec = location.search.slice(1)
const [width, theme, lang] = spec.split(',')
const check = (value, step) => { if (!value) throw Error(step) }
const wait = () => new Promise(resolve => setTimeout(resolve, 40))
const find = selector => document.querySelector(selector)
const press = (key, shiftKey = false) => {
  const event = new KeyboardEvent('keydown', { key, shiftKey, cancelable: true, bubbles: true })
  document.activeElement.dispatchEvent(event)
  return event.defaultPrevented
}

async function run() {
  document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr'
  document.documentElement.className = theme
  await loadLocale(lang)
  const t = (key, params) => translate(lang, key, params)
  const Screen = lazyScreen(attempt => {
    if (!attempt) throw Error('offline')
    return { ChatsView }
  }, m => m.ChatsView)
  function App() {
    const [open, show] = React.useState(false)
    window.fixture = { t, profile: {}, messages: [], localProgress: {}, nativeLanguageInfo: { base: lang },
      interfaceLanguageInfo: { code: lang }, setMobileSheet: () => show(true) }
    return <>
      <Screen loadingLabel={t('screenLoading')} errorLabel={t('screenLoadFailed')}
        retryLabel={t('screenLoadRetry')} compact={innerWidth > 900} />
      {open && <NotesSheet onClose={() => show(false)} />}
    </>
  }
  const root = createRoot(find('#app'))
  root.render(<App />)
  const until = async selector => {
    for (let n = 0; n < 25 && !find(selector); n++) await wait()
    return find(selector)
  }
  const retry = await until('[role=alert] button')
  check(retry && retry.textContent === t('screenLoadRetry'), 'retry')
  retry.focus()
  retry.click()
  const search = await until('input[type=search]')
  check(search && search.getAttribute('aria-label') !== 'chatsSearchPlaceholder', 'search')
  check(innerWidth === Number(width) && document.documentElement.scrollWidth <= innerWidth, 'layout')
  const notes = [...document.querySelectorAll('button')].find(b => b.textContent.includes(t('tutorNotes')))
  check(notes && t('tutorNotes') !== 'tutorNotes', 'label')
  notes.focus()
  notes.click()
  const close = await until('[role=dialog] button')
  await wait()
  check(close && document.activeElement === close, 'entry')
  check(press('Tab', true) && document.activeElement.matches('[role=region]'), 'backward')
  check(press('Tab') && document.activeElement === close, 'forward')
  check(document.documentElement.scrollWidth <= innerWidth, 'overflow')
  press('Escape')
  await wait()
  check(!find('[role=dialog]') && document.activeElement === notes, 'restore')

  const button = key => [...document.querySelectorAll('button')].find(b => b.textContent.trim() === t(key))
  const learner = window.fixture
  let result, saved, next, request, release
  Object.assign(learner, {
    authStep: 'placement', activeCourse: 'en', interfaceLanguage: lang, sessionId: 'synthetic-session',
    chooseCourse: id => { learner.activeCourse = id; root.render(<SetupFlow />); return true },
    completePlacement: (value, access) => {
      check(access.valid(), 'lease')
      result = value
      learner.profile = { placementResult: value }
      learner.authStep = 'level-reveal'
      root.render(<SetupFlow />)
      return true
    },
    setAuthStep: step => { learner.authStep = step; root.render(<SetupFlow />) },
    updateTutorPreferences: data => { saved = data; return true },
    applyRecommendedSetup: (interests, access) => {
      check(access.valid(), 'recommended')
      saved = { interests }
      next = true
      return true
    },
  })
  root.render(<SetupFlow />)
  await wait()
  check(button('placementAdaptiveStart'), 'start')
  check(document.documentElement.scrollWidth <= innerWidth, 'placementlayout')
  if (lang !== 'en') {
    check(!find('[role=radio]'), 'eligibility')
    button('placementAdaptiveStart').click()
    await wait()
    check(find('button.text-left') && !find('#sample-question'), 'english')
    if (lang === 'es') {
      let attempts = 0
      while (!result && attempts < 10) {
        const option = find('button.text-left')
        check(option && !option.disabled, 'answer')
        option.click()
        attempts++
        await wait()
        check(option.disabled, 'lock')
        await new Promise(resolve => setTimeout(resolve, 1260))
      }
      check(result?.courseId === 'en' && result.sampleSize === attempts && attempts >= 6 && !result.answers, 'diagnosis')
      check(button('enterPractice') && !document.body.textContent.includes(t('confidenceScore')), 'level')
      button('enterPractice').click()
      await wait()
      check(button('interest_travel') && !find('fieldset button[aria-pressed=true]'), 'optional')
      find('fieldset ~ div.grid button').click()
      await wait()
      check(next && saved?.interests.length === 0, 'neutral')
    }
    return
  }

  const courses = [...document.querySelectorAll('[role=radio]')]
  check(courses.length === 2, 'courses')
  courses[1].click()
  await wait()
  check(learner.activeCourse === 'es' && document.body.textContent.includes(t('courseSpanishLevel')), 'switch')
  button('placementAdaptiveStart').click()
  check(await until('#sample-question'), 'bank')
  const seen = new Set()
  for (let i = 0; i < 6; i++) {
    const target = find('section p[lang=es]')?.textContent
    check(target && !seen.has(target), 'different')
    seen.add(target)
    find('section button[aria-pressed]').click()
    await wait()
    check(find('[role=status]')?.textContent && button('ep1Continue'), 'feedback')
    button('ep1Continue').click()
    await wait()
  }
  check(result?.sampleSize === 6 && result.courseId === 'es' && !result.answers, 'diagnostic')
  const field = await until('input[lang=es]')
  check(field && document.documentElement.scrollWidth <= innerWidth, 'writing')
  const type = value => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(find('input[lang=es]'), value)
    find('input[lang=es]').dispatchEvent(new Event('input', { bubbles: true }))
  }
  type('Hola')
  await wait()
  find('form button[type=submit]').click()
  await wait()
  check(find('form [role=status]')?.textContent, 'response')
  button('ep1Continue').click()
  await wait()
  check(find('fieldset button[aria-pressed=false]') && button('interest_music'), 'interests')
  button('interest_music').click()
  await wait()
  check(find('fieldset button[aria-pressed=true]') && document.documentElement.scrollWidth <= innerWidth, 'choice')
  find('fieldset ~ div.grid button').click()
  await wait()
  check(next && saved?.interests.join() === 'music', 'retained')

  learner.messages = [{ role: 'user', text: 'synthetic-english-history' }]
  learner.navigateTo = view => { next = view }
  root.render(<ChatsView />)
  await wait()
  check(!document.body.textContent.includes('synthetic-english-history'), 'courseisolation')
  const spanish = [...document.querySelectorAll('button')].find(b => b.textContent.includes(t('courseChatTitle')))
  check(spanish, 'thread')
  spanish.click()
  check(next === 'practice', 'route')
  localStorage.removeItem('lc2-course-chat-es')
  learner.tutorPreferences = saved
  learner.conversationTopic = { interestId: 'music' }
  globalThis.fetch = (_, init) => {
    request = JSON.parse(init.body)
    return new Promise(resolve => {
      release = reply => resolve(new Response(JSON.stringify({ reply, focus: 'likes' }), { status: 200 }))
    })
  }
  root.render(<CourseChat onExit={() => {}} />)
  check(await until('input[lang=es]'), 'conversation')
  type('Hola')
  await wait()
  find('button[type=submit]').click()
  await wait()
  check(request?.target_language?.base === 'es' && !JSON.stringify(request).includes('music'), 'minimal')
  release('¿Qué te gusta?')
  await wait()
  check(document.body.textContent.includes('Me gusta la música.'), 'example')
  type('Me gusta viajar.')
  await wait()
  find('button[type=submit]').click()
  await wait()
  check(request.message === 'Me gusta viajar.', 'second')
  const before = localStorage.getItem('lc2-course-chat-es')
  localStorage.setItem('lc2-auth-generation', spec)
  release('late-other-account')
  await wait()
  check(!document.body.textContent.includes('late-other-account') && localStorage.getItem('lc2-course-chat-es') === before, 'late')
  localStorage.removeItem('lc2-auth-generation')
}

run().then(() => parent.postMessage('QA-pass-' + spec, '*'), error => {
  const step = /^[a-z]+$/.test(error.message) ? error.message : 'runtime'
  parent.postMessage('QA-fail-' + spec + '-' + step, '*')
})
