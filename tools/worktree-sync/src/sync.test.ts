import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { afterAll, beforeAll, beforeEach, describe, expect, it } from 'vitest';
import { activate } from './extension';
import {
  makeGroup,
  makeTab,
  makeTerminal,
  onDidChangeActiveTerminal,
  onDidChangeTabs,
  resetState,
  state,
  type StubGroup,
  type StubTab,
  type StubTerminal,
} from './testing/vscodeStub';

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));
const settle = () => sleep(320);

let root: string;
let repo: string;
const worktree = (name: string) => path.join(repo, '.claude', 'worktrees', 'dylan', name);

const aiTitle = (title: string, sessionId: string) =>
  JSON.stringify({ type: 'ai-title', aiTitle: title, sessionId });
const message = (cwd: string, sessionId: string) =>
  JSON.stringify({ type: 'user', cwd, sessionId });
const customTitle = (title: string, sessionId: string) =>
  JSON.stringify({ type: 'custom-title', customTitle: title, sessionId });
const lastPrompt = (prompt: string, sessionId: string) =>
  JSON.stringify({ type: 'last-prompt', lastPrompt: prompt, sessionId });
const worktreeState = (worktreePath: string, sessionId: string) =>
  JSON.stringify({
    type: 'worktree-state',
    worktreeSession: { worktreePath, worktreeName: path.basename(worktreePath) },
    sessionId,
  });

async function writeSession(
  dir: string,
  sessionId: string,
  lines: string[],
  mtime?: Date,
): Promise<void> {
  const target = path.join(root, 'projects', dir);
  await fs.mkdir(target, { recursive: true });
  const file = path.join(target, `${sessionId}.jsonl`);
  await fs.writeFile(file, lines.join('\n'), 'utf8');
  const stamp = mtime ?? new Date(Date.now() - 60_000);
  await fs.utimes(file, stamp, stamp);
}

async function touchSession(dir: string, sessionId: string): Promise<void> {
  const file = path.join(root, 'projects', dir, `${sessionId}.jsonl`);
  const now = new Date();
  await fs.utimes(file, now, now);
}

async function ageSession(dir: string, sessionId: string): Promise<void> {
  const file = path.join(root, 'projects', dir, `${sessionId}.jsonl`);
  const old = new Date(Date.now() - 60_000);
  await fs.utimes(file, old, old);
}

beforeAll(async () => {
  root = await fs.mkdtemp(path.join(os.tmpdir(), 'worktree-sync-'));
  repo = path.join(root, 'gridmatic-dev');

  await writeSession('wt-2401', 's2401', [
    message(repo, 's2401'),
    worktreeState(worktree('PLAT-2401'), 's2401'),
    aiTitle('PLAT-2401', 's2401'),
  ]);
  await writeSession('wt-2405', 's2405', [
    worktreeState(worktree('PLAT-2405'), 's2405'),
    aiTitle('PLAT-2405', 's2405'),
  ]);
  await writeSession('wt-2406', 's2406', [
    worktreeState(worktree('PLAT-2406'), 's2406'),
    aiTitle('PLAT-2406 fix', 's2406'),
  ]);
  await writeSession('wt-2407', 's2407', [
    worktreeState(worktree('PLAT-2407'), 's2407'),
    customTitle('PLAT-2407', 's2407'),
  ]);
  // A worktree session whose generated title is wrong, so it is only findable by
  // its worktree name; an older repo-root session already claims that name as a
  // title; and the rename itself lands in a stub with no location at all.
  await writeSession(
    'wt-2472',
    's2472',
    [
      worktreeState(worktree('PLAT-2472'), 's2472'),
      aiTitle('Monitor MR 761 merge then run fix-linear on PLAT-2472', 's2472'),
    ],
    new Date('2026-09-02T19:42:00Z'),
  );
  await writeSession(
    'repo-2472',
    's2472root',
    [aiTitle('PLAT-2472', 's2472root'), message(repo, 's2472root')],
    new Date('2026-09-02T18:50:00Z'),
  );
  await writeSession('repo-stub', 's2472stub', [customTitle('PLAT-2472', 's2472stub')]);

  await writeSession('repo', 's2819', [
    message(repo, 's2819'),
    lastPrompt('/fix-linear PLAT-2819', 's2819'),
    worktreeState(worktree('PLAT-2819'), 's2819'),
  ]);
  await writeSession('repo', 's2922', [
    message(repo, 's2922'),
    lastPrompt('/fix-linear dylan/PLAT-2922', 's2922'),
    worktreeState(worktree('PLAT-2922'), 's2922'),
  ]);
  await writeSession('repo', 's3001', [
    lastPrompt('/fix-linear dylan/PLAT-3001', 's3001'),
    worktreeState(worktree('PLAT-3001'), 's3001'),
  ]);
  await writeSession('repo', 's3002', [
    lastPrompt('/fix-linear dylan/PLAT-3002', 's3002'),
    worktreeState(worktree('PLAT-3002'), 's3002'),
  ]);

  await writeSession('repo-a', 's2408', [aiTitle('PLAT-2408', 's2408'), message(repo, 's2408')]);
  await writeSession('repo-b', 'schat', [
    aiTitle('Chat context check', 'schat'),
    message(repo, 'schat'),
  ]);
});

afterAll(async () => {
  await fs.rm(root, { recursive: true, force: true });
});

interface Fixture {
  group: StubGroup;
  tabNew: StubTab;
  tab2401: StubTab;
  tab2405: StubTab;
  tab2406: StubTab;
  tab2407: StubTab;
  tab2408: StubTab;
  tabChat: StubTab;
  t2401: StubTerminal;
  t2405: StubTerminal;
  t2406: StubTerminal;
  t2407: StubTerminal;
  t2401Nested: StubTerminal;
  tRepo: StubTerminal;
}

let f: Fixture;

function activateTab(tab: StubTab): void {
  for (const candidate of f.group.tabs) {
    candidate.isActive = false;
  }
  tab.isActive = true;
  f.group.activeTab = tab;
}

beforeEach(async () => {
  resetState();
  state.config.projectsDir = path.join(root, 'projects');

  const group = makeGroup(1);
  const tabNew = makeTab('Claude Code', group);
  const tab2401 = makeTab('PLAT-2401', group);
  const tab2405 = makeTab('PLAT-2405', group);
  const tab2406 = makeTab('PLAT-2406', group);
  const tab2407 = makeTab('PLAT-2407', group);
  const tab2408 = makeTab('PLAT-2408', group);
  const tabChat = makeTab('Chat context check', group);
  group.tabs = [tabNew, tab2401, tab2405, tab2406, tab2407, tab2408, tabChat];
  state.tabGroups = [group];

  const t2401 = makeTerminal('zsh 2401', worktree('PLAT-2401'));
  const t2405 = makeTerminal('zsh 2405', worktree('PLAT-2405'));
  const t2406 = makeTerminal('zsh 2406', worktree('PLAT-2406'));
  const t2407 = makeTerminal('zsh 2407', worktree('PLAT-2407'));
  const t2401Nested = makeTerminal('zsh nested', path.join(worktree('PLAT-2401'), 'apps/iam'));
  const tRepo = makeTerminal('zsh repo', repo);
  state.terminals = [t2401, t2405, t2406, t2407, t2401Nested, tRepo];

  f = {
    group,
    tabNew,
    tab2401,
    tab2405,
    tab2406,
    tab2407,
    tab2408,
    tabChat,
    t2401,
    t2405,
    t2406,
    t2407,
    t2401Nested,
    tRepo,
  };

  activate({ subscriptions: [] } as never);
  await settle();
  state.showCalls = [];
  state.commandCalls = [];
});

describe('activation', () => {
  it('registers its commands and builds the index', async () => {
    const manifest = JSON.parse(await fs.readFile(path.join(__dirname, '..', 'package.json'), 'utf8'));
    const contributed = manifest.contributes.commands.map((entry: { command: string }) => entry.command);
    expect([...state.registered.keys()].sort()).toEqual(contributed.sort());
    expect(state.logLines.some((line) => line.includes('indexed'))).toBe(true);
  });

  it('activates cleanly against the whole vscode surface it touches', async () => {
    const extRoot = await fs.mkdtemp(path.join(os.tmpdir(), 'worktree-sync-ext-'));
    await fs.mkdir(path.join(extRoot, 'dylanlarrabee.worktree-sync-0.1.12'));
    state.extension = {
      packageJSON: { version: '0.1.12' },
      extensionPath: path.join(extRoot, 'dylanlarrabee.worktree-sync-0.1.12'),
    };
    state.logLines = [];

    activate({ subscriptions: [] } as never);
    await settle();

    expect(state.logLines.some((line) => line.includes('newest installed'))).toBe(true);
    expect(state.warningMessages).toEqual([]);
  });

  it('warns when a newer build is installed than the one running', async () => {
    const extRoot = await fs.mkdtemp(path.join(os.tmpdir(), 'worktree-sync-ext-'));
    await fs.mkdir(path.join(extRoot, 'dylanlarrabee.worktree-sync-0.1.12'));
    await fs.mkdir(path.join(extRoot, 'dylanlarrabee.worktree-sync-0.2.0'));
    state.extension = {
      packageJSON: { version: '0.1.12' },
      extensionPath: path.join(extRoot, 'dylanlarrabee.worktree-sync-0.1.12'),
    };
    state.warningChoice = 'Reload Window';
    state.logLines = [];
    state.commandCalls = [];

    activate({ subscriptions: [] } as never);
    await settle();

    expect(state.logLines.some((line) => line.includes('reload required'))).toBe(true);
    expect(state.warningMessages.join(' ')).toContain('0.2.0');
    expect(state.commandCalls).toContain('workbench.action.reloadWindow');
  });
});

describe('Claude tab to terminal', () => {
  it('reveals the matching terminal without stealing focus', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual(['zsh 2401:preserveFocus=true']);
  });

  it('follows a switch to another tab', async () => {
    activateTab(f.tab2405);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual(['zsh 2405:preserveFocus=true']);
  });

  it('matches a tab named after its worktree when the ai title differs', async () => {
    activateTab(f.tab2406);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual(['zsh 2406:preserveFocus=true']);
  });

  it('matches a manually renamed tab that has only a custom-title', async () => {
    activateTab(f.tab2407);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual(['zsh 2407:preserveFocus=true']);
  });

  it('prefers the worktree over a repo-root session that claims the same name', async () => {
    const tab2472 = makeTab('PLAT-2472', f.group);
    f.group.tabs = [...f.group.tabs, tab2472];
    const t2472 = makeTerminal('zsh 2472', worktree('PLAT-2472'));
    state.terminals = [...state.terminals, t2472];

    activateTab(tab2472);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual(['zsh 2472:preserveFocus=true']);
  });

  it('does nothing for a tab with no session on disk', async () => {
    activateTab(f.tabNew);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual([]);
    expect(state.logLines.some((l) => l.includes('"Claude Code"') && l.includes('no worktree'))).toBe(true);
  });

  it('does nothing when no terminal is open for the worktree', async () => {
    state.terminals = [f.tRepo];
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual([]);
    expect(state.logLines.some((l) => l.includes('no terminal open'))).toBe(true);
  });
});

describe('Claude tab labelled by its prompt', () => {
  async function showFor(label: string, names: string[]): Promise<string[]> {
    const tab = makeTab(label, f.group);
    f.group.tabs = [...f.group.tabs, tab];
    state.terminals = [
      ...state.terminals,
      ...names.map((name) => makeTerminal(`zsh ${name}`, worktree(name))),
    ];
    activateTab(tab);
    onDidChangeTabs.fire({});
    await settle();
    return state.showCalls;
  }

  it('matches a tab showing the last prompt of a session with no title', async () => {
    expect(await showFor('/fix-linear PLAT-2819', ['PLAT-2819'])).toEqual([
      'zsh PLAT-2819:preserveFocus=true',
    ]);
  });

  it('matches a truncated prompt label by prefix, ignoring doubled spaces', async () => {
    expect(await showFor('/fix-linear  dylan/PLAT-292\u2026', ['PLAT-2922'])).toEqual([
      'zsh PLAT-2922:preserveFocus=true',
    ]);
  });

  it('skips a truncated label whose prefix fits sessions in different worktrees', async () => {
    expect(await showFor('/fix-linear dylan/PLAT-300\u2026', ['PLAT-3001', 'PLAT-3002'])).toEqual(
      [],
    );
  });
});

describe('terminal to Claude tab', () => {
  it('activates the matching tab and hands focus back', async () => {
    activateTab(f.tabNew);
    state.activeTerminal = f.t2401;
    onDidChangeActiveTerminal.fire(f.t2401);
    await settle();
    expect(state.commandCalls).toEqual([
      'workbench.action.focusFirstEditorGroup',
      `workbench.action.openEditorAtIndex(${f.group.tabs.indexOf(f.tab2401)})`,
      'workbench.action.terminal.focus',
    ]);
  });

  it('maps a subdirectory to its enclosing worktree, not the repo root', async () => {
    activateTab(f.tabNew);
    state.activeTerminal = f.t2401Nested;
    onDidChangeActiveTerminal.fire(f.t2401Nested);
    await settle();
    expect(state.commandCalls).toContain(
      `workbench.action.openEditorAtIndex(${f.group.tabs.indexOf(f.tab2401)})`,
    );
  });

  it('finds the worktree-named tab whose ai title differs', async () => {
    activateTab(f.tabNew);
    state.activeTerminal = f.t2406;
    onDidChangeActiveTerminal.fire(f.t2406);
    await settle();
    expect(state.commandCalls).toContain(
      `workbench.action.openEditorAtIndex(${f.group.tabs.indexOf(f.tab2406)})`,
    );
  });

  it('finds the manually renamed tab', async () => {
    activateTab(f.tabNew);
    state.activeTerminal = f.t2407;
    onDidChangeActiveTerminal.fire(f.t2407);
    await settle();
    expect(state.commandCalls).toContain(
      `workbench.action.openEditorAtIndex(${f.group.tabs.indexOf(f.tab2407)})`,
    );
  });

  it('skips rather than guessing when several tabs share a worktree', async () => {
    activateTab(f.tabNew);
    state.activeTerminal = f.tRepo;
    onDidChangeActiveTerminal.fire(f.tRepo);
    await settle();
    expect(state.commandCalls).toEqual([]);
    expect(state.logLines.some((line) => line.includes('ambiguous'))).toBe(true);
  });

  it('stays put when a matching tab is already active', async () => {
    activateTab(f.tab2408);
    state.activeTerminal = f.tRepo;
    onDidChangeActiveTerminal.fire(f.tRepo);
    await settle();
    expect(state.commandCalls).toEqual([]);
  });
});

describe('background session activity', () => {
  it('does not move the terminal when a finishing session reveals its own tab', async () => {
    activateTab(f.tab2405);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];

    // The user is working in a terminal, not clicking tabs.
    state.activeTerminal = f.t2405;
    onDidChangeActiveTerminal.fire(f.t2405);
    await settle();
    state.showCalls = [];
    state.commandCalls = [];

    // PLAT-2401 finishes: it writes to its transcript and reveals its panel, so
    // VS Code reports its tab as active without the user having clicked it.
    await touchSession('wt-2401', 's2401');
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();

    expect(state.showCalls).toEqual([]);
    expect(state.logLines.some((l) => l.includes('leaving the terminal alone'))).toBe(true);
  });

  it('follows a reveal when the user was last clicking tabs, not using a terminal', async () => {
    activateTab(f.tab2405);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];

    await touchSession('wt-2401', 's2401');
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();

    expect(state.showCalls).toEqual(['zsh 2401:preserveFocus=true']);
  });

  it('follows the active tab on demand even when the guard would block it', async () => {
    activateTab(f.tab2405);
    onDidChangeTabs.fire({});
    await settle();
    state.activeTerminal = f.t2405;
    onDidChangeActiveTerminal.fire(f.t2405);
    await settle();
    state.showCalls = [];

    await touchSession('wt-2401', 's2401');
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual([]);

    await state.registered.get('worktreeSync.followActiveTab')?.();
    await settle();
    expect(state.showCalls).toEqual(['zsh 2401:preserveFocus=true']);
  });

  it('recovers automatically: reveal is ignored, then clicking that tab follows it', async () => {
    // You are working in the PLAT-2405 terminal.
    activateTab(f.tab2405);
    onDidChangeTabs.fire({ changed: [f.tab2405] });
    await settle();
    state.activeTerminal = f.t2405;
    onDidChangeActiveTerminal.fire(f.t2405);
    await settle();
    state.showCalls = [];

    // PLAT-2401 finishes and reveals its own tab. Terminal must not move.
    await touchSession('wt-2401', 's2401');
    activateTab(f.tab2401);
    onDidChangeTabs.fire({ changed: [f.tab2401] });
    await settle();
    expect(state.showCalls).toEqual([]);

    // You then click that already-active tab. Claude clears its "done" icon,
    // which fires a change event naming the tab. The session is quiet by now.
    await ageSession('wt-2401', 's2401');
    onDidChangeTabs.fire({ changed: [f.tab2401] });
    await settle();
    expect(state.showCalls).toEqual(['zsh 2401:preserveFocus=true']);
  });

  it('a different session finishing does not un-stick the pending tab', async () => {
    activateTab(f.tab2405);
    onDidChangeTabs.fire({ changed: [f.tab2405] });
    await settle();
    state.activeTerminal = f.t2405;
    onDidChangeActiveTerminal.fire(f.t2405);
    await settle();
    state.showCalls = [];

    await touchSession('wt-2401', 's2401');
    activateTab(f.tab2401);
    onDidChangeTabs.fire({ changed: [f.tab2401] });
    await settle();
    expect(state.showCalls).toEqual([]);

    // PLAT-2406 finishes in the background: names a different tab, so ignored.
    await ageSession('wt-2401', 's2401');
    onDidChangeTabs.fire({ changed: [f.tab2406] });
    await settle();
    expect(state.showCalls).toEqual([]);
  });

  it('still follows a click on a session that has been idle', async () => {
    await ageSession('wt-2401', 's2401');
    activateTab(f.tab2405);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];

    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();

    expect(state.showCalls).toEqual(['zsh 2401:preserveFocus=true']);
  });

  it('does not move the terminal when a background tab gains a dot', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];

    // A background session finishes: VS Code re-reconciles the group, which
    // transiently leaves it with no active tab, then restores it.
    f.group.activeTab = undefined;
    onDidChangeTabs.fire({});
    f.group.activeTab = f.tab2401;
    onDidChangeTabs.fire({});
    await settle();

    expect(state.showCalls).toEqual([]);
  });

  it('ignores a background editor group whose active tab changes', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];

    // A second group the user is not looking at; its Claude session finishes and
    // VS Code re-marks that tab active inside its own group.
    const background = makeGroup(2);
    const tab2406bg = makeTab('PLAT-2406', background);
    background.tabs = [tab2406bg];
    background.activeTab = undefined;
    state.tabGroups = [f.group, background];
    state.activeGroupIndex = 0;
    onDidChangeTabs.fire({});

    background.activeTab = tab2406bg;
    onDidChangeTabs.fire({});
    await settle();

    expect(state.showCalls).toEqual([]);
  });

  it('does follow a switch the user makes inside a second group', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];

    const second = makeGroup(2);
    const tab2406b = makeTab('PLAT-2406', second);
    second.tabs = [tab2406b];
    second.activeTab = tab2406b;
    tab2406b.isActive = true;
    state.tabGroups = [f.group, second];
    state.activeGroupIndex = 1;
    onDidChangeTabs.fire({});
    await settle();

    expect(state.showCalls).toEqual(['zsh 2406:preserveFocus=true']);
  });

  it('does not move the terminal when a finished session regenerates the active tab title', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];

    // The user has not switched tabs. Claude regenerates the title on the tab
    // they are sitting on, and it now happens to name another worktree.
    f.tab2401.label = 'PLAT-2405';
    onDidChangeTabs.fire({});
    await settle();

    expect(state.showCalls).toEqual([]);
  });

  it('does not act on a tab that stopped being active before the debounce elapsed', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];
    state.config.debounceMs = 120;

    // A transient blip marks another session's tab active; it settles back
    // before the debounce fires, with no further event.
    f.group.activeTab = f.tab2406;
    onDidChangeTabs.fire({});
    await sleep(30);
    f.group.activeTab = f.tab2401;
    await sleep(500);

    expect(state.showCalls).toEqual([]);
  });

  it('does not re-sync when the active tab only regenerates its title', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];

    onDidChangeTabs.fire({});
    onDidChangeTabs.fire({});
    await settle();

    expect(state.showCalls).toEqual([]);
  });

  it('still follows a real switch made right after background churn', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    state.showCalls = [];

    f.group.activeTab = undefined;
    onDidChangeTabs.fire({});
    f.group.activeTab = f.tab2401;
    onDidChangeTabs.fire({});
    await settle();

    activateTab(f.tab2405);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual(['zsh 2405:preserveFocus=true']);
  });
});

describe('loop safety', () => {
  it('does nothing when both sides already agree', async () => {
    activateTab(f.tab2401);
    state.activeTerminal = f.t2401;
    onDidChangeActiveTerminal.fire(f.t2401);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.commandCalls).toEqual([]);
    expect(state.showCalls).toEqual([]);
  });

  it('does not lose a tab switch that lands while a previous sync is settling', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await sleep(40);
    expect(state.showCalls).toEqual(['zsh 2401:preserveFocus=true']);

    activateTab(f.tab2405);
    onDidChangeTabs.fire({});
    await sleep(700);
    expect(state.showCalls).toContain('zsh 2405:preserveFocus=true');
  });

  it('does not lose a tab switch that lands while background tabs are churning', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await sleep(40);

    activateTab(f.tab2406);
    onDidChangeTabs.fire({});
    onDidChangeTabs.fire({});
    onDidChangeTabs.fire({});
    await sleep(700);
    expect(state.showCalls).toContain('zsh 2406:preserveFocus=true');
  });

  it('settles after a tab switch instead of ping-ponging', async () => {
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await sleep(600);
    expect(state.showCalls).toEqual(['zsh 2401:preserveFocus=true']);
    expect(state.commandCalls).toEqual([]);
  });
});

describe('settings', () => {
  it('tabToTerminal suppresses the terminal-driven direction', async () => {
    state.config.direction = 'tabToTerminal';
    activateTab(f.tabNew);
    state.activeTerminal = f.t2401;
    onDidChangeActiveTerminal.fire(f.t2401);
    await settle();
    expect(state.commandCalls).toEqual([]);
  });

  it('terminalToTab suppresses the tab-driven direction', async () => {
    state.config.direction = 'terminalToTab';
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    await settle();
    expect(state.showCalls).toEqual([]);
  });

  it('disabled means inert in both directions', async () => {
    state.config.enabled = false;
    activateTab(f.tab2401);
    onDidChangeTabs.fire({});
    onDidChangeActiveTerminal.fire(f.t2405);
    await settle();
    expect(state.showCalls).toEqual([]);
    expect(state.commandCalls).toEqual([]);
  });
});

describe('diagnostics', () => {
  it('explains what resolved, what did not, and what is ambiguous', async () => {
    state.logLines = [];
    await state.registered.get('worktreeSync.diagnostics')?.();
    const report = state.logLines.join('\n');

    expect(report).toContain('--- Claude tabs ---');
    expect(report).toContain(worktree('PLAT-2401'));
    expect(report).toContain('UNRESOLVED (no session on disk with this title or worktree name)');
    expect(report).toContain('--- Ambiguous');
    expect(report).toContain('"PLAT-2408"');
    expect(report).toContain('cwd=');
  });

  it('reports a terminal with no shell integration rather than crashing', async () => {
    state.terminals = [makeTerminal('bare zsh', undefined)];
    state.logLines = [];
    await state.registered.get('worktreeSync.diagnostics')?.();
    expect(state.logLines.join('\n')).toContain('NO CWD (shell integration not ready)');
  });
});
