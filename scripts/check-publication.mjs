#!/usr/bin/env node
// Run on staged files too. CI is a regression check, not a pre-push deployment brake.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
const cwd = fileURLToPath(new URL('..', import.meta.url))
const git = (...args) => execFileSync('git', args, { cwd, encoding: 'utf8' })
const paths = git('ls-files', '-z').split('\0').filter(Boolean)
const staged = path => git('show', ':' + path)
const privatePath = p => /(^|\/)(?:\.env(?:\..+)?|.*\.env|.*\.(?:zip|bundle|bak|pem|p12|pfx|sqlite3?|diff)|holdout[^/]*\.jsonl|[^/]*-holdout[^/]*\.jsonl)$/i.test(p)
  && !p.endsWith('.env.example')
for (const p of ['.env', 'dir/.env.local', 'backup.zip', 'raw.diff', 'x/auth.env', 'snapshot.bundle', 'x/es-blind-holdout-v2.jsonl']) assert.ok(privatePath(p))
assert.ok(!privatePath('app/.env.example'))
const refused = paths.filter(p => p === 't' || privatePath(p) || /(^|\/)(\.qa|node_modules|dist|\.venv)\//.test(p))
assert.deepEqual(refused, [], 'unexpected private or generated paths in index: ' + refused.join(', '))
// Inspect the index, including staged changes. Never echo a matched sample.
const personal = text =>
  /[A-Za-z]:[\\/]+Users[\\/]+(?!<|%|public[\\/]|runner[\\/]|usuario[\\/]|username[\\/])[\p{L}\d][^\n\\/]{0,65}[\\/]/iu.test(text) ||
  /\b[\w.%+-]+@(?!(?:example\.(?:com|org|net|test)|users\.noreply\.github\.com)\b|[\w.-]+\.(?:invalid|test)\b)[\w.-]+\.[a-z]{2,}\b/i.test(text)
assert.ok(personal('C:\\Users\\Synthetic Person\\file'))
assert.ok(personal('sample' + '@mail.example.org'))
assert.ok(!personal('C:/Users/<usuario>/file person@example.test'))
const reports = paths.filter(p => /^(?:docs\/(?:release|audits|project)\/.*|STATE|TASKS|ROADMAP|SECURITY)\.md$/i.test(p))
const problems = reports.filter(p => personal(staged(p)))
assert.equal(problems.length, 0, 'personal data patterns in reports, inspect privately')
console.log('check-publication: %d reports checked for profile paths and email addresses', reports.length)
// Regression guard for this reviewed inventory. This is not a SQL sandbox.
const sql = staged('docs/release/2026-11-supabase-inventory-readonly.sql').replace(/--[^\n]*/g, '').trim()
assert.match(sql, /^begin;\s*set transaction read only;[\s\S]*rollback;$/i)
assert.doesNotMatch(sql, /pg_get_(trigger|constraint|function)def|p\.prosrc\s+from|p\.proconfig\s+as settings|\bqual,\s*with_check/i)
assert.ok(sql.split(';').slice(2, -2).every(stmt => /^\s*select\s/i.test(stmt)))
const config = JSON.parse(staged('vercel.json'))
assert.deepEqual(config.git?.deploymentEnabled, { main: false, 'codex/security-boundaries-1': false }, 'keep the main deployment lock, including no matching positive wildcard')
assert.ok(!paths.includes('vercel.ts'), 'review conflicting deployment config')
const rules = source => Object.fromEntries(config.headers.find(row => row.source === source).headers.map(({ key, value }) => [key, value]))
const site = rules('/(.*)')
const csp = site['Content-Security-Policy'].split('; ')
for (const directive of ["script-src 'self'", "base-uri 'none'", "frame-ancestors 'none'", "object-src 'none'", "form-action 'self'"]) assert.ok(csp.includes(directive))
assert.equal(site['Referrer-Policy'], 'no-referrer')
assert.equal(site['X-Content-Type-Options'], 'nosniff')
assert.equal(site['Strict-Transport-Security'], 'max-age=31536000')
for (const path of ['/api/(.*)', '/', '/index.html']) assert.equal(rules(path)['Cache-Control'], 'private, no-store')
const active = paths.filter(p => /^\.github\/workflows\/[^/]+\.ya?ml$/i.test(p))
for (const path of active) {
  assert.doesNotMatch(path, /claude/i)
  assert.doesNotMatch(staged(path), /anthropics\/|claude-code-action|gh workflow run|actions:\s*write|vercel\s+(deploy|--prod)/i)
}
console.log('check-publication: main auto-deploys disabled, %d active workflows, %d index paths checked', active.length, paths.length)
