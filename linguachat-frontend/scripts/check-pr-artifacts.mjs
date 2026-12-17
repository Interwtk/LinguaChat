// Bring the remaining public Cloud checks into the existing Linux PR job.
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

if (process.env.GITHUB_ACTIONS === 'true') {
  const cwd = fileURLToPath(new URL('../..', import.meta.url))
  for (const path of ['docs/auth-email/check-templates.mjs', 'scripts/product-guarantees.mjs']) {
    execFileSync(process.execPath, [path], { cwd, stdio: 'inherit' })
  }
  const check = (...args) => execFileSync('git', ['diff', '--check', ...args], { cwd, stdio: 'ignore' })
  check()
  check('--cached')
  if (process.env.GITHUB_EVENT_NAME === 'pull_request') check('HEAD^1', 'HEAD')
  console.log('PR artifacts and whitespace checks passed.')
}
