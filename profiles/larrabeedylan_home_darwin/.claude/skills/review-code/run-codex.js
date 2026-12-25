#!/usr/bin/env node
'use strict'

const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { spawn, spawnSync } = require('node:child_process')
const { createHash } = require('node:crypto')
const { isDeepStrictEqual, parseArgs } = require('node:util')

const CONCURRENCY = 6
const AGENT_TIMEOUT_MS = 20 * 60 * 1000
const PROBE_TIMEOUT_MS = 60 * 1000
const KILL_AFTER_SECONDS = 10
const NOTHING_REVIEWED = 1
const USAGE = 2
const UNAVAILABLE = 3
const INCOMPLETE = 4
const LIMIT = 5
const KEY = 'CODEX_API_KEY'
const SCRIPTS = path.join(__dirname, '..', '..', 'scripts')
const TOKEN_READER = path.join(SCRIPTS, 'forge-token.py')
const SKILL_ENV = path.join(SCRIPTS, 'skill-env.sh')
const TIERS = ['opus', 'sonnet']
const OPENAI = ['-c', 'model_provider="openai"']
const ONLY_OPENAI = [...OPENAI, '-c', 'openai_base_url=""', '-c', 'chatgpt_base_url="https://chatgpt.com/backend-api/"']
const PROFILE = 'demeter_review'
const TOOLS_IN_HOME = ['.local/bin', '.local/share/mise/installs', '.local/share/uv/python', '.local/share/uv/tools',
  '.nvm', '.pyenv', '.rustup', '.cargo/bin', '.cargo/registry', 'go/bin', 'go/pkg']
const temporary = []
const SCRATCH = temporaryDir(path.join(os.tmpdir(), 'run-codex-'))
const MODEL_REFUSED = /model.*(not supported|does not exist|not have access)/i
const LIMIT_REACHED = /usage limit|out of credits|spend cap|quota exceeded\. check your plan/i
const SHIMS = path.join(process.env.MISE_DATA_DIR || path.join(os.homedir(), '.local/share/mise'), 'shims')
process.env.PATH = [process.env.PATH, SHIMS].filter(Boolean).join(path.delimiter)

const children = new Set()
let lastFailure = ''
let journal = () => {}
let continuation = ''
let settleRun = () => {}

class ModelRefused extends Error {}
class LimitReached extends Error {}

function killGroup(child) {
  try {
    process.kill(-child.pid)
  } catch {
    return
  }
  spawn('/bin/sh', ['-c', `sleep ${KILL_AFTER_SECONDS}; kill -KILL -${child.pid} 2>/dev/null`], { detached: true, stdio: 'ignore' }).unref()
}

function stop(status, message) {
  for (const child of children) killGroup(child)
  console.error(`run-codex: ${message}${status === USAGE ? '' : continuation}`)
  process.exit(status)
}

function temporaryDir(prefix) {
  const dir = fs.realpathSync(fs.mkdtempSync(prefix))
  temporary.push(dir)
  return dir
}

function writeNew(file, text) {
  fs.rmSync(file, { force: true })
  fs.writeFileSync(file, text, { flag: 'wx' })
}

const utf8 = (text) => Buffer.from(text, 'latin1').toString()

function git(repoRoot, args, env = process.env, input = '') {
  const settings = ['core.quotePath=false', 'core.splitIndex=false', 'core.fsmonitor=false', 'status.showUntrackedFiles=all'].flatMap((setting) => ['-c', setting])
  const done = spawnSync('git', ['--no-optional-locks', '-C', repoRoot, ...settings, ...args], { env, input: Buffer.from(input, 'latin1'), encoding: 'latin1', maxBuffer: Infinity })
  if (done.status !== 0) stop(USAGE, `git ${args[0]} failed in ${repoRoot}: ${(done.stderr || String(done.error)).trim()}`)
  return done.stdout
}

function gitPath(repoRoot, ...args) {
  return path.resolve(repoRoot, utf8(git(repoRoot, ['rev-parse', ...args])).replace(/\n$/, ''))
}

function standing(repoRoot, pushedOnly) {
  return {
    head: git(repoRoot, ['rev-parse', 'HEAD']).trim(),
    dirty: git(repoRoot, ['status', '--porcelain', '--untracked-files=all', `--ignore-submodules=${pushedOnly ? 'none' : 'untracked'}`]).trim(),
  }
}

function resolveBase(repoRoot, base) {
  const remote = `refs/remotes/origin/${base}`
  const known = spawnSync('git', ['-C', repoRoot, 'rev-parse', '--verify', '--quiet', `${remote}^{commit}`]).status === 0
  const compared = known && !/^HEAD($|[~^@])/.test(base) ? remote : base
  const unrelated = spawnSync('git', ['-C', repoRoot, 'merge-base', 'HEAD', compared]).status === 1
  const from = unrelated ? ['rev-parse', '--verify', `${compared}^{commit}`] : ['merge-base', 'HEAD', compared]
  return { base: compared, mergeBase: git(repoRoot, from).trim() }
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

function readChange(runDir, repoRoot, requestedBase, pushedOnly) {
  if (fs.realpathSync(gitPath(repoRoot, '--show-toplevel')) !== fs.realpathSync(repoRoot)) {
    stop(USAGE, `--repo-root must be the top of the checkout, not a directory inside it: ${repoRoot}`)
  }
  const before = standing(repoRoot, pushedOnly)
  const { head, dirty } = before
  if (pushedOnly && dirty) {
    stop(USAGE, `the review worktree is not clean, and reviewers would read these files as the author's work: ${repoRoot}\n${utf8(dirty)}\n` +
      'Move them out of it, then run the review again')
  }
  const { base, mergeBase } = resolveBase(repoRoot, requestedBase)
  const ownIndex = gitPath(repoRoot, '--git-path', 'index')
  const index = path.join(runDir, 'index')
  fs.rmSync(index, { force: true })
  if (fs.existsSync(ownIndex)) {
    const writtenAt = Math.floor(fs.statSync(ownIndex).mtimeMs / 1000)
    fs.copyFileSync(ownIndex, index)
    fs.utimesSync(index, writtenAt, writtenAt)
  }
  const objects = path.join(runDir, 'objects')
  fs.mkdirSync(objects, { recursive: true })
  const env = {
    ...process.env,
    GIT_INDEX_FILE: index,
    GIT_OBJECT_DIRECTORY: objects,
    GIT_ALTERNATE_OBJECT_DIRECTORIES: gitPath(repoRoot, '--git-path', 'objects'),
  }
  const untracked = git(repoRoot, ['ls-files', '--others', '--exclude-standard', '-z']).split('\0').filter(Boolean)
  const otherRepositories = untracked.filter((file) => file.endsWith('/'))
  const added = untracked.filter((file) => !file.endsWith('/'))
  if (added.length) {
    git(repoRoot, ['--literal-pathspecs', 'add', '--intent-to-add', '--pathspec-from-file=-', '--pathspec-file-nul'], env, added.join('\0'))
  }
  const steady = ['--no-color', '--no-ext-diff', '--no-textconv', '--no-relative', '--ignore-submodules=untracked',
    '--src-prefix=a/', '--dst-prefix=b/', '--submodule=short']
  const read = (shape) => git(repoRoot, ['diff', shape, ...steady, ...(pushedOnly ? [mergeBase, 'HEAD'] : [mergeBase]), '--'], env)
  const files = read('--name-status')
  if (!files.trim()) stop(USAGE, `nothing to review: no change since ${mergeBase}`)
  const whole = read('--unified=3')
  const { diff, copies } = collapse(whole)
  const unchanged = read('--unified=3') === whole && read('--name-status') === files && isDeepStrictEqual(standing(repoRoot, pushedOnly), before)
  if (!unchanged) stop(USAGE, 'the repository changed while its diff was read. Run the review again')
  const change = { diff: utf8(diff), files: utf8(files) }
  writeNew(path.join(runDir, 'diff.txt'), change.diff)
  writeNew(path.join(runDir, 'files.txt'), change.files)
  console.log([`reviewing ${files.trim().split('\n').length} changed file(s) since ${mergeBase}, base ${base}`,
    ...otherRepositories.map((dir) => `left out: ${utf8(dir)} is a git repository of its own`),
    ...copies.map((copy) => `collapsed: ${utf8(copy)}`)].join('\n'))
  return { ...change, against: { base, mergeBase, head, clean: !dirty } }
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

async function readTiers(env, repoRoot) {
  const tiers = Object.fromEntries(TIERS.map((tier) => [tier, readTier(tier, repoRoot)]))
  const catalog = await codex([...ONLY_OPENAI, 'debug', 'models'], env, PROBE_TIMEOUT_MS)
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

async function codexEnv(visible) {
  const env = { ...process.env }
  const succeeds = async (...args) => (await codex(args, env, PROBE_TIMEOUT_MS)).code === 0

  if (!await succeeds('--version')) {
    stop(UNAVAILABLE, 'codex is not installed or does not run. Install it with: mise install npm:@openai/codex')
  }
  if (await succeeds('login', 'status')) {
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
  const probe = temporaryDir(path.join(SCRATCH, 'probe-'))
  const unlisted = temporaryDir(path.join(os.homedir(), '.run-codex-'))
  const [shown, hidden] = [probe, unlisted].map((dir) => path.join(dir, 'file'))
  for (const file of [shown, hidden]) fs.writeFileSync(file, '')
  const hides = await succeeds('sandbox', ...ONLY_OPENAI, '-P', PROFILE, '-C', probe, ...permissions(probe, visible),
    '--', '/bin/sh', '-c', 'cat "$1" && ! cat "$2"', 'sh', shown, hidden)
  fs.rmSync(unlisted, { recursive: true })
  if (!hides) {
    stop(UNAVAILABLE, 'the codex sandbox does not start, or does not hide a file in your home folder. ' +
      'On Linux, install the bubblewrap package. Update codex with: mise upgrade npm:@openai/codex\n' +
      'See whether it starts with: codex sandbox -- true')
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

const inside = (child, parent) => `${child}/`.startsWith(`${parent}/`)

function hide(dir, visible) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const file = path.join(dir, entry.name)
    if (entry.isSymbolicLink() || visible.includes(file)) return []
    return visible.some((kept) => inside(kept, file)) ? hide(file, visible) : [file]
  })
}

function readable(home, kept) {
  if (process.platform !== 'darwin') return [[':root', 'read'], ...hide(home, kept).map((file) => [file, 'deny'])]
  const system = fs.readdirSync('/', { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && !entry.name.startsWith('.') && !inside(home, `/${entry.name}`))
    .map((entry) => `/${entry.name}`)
  return [':minimal', ...system, ...kept].map((place) => [place, 'read'])
}

function permissions(work, visible) {
  const home = fs.realpathSync(os.homedir())
  const kept = [work, ...visible, ...TOOLS_IN_HOME.map((dir) => path.join(home, dir))]
  const login = [process.env.CODEX_HOME].filter(Boolean).map((dir) => [fs.realpathSync(dir), 'deny'])
  const rules = [...new Map([...readable(home, kept), ...login, [work, 'write']])]
    .map(([place, access]) => `${JSON.stringify(place)}="${access}"`)
  return ['-c', `permissions.${PROFILE}={filesystem={${rules.join(',')}},network={enabled=false}}`]
}

function isolation(work, visible) {
  const temp = `TMPDIR=${JSON.stringify(work)},TMPPREFIX=${JSON.stringify(path.join(work, 'zsh'))}`
  return [
    '--ignore-user-config', '--ignore-rules', ...OPENAI,
    '-c', 'approval_policy="never"',
    '-c', 'allow_login_shell=false',
    '-c', 'include_permissions_instructions=false',
    '-c', 'include_environment_context=false',
    '-c', `default_permissions="${PROFILE}"`,
    ...permissions(work, visible),
    '-c', `shell_environment_policy={inherit="core",set={${temp},GIT_CONFIG_GLOBAL="/dev/null"}}`,
  ]
}

function codex(args, env, timeout, input = '', onLine = () => {}) {
  const child = spawn('codex', args, { env, detached: true })
  const timer = setTimeout(() => killGroup(child), timeout)
  const printed = { stdout: '', stderr: '' }
  let unfinished = ''
  children.add(child)
  for (const stream of ['stdout', 'stderr']) child[stream].setEncoding('utf8').on('data', (text) => { printed[stream] += text })
  child.stdout.on('data', (text) => {
    const lines = (unfinished + text).split('\n')
    unfinished = lines.pop()
    lines.forEach(onLine)
  })
  child.stdin.on('error', () => {})
  child.stdin.end(input)
  return new Promise((resolve) => {
    child.on('error', (error) => resolve({ ...printed, stderr: error.message }))
    child.on('close', (code, signal) => resolve({ ...printed, code, signal }))
  }).finally(() => {
    clearTimeout(timer)
    children.delete(child)
  })
}

function failureIn(line) {
  try {
    const event = JSON.parse(line)
    return event.type === 'turn.failed' ? event.error.message.replace(/\s+/g, ' ').trim() : ''
  } catch {
    return ''
  }
}

async function runCodex(dir, visible, env, tier, prompt, schema, log) {
  const work = fs.mkdtempSync(path.join(SCRATCH, 'work-'))
  const schemaFile = path.join(dir, 'schema.json')
  const answerFile = path.join(dir, 'answer.json')
  const eventsFile = path.join(dir, 'events.jsonl')
  const withoutKey = (text) => text.replaceAll(env[KEY] || KEY, KEY)
  let reason = ''
  let unsaved = ''
  const saveEvent = (event) => {
    try {
      fs.appendFileSync(eventsFile, `${event}\n`)
    } catch (error) {
      unsaved ||= error.message
    }
  }
  fs.writeFileSync(schemaFile, JSON.stringify(schema))
  saveEvent(withoutKey(JSON.stringify({ type: 'prompt', text: prompt })))
  const { code, signal, stderr } = await codex([
    'exec', '-', '--json', '--ephemeral', '--skip-git-repo-check', '--color', 'never',
    '-m', tier.model, '--effort', tier.effort, ...isolation(work, visible),
    '-C', work, '--output-schema', schemaFile, '-o', answerFile,
  ], env, AGENT_TIMEOUT_MS, prompt, (line) => {
    const event = withoutKey(line)
    reason = failureIn(event) || reason
    saveEvent(event)
  })
  if (unsaved) log(`some events of this reviewer were not saved, so Agent Watch does not show them: ${unsaved}`)
  const errors = withoutKey(stderr)
  fs.writeFileSync(path.join(dir, 'stderr.log'), errors)
  if (code === 0) return JSON.parse(fs.readFileSync(answerFile, 'utf8'))
  reason ||= errors.trim().split('\n').pop()
  if (LIMIT_REACHED.test(reason)) throw new LimitReached(reason)
  if (MODEL_REFUSED.test(reason)) throw new ModelRefused(`${refusal(tier)}. Codex said: ${reason}`)
  throw new Error(`codex ended with ${code ?? signal}: ${reason}`)
}

function recordRun(runDir) {
  const file = path.join(runDir, 'run.json')
  const earlier = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {}
  const sessionId = process.env.CLAUDE_CODE_SESSION_ID || earlier.sessionId
  const run = { runId: path.basename(runDir), sessionId, pid: process.pid, status: 'running', logs: [], workflowProgress: [] }
  const save = () => {
    const { meta, ...record } = run
    writeNew(`${file}.part`, JSON.stringify({ ...record, workflowName: `${meta.name} · codex`, phases: meta.phases }))
    fs.renameSync(`${file}.part`, file)
  }
  settleRun = (status) => {
    if (!run.meta || run.status !== 'running') return
    run.status = status
    save()
  }
  return { run, save }
}

function openJournal(runDir, resuming) {
  const file = path.join(runDir, 'journal.jsonl')
  const finished = new Map()
  if (resuming && fs.existsSync(file)) {
    for (const line of fs.readFileSync(file, 'utf8').split('\n')) {
      try {
        const entry = JSON.parse(line)
        if (entry.type === 'result') finished.set(entry.key, entry)
      } catch {}
    }
  } else {
    writeNew(file, '')
  }
  journal = (entry) => fs.appendFileSync(file, `${JSON.stringify(entry)}\n`)
  if (resuming) journal({ type: 'resumed' })
  continuation = `\nContinue this review with: ${process.argv[1]} resume '${runDir}'\n` +
    'It keeps every reviewer that finished on the same code, and runs the rest'
  return finished
}

async function review(runDir, values, change, visible, env, finished) {
  const tiers = await readTiers(env, values['repo-root'])
  const { run, save } = recordRun(runDir)
  const log = (line) => fs.appendFileSync(path.join(runDir, 'progress.log'), `${line}\n`)
  const limited = limiter(CONCURRENCY)
  const reviewers = { replayed: 0, ran: 0 }
  const agent = (prompt, { label, phase, schema, model }) => limited(async () => {
    const tier = tiers[model]
    if (!tier) throw new Error(`workflow.js asks for the tier ${model}, which has no Codex model`)
    const key = createHash('sha256').update(JSON.stringify([change.against, prompt, schema, tier.model, tier.effort])).digest('hex')
    const kept = finished.get(key)
    const agentId = kept ? kept.agentId : path.basename(fs.mkdtempSync(path.join(runDir, 'agent-'))).slice('agent-'.length)
    const row = { type: 'workflow_agent', agentId, label, phaseTitle: phase, model: tier.model, effort: tier.effort }
    run.workflowProgress.push(row)
    const mark = (state, line) => {
      row.state = state
      save()
      log(line)
    }
    if (kept) {
      reviewers.replayed += 1
      mark('done', `replayed ${label}`)
      return kept.result
    }
    reviewers.ran += 1
    journal({ type: 'started', agentId, key })
    mark('progress', `started ${label} on ${tier.model} (${tier.effort})`)
    try {
      const answer = await runCodex(path.join(runDir, `agent-${agentId}`), visible, env, tier, prompt, schema, (line) => log(`${label}: ${line}`))
      journal({ type: 'result', agentId, key, result: answer })
      mark('done', `done ${label}`)
      return answer
    } catch (error) {
      journal({ type: 'failed', agentId, key })
      mark('error', `FAILED ${label}: ${error.message}`)
      if (error instanceof ModelRefused || error instanceof LimitReached) throw error
      lastFailure = error.message
      return null
    }
  })
  const parallel = (thunks) => Promise.all(thunks.map((thunk) => thunk()))
  const logOfScript = (line) => {
    run.logs.push(line)
    save()
    log(line)
  }
  const args = {
    diff: change.diff,
    files: change.files,
    repoRoot: values['repo-root'],
    defaultBranch: values['default-branch'],
    scale: Number(values.scale),
    changeLabel: values.branch && `incoming changes on branch ${values.branch}`,
  }
  const AsyncFunction = (async () => {}).constructor
  const script = fs.readFileSync(path.join(__dirname, 'workflow.js'), 'utf8')
    .replace('export const meta =', 'const meta = run.meta =')
  const result = await new AsyncFunction('agent', 'parallel', 'log', 'args', 'run', script)(agent, parallel, logOfScript, args, run)
  return { result, reviewers }
}

function parse() {
  try {
    return parseArgs({
      allowPositionals: true,
      options: {
        'repo-root': { type: 'string' },
        'default-branch': { type: 'string' },
        base: { type: 'string' },
        scale: { type: 'string' },
        branch: { type: 'string' },
      },
    })
  } catch (error) {
    return stop(USAGE, error.message)
  }
}

function stillReviews(pid, runDir) {
  const { stdout } = spawnSync('/bin/ps', ['-ww', '-o', 'command=', '-p', String(pid)], { encoding: 'utf8' })
  return Boolean(stdout) && stdout.includes(path.basename(runDir))
}

function savedArguments(runDir, given) {
  if (Object.keys(given).length) stop(USAGE, 'resume takes only the run dir. The review continues with the arguments it started with')
  const file = path.join(runDir, 'arguments.json')
  if (!fs.existsSync(file)) stop(USAGE, `there is no review to continue in ${runDir}`)
  const { pid, ...values } = JSON.parse(fs.readFileSync(file, 'utf8'))
  if (pid && stillReviews(pid, runDir)) {
    stop(USAGE, `this review is still running, as process ${pid}. Let it finish, or stop it with: kill ${pid}`)
  }
  return values
}

async function main() {
  const { values: given, positionals } = parse()
  if (positionals.length === 1 && positionals[0] === 'check') {
    const tiers = await readTiers(await codexEnv([]))
    console.log(`codex is ready: ${TIERS.map((tier) => `${tiers[tier].model} (${tiers[tier].effort}) for ${tier} agents`).join(', ')}`)
    return
  }
  const resuming = positionals.length === 2 && positionals[0] === 'resume'
  if (resuming) positionals.shift()
  const values = resuming ? savedArguments(positionals[0], given) : { scale: '1', ...given }
  if (positionals.length !== 1 || !values['repo-root'] || !values['default-branch'] || !['1', '2', '3'].includes(values.scale)) {
    stop(USAGE, 'usage: run-codex.js check | run-codex.js resume <run dir> | run-codex.js <run dir> --repo-root <path> --default-branch <name> [--base <ref>] [--scale 1|2|3] [--branch <name of the incoming branch checked out there>]')
  }
  for (const [name, dir] of [['the run dir', positionals[0]], ['--repo-root', values['repo-root']]]) {
    if (!path.isAbsolute(dir) || !fs.existsSync(dir)) stop(USAGE, `${name} must be an absolute path that exists: ${dir}`)
  }
  const runDir = fs.realpathSync(positionals[0])
  const repoRoot = fs.realpathSync(values['repo-root'])
  const home = fs.realpathSync(os.homedir())
  if (inside(home, repoRoot)) {
    stop(USAGE, `the repository under review holds your home directory, so its credentials cannot be hidden from reviewers: ${repoRoot}`)
  }
  if (inside(runDir, repoRoot)) stop(USAGE, `the run dir is inside the repository under review: ${runDir}`)
  if (!inside(runDir, home)) {
    stop(USAGE, `the run dir is outside your home folder, where the reviewers of any repository can read it: ${runDir}\n` +
      'Create one with: mkdir -p ~/.claude/review-runs && mktemp -d ~/.claude/review-runs/wf_codex-XXXXXX')
  }
  writeNew(path.join(runDir, 'arguments.json'), JSON.stringify({ ...values, pid: process.pid }))
  const finished = openJournal(runDir, resuming)
  const resultFile = path.join(runDir, 'result.json')
  fs.rmSync(resultFile, { force: true })
  if (!resuming) fs.rmSync(path.join(runDir, 'run.json'), { force: true })
  const change = readChange(runDir, values['repo-root'], values.base || values['default-branch'], Boolean(values.branch))
  const visible = [repoRoot, fs.realpathSync(gitPath(repoRoot, '--git-common-dir'))]
  const { result, reviewers } = await review(runDir, values, change, visible, await codexEnv(visible), finished)
  writeNew(resultFile, JSON.stringify({ provider: 'codex', ...change.against, ...result }, null, 2))
  if (!result.complete) {
    if (result.shortVotes) {
      continuation = '\nStart this review again in a new run dir. A finished reviewer left out a claim, and a resume would keep that answer'
    }
    stop(INCOMPLETE, 'the review is INCOMPLETE and does not count as a review.\n' +
      `failed lenses: ${result.failedLenses.join(', ') || 'none'}\n` +
      `locations the votes did not settle: ${result.unverified.join(', ') || 'none'}\n` +
      `skeptics that died: ${result.lostSkeptics}, claims short of a verdict: ${result.shortVotes}\n` +
      `last failure: ${lastFailure || 'none'}\npartial result: ${resultFile}`)
  }
  settleRun('completed')
  console.log(`codex review finished: ${result.confirmed.length} confirmed, scale ${result.scale}, ` +
    `${reviewers.ran} reviewers ran and ${reviewers.replayed} were kept from before\nresult: ${resultFile}`)
}

process.on('exit', (code) => {
  for (const record of [() => settleRun('failed'), () => journal({ type: 'ended', code })]) {
    try {
      record()
    } catch {}
  }
  for (const dir of temporary) {
    try {
      fs.rmSync(dir, { recursive: true, force: true })
    } catch {}
  }
})

for (const signal of ['SIGTERM', 'SIGINT', 'SIGHUP']) {
  process.on(signal, () => stop(NOTHING_REVIEWED, `stopped by ${signal}`))
}

main().catch((error) => {
  if (error instanceof ModelRefused) stop(UNAVAILABLE, error.message)
  if (error instanceof LimitReached) stop(LIMIT, `codex reached a usage limit, so the review stopped: ${error.message}`)
  stop(NOTHING_REVIEWED, lastFailure ? `${error.message}. Last failure: ${lastFailure}` : error.message)
})
