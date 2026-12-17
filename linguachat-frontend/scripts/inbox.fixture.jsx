import React from 'react'
import { createRoot } from 'react-dom/client'
import { translate, loadLocale } from '../src/i18n/translations.js'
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
  createRoot(find('#app')).render(<App />)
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
}

run().then(() => parent.postMessage('QA-pass-' + spec, '*'), error => {
  const step = /^[a-z]+$/.test(error.message) ? error.message : 'runtime'
  parent.postMessage('QA-fail-' + spec + '-' + step, '*')
})
