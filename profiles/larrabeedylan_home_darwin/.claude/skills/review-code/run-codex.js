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
const KEY = 'CODEX_API_KEY'
const SCRIPTS = path.join(__dirname, '..', '..', 'scripts')
const TOKEN_READER = path.join(SCRIPTS, 'forge-token.py')
const SKILL_ENV = path.join(SCRIPTS, 'skill-env.sh')
const TIERS = ['opus', 'sonnet']
const MODEL_REFUSED = /model.*(not supported|does not exist|not have access)/i

const children = new Set()
let lastFailure = ''

class ModelRefused extends Error {}

function stop(status, message) {
  for (const child of children) child.kill()
  console.error(`run-codex: ${message}`)
  process.exit(status)
}

function readTier(tier) {
  const setting = `review_codex_${tier}`
  const value = spawnSync(SKILL_ENV, ['get', setting], { encoding: 'utf8' }).stdout || ''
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

function readTiers(env) {
  const tiers = Object.fromEntries(TIERS.map((tier) => [tier, readTier(tier)]))
  const catalog = spawnSync('codex', ['debug', 'models'], { env, encoding: 'utf8', maxBuffer: Infinity })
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

function runCodex(runDir, env, tier, prompt, schema) {
  const dir = fs.mkdtempSync(path.join(runDir, 'agent-'))
  const work = path.join(dir, 'work')
  const schemaFile = path.join(dir, 'schema.json')
  const answerFile = path.join(dir, 'answer.json')
  const errorFile = path.join(dir, 'stderr.log')
  fs.mkdirSync(work)
  fs.writeFileSync(schemaFile, JSON.stringify(schema))
  const errors = fs.openSync(errorFile, 'w')

  return new Promise((resolve, reject) => {
    const child = spawn('codex', [
      'exec', '-', '--ephemeral', '--skip-git-repo-check', '--color', 'never',
      '-m', tier.model, '--effort', tier.effort,
      '-s', 'workspace-write', '-C', work, '--output-schema', schemaFile, '-o', answerFile,
    ], { env, stdio: ['pipe', 'ignore', errors], timeout: AGENT_TIMEOUT_MS })
    fs.closeSync(errors)
    children.add(child)
    child.stdin.on('error', () => {})
    child.stdin.end(prompt)
    child.on('error', reject)
    child.on('close', (code, signal) => {
      children.delete(child)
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
  })
}

async function review(runDir, values, env) {
  const tiers = readTiers(env)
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
    diff: fs.readFileSync(path.join(runDir, 'diff.txt'), 'utf8'),
    files: fs.readFileSync(path.join(runDir, 'files.txt'), 'utf8'),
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
    stop(USAGE, 'usage: run-codex.js check | run-codex.js <run dir> --repo-root <path> --default-branch <name> [--scale 1|2|3] [--label <text>]')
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
  const result = await review(runDir, values, codexEnv())
  fs.writeFileSync(resultFile, JSON.stringify({ provider: 'codex', ...result }, null, 2))
  console.log(`codex review finished: ${result.confirmed.length} confirmed, ${result.failedLenses.length} failed lens(es)\nresult: ${resultFile}`)
}

for (const signal of ['SIGTERM', 'SIGINT']) {
  process.on(signal, () => stop(NOTHING_REVIEWED, `stopped by ${signal}`))
}

main().catch((error) => {
  if (error instanceof ModelRefused) stop(UNAVAILABLE, error.message)
  stop(NOTHING_REVIEWED, lastFailure ? `${error.message}. Last failure: ${lastFailure}` : error.message)
})
