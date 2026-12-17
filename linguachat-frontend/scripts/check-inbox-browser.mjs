// Real React components and translations. No account, external requests or application server.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { tmpdir } from 'node:os'
import { pathToFileURL } from 'node:url'
import react from '@vitejs/plugin-react'
import { build } from 'vite'

export async function checkInbox(root) {
  const dir = mkdtempSync(join(tmpdir(), 'lc-inbox-'))
  try {
    const entry = join(root, 'scripts/inbox.fixture.jsx')
    const app = await build({
      root, envFile: false, configFile: false, publicDir: false, logLevel: 'error',
      define: { 'process.env.NODE_ENV': '"production"' },
      plugins: [react(), {
        name: 'synthetic-inbox',
        enforce: 'pre',
        load(id) {
          if (id.endsWith('/context/AppContext.jsx')) return 'export const useApp = () => window.fixture'
        },
      }],
      build: {
        write: false, lib: { entry, formats: ['iife'], name: 'InboxQA' },
        rollupOptions: { output: { inlineDynamicImports: true } },
      },
    })
    const files = [app].flat()[0].output
    writeFileSync(join(dir, 'inbox.js'), files.find(f => f.isEntry).code)
    writeFileSync(join(dir, 'app.css'), files.find(f => f.fileName.endsWith('.css')).source)
    writeFileSync(join(dir, 'case.html'), `<!doctype html><meta charset="utf-8">
      <meta http-equiv="Content-Security-Policy" content="connect-src 'none'; img-src data:; font-src 'none'">
      <link rel="stylesheet" href="app.css"><div id="app"></div><script src="inbox.js"></script>`)
    const page = join(dir, 'review.html')
    writeFileSync(page, `<!doctype html><body><script>
      const queue = [390, 1440].flatMap(w => ['light', 'dark'].flatMap(t => ['en', 'ar', 'es'].map(l => [w, t, l])))
      let frame
      function next() {
        if (!queue.length) return
        const spec = queue.shift()
        frame = document.createElement('iframe')
        frame.width = spec[0]
        frame.height = 850
        frame.src = 'case.html?' + spec.join(',')
        document.body.appendChild(frame)
      }
      addEventListener('message', e => {
        if (e.source !== frame.contentWindow || !/^QA-[A-Za-z0-9, -]+$/.test(e.data)) return
        document.body.appendChild(document.createTextNode(e.data + ' '))
        frame.remove()
        next()
      })
      next()
    </script></body>`)
    const result = execFileSync('google-chrome', [
      '--headless', '--no-first-run', '--disable-background-networking', '--disable-sync',
      '--host-resolver-rules=MAP * ~NOTFOUND', '--user-data-dir=' + join(dir, 'browser'),
      '--virtual-time-budget=90000', '--dump-dom', pathToFileURL(page).href,
    ], { timeout: 90000, encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] })
    const outcomes = result.match(/QA-(?:pass|fail)-[a-z0-9,-]+/gi) || []
    console.log('Inbox Chrome', outcomes.join(' '))
    assert.equal(new Set(outcomes.filter(x => x.startsWith('QA-pass-'))).size, 12)
    assert.equal(outcomes.length, 12)
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
}
