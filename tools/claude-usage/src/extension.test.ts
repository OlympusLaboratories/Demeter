import { execFile } from 'node:child_process';
import * as fs from 'node:fs';
import * as fsp from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { Mock, afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as stub from './testing/vscodeStub';
import { CacheRecord } from './cache';
import { activate } from './extension';

vi.mock('node:child_process', () => ({ execFile: vi.fn() }));

type ExecCallback = (error: (Error & { code?: unknown }) | null, stdout: string, stderr: string) => void;
const execFileMock = execFile as unknown as Mock<
  (file: string, args: string[], options: unknown, callback: ExecCallback) => void
>;

function claudeCannotRun() {
  execFileMock.mockImplementation((_file, _args, _options, callback) =>
    callback(Object.assign(new Error('spawn ENOENT'), { code: 'ENOENT' }), '', ''),
  );
}

function claudeReportsLoggedIn(...answers: boolean[]) {
  execFileMock.mockImplementation((_file, args, _options, callback) => {
    if (args.join(' ') === 'auth logout') {
      callback(null, '', '');
      return;
    }
    const loggedIn = answers.shift() ?? false;
    const stdout = JSON.stringify({ loggedIn, authMethod: loggedIn ? 'claude.ai' : 'none' });
    callback(loggedIn ? null : Object.assign(new Error('exit 1'), { code: 1 }), stdout, '');
  });
}

function claudeCalls(): string[] {
  return execFileMock.mock.calls.map(([file, args]) => [file, ...args].join(' '));
}

function payload() {
  const soon = Date.now() + 80 * 60_000 + 30_000;
  const later = Date.now() + 5 * 86_400_000 + 30_000;
  return {
    limits: [
      { kind: 'session', percent: 32, severity: 'normal', resets_at: new Date(soon).toISOString() },
      { kind: 'weekly_all', percent: 53, severity: 'normal', resets_at: new Date(later).toISOString() },
    ],
  };
}

class FakeSecretStorage {
  private readonly entries = new Map<string, string>();
  get(key: string) {
    return Promise.resolve(this.entries.get(key));
  }
  store(key: string, value: string) {
    this.entries.set(key, value);
    return Promise.resolve();
  }
  delete(key: string) {
    this.entries.delete(key);
    return Promise.resolve();
  }
}

function makeContext() {
  return { subscriptions: [] as { dispose(): void }[], secrets: new FakeSecretStorage() };
}

function jsonResponse(body: unknown, status = 200) {
  return {
    ok: status >= 200 && status < 300,
    status,
    headers: { get: () => null },
    json: () => Promise.resolve(body),
    text: () => Promise.resolve(JSON.stringify(body)),
  };
}

function meterItems(): stub.StubStatusBarItem[] {
  return stub.visibleItems().filter((item) => !item.text.startsWith('$('));
}

function newChatButton(): stub.StubStatusBarItem | undefined {
  return stub.visibleItems().find((item) => item.command === 'claudeUsage.newChat');
}

function historyButton(): stub.StubStatusBarItem | undefined {
  return stub.visibleItems().find((item) => item.command === 'claudeUsage.sessionHistory');
}

function chipItem(): stub.StubStatusBarItem | undefined {
  return stub
    .visibleItems()
    .filter((item) => item.command !== 'claudeUsage.sessionHistory')
    .find((item) => item.text.startsWith('$(history)') || item.text.startsWith('$(warning)'));
}

async function settle(): Promise<void> {
  for (let attempt = 0; attempt < 50; attempt += 1) {
    await new Promise((resolve) => setTimeout(resolve, 5));
    if (stub.visibleItems().some((item) => item.text.includes('%'))) {
      return;
    }
  }
}

function storedToken(expiresAt: number): void {
  fs.mkdirSync(path.join(cacheDir, '.claude'), { recursive: true });
  fs.writeFileSync(
    path.join(cacheDir, '.claude', '.credentials.json'),
    JSON.stringify({ claudeAiOauth: { accessToken: 'stored-token', expiresAt } }),
  );
}

let context: ReturnType<typeof makeContext>;
let cacheDir: string;

beforeEach(() => {
  stub.resetState();
  cacheDir = fs.mkdtempSync(path.join(os.tmpdir(), 'claude-usage-ext-'));
  process.env['CLAUDE_USAGE_CACHE_DIR'] = cacheDir;
  process.env['CLAUDE_CODE_OAUTH_TOKEN'] = 'test-token';
  process.env['CLAUDE_CONFIG_DIR'] = cacheDir;
  execFileMock.mockReset();
  claudeCannotRun();
  context = makeContext();
});

afterEach(() => {
  for (const disposable of context.subscriptions) {
    disposable.dispose();
  }
  fs.rmSync(cacheDir, { recursive: true, force: true });
  delete process.env['CLAUDE_USAGE_CACHE_DIR'];
  delete process.env['CLAUDE_CODE_OAUTH_TOKEN'];
  delete process.env['CLAUDE_CONFIG_DIR'];
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('activate', () => {
  it('renders one status bar item per visible window', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    const texts = meterItems().map((item) => item.text);
    expect(texts).toHaveLength(2);
    expect(texts[0]).toMatch(/^Claude 5h [●○]{6} 32% 1h20m$/);
    expect(texts[1]).toMatch(/^Claude 7d [●○]{6} 53% 5d$/);
  });

  it('shows how long ago the reading was taken', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    const chip = chipItem()!;
    expect(chip.text).toBe('$(history) now');
    expect(chip.backgroundColor).toBeUndefined();
    expect(chip.priority).toBeLessThan(meterItems()[0]!.priority);
  });

  it('flags a backoff in the status bar, with the retry countdown', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(payload()))
      .mockResolvedValueOnce({
        ok: false,
        status: 429,
        headers: { get: (name: string) => (name.toLowerCase() === 'retry-after' ? '120' : null) },
        json: () => Promise.resolve({}),
        text: () => Promise.resolve(''),
      });
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await settle();
    expect(chipItem()!.text).toBe('$(history) now');

    await stub.state.commands.get('claudeUsage.refresh')!();
    const chip = chipItem()!;
    expect(chip.text).toMatch(/^\$\(warning\) now · retry [12]m$/);
    expect((chip.backgroundColor as stub.ThemeColor).id).toBe('statusBarItem.warningBackground');
    expect(meterItems()).toHaveLength(2);
  });

  it('uses the short labels when asked', async () => {
    stub.state.config['labelStyle'] = 'short';
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    const texts = meterItems().map((item) => item.text);
    expect(texts[0]).toMatch(/^Cl 5h /);
    expect(texts[1]).toMatch(/^Cl 7d /);
  });

  it('can hide the age chip entirely', async () => {
    stub.state.config['age'] = 'never';
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    expect(chipItem()).toBeUndefined();
    expect(meterItems()).toHaveLength(2);
  });

  it('sends the bearer token and the oauth beta header', async () => {
    const fetchMock = vi.fn(() => Promise.resolve(jsonResponse(payload())));
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await settle();

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('https://api.anthropic.com/api/oauth/usage');
    const headers = init.headers as Record<string, string>;
    expect(headers['Authorization']).toBe('Bearer test-token');
    expect(headers['anthropic-beta']).toBe('oauth-2025-04-20');
  });

  it('orders the meters left to right by descending priority', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    const items = meterItems();
    expect(items[0]!.alignment).toBe(stub.StatusBarAlignment.Right);
    expect(items[0]!.priority).toBeGreaterThan(items[1]!.priority);
  });

  it('colours a window that crosses the warning threshold', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(() => Promise.resolve(jsonResponse({ limits: [{ kind: 'session', percent: 96, severity: 'normal' }] }))),
    );
    activate(context as never);
    await settle();

    const item = meterItems()[0]!;
    expect((item.backgroundColor as stub.ThemeColor).id).toBe('statusBarItem.errorBackground');
  });

  it('shows a sign-in affordance instead of meters when no token resolves', async () => {
    delete process.env['CLAUDE_CODE_OAUTH_TOKEN'];
    stub.state.config['credentials'] = 'browser';
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await new Promise((resolve) => setTimeout(resolve, 50));

    const items = stub
      .visibleItems()
      .filter((item) => item.command !== 'claudeUsage.newChat' && item.command !== 'claudeUsage.sessionHistory');
    expect(items).toHaveLength(1);
    expect(items[0]!.text).toContain('Claude usage');
    expect(items[0]!.command).toBe('claudeUsage.signIn');
  });

  it('keeps showing the last reading when a refresh fails', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(payload()))
      .mockResolvedValueOnce(jsonResponse({ error: 'boom' }, 500));
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await settle();

    await stub.state.commands.get('claudeUsage.refresh')!();
    const texts = meterItems().map((item) => item.text);
    expect(texts).toHaveLength(2);
    expect(texts[0]).toContain('32%');
  });

  it('makes one request for several windows sharing the cache', async () => {
    const fetchMock = vi.fn(() => Promise.resolve(jsonResponse(payload())));
    vi.stubGlobal('fetch', fetchMock);

    const windows = [makeContext(), makeContext(), makeContext()];
    for (const each of windows) {
      activate(each as never);
    }
    await settle();
    await new Promise((resolve) => setTimeout(resolve, 200));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    for (const each of windows) {
      for (const disposable of each.subscriptions) {
        disposable.dispose();
      }
    }
  });

  it('serves a second window from the cache without touching the network', async () => {
    const fetchMock = vi.fn(() => Promise.resolve(jsonResponse(payload())));
    vi.stubGlobal('fetch', fetchMock);

    activate(context as never);
    await settle();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    const second = makeContext();
    activate(second as never);
    await new Promise((resolve) => setTimeout(resolve, 150));

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const texts = meterItems().map((item) => item.text);
    expect(texts.filter((text) => text.includes('32%'))).toHaveLength(2);

    for (const disposable of second.subscriptions) {
      disposable.dispose();
    }
  });

  it('lets a manual refresh through even when the cache is warm', async () => {
    const fetchMock = vi.fn(() => Promise.resolve(jsonResponse(payload())));
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await settle();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await new Promise((resolve) => setTimeout(resolve, 20));
    await stub.state.commands.get('claudeUsage.refresh')!();
    expect(fetchMock.mock.calls.length).toBeGreaterThan(1);
  });

  it('eases off once readings stop changing, and snaps back when they move', async () => {
    let percent = 40;
    const fetchMock = vi.fn(() =>
      Promise.resolve(
        jsonResponse({
          limits: [
            {
              kind: 'session',
              percent,
              severity: 'normal',
              resets_at: new Date(Date.now() + 3_600_000).toISOString(),
            },
          ],
        }),
      ),
    );
    vi.stubGlobal('fetch', fetchMock);
    stub.state.config['pollSeconds'] = 60;
    stub.state.config['idlePollSeconds'] = 600;
    stub.state.config['steadyAfter'] = 2;

    activate(context as never);
    await settle();

    const interval = async () => {
      const raw = await fsp.readFile(path.join(cacheDir, 'usage.json'), 'utf8');
      return (JSON.parse(raw) as { intervalMs: number }).intervalMs;
    };
    const refresh = () => stub.state.commands.get('claudeUsage.refresh')!();

    expect(await interval()).toBe(60_000);

    await refresh();
    expect(await interval()).toBe(60_000);
    await refresh();
    expect(await interval()).toBe(120_000);
    await refresh();
    expect(await interval()).toBe(240_000);
    await refresh();
    expect(await interval()).toBe(480_000);
    await refresh();
    expect(await interval()).toBe(600_000);
    await refresh();
    expect(await interval()).toBe(600_000);

    percent = 41;
    await refresh();
    expect(await interval()).toBe(60_000);
  });

  it('shares the eased-off interval with other windows through the cache', async () => {
    const fetchMock = vi.fn(() => Promise.resolve(jsonResponse(payload())));
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await settle();

    const raw = await fsp.readFile(path.join(cacheDir, 'usage.json'), 'utf8');
    expect(JSON.parse(raw).intervalMs).toBeGreaterThanOrEqual(60_000);
  });

  it('registers the commands it contributes', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    expect([...stub.state.commands.keys()].sort()).toEqual([
      'claudeUsage.logoutClaudeCode',
      'claudeUsage.newChat',
      'claudeUsage.pickBarStyle',
      'claudeUsage.refresh',
      'claudeUsage.sessionHistory',
      'claudeUsage.showDetails',
      'claudeUsage.signIn',
      'claudeUsage.signOut',
    ]);
  });

  it('binds Cmd+. to the new-chat command on a Mac while the extension is enabled', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    const manifest = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'package.json'), 'utf8'));
    expect(manifest.contributes.keybindings).toEqual([
      { command: 'claudeUsage.newChat', key: 'cmd+.', when: 'isMac && config.claudeUsage.enabled' },
    ]);
    expect(stub.state.commands.has('claudeUsage.newChat')).toBe(true);
  });

  it('puts the new-chat button to the left of every meter', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    const button = newChatButton()!;
    expect(button.text).toBe('$(comment-discussion)');
    expect(button.alignment).toBe(stub.StatusBarAlignment.Right);
    for (const meter of meterItems()) {
      expect(button.priority).toBeGreaterThan(meter.priority);
    }
  });

  it('opens a Claude chat and locks the group it landed in', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    await stub.state.commands.get('claudeUsage.newChat')!();

    expect(stub.state.executedCommands).toEqual([
      'claude-vscode.editor.open',
      'workbench.action.lockEditorGroup',
    ]);
    expect(stub.state.warningMessages).toEqual([]);
  });

  it('warns instead of opening when Claude Code is not in this window', async () => {
    stub.state.externalCommands = ['workbench.action.lockEditorGroup'];
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    await stub.state.commands.get('claudeUsage.newChat')!();

    expect(stub.state.executedCommands).toEqual([]);
    expect(stub.state.warningMessages[0]).toContain('Claude Code extension is not available');
  });

  it('still opens the chat when the group cannot be locked', async () => {
    stub.state.commandErrors['workbench.action.lockEditorGroup'] = 'group is already locked';
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    await stub.state.commands.get('claudeUsage.newChat')!();

    expect(stub.state.executedCommands).toContain('claude-vscode.editor.open');
    expect(stub.state.warningMessages).toEqual([]);
    expect(stub.state.logLines.join('\n')).toContain('Could not lock the group');
  });

  it('can hide the new-chat button', async () => {
    stub.state.config['newChatButton'] = false;
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    expect(newChatButton()).toBeUndefined();
    expect(meterItems()).toHaveLength(2);
  });

  it('puts the session-history button to the left of the new-chat button', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    const history = historyButton()!;
    const newChat = newChatButton()!;
    expect(history.text).toBe('$(archive)');
    expect(history.alignment).toBe(stub.StatusBarAlignment.Right);
    expect(history.priority).toBeGreaterThan(newChat.priority);
    for (const meter of meterItems()) {
      expect(history.priority).toBeGreaterThan(meter.priority);
    }
  });

  it('does not draw the session-history button with the glyph the age chip uses', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    expect(historyButton()!.text).not.toBe('$(history)');
    expect(chipItem()!.command).toBe('claudeUsage.refresh');
  });

  it('opens the Claude session list without starting a chat', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    await stub.state.commands.get('claudeUsage.sessionHistory')!();

    expect(stub.state.executedCommands).toEqual(['workbench.view.extension.claude-sessions-sidebar']);
    expect(stub.state.warningMessages).toEqual([]);
  });

  it('warns instead of opening a session list when Claude Code is absent', async () => {
    stub.state.externalCommands = ['claude-vscode.editor.open'];
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    await stub.state.commands.get('claudeUsage.sessionHistory')!();

    expect(stub.state.executedCommands).toEqual([]);
    expect(stub.state.warningMessages[0]).toContain('Claude Code extension is not available');
  });

  it('reports a session list that refuses to open', async () => {
    stub.state.commandErrors['workbench.view.extension.claude-sessions-sidebar'] = 'no such view container';
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    await stub.state.commands.get('claudeUsage.sessionHistory')!();

    expect(stub.state.warningMessages[0]).toContain('Could not open the Claude session history');
    expect(stub.state.logLines.join('\n')).toContain('no such view container');
  });

  it('can hide the session-history button', async () => {
    stub.state.config['historyButton'] = false;
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    expect(historyButton()).toBeUndefined();
    expect(newChatButton()).toBeDefined();
    expect(meterItems()).toHaveLength(2);
  });

  it('hides everything when the extension is switched off', async () => {
    stub.state.config['enabled'] = false;
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await new Promise((resolve) => setTimeout(resolve, 50));

    expect(stub.visibleItems()).toHaveLength(0);
  });
});

function creditPayload(weeklyPercent: number, fablePercent: number | null = 12) {
  return {
    limits: [
      { kind: 'weekly_all', percent: weeklyPercent, severity: 'normal' },
      {
        kind: 'weekly_scoped',
        percent: fablePercent,
        severity: 'normal',
        scope: { model: { id: null, display_name: 'Fable' }, surface: null },
      },
    ],
    spend: { used: { amount_minor: 6506, currency: 'USD', exponent: 2 }, limit: null, percent: 0, enabled: true },
  };
}

function routedFetch(usage: unknown, prepaid: { body: unknown; status?: number }) {
  return vi.fn((url: string) => {
    if (url.endsWith('/api/oauth/profile')) {
      return Promise.resolve(jsonResponse({ organization: { uuid: 'org-1' } }));
    }
    if (url.includes('/prepaid/credits')) {
      return Promise.resolve(jsonResponse(prepaid.body, prepaid.status ?? 200));
    }
    return Promise.resolve(jsonResponse(usage));
  });
}

const balance = {
  amount: 3494,
  currency: 'USD',
  tranches: [{ remaining_amount_minor_units: 3494, granted_amount_minor_units: 10000 }],
};

function leftToRight(): string[] {
  return meterItems()
    .sort((left, right) => right.priority - left.priority)
    .map((item) => item.text);
}

describe('the credit bar', () => {
  it('shows the share of purchased credit used, first, while a plan limit is spent', async () => {
    const fetchMock = routedFetch(creditPayload(100), { body: balance });
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await settle();

    const texts = leftToRight();
    expect(texts).toHaveLength(2);
    expect(texts[0]).toMatch(/^Claude credit [●○]{6} 65%$/);
    expect(texts[1]).toMatch(/^Claude 7d [●○]{6} 100%$/);
    expect(fetchMock.mock.calls.map((call) => call[0])).toContain(
      'https://api.anthropic.com/api/oauth/organizations/org-1/prepaid/credits',
    );
    const tooltip = (meterItems()[0]!.tooltip as stub.MarkdownString).value;
    expect(tooltip).toContain('Extra usage credits: **65%** ($34.94 left of $100.00)');
  });

  it('shows the amount spent with no bar when the balance cannot be read', async () => {
    vi.stubGlobal('fetch', routedFetch(creditPayload(100), { body: {}, status: 403 }));
    activate(context as never);
    await settle();

    expect(leftToRight()[0]).toBe('Claude credit $65.06 spent');
    expect(stub.state.logLines.join(' ')).toContain('Credit balance unavailable (HTTP 403)');
  });

  it('stays out of the status bar while the plan limits have room', async () => {
    vi.stubGlobal('fetch', routedFetch(creditPayload(53), { body: balance }));
    activate(context as never);
    await settle();

    expect(leftToRight()).toHaveLength(1);
    expect(leftToRight()[0]).toMatch(/^Claude 7d /);
    expect((meterItems()[0]!.tooltip as stub.MarkdownString).value).toContain('Extra usage credits: **65%**');
  });

  it('makes no balance request when extra usage is off', async () => {
    const fetchMock = routedFetch(payload(), { body: balance });
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await settle();

    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe('the selected model', () => {
  it('shows the weekly bar of the model Claude Code is set to, after the weekly bar', async () => {
    fs.writeFileSync(path.join(cacheDir, 'settings.json'), JSON.stringify({ model: 'fable' }));
    vi.stubGlobal('fetch', routedFetch(creditPayload(53), { body: balance }));
    activate(context as never);
    await settle();

    const texts = leftToRight();
    expect(texts).toHaveLength(2);
    expect(texts[0]).toMatch(/^Claude 7d /);
    expect(texts[1]).toMatch(/^Claude Fable [●○]{6} 12%$/);
  });

  it('leaves another model out', async () => {
    fs.writeFileSync(path.join(cacheDir, 'settings.json'), JSON.stringify({ model: 'sonnet' }));
    vi.stubGlobal('fetch', routedFetch(creditPayload(53), { body: balance }));
    activate(context as never);
    await settle();

    expect(leftToRight().some((text) => text.startsWith('Claude Fable'))).toBe(false);
  });
});

describe('the advisor model', () => {
  async function showWith(settings: object, fablePercent: number | null): Promise<void> {
    fs.writeFileSync(path.join(cacheDir, 'settings.json'), JSON.stringify(settings));
    vi.stubGlobal('fetch', routedFetch(creditPayload(53, fablePercent), { body: balance }));
    activate(context as never);
    await settle();
  }

  function hover(): string {
    return (meterItems()[0]!.tooltip as stub.MarkdownString).value;
  }

  it('lists the advisor model in the hover but keeps its bar off below 50%', async () => {
    await showWith({ advisorModel: 'fable' }, 12);

    expect(leftToRight().some((text) => text.startsWith('Claude Fable'))).toBe(false);
    expect(hover()).toContain('Current week (Fable): **12%**');
  });

  it.each([50, 51])('shows the advisor model bar at %i%%', async (percent) => {
    await showWith({ advisorModel: 'fable' }, percent);

    const texts = leftToRight();
    expect(texts).toHaveLength(2);
    expect(texts[1]).toMatch(new RegExp(`^Claude Fable [●○]{6} ${percent}%$`));
  });

  it.each([12, 50, 100])('shows no Fable bar at %i%% without an advisor model', async (percent) => {
    await showWith({}, percent);

    expect(leftToRight().some((text) => text.startsWith('Claude Fable'))).toBe(false);
  });

  it('keeps the bar on below 50% when the advisor model is also the selected model', async () => {
    await showWith({ model: 'fable', advisorModel: 'fable' }, 12);

    expect(leftToRight()[1]).toMatch(/^Claude Fable [●○]{6} 12%$/);
  });

  it('drops a window that reports no percent, without failing', async () => {
    await showWith({ advisorModel: 'fable' }, null);

    expect(leftToRight()).toHaveLength(1);
    expect(hover()).not.toContain('Fable');
  });
});

describe('bar order', () => {
  it('keeps the session bar left of the weekly bar when it first appears on a later reading', async () => {
    const weeklyOnly = { limits: [{ kind: 'weekly_all', percent: 53, severity: 'normal' }] };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(weeklyOnly))
      .mockResolvedValue(jsonResponse(payload()));
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await settle();
    expect(leftToRight()).toHaveLength(1);

    await stub.state.commands.get('claudeUsage.refresh')!();

    const texts = leftToRight();
    expect(texts[0]).toMatch(/^Claude 5h /);
    expect(texts[1]).toMatch(/^Claude 7d /);
  });
});

describe('logging out of Claude Code', () => {
  const claude = path.join('/nonexistent/anthropic.claude-code', 'resources', 'native-binary', 'claude');
  const status = `${claude} auth status --json`;
  const verified = 'Logged out of Claude Code. Checked: no login remains on this computer.';

  async function logOut(): Promise<void> {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    stub.state.warningAnswer = 'Log Out';
    activate(context as never);
    await settle();
    await stub.state.commands.get('claudeUsage.logoutClaudeCode')!();
  }

  it('runs the Claude Code logout once it is confirmed, then checks no login remains', async () => {
    claudeReportsLoggedIn(false);

    await logOut();

    expect(stub.state.warningMessages).toEqual(['Log out of Claude Code?']);
    expect(stub.state.executedCommands).toEqual(['claude-vscode.logout']);
    expect(claudeCalls()).toEqual([status]);
    expect(stub.state.infoMessages).toContain(verified);
  });

  it('runs claude auth logout itself when a login remains', async () => {
    claudeReportsLoggedIn(true, false);

    await logOut();

    expect(claudeCalls()).toEqual([status, `${claude} auth logout`, status]);
    expect(stub.state.infoMessages).toContain(verified);
  });

  it('runs claude without ANTHROPIC_API_KEY, keeping the rest of the environment', async () => {
    vi.stubEnv('ANTHROPIC_API_KEY', 'test-sentinel');
    claudeReportsLoggedIn(true, false);

    await logOut();

    const envs = execFileMock.mock.calls.map(([, , options]) => (options as { env: NodeJS.ProcessEnv }).env);
    expect(envs).toHaveLength(3);
    for (const env of envs) {
      expect(env).not.toHaveProperty('ANTHROPIC_API_KEY');
      expect(env['CLAUDE_CONFIG_DIR']).toBe(cacheDir);
    }
    expect(process.env['ANTHROPIC_API_KEY']).toBe('test-sentinel');
  });

  it('still logs out when the Claude Code command fails', async () => {
    stub.state.commandErrors['claude-vscode.logout'] = 'boom';
    claudeReportsLoggedIn(true, false);

    await logOut();

    expect(claudeCalls()).toEqual([status, `${claude} auth logout`, status]);
    expect(stub.state.infoMessages).toContain(verified);
  });

  it('names the login that survives', async () => {
    claudeReportsLoggedIn(true, true);

    await logOut();

    expect(stub.state.warningMessages.at(-1)).toContain('still logged in on this computer (claude.ai)');
    expect(stub.state.infoMessages).not.toContain(verified);
  });

  it('says the logout is unconfirmed when the binary cannot run', async () => {
    await logOut();

    expect(claudeCalls()).toEqual([status]);
    expect(stub.state.warningMessages.at(-1)).toContain('Could not confirm the logout');
  });

  it('does nothing when the confirmation is dismissed', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    await stub.state.commands.get('claudeUsage.logoutClaudeCode')!();

    expect(stub.state.executedCommands).toEqual([]);
    expect(execFileMock).not.toHaveBeenCalled();
  });

  it('warns when Claude Code is not in this window', async () => {
    stub.state.externalCommands = [];
    stub.state.warningAnswer = 'Log Out';
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    await stub.state.commands.get('claudeUsage.logoutClaudeCode')!();

    expect(stub.state.executedCommands).toEqual([]);
    expect(execFileMock).not.toHaveBeenCalled();
    expect(stub.state.warningMessages[0]).toContain('Claude Code extension is not available');
  });

  function rateLimited() {
    return {
      ok: false,
      status: 429,
      headers: { get: (name: string) => (name.toLowerCase() === 'retry-after' ? '120' : null) },
      json: () => Promise.resolve({}),
      text: () => Promise.resolve(''),
    };
  }

  async function backingOff(afterLogout: ReturnType<typeof jsonResponse>): Promise<void> {
    vi.stubEnv('HOME', cacheDir);
    claudeReportsLoggedIn(false);
    stub.state.warningAnswer = 'Log Out';
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValueOnce(jsonResponse(payload()))
        .mockResolvedValueOnce(rateLimited())
        .mockResolvedValue(afterLogout),
    );
    activate(context as never);
    await settle();
    await stub.state.commands.get('claudeUsage.refresh')!();
    expect(meterItems()).toHaveLength(2);
  }

  it('clears the bars and the shared reading when no login remains', async () => {
    await backingOff(jsonResponse(payload()));
    delete process.env['CLAUDE_CODE_OAUTH_TOKEN'];
    await stub.state.commands.get('claudeUsage.logoutClaudeCode')!();

    expect(meterItems()).toHaveLength(0);
    const record = JSON.parse(await fsp.readFile(path.join(cacheDir, 'usage.json'), 'utf8')) as CacheRecord;
    expect(record.snapshot).toBeUndefined();
  });

  it('shows a fresh reading when a login still resolves', async () => {
    const after = payload();
    after.limits[0]!.percent = 41;
    await backingOff(jsonResponse(after));
    await stub.state.commands.get('claudeUsage.logoutClaudeCode')!();

    const texts = meterItems().map((item) => item.text);
    expect(texts).toHaveLength(2);
    expect(texts.join(' ')).toContain('41%');
    expect(texts.join(' ')).not.toContain('32%');
  });

  it('offers the logout from the tooltip', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    activate(context as never);
    await settle();

    expect((meterItems()[0]!.tooltip as stub.MarkdownString).value).toContain(
      '[Log out](command:claudeUsage.logoutClaudeCode)',
    );
  });
});

describe('a closed window', () => {
  it('draws nothing when its reading ends later', async () => {
    let answer = (_response: unknown) => undefined as void;
    const fetchMock = vi.fn(() => new Promise((resolve) => (answer = resolve)));
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    context.subscriptions.forEach((disposable) => disposable.dispose());
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse({}, 404)));
    answer(jsonResponse(payload()));
    await vi.waitFor(() => expect(fs.existsSync(path.join(cacheDir, 'usage.json'))).toBe(true));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(stub.visibleItems()).toEqual([]);
  });
});

describe('a rejected Claude Code token', () => {
  it('is not tried again by a second window until it changes', async () => {
    delete process.env['CLAUDE_CODE_OAUTH_TOKEN'];
    vi.stubEnv('HOME', cacheDir);
    storedToken(Date.now() + 3_600_000);
    const fetchMock = vi.fn(() => Promise.resolve(jsonResponse({}, 401)));
    vi.stubGlobal('fetch', fetchMock);
    activate(context as never);
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    await vi.waitFor(() => expect(fs.existsSync(path.join(cacheDir, 'usage.json'))).toBe(true));

    const second = makeContext();
    activate(second as never);
    const recorded = () => JSON.parse(fs.readFileSync(path.join(cacheDir, 'usage.json'), 'utf8')) as CacheRecord;
    const signIns = () => stub.visibleItems().filter((item) => item.text === '$(sign-in) Claude usage');
    await vi.waitFor(() => expect(signIns()).toHaveLength(2));
    await stub.state.commands.get('claudeUsage.refresh')!();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(JSON.stringify(recorded())).not.toContain('stored-token');

    storedToken(Date.now() + 7_200_000);
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse(payload())));
    await stub.state.commands.get('claudeUsage.refresh')!();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    for (const disposable of second.subscriptions) {
      disposable.dispose();
    }
  });
});

describe('an expired Claude Code token', () => {
  it('leaves the last reading in place, and a renewed token is used at once', async () => {
    delete process.env['CLAUDE_CODE_OAUTH_TOKEN'];
    vi.stubEnv('HOME', cacheDir);
    storedToken(Date.now() - 1_000);
    const fetchMock = vi.fn(() => Promise.resolve(jsonResponse(payload())));
    vi.stubGlobal('fetch', fetchMock);
    const hourAgo = Date.now() - 3_600_000;
    const meters = [{ id: 'session', group: 'session', label: 'Session', shortLabel: '5h', title: 'Session', percent: 40, severity: 'normal' }];
    const saved = JSON.stringify({ updatedAt: hourAgo, snapshot: { meters, fetchedAt: hourAgo } });
    fs.writeFileSync(path.join(cacheDir, 'usage.json'), saved);
    activate(context as never);
    await vi.waitFor(() => expect(meterItems().map((item) => item.text)).toEqual([expect.stringContaining('40%')]));
    await stub.state.commands.get('claudeUsage.refresh')!();
    expect(fs.readFileSync(path.join(cacheDir, 'usage.json'), 'utf8')).toBe(saved);
    expect(fetchMock).not.toHaveBeenCalled();

    storedToken(Date.now() + 3_600_000);
    await stub.state.commands.get('claudeUsage.refresh')!();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(meterItems()[0]!.text).toContain('32%');
  });
});

describe('changing the login during a backoff', () => {
  it('asks at once instead of waiting for the retry time', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(jsonResponse(payload()))));
    const now = Date.now();
    fs.writeFileSync(
      path.join(cacheDir, 'usage.json'),
      JSON.stringify({ updatedAt: now - 1_000, retryUntil: now + 600_000, notice: 'Sign in to show Claude usage.', signIn: true }),
    );
    activate(context as never);
    await vi.waitFor(() => expect(stub.visibleItems().some((item) => item.text.includes('Claude usage'))).toBe(true));
    expect(meterItems()).toHaveLength(0);

    await stub.state.commands.get('claudeUsage.signOut')!();
    expect(meterItems()).toHaveLength(2);
  });
});
