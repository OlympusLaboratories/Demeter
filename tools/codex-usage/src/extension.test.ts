import { execFile, spawn } from 'node:child_process';
import * as fs from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';
import { Mock, afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { activate } from './extension';
import { FakeCodex, Reply, answers, rateLimits } from './testing/fakeCodex';
import * as stub from './testing/vscodeStub';

vi.mock('node:child_process', () => ({ spawn: vi.fn(), execFile: vi.fn() }));
const spawnMock = spawn as unknown as Mock<() => FakeCodex>;
const execFileMock = execFile as unknown as Mock<
  (file: string, args: string[], options: unknown, callback: (error: Error | null) => void) => void
>;

const NO_LOGIN: Reply = { error: { code: -32600, message: 'codex account authentication required to read rate limits' } };
let context: { subscriptions: { dispose(): void }[] };
let folder: string;

function codexAnswers(limits: Reply, model: string | null = null): void {
  spawnMock.mockImplementation(() => new FakeCodex(answers(limits, model)));
}

function answerLate(codex: FakeCodex): void {
  const replies = Object.values(answers({ result: rateLimits() }));
  codex.stdout.write(replies.map((reply, at) => `${JSON.stringify({ id: at + 1, ...reply })}\n`).join(''));
}

function meterTexts(): string[] {
  return stub
    .visibleItems()
    .filter((item) => !item.text.startsWith('$('))
    .sort((left, right) => right.priority - left.priority)
    .map((item) => item.text);
}

function run(command: string): Promise<unknown> {
  return Promise.resolve(stub.state.commands.get(`codexUsage.${command}`)!());
}

async function start(): Promise<void> {
  activate(context as never);
  await vi.waitFor(() =>
    expect(stub.visibleItems().some((item) => /%|Codex usage/.test(item.text))).toBe(true),
  );
}

function logIn(): void {
  fs.writeFileSync(path.join(folder, 'auth.json'), '');
  const later = Date.now() / 1000 + 5;
  fs.utimesSync(path.join(folder, 'auth.json'), later, later);
}

beforeEach(() => {
  stub.resetState();
  folder = fs.mkdtempSync(path.join(os.tmpdir(), 'codex-usage-ext-'));
  vi.stubEnv('CODEX_USAGE_CACHE_DIR', folder);
  vi.stubEnv('CODEX_HOME', folder);
  spawnMock.mockReset();
  execFileMock.mockReset();
  execFileMock.mockImplementation((_file, _args, _options, callback) => callback(null));
  context = { subscriptions: [] };
});

afterEach(() => {
  context.subscriptions.forEach((disposable) => disposable.dispose());
  fs.rmSync(folder, { recursive: true, force: true });
  vi.unstubAllEnvs();
});

describe('the status bar', () => {
  it('shows a bar for each window, with its age', async () => {
    codexAnswers({ result: rateLimits() });
    await start();
    expect(meterTexts()).toEqual([
      expect.stringMatching(/^Codex 5h [●○]{6} 32% 1h20m$/),
      expect.stringMatching(/^Codex 7d [●○]{6} 53% 5d$/),
    ]);
    expect(stub.visibleItems().some((item) => item.text === '$(history) now')).toBe(true);
  });

  it('shares one reading between windows', async () => {
    codexAnswers({ result: rateLimits() });
    await start();
    activate(context as never);
    await vi.waitFor(() => expect(meterTexts()).toHaveLength(4));
    expect(spawnMock).toHaveBeenCalledTimes(1);
  });

  it('shows the limit of a model when it is selected or half used', async () => {
    const limit = (name: string, usedPercent: number) => ({
      limitName: name,
      normalModelSlug: name,
      primary: { usedPercent, windowDurationMins: 10080, resetsAt: null },
    });
    const others = { a: limit('gpt-spark', 3), b: limit('gpt-half', 50), c: limit('gpt-quiet', 49) };
    codexAnswers({ result: rateLimits(1, 2, {}, others) }, 'gpt-spark');
    await start();
    expect(meterTexts().slice(2).map((text) => text.split(' ')[0])).toEqual(['gpt-spark', 'gpt-half']);
  });

  it('shows the credits left only while a plan limit is spent', async () => {
    const credits = { credits: { hasCredits: true, unlimited: false, balance: '40' } };
    codexAnswers({ result: rateLimits(99, 2, credits) });
    await start();
    expect(meterTexts()).toHaveLength(2);
    codexAnswers({ result: rateLimits(100, 2, credits) });
    await run('refresh');
    expect(meterTexts()[0]).toBe('Codex credit 40 credits left');
  });

  it('cannot be given a command link by text from Codex', async () => {
    codexAnswers({ error: { code: -32603, message: '[x](command:evil)' } });
    await start();
    const notice = stub.visibleItems().find((item) => item.text === '$(warning) Codex usage')!;
    expect((notice.tooltip as stub.MarkdownString).value).not.toContain('[x](command:evil)');
    expect((notice.tooltip as stub.MarkdownString).value).toContain('(command:codexUsage.refresh)');
  });

  it('draws nothing when a reading ends after the window has closed', async () => {
    const slow = new FakeCodex({});
    spawnMock.mockReturnValue(slow);
    activate(context as never);
    await vi.waitFor(() => expect(spawnMock).toHaveBeenCalledTimes(1));
    context.subscriptions.forEach((disposable) => disposable.dispose());
    answerLate(slow);
    await vi.waitFor(() => expect(fs.existsSync(path.join(folder, 'usage.json'))).toBe(true));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(stub.visibleItems()).toEqual([]);
  });

  it('hides everything when it is switched off', async () => {
    stub.state.config['enabled'] = false;
    activate(context as never);
    expect(stub.visibleItems()).toEqual([]);
    expect(spawnMock).not.toHaveBeenCalled();
  });
});

describe('the login', () => {
  it('offers a sign-in, then reads again as soon as the login changes', async () => {
    codexAnswers(NO_LOGIN);
    await start();
    const notice = stub.visibleItems().find((item) => item.text === '$(sign-in) Codex usage')!;
    expect(notice.command).toBe('codexUsage.signIn');

    codexAnswers({ result: rateLimits() });
    await run('refresh');
    expect(spawnMock).toHaveBeenCalledTimes(1);

    logIn();
    stub.onDidChangeWindowState.fire({ focused: true });
    await vi.waitFor(() => expect(meterTexts()).toHaveLength(2));
    expect(spawnMock).toHaveBeenCalledTimes(2);
  });

  it.each([
    [undefined, 'codex login'],
    ['ssh-remote', 'codex login --device-auth'],
  ])('signs in from a terminal (remote: %s)', async (remoteName, command) => {
    codexAnswers(NO_LOGIN);
    await start();
    stub.env.remoteName = remoteName;
    await run('signIn');
    expect(stub.state.terminals).toMatchObject([{ sent: [command], shown: true }]);
    expect(stub.state.terminals[0]!.env['PATH']).toContain('shims');
  });

  it('logs out after a confirmation and checks the result', async () => {
    codexAnswers({ result: rateLimits() });
    await start();
    await run('logout');
    expect(execFileMock).not.toHaveBeenCalled();

    stub.state.warningAnswer = 'Log Out';
    codexAnswers(NO_LOGIN);
    await run('logout');
    expect(execFileMock.mock.calls[0]!.slice(0, 2)).toEqual(['codex', ['logout']]);
    expect(stub.state.infoMessages).toHaveLength(1);
    expect(meterTexts()).toEqual([]);
  });

  it('checks the logout while the meters are switched off', async () => {
    stub.state.config['enabled'] = false;
    activate(context as never);
    stub.state.warningAnswer = 'Log Out';
    codexAnswers(NO_LOGIN);
    await run('logout');
    expect(stub.state.infoMessages).toHaveLength(1);
    expect(stub.visibleItems()).toEqual([]);
  });

  it('checks the logout itself while an older reading is on its way', async () => {
    codexAnswers({ result: rateLimits() });
    await start();
    const slow = new FakeCodex({});
    spawnMock.mockImplementationOnce(() => slow);
    const older = run('refresh');
    await vi.waitFor(() => expect(spawnMock).toHaveBeenCalledTimes(2));

    stub.state.warningAnswer = 'Log Out';
    codexAnswers(NO_LOGIN);
    const loggedOut = run('logout');
    await vi.waitFor(() => expect(execFileMock).toHaveBeenCalledTimes(1));
    answerLate(slow);
    await Promise.all([older, loggedOut]);
    expect(stub.state.infoMessages).toHaveLength(1);
    expect(meterTexts()).toEqual([]);
  });

  it('says so when a login remains after the logout', async () => {
    codexAnswers({ result: rateLimits() });
    await start();
    stub.state.warningAnswer = 'Log Out';
    await run('logout');
    expect(stub.state.warningMessages.at(-1)).toContain('Could not confirm the logout');
  });
});

describe('the buttons', () => {
  it.each([
    ['newChat', 'chatgpt.newCodexPanel', 'codex'],
    ['sessionHistory', 'chatgpt.openSidebar', 'codex resume'],
  ])('%s uses the Codex extension, else a terminal', async (command, extensionCommand, shellCommand) => {
    codexAnswers({ result: rateLimits() });
    await start();
    await run(command);
    expect(stub.state.executedCommands).toEqual([extensionCommand]);
    expect(stub.state.terminals).toEqual([]);

    stub.state.commandErrors[extensionCommand] = 'broken';
    await run(command);
    stub.state.externalCommands = [];
    await run(command);
    expect(stub.state.terminals.map((terminal) => terminal.sent)).toEqual([[shellCommand], [shellCommand]]);
  });

  it('registers every command it contributes', async () => {
    codexAnswers({ result: rateLimits() });
    await start();
    const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'package.json'), 'utf8'));
    const contributed = manifest.contributes.commands.map((entry: { command: string }) => entry.command);
    expect([...stub.state.commands.keys()].sort()).toEqual(contributed.sort());
  });
});
