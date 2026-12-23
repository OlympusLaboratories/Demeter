import { execFile, spawn } from 'node:child_process';
import * as fs from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';
import { Mock, afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { codexEnv, logOut, loginChangedAt, parseLimits, readUsage } from './codex';
import { FakeCodex, NOW_SECONDS, Reply, answers, rateLimits } from './testing/fakeCodex';

vi.mock('node:child_process', () => ({ spawn: vi.fn(), execFile: vi.fn() }));
const spawnMock = spawn as unknown as Mock<
  (file: string, args: string[], options: { cwd: string; detached: boolean }) => FakeCodex
>;
const PLANTED_TOKEN = 'eyJ-planted.token_that-is-long-enough';

function codexAnswers(limits: Reply, model: string | null = null, pieces = 1): FakeCodex {
  const child = new FakeCodex(answers(limits, model), pieces);
  spawnMock.mockReturnValue(child);
  return child;
}

function refuses(message: string, code = -32603): void {
  codexAnswers({ error: { code, message } });
}

beforeEach(() => spawnMock.mockReset());
afterEach(() => vi.useRealTimers());

describe('readUsage', () => {
  it('asks Codex for the limits from the root folder and closes its input', async () => {
    const child = codexAnswers({ result: rateLimits() });
    const outcome = await readUsage();

    expect(spawnMock.mock.calls[0]!.slice(0, 2)).toEqual(['codex', ['app-server', '--disable', 'plugins']]);
    expect(spawnMock.mock.calls[0]![2].cwd).toBe(path.parse(os.homedir()).root);
    expect(child.asked.map((request) => request['method'])).toEqual([
      'initialize',
      'initialized',
      'account/rateLimits/read',
      'config/read',
      'model/list',
    ]);
    expect(child.stdin.writableEnded).toBe(true);
    expect(outcome).toMatchObject({
      kind: 'read',
      snapshot: {
        meters: [
          { id: 'session:5h', group: 'session', label: 'Codex 5h', percent: 32, resetsAt: (NOW_SECONDS + 4830) * 1000 },
          { id: 'weekly:7d', group: 'weekly', label: 'Codex 7d', percent: 53 },
        ],
      },
    });
  });

  it('puts together answers that arrive in pieces', async () => {
    codexAnswers({ result: rateLimits() }, null, 40);
    expect((await readUsage()).kind).toBe('read');
  });

  it.each([
    ['codex account authentication required to read rate limits', -32600, 'missing', true],
    ['chatgpt authentication required to read rate limits', -32600, 'missing', false],
    ['failed to fetch codex rate limits: 401 Unauthorized', -32603, 'missing', true],
  ])('turns "%s" into a login state', async (message, code, kind, signIn) => {
    refuses(message, code);
    expect(await readUsage()).toMatchObject({ kind, signIn });
  });

  it.each([
    ['failed to fetch codex rate limits: 429 Too Many Requests', 'Rate limited; backing off.'],
    ['error sending request\n for url', 'error sending request for url'],
    [`bad header: Bearer ${PLANTED_TOKEN}\n${PLANTED_TOKEN}`, 'bad header: Bearer … …'],
  ])('turns "%s" into a failure to try again later', async (message, notice) => {
    refuses(message);
    expect(await readUsage()).toEqual({ kind: 'failed', notice });
  });

  it('says so when Codex is not installed', async () => {
    const child = new FakeCodex({});
    spawnMock.mockReturnValue(child);
    const outcome = readUsage();
    child.emit('error', Object.assign(new Error('spawn codex ENOENT'), { code: 'ENOENT' }));
    expect(await outcome).toMatchObject({ kind: 'missing', signIn: false });
  });

  it('names the reason when Codex cannot start', async () => {
    const child = new FakeCodex({});
    spawnMock.mockReturnValue(child);
    const outcome = readUsage();
    child.emit('error', Object.assign(new Error('planted text'), { code: 'EACCES' }));
    expect(await outcome).toEqual({ kind: 'failed', notice: 'Codex does not start (EACCES).' });
  });

  it('fails when Codex ends early', async () => {
    const child = new FakeCodex({});
    spawnMock.mockReturnValue(child);
    const outcome = readUsage();
    child.emit('close', 1);
    expect(await outcome).toEqual({ kind: 'failed', notice: 'Codex ended before it answered.' });
  });

  it('stops waiting for a Codex that hangs, and ends it', async () => {
    vi.useFakeTimers();
    const child = new FakeCodex({});
    child.stdin.removeAllListeners('end');
    spawnMock.mockReturnValue(child);
    const outcome = readUsage();
    await vi.advanceTimersByTimeAsync(20_000);
    expect(await outcome).toEqual({ kind: 'failed', notice: 'Codex gave no answer in 20 seconds.' });
    await vi.advanceTimersByTimeAsync(2_000);
    expect(child.killed).toBe(true);
  });

  it('leaves a Codex alone that ends by itself', async () => {
    vi.useFakeTimers();
    const kill = vi.spyOn(process, 'kill').mockReturnValue(true);
    codexAnswers({ result: rateLimits() }).pid = 4321;
    await readUsage();
    await vi.advanceTimersByTimeAsync(2_000);
    expect(kill).not.toHaveBeenCalled();
    kill.mockRestore();
  });

  it('ends every process that a hung Codex started', async () => {
    vi.useFakeTimers();
    const kill = vi.spyOn(process, 'kill').mockReturnValue(true);
    const child = new FakeCodex({});
    child.pid = 4321;
    child.stdin.removeAllListeners('end');
    spawnMock.mockReturnValue(child);
    const outcome = readUsage();
    await vi.advanceTimersByTimeAsync(20_000);
    await outcome;
    child.emit('exit', 0);
    await vi.advanceTimersByTimeAsync(2_000);
    expect(spawnMock.mock.calls[0]![2].detached).toBe(process.platform !== 'win32');
    expect(kill.mock.calls).toEqual([[-4321, 'SIGKILL']]);
    kill.mockRestore();
  });

  it('still shows the limits when the model questions go unanswered', async () => {
    vi.useFakeTimers();
    const { 'model/list': _models, ...rest } = answers({ result: rateLimits() });
    spawnMock.mockReturnValue(new FakeCodex(rest));
    const outcome = readUsage();
    await vi.advanceTimersByTimeAsync(20_000);
    expect((await outcome).kind).toBe('read');
  });
});

describe('logOut', () => {
  it('gives an error that has no token in it', async () => {
    (execFile as unknown as Mock).mockImplementation((_file, _args, _options, callback) =>
      callback(new Error(`Command failed: codex logout ${PLANTED_TOKEN}`)),
    );
    expect(await logOut()).toBe('Command failed: codex logout …');
  });
});

describe('parseLimits', () => {
  const spark = {
    limitId: 'codex_spark',
    limitName: 'GPT Spark',
    normalModelSlug: 'gpt-spark',
    primary: { usedPercent: 10, windowDurationMins: 300, resetsAt: null },
    secondary: null,
  };
  const models = answers({ result: {} })['model/list'] as { result: unknown };

  it('marks the limit of the model Codex is set to', () => {
    const limits = rateLimits(1, 2, {}, { codex_spark: spark });
    const chosen = parseLimits(limits, { config: { model: 'gpt-spark' } }, models.result).at(-1);
    expect(chosen).toMatchObject({ group: 'scoped', label: 'GPT Spark 5h', percent: 10, selected: true });
    expect(parseLimits(limits, { config: { model: null } }, models.result).at(-1)!.selected).toBeUndefined();
  });

  it('shows credits left and the spending cap', () => {
    const limits = rateLimits(100, 2, {
      credits: { hasCredits: true, unlimited: false, balance: '1250' },
      individualLimit: { unit: 'usd', limit: '50', used: '12.5', remainingPercent: 75, resetsAt: NOW_SECONDS },
    });
    expect(parseLimits(limits).filter((meter) => meter.group === 'spend')).toMatchObject([
      { id: 'spend:cap', percent: 25, detail: '$12.50 of $50.00', resetsAt: NOW_SECONDS * 1000 },
      { id: 'spend:credits', valueText: '1,250 credits left' },
    ]);
  });

  it('leaves out an unlimited cap, unlimited credits and an account id', () => {
    const limits = rateLimits(1, 2, {
      accountId: 'acct-1',
      credits: { hasCredits: true, unlimited: true, balance: '0' },
      individualLimit: { unit: 'credit', limit: 'unlimited', used: '3', remainingPercent: 0, resetsAt: null },
    });
    const meters = parseLimits(limits);
    expect(meters.map((meter) => meter.group)).toEqual(['session', 'weekly']);
    expect(JSON.stringify(meters)).not.toContain('acct-1');
  });

  it('gives no meters for an answer it does not know', () => {
    expect(parseLimits(null)).toEqual([]);
    expect(parseLimits({ rateLimits: { primary: { usedPercent: 'many' } } })).toEqual([]);
  });
});

describe('finding Codex and its login', () => {
  it('adds the mise shims after the existing PATH', () => {
    expect(codexEnv({ PATH: '/bin' }, '/home/me')['PATH']).toBe('/bin:/home/me/.local/share/mise/shims');
    expect(codexEnv({ PATH: '/bin', MISE_DATA_DIR: '/mise' }, '/home/me')['PATH']).toBe('/bin:/mise/shims');
  });

  it('reads only when the login file changed', () => {
    const home = fs.mkdtempSync(path.join(os.tmpdir(), 'codex-usage-login-'));
    expect(loginChangedAt({ CODEX_HOME: home })).toBeUndefined();
    const file = path.join(home, 'auth.json');
    fs.writeFileSync(file, 'x', { mode: 0o000 });
    fs.utimesSync(file, 1000, 1000);
    expect(loginChangedAt({ CODEX_HOME: home })).toBe(1_000_000);
    fs.rmSync(home, { recursive: true, force: true });
  });
});
