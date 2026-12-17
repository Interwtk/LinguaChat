// Node build tooling. Errors never include a value, path or environment dump.
import { Buffer } from 'node:buffer'
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const allowed = new Set([
  'VITE_API_URL', 'VITE_AUTH_SEND_TOKEN', 'VITE_PRIVACY_CONTACT_EMAIL',
  'VITE_SUPABASE_URL', 'VITE_SUPABASE_ANON_KEY', 'VITE_AUTH_REDIRECT_ORIGIN',
])
const unsafe = /\bsk-[\w-]{20,}|\bsb_secret_[\w-]+|\bgh[pousr]_[\w-]{30,}|\bgithub_pat_[\w-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-{5}/
const refuse = () => { throw new Error('Unsafe browser configuration or artifact. Review public inputs privately.') }

function publicProjectKey(value) {
  if (/^sb_publishable_[A-Za-z0-9_-]+$/.test(value)) return true
  const parts = value.split('.')
  if (parts.length !== 3 || !parts.every(x => /^[a-zA-Z0-9_-]+$/.test(x))) return false
  try {
    const claims = JSON.parse(Buffer.from(parts[1], 'base64url').toString())
    return claims?.role === 'anon' && !('sub' in claims) && !('session_id' in claims)
  } catch { return false }
}

export function validatePublicInputs(env, dev = false) {
  for (const [key, value] of Object.entries(env)) {
    if (!key.startsWith('VITE_')) continue
    if (!allowed.has(key) || typeof value !== 'string' || unsafe.test(value)) refuse()
    if (!value) continue
    if (key === 'VITE_API_URL' && value !== '/api' &&
      !(dev && env.VITE_AUTH_SEND_TOKEN !== 'true' && /^http:\/\/(127\.0\.0\.1|localhost):8000$/.test(value))) refuse()
    if (key === 'VITE_AUTH_SEND_TOKEN' && !['true', 'false'].includes(value)) refuse()
    if (key === 'VITE_SUPABASE_ANON_KEY' && !publicProjectKey(value)) refuse()
    if (key === 'VITE_SUPABASE_URL' && !/^https:\/\/[a-z0-9]{20}\.supabase\.co\/?$/.test(value)) refuse()
    if (key === 'VITE_AUTH_REDIRECT_ORIGIN' && !/^https:\/\/[a-z0-9.-]+\/?$/i.test(value)) refuse()
    if (key === 'VITE_PRIVACY_CONTACT_EMAIL' && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) refuse()
  }
}

export function inspectAsset(name, text) {
  if (/\.map$/i.test(name) || unsafe.test(text) || /sourceMappingURL=data:/i.test(text)) refuse()
  for (const [token] of text.matchAll(/\beyJ[\w-]{8,}\.eyJ[\w-]{8,}\.[\w-]+/g)) {
    if (!publicProjectKey(token)) refuse()
  }
}

function checkOutput(root) {
  for (const entry of readdirSync(root, { withFileTypes: true })) {
    const path = join(root, entry.name)
    if (entry.isSymbolicLink()) refuse()
    if (entry.isDirectory()) checkOutput(path)
    else if (entry.isFile()) inspectAsset(entry.name, readFileSync(path, 'utf8'))
  }
}

export function publicBuildGuard() {
  let output, connections
  return {
    name: 'linguachat-public-boundary',
    enforce: 'post',
    configResolved(config) {
      validatePublicInputs(config.env, config.command === 'serve')
      if (config.build.sourcemap) refuse()
      output = config.build.outDir
      if (config.command === 'build') {
        const url = config.env.VITE_SUPABASE_URL
        connections = "connect-src 'self'" + (url ? ' ' + new URL(url).origin : '')
      }
    },
    transformIndexHtml() {
      if (connections) return [{
        tag: 'meta', injectTo: 'head-prepend',
        attrs: { 'http-equiv': 'Content-Security-Policy', content: connections },
      }]
    },
    generateBundle(_, bundle) {
      for (const [name, file] of Object.entries(bundle)) {
        inspectAsset(name, file.type === 'chunk' ? file.code : Buffer.from(file.source).toString())
      }
    },
    writeBundle(options) {
      checkOutput(options.dir || output)
      console.log('Public build guard passed for emitted files and copied assets.')
    },
  }
}
