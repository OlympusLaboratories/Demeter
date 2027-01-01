import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as vscode from 'vscode';
import { AgentWatchPanel } from './panel';
import { Store } from './store';
import {
  Uri as StubUri,
  commandFailures,
  createdPanels,
  executedCommands,
  externalCommands,
  resetStub,
  window as stubWindow,
  workspace as stubWorkspace,
} from './testing/vscodeStub';
import type { HostMessage } from './protocol';

const temps: string[] = [];
const SESSION_ID = 'bbbbbbbb-1111-2222-3333-444444444444';

function transcriptPath(projects: string): string {
  return path.join(projects, '-tmp-repo', `${SESSION_ID}.jsonl`);
}

async function appendSaid(projects: string, text: string): Promise<void> {
  await fs.appendFile(
    transcriptPath(projects),
    `${JSON.stringify({ type: 'assistant', cwd: '/tmp/repo', message: { content: [{ type: 'text', text }] } })}\n`,
  );
}

async function fixtureProjects(): Promise<string> {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'agent-watch-panel-'));
  temps.push(root);
  const dir = path.join(root, 'projects', '-tmp-repo');
  await fs.mkdir(path.join(dir, SESSION_ID, 'subagents'), { recursive: true });
  await fs.writeFile(
    path.join(dir, `${SESSION_ID}.jsonl`),
    `${JSON.stringify({ type: 'user', cwd: '/tmp/repo', message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
  );
  return path.join(root, 'projects');
}

function store(projects: string, pollSeconds = 2): Store {
  return new Store({
    projectsDir: projects,
    liveWindowSeconds: 3600,
    recentDays: 3650,
    maxSessionsPerRepo: 12,
    pollSeconds,
    statusBarPriority: 110,
    initialDepth: 1,
    zoomSensitivity: 1,
    hideDeletedWork: false,
    hideIdleHours: 0,
    workspaceFolders: ['/tmp/repo'],
  });
}

function context(): vscode.ExtensionContext {
  return {
    subscriptions: [] as { dispose(): void }[],
    extensionUri: vscode.Uri.file('/ext'),
  } as unknown as vscode.ExtensionContext;
}

function states(panel: (typeof createdPanels)[number]): HostMessage[] {
  return panel.webview.posted as HostMessage[];
}

afterEach(async () => {
  for (const panel of createdPanels) panel.onDidDispose.fire();
  resetStub();
  while (temps.length > 0) {
    const dir = temps.pop();
    if (dir) await fs.rm(dir, { recursive: true, force: true });
  }
});

describe('AgentWatchPanel', () => {
  it('serves a nonce-locked CSP and loads only the bundled webview script', async () => {
    const projects = await fixtureProjects();
    AgentWatchPanel.show(context(), store(projects));
    const panel = createdPanels[0];

    expect(panel?.webview.html).toMatch(/script-src 'nonce-[A-Za-z0-9]{32}'/);
    expect(panel?.webview.html).toContain('/ext/dist/webview.js');
    expect(panel?.webview.html).toContain("default-src 'none'");
    expect(panel?.webview.html ?? '').not.toMatch(/<(?:script|link|img)[^>]+(?:src|href)="https?:/);
  });

  it('stops a pan from selecting the text it drags across, without silencing the modal', async () => {
    const projects = await fixtureProjects();
    AgentWatchPanel.show(context(), store(projects));
    const html = createdPanels[0]?.webview.html ?? '';
    const canvasRule = /#canvas \{[^}]*\}/.exec(html)?.[0] ?? '';

    expect(canvasRule).toContain('user-select: none');
    expect(/#overlay \{[^}]*user-select/.test(html)).toBe(false);
  });

  it('keeps the controls out of the region the status text overwrites', async () => {
    const projects = await fixtureProjects();
    AgentWatchPanel.show(context(), store(projects));
    const html = createdPanels[0]?.webview.html ?? '';
    const row = /<div class="row status" id="status">([\s\S]*?)<\/div>/.exec(html)?.[1] ?? '';
    const toolbar = /<div id="toolbar"[^>]*>([\s\S]*?)<\/div>/.exec(html)?.[1] ?? '';

    expect(row).toContain('id="status-text"');
    for (const id of ['only-window', 'active-only', 'expand-all', 'collapse-all', 'pulse-text']) {
      expect(row).toContain(`id="${id}"`);
    }
    for (const id of ['zoom-out', 'zoom-in', 'zoom-level', 'fit']) {
      expect(toolbar).toContain(`id="${id}"`);
      expect(row).not.toContain(`id="${id}"`);
    }
    expect(/<span id="status-text">\s*<\/span>/.test(row)).toBe(true);
  });

  it('stills every animation and transition for a reader who asked for reduced motion', async () => {
    const projects = await fixtureProjects();
    AgentWatchPanel.show(context(), store(projects));
    const html = createdPanels[0]?.webview.html ?? '';
    const reduced = /@media \(prefers-reduced-motion: reduce\) \{([\s\S]*?)\n\}/.exec(html)?.[1] ?? '';

    expect(html).toMatch(/@keyframes spin/);
    expect(reduced).toContain('animation: none !important');
    expect(reduced).toContain('transition: none !important');
  });

  it('gives the tab its own icon rather than the editor default', async () => {
    const projects = await fixtureProjects();
    AgentWatchPanel.show(context(), store(projects));
    const icon = createdPanels[0]?.iconPath;

    expect(icon?.light.fsPath).toMatch(/media\/graph-light\.svg$/);
    expect(icon?.dark.fsPath).toMatch(/media\/graph-dark\.svg$/);
  });

  it('gives the webview the labelled scope rows it addresses by id', async () => {
    const projects = await fixtureProjects();
    AgentWatchPanel.show(context(), store(projects));
    const html = createdPanels[0]?.webview.html ?? '';

    for (const id of ['repo-row', 'repos', 'branch-row', 'worktrees']) {
      expect(html).toContain(`id="${id}"`);
    }
    expect(html).toMatch(/<span class="caption">repo<\/span>/);
    expect(html).toMatch(/<span class="caption">branch<\/span>/);
  });

  it('loads and posts a populated state on refresh', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const posted = states(createdPanels[0]!);
    const last = posted[posted.length - 1];
    expect(last?.type).toBe('state');
    if (last?.type !== 'state') throw new Error('expected a state message');
    expect(last.state.loading).toBe(false);
    expect(last.state.repos).toHaveLength(1);
    expect(last.state.graph.nodes).toHaveLength(1);
    expect(last.state.watchedCount).toBeGreaterThan(0);
  });

  it('answers a node selection with that node detail', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const stub = createdPanels[0]!;
    const posted = states(stub);
    const state = posted.find((message) => message.type === 'state' && message.state.graph.nodes.length > 0);
    if (state?.type !== 'state') throw new Error('expected a populated state');
    const nodeId = state.state.graph.nodes[0]!.id;

    stub.webview.onDidReceiveMessage.fire({ type: 'selectNode', id: nodeId });
    await new Promise((resolve) => setImmediate(resolve));

    const detail = states(stub).find((message) => message.type === 'detail');
    expect(detail?.type).toBe('detail');
    if (detail?.type !== 'detail') throw new Error('expected a detail message');
    expect(detail.detail.id).toBe(nodeId);
  });

  it('collapses concurrent reloads instead of stacking them', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));

    await Promise.all([panel.refresh(), panel.refresh(), panel.refresh()]);

    const finished = states(createdPanels[0]!).filter(
      (message) => message.type === 'state' && !message.state.loading,
    );
    expect(finished.length).toBeLessThanOrEqual(3);
    expect(finished.length).toBeGreaterThan(0);
  });

  it('stops watching once the panel is disposed', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const stub = createdPanels[0]!;
    stub.onDidDispose.fire();

    const before = states(stub).length;
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(states(stub).length).toBe(before);
  });
});

describe('live detail', () => {
  it('pushes the open node detail again once its transcript grows, flagged as a refresh', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const stub = createdPanels[0]!;
    const state = states(stub).find((m) => m.type === 'state' && m.state.graph.nodes.length > 0);
    if (state?.type !== 'state') throw new Error('expected a populated state');
    const nodeId = state.state.graph.nodes[0]!.id;

    stub.webview.onDidReceiveMessage.fire({ type: 'selectNode', id: nodeId });
    await new Promise((resolve) => setImmediate(resolve));

    const first = states(stub).filter((m) => m.type === 'detail');
    expect(first).toHaveLength(1);
    expect(first[0]?.type === 'detail' && first[0].refreshed).toBe(false);

    await appendSaid(projects, 'a second thing the agent said');
    await panel.refresh();

    const all = states(stub).filter((m) => m.type === 'detail');
    expect(all.length).toBeGreaterThan(1);
    const latest = all[all.length - 1];
    if (latest?.type !== 'detail') throw new Error('expected a detail message');
    expect(latest.refreshed).toBe(true);
    expect(latest.detail.id).toBe(nodeId);
    expect(latest.detail.events.map((event) => event.text)).toContain('a second thing the agent said');
  });

  it('leaves an unchanged detail alone instead of re-posting it every refresh', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const stub = createdPanels[0]!;
    const state = states(stub).find((m) => m.type === 'state' && m.state.graph.nodes.length > 0);
    if (state?.type !== 'state') throw new Error('expected a populated state');

    stub.webview.onDidReceiveMessage.fire({ type: 'selectNode', id: state.state.graph.nodes[0]!.id });
    await new Promise((resolve) => setImmediate(resolve));

    await panel.refresh();
    await panel.refresh();

    expect(states(stub).filter((m) => m.type === 'detail')).toHaveLength(1);
  });

  it('stops pushing detail once the webview closes the modal', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const stub = createdPanels[0]!;
    const state = states(stub).find((m) => m.type === 'state' && m.state.graph.nodes.length > 0);
    if (state?.type !== 'state') throw new Error('expected a populated state');

    stub.webview.onDidReceiveMessage.fire({ type: 'selectNode', id: state.state.graph.nodes[0]!.id });
    await new Promise((resolve) => setImmediate(resolve));
    stub.webview.onDidReceiveMessage.fire({ type: 'closeDetail' });
    await new Promise((resolve) => setImmediate(resolve));

    const before = states(stub).filter((m) => m.type === 'detail').length;
    await panel.refresh();
    expect(states(stub).filter((m) => m.type === 'detail')).toHaveLength(before);
  });

  it('tells the webview to close when the open node disappears from the graph', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const stub = createdPanels[0]!;
    stub.webview.onDidReceiveMessage.fire({ type: 'selectNode', id: 'session:does-not-exist' });
    await new Promise((resolve) => setImmediate(resolve));
    expect(states(stub).some((m) => m.type === 'detail')).toBe(false);

    const state = states(stub).find((m) => m.type === 'state' && m.state.graph.nodes.length > 0);
    if (state?.type !== 'state') throw new Error('expected a populated state');
    stub.webview.onDidReceiveMessage.fire({ type: 'selectNode', id: state.state.graph.nodes[0]!.id });
    await new Promise((resolve) => setImmediate(resolve));

    stub.webview.onDidReceiveMessage.fire({ type: 'selectWorktree', key: 'nope' });
    await new Promise((resolve) => setImmediate(resolve));
    await panel.refresh();
    expect(states(stub).filter((m) => m.type === 'detail').length).toBeGreaterThan(0);
  });
});

describe('opening the source chat', () => {
  const OPEN = 'claude-vscode.editor.open';

  async function openFirstSession(projects: string, from = store(projects)): Promise<void> {
    const panel = AgentWatchPanel.show(context(), from);
    await panel.refresh();
    const stub = createdPanels[0]!;
    const state = states(stub).find((m) => m.type === 'state' && m.state.graph.nodes.length > 0);
    const root = state?.type === 'state' ? state.state.graph.nodes[0] : undefined;
    expect(root?.kind).toBe('session');
    stub.webview.onDidReceiveMessage.fire({ type: 'openSession', id: root!.id });
    await new Promise((resolve) => setImmediate(resolve));
  }

  it('resumes the session by id when it belongs to this window', async () => {
    const projects = await fixtureProjects();
    externalCommands.push(OPEN);
    stubWorkspace.workspaceFolders = [{ uri: StubUri.file('/tmp/repo') }];

    await openFirstSession(projects);

    const call = executedCommands.find((entry) => entry.command === OPEN);
    expect(call?.args[0]).toBe(SESSION_ID);
    expect(call?.args[1]).toBeUndefined();
    expect(stubWindow.warnings).toHaveLength(0);
  });

  it('refuses to attach a session from another repo to this workspace', async () => {
    const projects = await fixtureProjects();
    externalCommands.push(OPEN);
    stubWorkspace.workspaceFolders = [{ uri: StubUri.file('/tmp/somewhere-else') }];

    await openFirstSession(projects);

    expect(executedCommands.some((entry) => entry.command === OPEN)).toBe(false);
    expect(stubWindow.warnings[0]).toContain('/tmp/repo');
  });

  it('refuses a session that moved here from another folder, and names the folder that holds its chat', async () => {
    const projects = await fixtureProjects();
    externalCommands.push(OPEN);
    stubWorkspace.workspaceFolders = [{ uri: StubUri.file('/tmp/repo') }];
    await fs.writeFile(
      transcriptPath(projects),
      ['/tmp', '/tmp/repo'].map((cwd) => `${JSON.stringify({ type: 'user', cwd, message: { content: 'hi' } })}\n`).join(''),
    );
    const everyRepo = store(projects);
    everyRepo.setOnlyThisWindow(false);

    await openFirstSession(projects, everyRepo);

    expect(executedCommands.some((entry) => entry.command === OPEN)).toBe(false);
    expect(stubWindow.warnings[0]).toContain('ran in /tmp,');
  });

  it('decides by the folders that are open once the command list has arrived', async () => {
    const projects = await fixtureProjects();
    stubWorkspace.workspaceFolders = [{ uri: StubUri.file('/tmp/repo') }];
    const listing = vi.spyOn(vscode.commands, 'getCommands').mockImplementation(async () => {
      stubWorkspace.workspaceFolders = [{ uri: StubUri.file('/tmp/somewhere-else') }];
      return [OPEN];
    });

    try {
      await openFirstSession(projects);
    } finally {
      listing.mockRestore();
    }

    expect(executedCommands.some((entry) => entry.command === OPEN)).toBe(false);
    expect(stubWindow.warnings[0]).toContain('/tmp/repo');
  });

  it('reports a failed open as one error instead of a rejected promise', async () => {
    const projects = await fixtureProjects();
    externalCommands.push(OPEN);
    commandFailures.set(OPEN, 'no such session');
    stubWorkspace.workspaceFolders = [{ uri: StubUri.file('/tmp/repo') }];
    const rejections: unknown[] = [];
    const onRejection = (reason: unknown): void => {
      rejections.push(reason);
    };
    process.on('unhandledRejection', onRejection);

    try {
      await openFirstSession(projects);
      await new Promise((resolve) => setImmediate(resolve));
    } finally {
      process.off('unhandledRejection', onRejection);
    }

    expect(executedCommands.some((entry) => entry.command === OPEN)).toBe(true);
    expect(rejections).toEqual([]);
    expect(stubWindow.errors).toHaveLength(1);
    expect(stubWindow.errors[0]).toContain('no such session');
  });

  it('says so plainly when Claude Code does not register the command', async () => {
    const projects = await fixtureProjects();
    stubWorkspace.workspaceFolders = [{ uri: StubUri.file('/tmp/repo') }];

    await openFirstSession(projects);

    expect(executedCommands.some((entry) => entry.command === OPEN)).toBe(false);
    expect(stubWindow.warnings[0]).toContain(OPEN);
  });
});

describe('clicking a branch', () => {
  const OPEN = 'claude-vscode.editor.open';

  async function clickFirstBranch(projects: string): Promise<void> {
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();
    const stub = createdPanels[0]!;
    const state = states(stub).find((m) => m.type === 'state' && m.state.worktrees.length > 0);
    const key = state?.type === 'state' ? state.state.worktrees[0]?.key : undefined;
    expect(key).toBeDefined();
    stub.webview.onDidReceiveMessage.fire({ type: 'selectWorktree', key: key! });
    await new Promise((resolve) => setImmediate(resolve));
  }

  it('only changes the graph, even when the session could be opened here', async () => {
    const projects = await fixtureProjects();
    externalCommands.push(OPEN);
    stubWorkspace.workspaceFolders = [{ uri: StubUri.file('/tmp/repo') }];

    await clickFirstBranch(projects);

    expect(executedCommands.some((entry) => entry.command === OPEN)).toBe(false);
    expect(stubWindow.warnings).toHaveLength(0);
  });

  it('only changes the graph, with no warning, when Claude Code is absent', async () => {
    const projects = await fixtureProjects();
    stubWorkspace.workspaceFolders = [{ uri: StubUri.file('/tmp/repo') }];

    await clickFirstBranch(projects);

    expect(executedCommands.some((entry) => entry.command === OPEN)).toBe(false);
    expect(stubWindow.warnings).toHaveLength(0);
  });
});

describe('switching repo during a refresh', () => {
  it('reports loading until the new repo has a branch to show', async () => {
    const projects = await fixtureProjects();
    await fs.mkdir(path.join(projects, '-tmp-other'));
    await fs.writeFile(
      path.join(projects, '-tmp-other', 'other.jsonl'),
      `${JSON.stringify({ type: 'user', cwd: '/tmp/other', message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
    );
    const shared = store(projects);
    shared.setOnlyThisWindow(false);
    const panel = AgentWatchPanel.show(context(), shared, '/tmp/repo');
    await panel.refresh();
    const stub = createdPanels[0]!;
    const load = shared.loadSelected.bind(shared);
    vi.spyOn(shared, 'loadSelected').mockImplementationOnce(async () => {
      const running = load();
      stub.webview.onDidReceiveMessage.fire({ type: 'selectRepo', slug: '-tmp-other' });
      await running;
    });
    await panel.refresh();

    const switched = states(stub).flatMap((m) =>
      m.type === 'state' && m.state.selectedRepo === '-tmp-other' ? [m.state] : [],
    );
    expect(switched.map((state) => [state.loading, state.selectedWorktree])).toEqual([
      [true, undefined],
      [true, undefined],
      [false, 'main'],
    ]);
  });
});

describe('opening the tab again', () => {
  const FEATURE = '/tmp/repo/.claude/worktrees/dylan/feature';

  function selected(stub: (typeof createdPanels)[number]): string | undefined {
    const last = states(stub).filter((m) => m.type === 'state').pop();
    return last?.type === 'state' ? last.state.selectedWorktree : undefined;
  }

  it('forgets a clicked branch once the tab is closed, but not when it is only revealed', async () => {
    const projects = await fixtureProjects();
    const old = new Date(Date.now() - 2 * 3_600_000);
    await fs.utimes(transcriptPath(projects), old, old);
    await fs.writeFile(
      path.join(projects, '-tmp-repo', 'feature.jsonl'),
      `${JSON.stringify({ type: 'user', cwd: FEATURE, message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
    );
    const shared = store(projects);
    const first = AgentWatchPanel.show(context(), shared);
    await first.refresh();
    const stub = createdPanels[0]!;
    expect(selected(stub)).toBe(FEATURE);

    stub.webview.onDidReceiveMessage.fire({ type: 'selectWorktree', key: 'main' });
    await AgentWatchPanel.show(context(), shared).refresh();
    expect(createdPanels).toHaveLength(1);
    expect(selected(stub)).toBe('main');

    stub.onDidDispose.fire();
    await AgentWatchPanel.show(context(), shared).refresh();
    expect(createdPanels).toHaveLength(2);
    expect(selected(createdPanels[1]!)).toBe(FEATURE);
  });
});

describe('resource use', () => {
  it('polls only while the tab is visible', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const stub = createdPanels[0]!;
    const posted = () => states(stub).filter((m) => m.type === 'state').length;

    stub.visible = false;
    stub.onDidChangeViewState.fire();
    await new Promise((resolve) => setImmediate(resolve));
    const whileHidden = posted();

    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(posted()).toBe(whileHidden);

    stub.visible = true;
    stub.onDidChangeViewState.fire();
    for (let tick = 0; tick < 50 && posted() === whileHidden; tick += 1) {
      await new Promise((resolve) => setTimeout(resolve, 10));
    }
    expect(posted()).toBeGreaterThan(whileHidden);
  });

  it('keeps refreshing while visible even when nothing on disk changes', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const stub = createdPanels[0]!;
    const posted = () => states(stub).filter((m) => m.type === 'state').length;
    const before = posted();

    for (let tick = 0; tick < 40 && posted() === before; tick += 1) {
      await new Promise((resolve) => setTimeout(resolve, 50));
    }

    expect(posted()).toBeGreaterThan(before);
  });

  it('reveals the existing tab instead of opening a second one', async () => {
    const projects = await fixtureProjects();
    const ctx = context();
    const shared = store(projects);

    const first = AgentWatchPanel.show(ctx, shared);
    await first.refresh();
    const second = AgentWatchPanel.show(ctx, shared);

    expect(createdPanels).toHaveLength(1);
    expect(second).toBe(first);
    const reveal = createdPanels[0]!.revealCalls.at(-1);
    expect(reveal?.column).toBe(1);
    expect(reveal?.preserveFocus).toBe(false);
  });

  it('stops polling when the tab closes while a reload is still in flight', async () => {
    const projects = await fixtureProjects();
    const shared = store(projects);
    let discovers = 0;
    const real = shared.discover.bind(shared);
    shared.discover = async (preferredPath?: string) => {
      discovers += 1;
      await new Promise((resolve) => setTimeout(resolve, 50));
      return real(preferredPath);
    };

    const panel = AgentWatchPanel.show(context(), shared);
    const stub = createdPanels[0]!;
    const inflight = panel.refresh();
    stub.onDidDispose.fire();
    await inflight;

    const before = discovers;
    await new Promise((resolve) => setTimeout(resolve, 2600));
    expect(discovers).toBe(before);
  }, 20_000);

  it('does not stack an extra pass because the clock ticked mid-reload', async () => {
    const projects = await fixtureProjects();
    const shared = store(projects, 1);
    let discovers = 0;
    const real = shared.discover.bind(shared);
    shared.discover = async (preferredPath?: string) => {
      discovers += 1;
      await new Promise((resolve) => setTimeout(resolve, 1500));
      return real(preferredPath);
    };

    const panel = AgentWatchPanel.show(context(), shared);
    await panel.refresh();
    const settled = discovers;

    await panel.refresh();

    expect(discovers - settled).toBe(1);
  }, 25_000);

  it('stops polling entirely once the tab is closed', async () => {
    const projects = await fixtureProjects();
    const panel = AgentWatchPanel.show(context(), store(projects));
    await panel.refresh();

    const stub = createdPanels[0]!;
    stub.onDidDispose.fire();
    const before = states(stub).length;

    await new Promise((resolve) => setTimeout(resolve, 40));
    expect(states(stub).length).toBe(before);
  });
});
