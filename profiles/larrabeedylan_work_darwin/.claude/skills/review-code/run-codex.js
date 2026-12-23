#!/usr/bin/env node
'use strict'

const fs = require('node:fs')
const path = require('node:path')
const { spawn, spawnSync } = require('node:child_process')
const { parseArgs } = require('node:util')

const CONCURRENCY = 6
const AGENT_TIMEOUT_MS = 20 * 60 * 1000
const NOTHING_REVIEWED = 1
const USAGE = 2
const UNAVAILABLE = 3
const INCOMPLETE = 4
const KEY = 'CODEX_API_KEY'
const SCRIPTS = path.join(__dirname, '..', '..', 'scripts')
const TOKEN_READER = path.join(SCRIPTS, 'forge-token.py')
const SKILL_ENV = path.join(SCRIPTS, 'skill-env.sh')
const TIERS = ['opus', 'sonnet']
const OPENAI = ['-c', 'model_provider="openai"']
const MODEL_REFUSED = /model.*(not supported|does not exist|not have access)/i

const children = new Set()
let lastFailure = ''

class ModelRefused extends Error {}

function killGroup(child) {
  try {
    process.kill(-child.pid)
  } catch {}
}

function stop(status, message) {
  for (const child of children) killGroup(child)
  console.error(`run-codex: ${message}`)
  process.exit(status)
}

function writeNew(file, text) {
  fs.rmSync(file, { force: true })
  fs.writeFileSync(file, text, { flag: 'wx' })
}

function git(repoRoot, args, env = process.env, input = '') {
  const done = spawnSync('git', ['--no-optional-locks', '-C', repoRoot, '-c', 'core.quotePath=false', ...args], { env, input: Buffer.from(input, 'latin1'), encoding: 'latin1', maxBuffer: Infinity })
  if (done.status !== 0) stop(USAGE, `git ${args[0]} failed in ${repoRoot}: ${(done.stderr || String(done.error)).trim()}`)
  return done.stdout
}

function resolveBase(repoRoot, base) {
  const remote = `refs/remotes/origin/${base}`
  const known = spawnSync('git', ['-C', repoRoot, 'show-ref', '--verify', '--quiet', remote]).status === 0
  const compared = known && base !== 'HEAD' ? remote : base
  return { base: compared, mergeBase: git(repoRoot, ['merge-base', 'HEAD', compared]).trim() }
}

function collapse(diff) {
  const shown = new Map()
  const copies = []
  const sections = `\n${diff.replace(/\n$/, '')}`.split('\ndiff --git ').slice(1).map((section) => {
    const start = section.indexOf('\n@@ ')
    if (start < 0) return section
    const [head, hunks] = [section.slice(0, start), section.slice(start)]
    const [, before, after] = head.match(/\n--- (.+)\n\+\+\+ (.+)$/)
    const name = (after === '/dev/null' ? before : after).replace(/\t$/, '').replace(/^("?)[ab]\//, '$1')
    if (!shown.has(hunks)) {
      shown.set(hunks, name)
      return section
    }
    copies.push(`${name} has the same hunks as ${shown.get(hunks)}`)
    return `${head}\n[IDENTICAL COPY: ${copies.at(-1)}]`
  })
  return { diff: sections.map((section) => `diff --git ${section}\n`).join(''), copies }
}

function readChange(runDir, repoRoot, requestedBase) {
  if (fs.realpathSync(git(repoRoot, ['rev-parse', '--show-toplevel']).trim()) !== fs.realpathSync(repoRoot)) {
    stop(USAGE, `--repo-root must be the top of the checkout, not a directory inside it: ${repoRoot}`)
  }
  const { base, mergeBase } = resolveBase(repoRoot, requestedBase)
  const ownIndex = path.resolve(repoRoot, git(repoRoot, ['rev-parse', '--git-path', 'index']).trim())
  const index = path.join(runDir, 'index')
  const writtenAt = Math.floor(fs.statSync(ownIndex).mtimeMs / 1000)
  fs.copyFileSync(ownIndex, index)
  fs.utimesSync(index, writtenAt, writtenAt)
  const env = { ...process.env, GIT_INDEX_FILE: index }
  const untracked = git(repoRoot, ['ls-files', '--others', '--exclude-standard', '-z']).split('\0').filter(Boolean)
  const otherRepositories = untracked.filter((file) => file.endsWith('/'))
  const added = untracked.filter((file) => !file.endsWith('/'))
  if (added.length) {
    git(repoRoot, ['--literal-pathspecs', 'add', '--intent-to-add', '--pathspec-from-file=-', '--pathspec-file-nul'], env, added.join('\0'))
  }
  const files = git(repoRoot, ['diff', '--name-status', '--no-relative', mergeBase, '--'], env)
  if (!files.trim()) stop(USAGE, `nothing to review: no change since ${mergeBase}`)
  const { diff, copies } = collapse(git(repoRoot, [
    'diff', '--no-color', '--no-ext-diff', '--no-textconv', '--no-relative', '--unified=3',
    '--src-prefix=a/', '--dst-prefix=b/', mergeBase, '--',
  ], env))
  const utf8 = (text) => Buffer.from(text, 'latin1').toString()
  const change = { diff: utf8(diff), files: utf8(files) }
  writeNew(path.join(runDir, 'diff.txt'), change.diff)
  writeNew(path.join(runDir, 'files.txt'), change.files)
  console.log([`reviewing ${files.trim().split('\n').length} changed file(s) since ${mergeBase}`,
    ...otherRepositories.map((dir) => `left out: ${utf8(dir)} is a git repository of its own`),
    ...copies.map((copy) => `collapsed: ${utf8(copy)}`)].join('\n'))
  return {
    ...change,
    against: {
      base, mergeBase, head: git(repoRoot, ['rev-parse', 'HEAD']).trim(),
      clean: !git(repoRoot, ['status', '--porcelain', '--untracked-files=all']).trim(),
    },
  }
}

function readTier(tier, repoRoot) {
  const setting = `review_codex_${tier}`
  const value = spawnSync(SKILL_ENV, ['get', setting], { cwd: repoRoot, encoding: 'utf8' }).stdout || ''
  const words = value.trim().split(/\s+/)
  if (words.length !== 2) {
    stop(UNAVAILABLE, `${setting} must be "<model> <effort>", not "${value.trim()}". Set it in ~/.claude/environment.json`)
  }
  return { setting, model: words[0], effort: words[1] }
}

function refusal({ setting, model }) {
  return `codex does not offer ${model} to this login. Log in with an account that has it, ` +
    `or set ${setting} to "<model> <effort>" in ~/.claude/environment.json`
}

function readTiers(env, repoRoot) {
  const tiers = Object.fromEntries(TIERS.map((tier) => [tier, readTier(tier, repoRoot)]))
  const catalog = spawnSync('codex', [...OPENAI, 'debug', 'models'], { env, encoding: 'utf8', maxBuffer: Infinity })
  let models
  try {
    models = JSON.parse(catalog.stdout).models
  } catch {}
  if (!Array.isArray(models)) return tiers
  for (const tier of Object.values(tiers)) {
    if (!models.some((model) => model.slug === tier.model)) {
      const listed = models.filter((model) => model.visibility === 'list').map((model) => model.slug)
      stop(UNAVAILABLE, `${refusal(tier)}. This login offers: ${listed.join(', ')}`)
    }
  }
  return tiers
}

function codexEnv() {
  const env = { ...process.env }
  const succeeds = (...args) => spawnSync('codex', args, { env, stdio: 'ignore' }).status === 0

  if (!succeeds('--version')) {
    stop(UNAVAILABLE, 'codex is not installed or does not run. Install it with: mise install npm:@openai/codex')
  }
  if (succeeds('login', 'status')) {
    delete env[KEY]
  } else if (!env[KEY]) {
    const key = spawnSync(TOKEN_READER, [KEY], { encoding: 'utf8' })
    if (key.status !== 0 || !key.stdout) {
      stop(UNAVAILABLE, `codex is not logged in, and ~/.secrets sets no usable ${KEY}. Log in with: codex login\n` +
        'On a machine with no browser: codex login --device-auth\n' +
        'Setup steps: the "Codex for review swarms" section of the Demeter README')
    }
    env[KEY] = key.stdout
  }
  if (!succeeds('sandbox', '--', 'true')) {
    stop(UNAVAILABLE, 'the codex sandbox does not start. On Linux, install the bubblewrap package. See why with: codex sandbox -- true')
  }
  return env
}

function limiter(slots) {
  const waiting = []
  return async (task) => {
    if (slots > 0) slots -= 1
    else await new Promise((resolve) => waiting.push(resolve))
    try {
      return await task()
    } finally {
      if (waiting.length) waiting.shift()()
      else slots += 1
    }
  }
}

function isolation(work) {
  const temp = `TMPDIR=${JSON.stringify(work)},TMPPREFIX=${JSON.stringify(path.join(work, 'zsh'))}`
  return [
    '--ignore-user-config', '--ignore-rules', ...OPENAI,
    '-c', 'approval_policy="never"',
    '-c', 'allow_login_shell=false',
    '-c', 'sandbox_workspace_write={exclude_slash_tmp=true,exclude_tmpdir_env_var=true,network_access=false,writable_roots=[]}',
    '-c', `shell_environment_policy={inherit="core",set={${temp}}}`,
  ]
}

function runCodex(runDir, env, tier, prompt, schema) {
  const dir = fs.mkdtempSync(path.join(runDir, 'agent-'))
  const work = path.join(dir, 'work')
  const schemaFile = path.join(dir, 'schema.json')
  const answerFile = path.join(dir, 'answer.json')
  const errorFile = path.join(dir, 'stderr.log')
  fs.mkdirSync(work)
  fs.writeFileSync(schemaFile, JSON.stringify(schema))
  const errors = fs.openSync(errorFile, 'w')
  const child = spawn('codex', [
    'exec', '-', '--ephemeral', '--skip-git-repo-check', '--color', 'never',
    '-m', tier.model, '--effort', tier.effort, ...isolation(work),
    '-s', 'workspace-write', '-C', work, '--output-schema', schemaFile, '-o', answerFile,
  ], { env, stdio: ['pipe', 'ignore', errors], detached: true })
  const timer = setTimeout(() => killGroup(child), AGENT_TIMEOUT_MS)
  fs.closeSync(errors)
  children.add(child)
  child.stdin.on('error', () => {})
  child.stdin.end(prompt)

  return new Promise((resolve, reject) => {
    child.on('error', reject)
    child.on('close', (code, signal) => {
      if (code !== 0) {
        const lastLine = fs.readFileSync(errorFile, 'utf8').trim().split('\n').pop().replaceAll(env[KEY] || KEY, KEY)
        reject(MODEL_REFUSED.test(lastLine)
          ? new ModelRefused(`${refusal(tier)}. Codex said: ${lastLine}`)
          : new Error(`codex ended with ${code ?? signal}: ${lastLine}`))
        return
      }
      try {
        resolve(JSON.parse(fs.readFileSync(answerFile, 'utf8')))
      } catch (error) {
        reject(error)
      }
    })
  }).finally(() => {
    clearTimeout(timer)
    children.delete(child)
  })
}

async function review(runDir, values, change, env) {
  const tiers = readTiers(env, values['repo-root'])
  const log = (line) => fs.appendFileSync(path.join(runDir, 'progress.log'), `${line}\n`)
  const limited = limiter(CONCURRENCY)
  const agent = (prompt, { label, schema, model }) => limited(async () => {
    const tier = tiers[model]
    if (!tier) throw new Error(`workflow.js asks for the tier ${model}, which has no Codex model`)
    log(`started ${label} on ${tier.model} (${tier.effort})`)
    try {
      const answer = await runCodex(runDir, env, tier, prompt, schema)
      log(`done ${label}`)
      return answer
    } catch (error) {
      if (error instanceof ModelRefused) throw error
      lastFailure = error.message
      log(`FAILED ${label}: ${error.message}`)
      return null
    }
  })
  const parallel = (thunks) => Promise.all(thunks.map((thunk) => thunk()))
  const args = {
    diff: change.diff,
    files: change.files,
    repoRoot: values['repo-root'],
    defaultBranch: values['default-branch'],
    scale: Number(values.scale),
    changeLabel: values.label,
  }
  const AsyncFunction = (async () => {}).constructor
  const script = fs.readFileSync(path.join(__dirname, 'workflow.js'), 'utf8')
    .replace('export const meta =', 'const meta =')
  return new AsyncFunction('agent', 'parallel', 'log', 'args', script)(agent, parallel, log, args)
}

function parse() {
  try {
    return parseArgs({
      allowPositionals: true,
      options: {
        'repo-root': { type: 'string' },
        'default-branch': { type: 'string' },
        base: { type: 'string' },
        scale: { type: 'string', default: '1' },
        label: { type: 'string' },
      },
    })
  } catch (error) {
    return stop(USAGE, error.message)
  }
}

async function main() {
  const { values, positionals } = parse()
  if (positionals.length === 1 && positionals[0] === 'check') {
    const tiers = readTiers(codexEnv())
    console.log(`codex is ready: ${TIERS.map((tier) => `${tiers[tier].model} (${tiers[tier].effort}) for ${tier} agents`).join(', ')}`)
    return
  }
  if (positionals.length !== 1 || !values['repo-root'] || !values['default-branch'] || !['1', '2', '3'].includes(values.scale)) {
    stop(USAGE, 'usage: run-codex.js check | run-codex.js <run dir> --repo-root <path> --default-branch <name> [--base <ref>] [--scale 1|2|3] [--label <text>]')
  }
  for (const [name, dir] of [['the run dir', positionals[0]], ['--repo-root', values['repo-root']]]) {
    if (!path.isAbsolute(dir) || !fs.existsSync(dir)) stop(USAGE, `${name} must be an absolute path that exists: ${dir}`)
  }
  const runDir = fs.realpathSync(positionals[0])
  if (`${runDir}/`.startsWith(`${fs.realpathSync(values['repo-root'])}/`)) {
    stop(USAGE, `the run dir is inside the repository under review: ${runDir}`)
  }
  const resultFile = path.join(runDir, 'result.json')
  fs.rmSync(resultFile, { force: true })
  const change = readChange(runDir, values['repo-root'], values.base || values['default-branch'])
  const result = await review(runDir, values, change, codexEnv())
  writeNew(resultFile, JSON.stringify({ provider: 'codex', ...change.against, ...result }, null, 2))
  if (!result.complete) {
    stop(INCOMPLETE, 'the review is INCOMPLETE and does not count as a review. Run it again in full.\n' +
      `failed lenses: ${result.failedLenses.join(', ') || 'none'}\n` +
      `locations with no verdict: ${result.unverified.join(', ') || 'none'}\n` +
      `skeptics that died: ${result.lostSkeptics}\n` +
      `last failure: ${lastFailure || 'none'}\npartial result: ${resultFile}`)
  }
  console.log(`codex review finished: ${result.confirmed.length} confirmed, scale ${result.scale}\nresult: ${resultFile}`)
}

for (const signal of ['SIGTERM', 'SIGINT', 'SIGHUP']) {
  process.on(signal, () => stop(NOTHING_REVIEWED, `stopped by ${signal}`))
}

main().catch((error) => {
  if (error instanceof ModelRefused) stop(UNAVAILABLE, error.message)
  stop(NOTHING_REVIEWED, lastFailure ? `${error.message}. Last failure: ${lastFailure}` : error.message)
})
