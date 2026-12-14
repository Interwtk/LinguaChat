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
const config = JSON.parse(staged('vercel.json'))
assert.deepEqual(config.git?.deploymentEnabled, { main: false, 'codex/security-boundaries-1': false }, 'keep the main deployment lock, including no matching positive wildcard')
assert.ok(!paths.includes('vercel.ts'), 'review conflicting deployment config')
const active = paths.filter(p => /^\.github\/workflows\/[^/]+\.ya?ml$/i.test(p))
for (const path of active) {
  assert.doesNotMatch(path, /claude/i)
  assert.doesNotMatch(staged(path), /anthropics\/|claude-code-action|gh workflow run|actions:\s*write|vercel\s+(deploy|--prod)/i)
}
console.log('check-publication: main auto-deploys disabled, %d active workflows, %d index paths checked', active.length, paths.length)
