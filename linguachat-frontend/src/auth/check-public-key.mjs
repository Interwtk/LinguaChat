#!/usr/bin/env node
/*
 * check-public-key — the browser accepts either public Supabase key form and
 * refuses a secret one, whatever variable it was put in. No network.
 */
import assert from 'node:assert/strict'
import { readPublicAuthConfig } from './client.js'
import { validatePublicInputs, inspectAsset, publicBuildGuard } from './publicBuild.mjs'

let passed = 0
const check = (name, run) => { run(); passed++; console.log('  ok  ' + name) }
const jwt = (role) => `h.${Buffer.from(JSON.stringify({ role })).toString('base64url')}.s`
const config = (key) => readPublicAuthConfig({ VITE_SUPABASE_URL: 'https://auth.example.test', VITE_SUPABASE_ANON_KEY: key })

check('a legacy anon key is accepted', () => assert.equal(config(jwt('anon')).anonKey, jwt('anon')))
check('a publishable key is accepted in the same variable', () => assert.equal(config('sb_publishable_example').anonKey, 'sb_publishable_example'))
check('a secret key is refused', () => assert.throws(() => config('sb_secret_example'), /secret key/))
check('a service role JWT is refused', () => assert.throws(() => config(jwt(['service', 'role'].join('_'))), /secret key/))
check('an authenticated user token is not a project key', () => assert.throws(() => config(jwt('authenticated')), /secret key/))
check('only declared public inputs and public project keys can enter a build', () => {
  const config = { VITE_API_URL: '/api', VITE_SUPABASE_ANON_KEY: jwt('anon') }
  validatePublicInputs(config)
  validatePublicInputs({ ...config, VITE_SUPABASE_ANON_KEY: 'sb_publishable_example' })
  for (const input of [
    { VITE_OPENAI_API_KEY: 'fixture' }, { VITE_UNKNOWN: 'fixture' },
    { VITE_API_URL: 'https://other.invalid' }, { VITE_API_URL: '//other.invalid/api' },
    { VITE_SUPABASE_ANON_KEY: 'sb_secret_fixture' }, { VITE_SUPABASE_ANON_KEY: jwt('authenticated') },
    { VITE_SUPABASE_ANON_KEY: 'unknown-format' }, { VITE_SUPABASE_URL: 'https://example.invalid' },
    { VITE_PRIVACY_CONTACT_EMAIL: 'sb_secret_fixture' },
  ]) assert.throws(() => validatePublicInputs(input), /Unsafe browser/)
})
check('build policy only adds the validated project origin', () => {
  const guard = publicBuildGuard()
  const origin = 'https://' + 'z'.repeat(20) + '.supabase.co'
  for (const url of ['', origin + '/']) {
    guard.configResolved({ env: { VITE_SUPABASE_URL: url }, command: 'build', build: {} })
    assert.equal(guard.transformIndexHtml()[0].attrs.content, "connect-src 'self'" + (url ? ' ' + origin : ''))
  }
})
check('reject secret canaries without printing values or permitting public maps', () => {
  const sample = 'sk-' + 'z'.repeat(28)
  for (const file of ['index.html', 'chunk.js', 'main.css', 'app.json']) {
    assert.throws(() => inspectAsset(file, sample), e => e.message.includes('Unsafe') && !e.message.includes(sample))
  }
  assert.throws(() => inspectAsset('main.js.map', ''), /Unsafe browser/)
  assert.throws(() => inspectAsset('main.js', '//# sourceMappingURL=data:fixture'), /Unsafe browser/)
  inspectAsset('index.html', '<main></main>')
})
check('reject copied configuration files and server-only values regardless of prefix', () => {
  const marker = 'synthetic-private-marker-for-browser-ci'
  for (const path of ['.env', 'copy/.env.production', 'assets/config.pem', 'client.js.map.gz']) {
    assert.throws(() => inspectAsset(path, ''), /Unsafe browser/)
  }
  for (const path of ['index.html', 'assets/chunk.js', 'assets/site.css', 'data.json']) {
    assert.throws(() => inspectAsset(path, 'prefix' + marker, [marker]), e => e.message.includes('Unsafe') && !e.message.includes(marker))
  }
})
check('bundle scan catches encoded markers without including their values in errors', () => {
  const marker = 'synthetic-credential/?%:for-ci'
  const envKey = 'LC_TEST_ONLY_SIGNING_KEY'
  const before = process.env[envKey]
  try {
    process.env[envKey] = marker
    const guard = publicBuildGuard()
    for (const code of [marker, encodeURIComponent(marker), Buffer.from(marker).toString('base64url')]) {
      assert.throws(() => guard.generateBundle({}, { 'app.js': { type: 'chunk', code } }),
        e => e.message.includes('Unsafe') && !e.message.includes(code))
    }
  } finally {
    if (before === undefined) delete process.env[envKey]
    else process.env[envKey] = before
  }
})
console.log(`check-public-key: ${passed} passed, 0 failed`)
