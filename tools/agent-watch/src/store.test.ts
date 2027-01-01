import { execFile } from 'node:child_process';
import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { promisify } from 'node:util';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { slugForPath } from './paths';
import { GitFacts } from './repos';
import { Store, type StoreSettings } from './store';

vi.mock('node:os', async (importActual) => ({
  ...(await importActual<typeof import('node:os')>()),
  uptime: () => 24 * 60 * 60,
}));

const run = promisify(execFile);

const SESSION_ID = 'aaaaaaaa-1111-2222-3333-444444444444';

const temps: string[] = [];

async function fixture(): Promise<{ projects: string; transcript: string; subagents: string }> {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'agent-watch-store-'));
  temps.push(root);
  const projects = path.join(root, 'projects');
  const slug = '-tmp-repo';
  const sessionId = SESSION_ID;
  const dir = path.join(projects, slug);
  const subagents = path.join(dir, sessionId, 'subagents');
  await fs.mkdir(subagents, { recursive: true });

  const transcript = path.join(dir, `${sessionId}.jsonl`);
  await fs.writeFile(
    transcript,
    `${JSON.stringify({ type: 'user', cwd: '/tmp/repo', gitBranch: 'main', message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
  );
  return { projects, transcript, subagents };
}

function settings(projects: string): StoreSettings {
  return {
    projectsDir: projects,
    liveWindowSeconds: 3600,
    recentDays: 3650,
    maxSessionsPerRepo: 12,
    pollSeconds: 2,
    statusBarPriority: 110,
    initialDepth: 1,
    zoomSensitivity: 1,
    hideDeletedWork: false,
    hideIdleHours: 0,
    workspaceFolders: ['/tmp/repo'],
  };
}

async function gitWorktreePair(): Promise<{ projects: string; main: string; sibling: string }> {
  const root = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'agent-watch-git-')));
  temps.push(root);
  const main = path.join(root, 'app');
  const sibling = path.join(root, 'app-feature');
  const env = { ...process.env, GIT_CONFIG_GLOBAL: '/dev/null', GIT_CONFIG_NOSYSTEM: '1' };
  await fs.mkdir(main);
  await run('git', ['init', '-q'], { cwd: main, env });
  await run('git', ['worktree', 'add', '-q', '--orphan', '-b', 'feature', sibling], { cwd: main, env });
  return { projects: path.join(root, 'projects'), main, sibling };
}

async function gitIn(cwd: string, ...args: string[]): Promise<void> {
  const env = { ...process.env, GIT_CONFIG_GLOBAL: '/dev/null', GIT_CONFIG_NOSYSTEM: '1' };
  await run('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'protocol.file.allow=always', ...args], { cwd, env });
}

async function outsideGit(): Promise<string> {
  const dir = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'agent-watch-outside-')));
  temps.push(dir);
  return dir;
}

async function sessionIn(projects: string, cwd: string, slug = '-app'): Promise<void> {
  const dir = path.join(projects, slug);
  await fs.mkdir(dir, { recursive: true });
  await fs.writeFile(
    path.join(dir, `${slug}-session.jsonl`),
    `${JSON.stringify({ type: 'user', cwd, message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
  );
}

async function branchSession(projects: string, slug: string, cwd: string): Promise<string> {
  const dir = path.join(projects, slug);
  await fs.mkdir(dir, { recursive: true });
  const file = path.join(dir, `${path.basename(cwd)}-session.jsonl`);
  await fs.writeFile(
    file,
    `${JSON.stringify({ type: 'user', cwd, message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
  );
  return file;
}

async function touch(file: string): Promise<void> {
  const now = new Date();
  await fs.utimes(file, now, now);
}

async function stale(...files: string[]): Promise<void> {
  const when = new Date(Date.now() - 2 * 60 * 60 * 1000);
  for (const file of files) await fs.utimes(file, when, when);
}

async function reviewRun(
  projects: string,
  name: string,
  record: Record<string, unknown>,
  events: Record<string, Record<string, unknown>[]> = {},
): Promise<string> {
  const dir = path.join(path.dirname(projects), 'review-runs', name);
  await fs.mkdir(dir, { recursive: true });
  for (const [agentId, lines] of Object.entries(events)) {
    await fs.mkdir(path.join(dir, `agent-${agentId}`));
    await fs.writeFile(
      path.join(dir, `agent-${agentId}`, 'events.jsonl'),
      lines.map((line) => `${JSON.stringify(line)}\n`).join(''),
    );
  }
  await fs.writeFile(path.join(dir, 'run.json'), JSON.stringify({ runId: name, workflowName: 'review-code · codex', ...record }));
  return dir;
}

function reviewer(agentId: string, phaseTitle: string, state: string, model = 'gpt-6.2-sol'): Record<string, unknown> {
  return { type: 'workflow_agent', agentId, label: `${phaseTitle}:${agentId}`, phaseTitle, state, model, effort: 'high' };
}

const REVIEW_PHASES = [{ title: 'Review' }, { title: 'Verify' }];
const NO_SUCH_PID = 2 ** 30;

async function loaded(projects: string): Promise<Store> {
  const store = new Store({ ...settings(projects), initialDepth: 3 });
  await store.discover();
  await store.loadSelected();
  store.setActiveOnly(false);
  return store;
}

afterEach(async () => {
  while (temps.length > 0) {
    const dir = temps.pop();
    if (dir) await fs.rm(dir, { recursive: true, force: true });
  }
});

describe('Store', () => {
  it('discovers a repo, loads its session, and exposes what to watch', async () => {
    const { projects, transcript, subagents } = await fixture();
    const store = new Store(settings(projects));

    await store.discover();
    await store.loadSelected();
    const view = store.view(false);

    expect(view.repos).toHaveLength(1);
    expect(view.repos[0]?.label).toBe('repo');
    expect(view.worktrees).toHaveLength(1);
    expect(view.graph.nodes).toHaveLength(1);
    expect(view.graph.nodes[0]?.status).toBe('live');

    expect(store.watchTargets()).toContain(transcript);
    expect(store.watchTargets()).toContain(subagents);
  });

  it('drops a project directory that is not inside a git repository', async () => {
    const { projects } = await fixture();
    const store = new Store({ ...settings(projects), workspaceFolders: [], hideDeletedWork: true });

    await store.discover();
    await store.loadSelected();

    expect(store.view(false).repos).toHaveLength(0);
  });

  it('keeps that directory when the filter is turned off', async () => {
    const { projects } = await fixture();
    const store = new Store(settings(projects));

    await store.discover();
    await store.loadSelected();

    expect(store.view(false).repos).toHaveLength(1);
    expect(store.view(false).removedCount).toBe(0);
  });

  it('never reports an empty world while it is reloading', async () => {
    const { projects } = await fixture();
    const store = new Store(settings(projects));
    await store.discover();
    await store.loadSelected();

    const before = store.view(false);
    expect(before.graph.nodes.length).toBeGreaterThan(0);

    const inflight = store.loadSelected();
    const during = store.view(false);
    await inflight;

    expect(during.graph.nodes).toHaveLength(before.graph.nodes.length);
    expect(during.worktrees).toHaveLength(before.worktrees.length);
  });

  it('does not let a click vanish into a reload', async () => {
    const { projects, subagents } = await fixture();
    await fs.writeFile(path.join(subagents, 'agent-a1.meta.json'), JSON.stringify({ description: 'worker' }));
    await fs.writeFile(path.join(subagents, 'agent-a1.jsonl'), '');

    const store = new Store(settings(projects));
    await store.discover();
    await store.loadSelected();
    expect(store.view(false).graph.nodes.some((node) => node.id === 'agent:a1')).toBe(true);

    const inflight = store.loadSelected();
    const toggled = store.toggleNode(`session:${SESSION_ID}`);
    await inflight;

    expect(toggled).toBe(false);
    expect(store.view(false).graph.nodes.find((n) => n.id === `session:${SESSION_ID}`)?.expanded).toBe(false);
  });

  it('puts the working repos first, each half by name, and only marks the window own repo', async () => {
    const { projects, transcript } = await fixture();
    await branchSession(projects, '-tmp-zeta', '/tmp/zeta');
    await branchSession(projects, '-tmp-Mid', '/tmp/Mid');
    await stale(transcript, await branchSession(projects, '-tmp-alpha', '/tmp/alpha'));

    const store = new Store({ ...settings(projects), workspaceFolders: [] });
    await store.discover('/tmp/repo');
    await store.loadSelected();
    const view = store.view(false);

    expect(view.selectedRepo).toBe('-tmp-repo');
    expect(view.repos.map((entry) => [entry.label, entry.liveCount])).toEqual([
      ['Mid', 1],
      ['zeta', 1],
      ['alpha', 0],
      ['repo', 0],
    ]);
    expect(view.repos.filter((entry) => entry.isWorkspace).map((entry) => entry.label)).toEqual(['repo']);
  });

  it('keeps a repo out of the working half when the graph hides its only waiting session as idle', async () => {
    const { projects, transcript } = await fixture();
    await fs.appendFile(
      transcript,
      `${JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', id: 'toolu_1', name: 'Bash', input: { command: 'sleep 600' } }] } })}\n`,
    );
    const old = new Date(Date.now() - 48 * 3_600_000);
    await fs.utimes(transcript, old, old);
    await branchSession(projects, '-tmp-zeta', '/tmp/zeta');

    const open = async (hideIdleHours: number): Promise<[number, [string, number][]]> => {
      const store = new Store({ ...settings(projects), workspaceFolders: [], hideIdleHours });
      await store.discover('/tmp/repo');
      await store.loadSelected();
      const view = store.view(false);
      return [view.graph.nodes.length, view.repos.map((entry) => [entry.label, entry.liveCount])];
    };

    expect(await open(24)).toEqual([0, [['zeta', 1], ['repo', 0]]]);
    expect(await open(0)).toEqual([1, [['repo', 1], ['zeta', 1]]]);
  });

  it('counts a repo that comes back before it is loaded again', async () => {
    const { projects } = await fixture();
    const store = new Store(settings(projects));
    await store.discover();
    await store.loadSelected();

    await fs.rename(projects, `${projects}-away`);
    await store.discover();
    await store.loadSelected();
    expect(store.view(false).repos).toHaveLength(0);

    await fs.rename(`${projects}-away`, projects);
    await store.discover();
    expect(store.view(true).repos.map((entry) => entry.liveCount)).toEqual([1]);
  });

  it('does not lend a repo the count of the one it replaces while it loads', async () => {
    const { projects } = await fixture();
    await stale(await branchSession(projects, '-tmp-alpha', '/tmp/alpha'));
    const store = new Store({ ...settings(projects), workspaceFolders: [] });
    await store.discover('/tmp/repo');
    await store.loadSelected();
    const order = (): [string, number][] => store.view(true).repos.map((entry) => [entry.label, entry.liveCount]);
    const before = order();

    store.selectRepo('-tmp-alpha');
    expect(order()).toEqual(before);
    await store.loadSelected();
    expect(order()).toEqual(before);
    expect(before).toEqual([
      ['repo', 1],
      ['alpha', 0],
    ]);
  });

  it('marks nothing when the window is not in any repo it can see', async () => {
    const { projects } = await fixture();
    const store = new Store(settings(projects));
    await store.discover('/tmp/somewhere-unrelated');
    await store.loadSelected();

    expect(store.view(false).repos.some((entry) => entry.isWorkspace)).toBe(false);
  });

  it('hides a repo it has found to be empty, and moves you off it', async () => {
    const { projects } = await fixture();
    const other = path.join(projects, '-tmp-elsewhere');
    await fs.mkdir(other, { recursive: true });
    await fs.writeFile(
      path.join(other, 'dddddddd-0000-0000-0000-000000000004.jsonl'),
      `${JSON.stringify({ type: 'user', cwd: '/tmp/elsewhere', message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
    );

    const store = new Store({ ...settings(projects), workspaceFolders: ['/tmp/elsewhere'] });
    store.setOnlyThisWindow(false);
    await store.discover();
    store.selectRepo('-tmp-repo');
    await store.loadSelected();
    expect(store.view(false).repos).toHaveLength(2);

    store.setOnlyThisWindow(true);
    await store.loadSelected();
    const view = store.view(false);

    expect(view.selectedRepo).toBe('-tmp-elsewhere');
    expect(view.repos.map((entry) => entry.slug)).toEqual(['-tmp-elsewhere']);
    expect(view.graph.nodes.length).toBeGreaterThan(0);
  });

  it('hides what is not working when active only is on, and says how much it hid', async () => {
    const { projects, transcript, subagents } = await fixture();
    await fs.writeFile(path.join(subagents, 'agent-a1.meta.json'), JSON.stringify({ description: 'finished' }));
    await fs.writeFile(path.join(subagents, 'agent-a1.jsonl'), '');
    await fs.writeFile(
      path.join(subagents, 'agent-a2.meta.json'),
      JSON.stringify({ description: 'still going', toolUseId: 'toolu_pending' }),
    );
    await fs.writeFile(path.join(subagents, 'agent-a2.jsonl'), '');
    await stale(transcript, path.join(subagents, 'agent-a1.jsonl'), path.join(subagents, 'agent-a2.jsonl'));

    const store = new Store({ ...settings(projects), liveWindowSeconds: 60 });
    await store.discover();
    await store.loadSelected();

    store.setActiveOnly(false);
    const everything = store.view(false);
    expect(everything.activeOnly).toBe(false);
    expect(everything.inactiveHidden).toBe(0);
    expect(everything.graph.nodes.map((node) => node.id)).toEqual([
      `session:${SESSION_ID}`,
      'agent:a1',
      'agent:a2',
    ]);

    store.setActiveOnly(true);
    const filtered = store.view(false);

    expect(filtered.activeOnly).toBe(true);
    expect(filtered.graph.nodes.map((node) => node.id)).toEqual([`session:${SESSION_ID}`, 'agent:a2']);
    expect(filtered.inactiveHidden).toBe(1);

    store.setActiveOnly(false);
    expect(store.view(false).graph.nodes).toHaveLength(3);
  });

  it('starts with active only on, so a quiet repo opens filtered', async () => {
    const { projects, transcript } = await fixture();
    const old = new Date(Date.now() - 3_600_000);
    await fs.utimes(transcript, old, old);

    const store = new Store({ ...settings(projects), liveWindowSeconds: 60 });
    await store.discover();
    await store.loadSelected();
    const view = store.view(false);

    expect(view.activeOnly).toBe(true);
    expect(view.graph.nodes).toHaveLength(0);
    expect(view.inactiveHidden).toBe(1);
  });

  it('hides a session idle longer than the window and says how much it hid', async () => {
    const { projects, transcript, subagents } = await fixture();
    await fs.writeFile(path.join(subagents, 'agent-a1.meta.json'), JSON.stringify({ description: 'worker' }));
    await fs.writeFile(path.join(subagents, 'agent-a1.jsonl'), '');
    const old = new Date(Date.now() - 30 * 3_600_000);
    for (const file of [transcript, path.join(subagents, 'agent-a1.jsonl')]) {
      await fs.utimes(file, old, old);
    }

    const store = new Store({ ...settings(projects), hideIdleHours: 24 });
    store.setActiveOnly(false);
    await store.discover();
    await store.loadSelected();
    const view = store.view(false);

    expect(view.graph.nodes).toHaveLength(0);
    expect(view.staleHidden).toBe(2);
    expect(view.hideIdleHours).toBe(24);
  });

  it('keeps an old session whose agent worked inside the window, and keeps its old agents too', async () => {
    const { projects, transcript, subagents } = await fixture();
    for (const id of ['a1', 'a2']) {
      await fs.writeFile(path.join(subagents, `agent-${id}.meta.json`), JSON.stringify({ description: id }));
      await fs.writeFile(path.join(subagents, `agent-${id}.jsonl`), '');
    }
    const ancient = new Date(Date.now() - 100 * 3_600_000);
    await fs.utimes(transcript, ancient, ancient);
    await fs.utimes(path.join(subagents, 'agent-a1.jsonl'), ancient, ancient);
    const recent = new Date(Date.now() - 3_600_000);
    await fs.utimes(path.join(subagents, 'agent-a2.jsonl'), recent, recent);

    const store = new Store({ ...settings(projects), hideIdleHours: 24 });
    store.setActiveOnly(false);
    await store.discover();
    await store.loadSelected();
    const view = store.view(false);

    expect(view.graph.nodes.map((node) => node.id)).toEqual([
      `session:${SESSION_ID}`,
      'agent:a1',
      'agent:a2',
    ]);
    expect(view.staleHidden).toBe(0);
  });

  it('shows everything the load window carries when the idle window is off', async () => {
    const { projects, transcript } = await fixture();
    const old = new Date(Date.now() - 100 * 3_600_000);
    await fs.utimes(transcript, old, old);

    const store = new Store({ ...settings(projects), hideIdleHours: 0 });
    store.setActiveOnly(false);
    await store.discover();
    await store.loadSelected();
    const view = store.view(false);

    expect(view.graph.nodes).toHaveLength(1);
    expect(view.staleHidden).toBe(0);
  });

  it('empties the graph rather than showing stale work when nothing is active', async () => {
    const { projects, transcript } = await fixture();
    await stale(transcript);
    const store = new Store({ ...settings(projects), liveWindowSeconds: 60 });
    await store.discover();
    await store.loadSelected();

    store.setActiveOnly(true);
    const view = store.view(false);

    expect(view.graph.nodes).toHaveLength(0);
    expect(view.inactiveHidden).toBe(1);
    expect(view.worktrees).toHaveLength(1);
  });

  it('drops the other repos as soon as the window filter goes on', async () => {
    const { projects } = await fixture();
    for (const [slug, cwd] of [['-tmp-one', '/tmp/one'], ['-tmp-two', '/tmp/two']]) {
      const dir = path.join(projects, slug as string);
      await fs.mkdir(dir, { recursive: true });
      await fs.writeFile(
        path.join(dir, `${slug}-session.jsonl`),
        `${JSON.stringify({ type: 'user', cwd, message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
      );
    }

    const store = new Store({ ...settings(projects), workspaceFolders: ['/tmp/repo'] });
    store.setOnlyThisWindow(false);
    await store.discover('/tmp/repo');
    await store.loadSelected();
    const opening = store.view(false);
    expect(opening.repos).toHaveLength(3);
    expect(opening.selectedRepo).toBe('-tmp-repo');
    expect(opening.graph.nodes.length).toBeGreaterThan(0);

    store.setOnlyThisWindow(true);
    await store.discover('/tmp/repo');
    await store.loadSelected();

    expect(store.view(false).repos.map((entry) => entry.slug)).toEqual(['-tmp-repo']);
    expect(store.view(false).onlyThisWindow).toBe(true);
  });

  it('opens scoped to the repo this window has open, and widens when that is switched off', async () => {
    const { projects } = await fixture();
    const other = path.join(projects, '-tmp-elsewhere');
    await fs.mkdir(other, { recursive: true });
    await fs.writeFile(
      path.join(other, 'eeeeeeee-0000-0000-0000-000000000005.jsonl'),
      `${JSON.stringify({ type: 'user', cwd: '/tmp/elsewhere', message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
    );

    const store = new Store({ ...settings(projects), workspaceFolders: ['/tmp/repo'] });
    await store.discover('/tmp/repo');
    await store.loadSelected();

    const opening = store.view(false);
    expect(opening.onlyThisWindow).toBe(true);
    expect(opening.repos.map((entry) => entry.slug)).toEqual(['-tmp-repo']);
    expect(opening.graph.nodes.length).toBeGreaterThan(0);

    store.setOnlyThisWindow(false);
    await store.discover('/tmp/repo');
    await store.loadSelected();

    const widened = store.view(false);
    expect(widened.onlyThisWindow).toBe(false);
    expect(widened.repos.map((entry) => entry.slug).sort()).toEqual(['-tmp-elsewhere', '-tmp-repo']);
    expect(widened.selectedRepo).toBe('-tmp-repo');
  });

  it('shows a session from a sibling worktree of the repo this window has open', async () => {
    const { projects, main, sibling } = await gitWorktreePair();
    await sessionIn(projects, sibling);
    const store = new Store({ ...settings(projects), workspaceFolders: [main] });
    await store.discover(main);
    await store.loadSelected();
    const view = store.view(false);

    expect(view.repos.map((entry) => entry.slug)).toEqual(['-app']);
    expect(view.graph.nodes.length).toBeGreaterThan(0);
  });

  it('shows main-checkout sessions when the window has a worktree open', async () => {
    const { projects, main, sibling } = await gitWorktreePair();
    await sessionIn(projects, main);
    const store = new Store({ ...settings(projects), workspaceFolders: [sibling] });
    await store.discover(sibling);
    await store.loadSelected();
    const view = store.view(false);

    expect(view.repos.map((entry) => entry.slug)).toEqual(['-app']);
    expect(view.graph.nodes.length).toBeGreaterThan(0);
  });

  it('names the main checkout main and a sibling worktree by its branch, wherever the project was started', async () => {
    const { projects, main, sibling } = await gitWorktreePair();
    const dir = path.join(projects, '-app');
    await fs.mkdir(dir, { recursive: true });
    const write = async (id: string, cwd: string, gitBranch: string, mtime: Date): Promise<void> => {
      const file = path.join(dir, `${id}.jsonl`);
      await fs.writeFile(
        file,
        `${JSON.stringify({ type: 'user', cwd, gitBranch, message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
      );
      await fs.utimes(file, mtime, mtime);
    };
    await write('in-main', path.join(main, 'apps'), 'dylan/other', new Date(Date.now() - 1000));
    await write('in-sibling', sibling, 'feature', new Date());

    const store = new Store({ ...settings(projects), workspaceFolders: [main] });
    await store.discover(main);
    await store.loadSelected();

    expect(store.view(false).worktrees.map((tree) => [tree.key, tree.label])).toEqual([
      ['main', 'main'],
      [sibling, 'feature'],
    ]);
  });

  it('selects the window worktree own project over the main checkout it shares a repo with', async () => {
    const { projects, main, sibling } = await gitWorktreePair();
    await sessionIn(projects, main, '-app');
    await sessionIn(projects, sibling, '-app-feature');
    const store = new Store({ ...settings(projects), workspaceFolders: [sibling] });
    await store.discover(sibling);
    await store.loadSelected();
    const view = store.view(false);

    expect(view.selectedRepo).toBe('-app-feature');
    expect(view.repos.map((entry) => entry.slug)).toContain('-app');
  });

  it('asks once per working directory whether its sessions belong to this window', async () => {
    const { projects, transcript } = await fixture();
    const dir = path.join(projects, '-tmp-repo');
    const sessions: [string, string][] = [
      ['cccccccc-0000-0000-0000-000000000001', '/tmp/repo'],
      ['cccccccc-0000-0000-0000-000000000002', '/tmp/elsewhere'],
      ['cccccccc-0000-0000-0000-000000000003', '/tmp/repo/apps'],
      ['cccccccc-0000-0000-0000-000000000004', '/tmp/elsewhere'],
    ];
    for (const [id, cwd] of sessions) {
      await fs.writeFile(
        path.join(dir, `${id}.jsonl`),
        `${JSON.stringify({ type: 'user', cwd, message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
      );
    }
    const newest = new Date(Date.now() + 1000);
    await fs.utimes(transcript, newest, newest);

    const store = new Store(settings(projects));
    await store.discover('/tmp/repo');
    const asked = vi.spyOn(
      Store.prototype as unknown as { inThisWindow(dir?: string): Promise<boolean> },
      'inThisWindow',
    );
    try {
      await store.loadSelected();
      expect(asked.mock.calls.map(([cwd]) => cwd).sort()).toEqual(['/tmp/elsewhere', '/tmp/repo', '/tmp/repo/apps']);
    } finally {
      asked.mockRestore();
    }

    const shown = store
      .view(false)
      .graph.nodes.filter((node) => node.kind === 'session')
      .map((node) => node.id)
      .sort();
    expect(shown).toEqual([
      'session:aaaaaaaa-1111-2222-3333-444444444444',
      'session:cccccccc-0000-0000-0000-000000000001',
      'session:cccccccc-0000-0000-0000-000000000003',
    ]);
  });

  it('leaves everything alone when the window has no folder open', async () => {
    const { projects } = await fixture();
    const store = new Store({ ...settings(projects), workspaceFolders: [] });
    await store.discover();
    store.setOnlyThisWindow(true);
    await store.discover();
    await store.loadSelected();

    expect(store.view(false).repos).toHaveLength(1);
    expect(store.view(false).graph.nodes.length).toBeGreaterThan(0);
  });

  it('lights the repo chip for an agent working under an idle session', async () => {
    const { projects, transcript, subagents } = await fixture();
    const old = new Date(Date.now() - 3_600_000);
    await fs.utimes(transcript, old, old);
    await fs.writeFile(path.join(subagents, 'agent-a1.meta.json'), JSON.stringify({ description: 'worker' }));
    await fs.writeFile(path.join(subagents, 'agent-a1.jsonl'), '');

    const store = new Store({ ...settings(projects), liveWindowSeconds: 60 });
    await store.discover();
    await store.loadSelected();
    const view = store.view(false);

    expect(view.repos[0]?.liveCount).toBe(1);
    expect(view.worktrees[0]?.liveCount).toBe(1);
  });

  it('counts a session blocked on a tool as active in both chips', async () => {
    const { projects, transcript } = await fixture();
    await fs.appendFile(
      transcript,
      `${JSON.stringify({ type: 'assistant', cwd: '/tmp/repo', gitBranch: 'main', timestamp: new Date().toISOString(), message: { content: [{ type: 'tool_use', id: 'toolu_1', name: 'Bash', input: { command: 'sleep 600' } }] } })}\n`,
    );
    const old = new Date(Date.now() - 3_600_000);
    await fs.utimes(transcript, old, old);

    const store = new Store({ ...settings(projects), liveWindowSeconds: 60 });
    await store.discover();
    await store.loadSelected();
    const view = store.view(false);

    expect(view.graph.nodes[0]?.status).toBe('running');
    expect(view.worktrees[0]?.liveCount).toBe(1);
    expect(view.repos[0]?.liveCount).toBe(1);
  });

  it('expands and collapses every branch at once', async () => {
    const { projects, transcript, subagents } = await fixture();
    await fs.writeFile(path.join(subagents, 'agent-a1.meta.json'), JSON.stringify({ description: 'worker' }));
    await fs.writeFile(path.join(subagents, 'agent-a1.jsonl'), '');

    const old = new Date(Date.now() - 3_600_000);
    for (const file of [transcript, path.join(subagents, 'agent-a1.jsonl')]) {
      await fs.utimes(file, old, old);
    }

    const store = new Store({ ...settings(projects), initialDepth: 0, liveWindowSeconds: 60 });
    store.setActiveOnly(false);
    await store.discover();
    await store.loadSelected();
    expect(store.view(false).graph.nodes).toHaveLength(1);

    store.setAllExpanded(true);
    expect(store.view(false).graph.nodes).toHaveLength(2);

    store.setAllExpanded(true);
    expect(store.view(false).graph.nodes).toHaveLength(2);

    store.setAllExpanded(false);
    expect(store.view(false).graph.nodes).toHaveLength(1);
  });

  it('collapses every branch while a filter hides a finished one', async () => {
    const { projects, transcript, subagents } = await fixture();
    await fs.writeFile(path.join(subagents, 'agent-a1.meta.json'), JSON.stringify({ description: 'worker' }));
    await fs.writeFile(path.join(subagents, 'agent-a1.jsonl'), '');

    const finished = path.join(projects, '-tmp-repo', 'dddddddd-1111-2222-3333-444444444444');
    const finishedAgent = path.join(finished, 'subagents', 'agent-b1.jsonl');
    await fs.mkdir(path.dirname(finishedAgent), { recursive: true });
    await fs.copyFile(transcript, `${finished}.jsonl`);
    await fs.writeFile(path.join(finished, 'subagents', 'agent-b1.meta.json'), JSON.stringify({ description: 'over' }));
    await fs.writeFile(finishedAgent, '');
    await stale(`${finished}.jsonl`, finishedAgent);

    const store = new Store({ ...settings(projects), liveWindowSeconds: 60 });
    await store.discover();
    await store.loadSelected();
    expect(store.view(false).inactiveHidden).toBe(2);
    expect(store.view(false).graph.nodes).toHaveLength(2);

    store.setAllExpanded(false);
    expect(store.view(false).graph.nodes).toHaveLength(1);

    store.setActiveOnly(false);
    expect(store.view(false).graph.nodes).toHaveLength(2);

    store.setAllExpanded(true);
    expect(store.view(false).graph.nodes).toHaveLength(4);
  });

  it('picks up a subagent that appears after the first load', async () => {
    const { projects, subagents } = await fixture();
    const store = new Store(settings(projects));

    await store.discover();
    await store.loadSelected();
    expect(store.view(false).graph.nodes).toHaveLength(1);

    await fs.writeFile(
      path.join(subagents, 'agent-a1.meta.json'),
      JSON.stringify({ agentType: 'Explore', description: 'look around', spawnDepth: 1 }),
    );
    await fs.writeFile(
      path.join(subagents, 'agent-a1.jsonl'),
      `${JSON.stringify({ type: 'assistant', message: { content: [{ type: 'text', text: 'found it' }] } })}\n`,
    );

    await store.discover();
    await store.loadSelected();
    const nodes = store.view(false).graph.nodes;

    expect(nodes).toHaveLength(2);
    expect(nodes.map((node) => node.label)).toContain('look around');
  });

  it('reflects transcript growth without re-reading from the start', async () => {
    const { projects, transcript } = await fixture();
    const store = new Store(settings(projects));

    await store.discover();
    await store.loadSelected();
    const before = store.view(false).graph.nodes[0]?.eventCount ?? 0;

    await fs.appendFile(
      transcript,
      `${JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', id: 't1', name: 'Bash', input: { command: 'ls' } }] } })}\n`,
    );

    await store.loadSelected();
    expect(store.view(false).graph.nodes[0]?.eventCount).toBe(before + 1);
  });

  it('returns an empty view rather than throwing when the projects dir is missing', async () => {
    const store = new Store(settings('/definitely/not/here'));
    await store.discover();
    await store.loadSelected();

    const view = store.view(false);
    expect(view.repos).toEqual([]);
    expect(view.graph.nodes).toEqual([]);
    expect(view.watchedCount).toBe(0);
  });

  it('exposes the poll interval in milliseconds with a floor of one second', () => {
    expect(new Store({ ...settings('/x'), pollSeconds: 5 }).pollMs()).toBe(5000);
    expect(new Store({ ...settings('/x'), pollSeconds: 0 }).pollMs()).toBe(1000);
  });
});

describe('the branch nobody clicked', () => {
  const FEATURE = '/tmp/repo/.claude/worktrees/dylan/feature';

  async function quietRepo(): Promise<{ store: Store; projects: string; feature: string; transcript: string }> {
    const { projects, transcript } = await fixture();
    const feature = await branchSession(projects, '-tmp-repo', FEATURE);
    await stale(transcript, feature);
    return { store: new Store(settings(projects)), projects, feature, transcript };
  }

  async function reload(store: Store): Promise<string | undefined> {
    await store.discover();
    await store.loadSelected();
    return store.view(false).selectedWorktree;
  }

  it('is the working one on opening, and main when none is', async () => {
    const quiet = await quietRepo();
    expect(await reload(quiet.store)).toBe('main');

    const busy = await quietRepo();
    await touch(busy.feature);
    expect(await reload(busy.store)).toBe(FEATURE);
    expect(busy.store.view(false).graph.nodes).toHaveLength(1);
  });

  it('gives way when it is quiet and another branch starts work, then stays there', async () => {
    const { store, feature, transcript } = await quietRepo();
    expect(await reload(store)).toBe('main');

    await touch(feature);
    expect(await reload(store)).toBe(FEATURE);

    await touch(transcript);
    expect(await reload(store)).toBe(FEATURE);
  });

  it('is not one whose waiting session is hidden as idle', async () => {
    const { projects, feature } = await quietRepo();
    const stuck = await branchSession(projects, '-tmp-repo', '/tmp/repo/.claude/worktrees/dylan/abandoned');
    await fs.appendFile(
      stuck,
      `${JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', id: 'toolu_1', name: 'Bash', input: { command: 'sleep 600' } }] } })}\n`,
    );
    const old = new Date(Date.now() - 48 * 3_600_000);
    await fs.utimes(stuck, old, old);
    await touch(feature);

    const store = new Store({ ...settings(projects), hideIdleHours: 24 });
    expect(await reload(store)).toBe(FEATURE);
    expect(store.view(false).worktrees.map((tree) => [tree.label, tree.liveCount])).toEqual([
      ['main', 0],
      ['abandoned', 0],
      ['feature', 1],
    ]);
  });

  it('is never swapped for one that was clicked', async () => {
    const { store, feature } = await quietRepo();
    await reload(store);
    store.selectWorktree('main');

    await touch(feature);
    expect(await reload(store)).toBe('main');
  });

  it('keeps finished work on screen while active only is off', async () => {
    const { store, feature } = await quietRepo();
    store.setActiveOnly(false);
    expect(await reload(store)).toBe('main');

    await touch(feature);
    expect(await reload(store)).toBe('main');
  });

  it('gives way as soon as active only goes on, without waiting for a load', async () => {
    const { store, feature } = await quietRepo();
    store.setActiveOnly(false);
    await reload(store);
    await touch(feature);
    expect(await reload(store)).toBe('main');

    store.setActiveOnly(true);
    expect(store.view(false).selectedWorktree).toBe(FEATURE);
    expect(store.view(false).graph.nodes).toHaveLength(1);
  });

  it('is not taken from the previous repo when active only changes during a switch', async () => {
    const { projects, feature } = await quietRepo();
    await touch(feature);
    await branchSession(projects, '-tmp-other', '/tmp/other');
    const store = new Store({ ...settings(projects), workspaceFolders: [] });
    await store.discover('/tmp/other');
    await store.loadSelected();

    store.selectRepo('-tmp-repo');
    store.setActiveOnly(false);
    await store.loadSelected();
    expect(store.view(false).selectedWorktree).toBe(FEATURE);
  });

  it('is chosen afresh when the selected repo leaves the list', async () => {
    const { projects, feature } = await quietRepo();
    await touch(feature);
    await branchSession(projects, '-tmp-other', '/tmp/other');
    const store = new Store({ ...settings(projects), workspaceFolders: [] });
    await store.discover('/tmp/other');
    await store.loadSelected();
    store.selectWorktree('main');

    await fs.rm(path.join(projects, '-tmp-other'), { recursive: true });
    expect(await reload(store)).toBe(FEATURE);
  });

  it('comes from the repo just picked, not from the one still loading', async () => {
    const { projects, feature } = await quietRepo();
    await touch(feature);
    await branchSession(projects, '-tmp-other', '/tmp/other');
    const store = new Store({ ...settings(projects), workspaceFolders: [] });
    store.setActiveOnly(false);
    await store.discover('/tmp/other');
    expect(store.view(true).selectedRepo).toBe('-tmp-other');

    const inflight = store.loadSelected();
    store.selectRepo('-tmp-repo');
    await inflight;
    await store.loadSelected();

    expect(store.view(false).selectedWorktree).toBe(FEATURE);
  });
});

describe('a session started in a folder that is not a repo', () => {
  const HOME_SESSION = 'ffffffff-1111-2222-3333-444444444444';

  async function homeFixture(): Promise<{
    projects: string;
    home: string;
    main: string;
    worktree: string;
    move: (cwd: string, gitBranch: string, text?: string) => Promise<void>;
    open: (window: string, tweak?: (store: Store) => void) => Promise<Store>;
    reload: (store: Store, window: string) => Promise<void>;
  }> {
    const { projects, main, sibling } = await gitWorktreePair();
    const home = path.dirname(main);
    const file = path.join(projects, '-home', `${HOME_SESSION}.jsonl`);
    await fs.mkdir(path.dirname(file), { recursive: true });
    const move = (cwd: string, gitBranch: string, text = 'hi'): Promise<void> =>
      fs.appendFile(
        file,
        `${JSON.stringify({ type: 'user', cwd, gitBranch, message: { content: [{ type: 'text', text }] } })}\n`,
      );
    await move(home, 'HEAD');
    const reload = async (store: Store, window: string): Promise<void> => {
      await store.discover(window);
      await store.loadSelected();
    };
    const open = async (window: string, tweak?: (store: Store) => void): Promise<Store> => {
      const store = new Store({
        ...settings(projects),
        liveWindowSeconds: 60,
        hideDeletedWork: true,
        workspaceFolders: [window],
      });
      tweak?.(store);
      await reload(store, window);
      return store;
    };
    return { projects, home, main, worktree: sibling, move, open, reload };
  }

  async function addAgent(projects: string): Promise<void> {
    const subagents = path.join(projects, '-home', HOME_SESSION, 'subagents');
    await fs.mkdir(subagents, { recursive: true });
    await fs.writeFile(path.join(subagents, 'agent-a1.meta.json'), JSON.stringify({ description: 'worker' }));
    await fs.writeFile(path.join(subagents, 'agent-a1.jsonl'), '');
  }

  const chips = (store: Store): [string, number][] =>
    store.view(false).repos.map((entry) => [entry.label, entry.liveCount]);

  it('opens on the worktree it moved to, with its agents, from a window on that folder or on the repo', async () => {
    const { projects, home, main, worktree, move, open } = await homeFixture();
    await stale(await branchSession(projects, '-home-app', main));
    await move(main, 'HEAD');
    await move(worktree, 'feature', 'x'.repeat(200_000));
    await addAgent(projects);

    for (const window of [home, main]) {
      const store = await open(window);
      const view = store.view(false);
      expect(chips(store)).toEqual([['app', 1]]);
      expect(view.worktrees.find((entry) => entry.key === view.selectedWorktree)?.label).toBe('feature');
      expect(view.graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`, 'agent:a1']);
      expect(view.removedCount).toBe(0);
    }
  });

  it('stays under its repo while it works in a folder outside git, in a store that saw it move and in a new one', async () => {
    const { projects, home, main, move, open, reload } = await homeFixture();
    const elsewhere = await fs.mkdtemp(path.join(os.tmpdir(), 'agent-watch-outside-'));
    temps.push(elsewhere);
    await stale(await branchSession(projects, '-home-app', main));
    await move(main, 'HEAD');
    const watching = await open(home);
    await move(elsewhere, 'HEAD', 'x'.repeat(200_000));
    await reload(watching, home);

    for (const store of [watching, await open(home), await open(main)]) {
      expect(chips(store)).toEqual([['app', 1]]);
      expect(store.view(false).graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`]);
    }
  });

  it('is listed under that folder when it left it only for a folder outside git', async () => {
    const { home, move, open } = await homeFixture();
    const elsewhere = await fs.mkdtemp(path.join(os.tmpdir(), 'agent-watch-outside-'));
    temps.push(elsewhere);
    await move(elsewhere, 'HEAD');

    const store = await open(home);
    expect(chips(store)).toEqual([[path.basename(home), 1]]);
    expect(store.view(false).graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`]);
  });

  it('is listed under a repo that has no project folder of its own, on main while it has no branch', async () => {
    const { home, main, move, open } = await homeFixture();
    const env = { ...process.env, GIT_CONFIG_GLOBAL: '/dev/null', GIT_CONFIG_NOSYSTEM: '1' };
    await run('git', ['-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'x'], { cwd: main, env });
    await move(main, 'HEAD');

    const view = (await open(home)).view(false);
    expect(view.repos.map((entry) => entry.label)).toEqual(['app']);
    expect(view.worktrees.map((entry) => entry.label)).toEqual(['main']);
    expect(view.graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`]);
  });

  it('is listed under that folder while it stays there, and only in a window that has the folder open', async () => {
    const { home, main, open } = await homeFixture();

    expect(chips(await open(home))).toEqual([[path.basename(home), 1]]);
    expect(chips(await open(main, (store) => store.setOnlyThisWindow(false)))).toEqual([]);
  });

  it('is followed when it moves, unless a repo was clicked or the repo in view still works', async () => {
    const { projects, home, main, worktree, move, open, reload } = await homeFixture();
    const quiet = await branchSession(projects, '-home', home);
    await stale(quiet, await branchSession(projects, '-home-app', main));
    const followed = await open(home);
    const clicked = await open(home, (store) => store.selectRepo('-home'));
    expect(followed.view(false).selectedRepo).toBe('-home');

    await move(worktree, 'feature');
    for (const store of [followed, clicked]) {
      await reload(store, home);
      await reload(store, home);
    }

    expect(followed.view(false).selectedRepo).toBe('-home-app');
    expect(clicked.view(false).selectedRepo).toBe('-home');

    await touch(quiet);
    await reload(followed, home);
    await reload(followed, home);
    expect(followed.view(false).selectedRepo).toBe('-home-app');
  });

  it('is followed from a folder that held no listed repo when the panel opened', async () => {
    const { projects, home, worktree, move, open, reload } = await homeFixture();
    await stale(await branchSession(projects, '-home', home));
    const store = await open(home);
    expect(store.view(false).repos).toHaveLength(1);

    await move(worktree, 'feature');
    await reload(store, home);
    await reload(store, home);

    expect(store.view(false).graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`]);
  });

  it('is listed although the newest session of the repo started in a worktree that is gone', async () => {
    const { projects, home, main, worktree, move, open } = await homeFixture();
    const slug = main.replace(/[^a-zA-Z0-9]/g, '-');
    await stale(await branchSession(projects, slug, main));
    await branchSession(projects, slug, path.join(main, '.claude', 'worktrees', 'me', 'gone'));
    await move(worktree, 'feature');

    for (const window of [home, main]) {
      const view = (await open(window)).view(false);
      expect(view.repos.map((entry) => [entry.slug, entry.label])).toEqual([[slug, 'app']]);
      expect(view.graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`]);
      expect(view.removedCount).toBe(1);
    }
  });

  it('does not swing between repos whose last sessions have just been cleaned up', async () => {
    const { projects, home, main, open, reload } = await homeFixture();
    const other = path.join(home, 'other');
    await fs.mkdir(other);
    await run('git', ['init', '-q'], { cwd: other });
    for (const [slug, repo] of [['-home-app', main], ['-home-other', other]] as const) {
      await stale(await branchSession(projects, slug, repo));
      await branchSession(projects, slug, path.join(repo, '.claude', 'worktrees', 'me', 'gone'));
    }
    await stale(path.join(projects, '-home', `${HOME_SESSION}.jsonl`));
    const store = await open(home);

    const seen: (string | undefined)[] = [];
    for (let poll = 0; poll < 5; poll += 1) {
      await reload(store, home);
      seen.push(store.view(false).selectedRepo);
    }

    expect(new Set(seen.slice(1)).size).toBe(1);
  });

  it('counts the agent of a session that stays behind when newer ones have moved to a repo', async () => {
    const { projects, home, main, open } = await homeFixture();
    await addAgent(projects);
    await stale(path.join(projects, '-home', `${HOME_SESSION}.jsonl`));
    for (let index = 0; index < 5; index += 1) {
      await fs.writeFile(
        path.join(projects, '-home', `moved-${index}.jsonl`),
        [home, main].map((cwd) => `${JSON.stringify({ type: 'user', cwd, message: { content: 'hi' } })}\n`).join(''),
      );
    }

    expect(chips(await open(home))).toEqual([[path.basename(home), 1], ['app', 5]]);
  });

  it('does not swing between repos whose reviews have just finished, and follows the next write', async () => {
    const { projects, home, main, open, reload } = await homeFixture();
    const other = path.join(home, 'other');
    await gitIn(home, 'init', '-q', other);
    await stale(path.join(projects, '-home', `${HOME_SESSION}.jsonl`));
    const transcripts: string[] = [];
    for (const [slug, repo] of [['-home-app', main], ['-home-other', other]] as const) {
      transcripts.push(await branchSession(projects, slug, repo));
      await reviewRun(projects, `wf_codex${slug}`, {
        sessionId: `${path.basename(repo)}-session`,
        pid: process.pid,
        status: 'completed',
        phases: REVIEW_PHASES,
        workflowProgress: [reviewer('r1', 'Review', 'done')],
      });
    }
    await stale(...transcripts);
    const store = await open(home);

    const seen: (string | undefined)[] = [];
    for (let poll = 0; poll < 5; poll += 1) {
      await reload(store, home);
      seen.push(store.view(false).selectedRepo);
    }
    expect(new Set(seen.slice(1)).size).toBe(1);

    const quiet = seen[4] === '-home-app' ? 1 : 0;
    await touch(transcripts[quiet]!);
    await reload(store, home);
    expect(chips(store)).toContainEqual([['app', 'other'][quiet], 1]);
    expect(store.view(false).selectedRepo).toBe(['-home-app', '-home-other'][quiet]);
  });

  it('is found on refresh in a folder that has become a repo, without losing the places already seen', async () => {
    const { projects, home, main, move, open, reload } = await homeFixture();
    const fresh = path.join(home, 'fresh');
    await fs.mkdir(fresh);
    await move(fresh, 'HEAD');
    const long = path.join(projects, '-home', 'long.jsonl');
    const line = (cwd: string, text: string): string =>
      `${JSON.stringify({ type: 'user', cwd, message: { content: text } })}\n`;
    await fs.writeFile(long, line(home, 'hi') + line(main, 'hi'));
    const store = await open(home);
    await fs.appendFile(long, line(home, 'x'.repeat(2 ** 20)).repeat(5));
    await reload(store, home);

    await gitIn(fresh, 'init', '-q');
    store.invalidateGit();
    await reload(store, home);

    expect(chips(store)).toEqual([['app', 1], ['fresh', 1]]);
  });

  it('brings back the chip of a repo that was found empty', async () => {
    const { projects, home, main, worktree, move, open, reload } = await homeFixture();
    const gone = path.join(main, '.claude', 'worktrees', 'me', 'gone');
    const file = path.join(projects, '-home-app', 'gone.jsonl');
    await fs.mkdir(path.dirname(file), { recursive: true });
    await fs.writeFile(
      file,
      [main, gone].map((cwd) => `${JSON.stringify({ type: 'user', cwd, message: { content: 'hi' } })}\n`).join(''),
    );
    await stale(file);
    const store = await open(home);
    store.selectRepo('-home-app');
    await store.loadSelected();
    expect(chips(store)).toEqual([[path.basename(home), 1]]);

    await move(worktree, 'feature');
    await reload(store, home);
    expect(chips(store)).toEqual([['app', 1]]);
  });

  it('is followed into a repo that was once found empty', async () => {
    const { projects, home, main, worktree, move, open, reload } = await homeFixture();
    const gone = path.join(main, '.claude', 'worktrees', 'me', 'gone');
    const old = await branchSession(projects, '-home-app', main);
    await fs.appendFile(old, `${JSON.stringify({ type: 'user', cwd: gone, message: { content: 'hi' } })}\n`);
    await stale(old, await branchSession(projects, '-home', home));
    const store = await open(home);
    store.selectRepo('-home-app');
    await reload(store, home);
    expect(store.view(false).selectedRepo).toBe('-home');
    store.resetWorktree();

    await move(worktree, 'feature');
    await reload(store, home);
    await reload(store, home);

    const view = store.view(false);
    expect(view.selectedRepo).toBe('-home-app');
    expect(view.graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`]);
  });

  it('appears at once in a worktree made after the repo was last read', async () => {
    const { home, main, move, open, reload } = await homeFixture();
    await move(main, 'HEAD');
    const store = await open(home);
    expect(chips(store)).toEqual([['app', 1]]);

    const fresh = path.join(main, '.claude', 'worktrees', 'me', 'fresh');
    await run('git', ['worktree', 'add', '-q', '--orphan', '-b', 'me/fresh', fresh], { cwd: main });
    await move(fresh, 'me/fresh');
    await reload(store, home);

    expect(store.view(false).worktrees.map((entry) => [entry.label, entry.liveCount])).toEqual([['me/fresh', 1]]);
  });

  it('is not followed while a card is open', async () => {
    const { projects, home, main, worktree, move, open } = await homeFixture();
    await stale(await branchSession(projects, '-home', home), await branchSession(projects, '-home-app', main));
    const store = await open(home);

    await move(worktree, 'feature');
    for (const [hold, selected] of [[true, '-home'], [true, '-home'], [false, '-home-app']] as const) {
      await store.discover(home, hold);
      await store.loadSelected();
      expect(store.view(false).selectedRepo).toBe(selected);
    }
  });

  it('asks git again once, not on every poll, about a working session on a deleted branch', async () => {
    const { home, main, move, open, reload } = await homeFixture();
    await move(path.join(main, '.claude', 'worktrees', 'me', 'gone'), 'me/gone');
    const forget = vi.spyOn(GitFacts.prototype, 'forgetLists');
    try {
      const store = await open(home);
      await reload(store, home);
      await reload(store, home);
      expect(forget).toHaveBeenCalledTimes(1);
      expect(store.view(false).graph.nodes).toEqual([]);
    } finally {
      forget.mockRestore();
    }
  });

  it('follows a move whose record was only half written when it looked', async () => {
    const { projects, home, main, worktree, move, open, reload } = await homeFixture();
    await move(main, 'HEAD', 'é'.repeat(1000));
    const store = await open(home);
    const record = `${JSON.stringify({ type: 'user', cwd: worktree, gitBranch: 'feature', message: { content: 'hi' } })}\n`;

    const before = `${JSON.stringify({ type: 'user', cwd: main, gitBranch: 'HEAD', message: { content: 'é' } })}\n`;

    for (const part of [before + record.slice(0, 40), record.slice(40, 60), record.slice(60)]) {
      await fs.appendFile(path.join(projects, '-home', `${HOME_SESSION}.jsonl`), part);
      await reload(store, home);
    }

    expect(store.view(false).worktrees.map((entry) => entry.label)).toEqual(['feature']);
  });

  it('is looked for in the last 4 MiB only, and keeps the place an open panel has seen', async () => {
    const { home, main, move, open, reload } = await homeFixture();
    const elsewhere = await outsideGit();
    await move(main, 'HEAD');
    const watching = await open(home);

    for (let mib = 0; mib < 3; mib += 1) await move(elsewhere, 'HEAD', 'x'.repeat(2 ** 20));
    expect(chips(await open(home))).toEqual([['app', 1]]);

    for (let mib = 0; mib < 2; mib += 1) await move(elsewhere, 'HEAD', 'x'.repeat(2 ** 20));
    await reload(watching, home);
    expect(chips(watching)).toEqual([['app', 1]]);
    expect(chips(await open(home))).toEqual([[path.basename(home), 1]]);
  });

  it('is cleaned up with the branch it worked on, although it went on in a folder outside git', async () => {
    const { home, main, move, open } = await homeFixture();
    await gitIn(main, 'commit', '-q', '--allow-empty', '-m', 'x');
    await move(main, 'deleted');
    await move(await outsideGit(), 'HEAD');

    const view = (await open(home)).view(false);
    expect(view.graph.nodes).toEqual([]);
    expect(view.removedCount).toBe(1);
  });

  it('is not judged by the branch of a repo it enters while the panel reads it', async () => {
    const { home, main, move, open, reload } = await homeFixture();
    const other = path.join(home, 'other');
    await gitIn(home, 'init', '-q', other);
    await gitIn(main, 'commit', '-q', '--allow-empty', '-m', 'x');
    await move(main, 'HEAD');
    const store = await open(home);

    await store.discover(home);
    await move(other, 'only-in-other');
    await store.loadSelected();
    expect(store.view(false).graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`]);

    await reload(store, home);
    expect(chips(store)).toEqual([['other', 1]]);
  });

  it('brings back the chip of its repo when it changes from a deleted branch to one that exists', async () => {
    const { projects, home, main, move, open, reload } = await homeFixture();
    await stale(await branchSession(projects, '-home', home));
    await gitIn(main, 'commit', '-q', '--allow-empty', '-m', 'x');
    await gitIn(main, 'branch', 'kept');
    await move(main, 'deleted');
    const store = await open(home);
    expect(chips(store)).toEqual([[path.basename(home), 0]]);

    await move(main, 'kept');
    await reload(store, home);
    expect(chips(store)).toContainEqual(['app', 1]);
  });

  it('is judged in a submodule by the branches of the submodule', async () => {
    const { home, main, move, open } = await homeFixture();
    const lib = path.join(home, 'lib');
    await gitIn(home, 'init', '-q', lib);
    for (const repo of [lib, main]) await gitIn(repo, 'commit', '-q', '--allow-empty', '-m', 'x');
    await gitIn(main, 'submodule', '--quiet', 'add', lib, 'lib');
    await gitIn(path.join(main, 'lib'), 'branch', 'only-in-lib');

    await move(path.join(main, 'lib'), 'only-in-lib');
    const store = await open(home);
    expect(chips(store)).toEqual([['app', 1]]);
    expect(store.view(false).graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`]);

    await move(path.join(main, 'lib'), 'deleted');
    expect((await open(home)).view(false).removedCount).toBe(1);
  });

  it('stays apart from a repo whose path differs only in punctuation, whichever worked last', async () => {
    const { projects, home, move, open, reload } = await homeFixture();
    const [dash, underscore] = [path.join(home, 'foo-bar'), path.join(home, 'foo_bar')];
    for (const repo of [dash, underscore]) await gitIn(home, 'init', '-q', repo);
    const second = await branchSession(projects, '-home', home);
    await fs.appendFile(second, `${JSON.stringify({ type: 'user', cwd: dash, message: { content: 'hi' } })}\n`);
    await move(underscore, 'HEAD');

    const store = await open(home);
    const chipOf = (label: string): string | undefined =>
      store.view(false).repos.find((entry) => entry.label === label)?.slug;
    expect(chips(store)).toEqual([['foo_bar', 1], ['foo-bar', 1]]);
    const before = [chipOf('foo-bar'), chipOf('foo_bar')];
    expect(new Set(before).size).toBe(2);

    await touch(second);
    await reload(store, home);
    expect([chipOf('foo-bar'), chipOf('foo_bar')]).toEqual(before);
    expect((await open(underscore)).view(false).graph.nodes.map((node) => node.id)).toEqual([`session:${HOME_SESSION}`]);
  });

  async function chatOf(projects: string, cwds: string[]): Promise<(window: string) => unknown> {
    const dir = path.join(projects, slugForPath(cwds[0]!));
    await fs.mkdir(dir, { recursive: true });
    await fs.writeFile(
      path.join(dir, 'chat.jsonl'),
      cwds.map((cwd) => `${JSON.stringify({ type: 'user', cwd, message: { content: 'hi' } })}\n`).join(''),
    );
    const store = new Store({ ...settings(projects), workspaceFolders: [] });
    await store.discover();
    const place = store.view(false).repos.find((repo) => repo.sessionCount > 0 && repo.slug !== '-home');
    store.selectRepo(place!.slug);
    await store.loadSelected();
    return (window) => store.sessionTarget('session:chat', [window]);
  }

  it('opens its chat from the folder it started in, and from no other', async () => {
    const { projects, home, main, worktree } = await homeFixture();
    const [launch, scratch] = [await outsideGit(), await outsideGit()];

    for (const [cwds, others] of [
      [[launch, main], [main, home]],
      [[worktree, main, scratch], [main, scratch]],
      [[main, scratch], [scratch, worktree, home]],
    ] as const) {
      const from = await chatOf(projects, [...cwds]);
      expect(await from(cwds[0])).toMatchObject({ opensHere: true });
      for (const window of others) expect(await from(window)).toMatchObject({ opensHere: false, dir: cwds[0] });
      await fs.rm(path.join(projects, slugForPath(cwds[0])), { recursive: true });
    }
  });

  it('opens the chat of a worktree from the checkout around it only when they share a project folder', async () => {
    const { projects, main } = await homeFixture();
    const inside = path.join(main, '.claude', 'worktrees', 'me', 'inside');
    await gitIn(main, 'worktree', 'add', '-q', '--orphan', '-b', 'me/inside', inside);
    const from = await chatOf(projects, [inside]);
    expect(await from(main)).toMatchObject({ opensHere: false, dir: inside });

    await fs.symlink(path.join(projects, slugForPath(inside)), path.join(projects, slugForPath(main)));
    expect(await from(main)).toMatchObject({ opensHere: true });
  });

  it('brings its Codex review along', async () => {
    const { projects, home, worktree, move, open } = await homeFixture();
    await move(worktree, 'feature');
    await reviewRun(projects, 'wf_codex-home', {
      sessionId: HOME_SESSION,
      pid: process.pid,
      status: 'running',
      phases: REVIEW_PHASES,
      workflowProgress: [reviewer('r1', 'Review', 'progress')],
    });

    const store = await open(home);
    store.setAllExpanded(true);
    expect(store.view(false).graph.nodes.map((node) => node.id)).toContain('agent:r1');
  });
});

describe('a Codex review', () => {
  const PROMPT = { type: 'prompt', text: 'You are reviewing a change.' };
  const COMMAND = { id: 'item_1', type: 'command_execution', command: 'cat a.py', aggregated_output: '', status: 'in_progress' };

  it('sits under the session that started it, in its phases, with the model and effort of each reviewer', async () => {
    const { projects } = await fixture();
    const other = 'bbbbbbbb-1111-2222-3333-444444444444';
    await fs.writeFile(
      path.join(projects, '-tmp-repo', `${other}.jsonl`),
      `${JSON.stringify({ type: 'user', cwd: '/tmp/repo', message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
    );
    const dir = await reviewRun(
      projects,
      'run1',
      {
        sessionId: SESSION_ID,
        pid: process.pid,
        status: 'running',
        logs: ['2 lenses'],
        phases: REVIEW_PHASES,
        workflowProgress: [
          reviewer('r1', 'Review', 'done'),
          reviewer('r2', 'Review', 'error', 'gpt-6-luna'),
          reviewer('v1', 'Verify', 'progress'),
        ],
      },
      {
        r1: [PROMPT, { type: 'item.completed', item: { id: 'item_1', type: 'agent_message', text: '{}' } }],
        r2: [
          PROMPT,
          { type: 'error', message: 'usage limit' },
          { type: 'turn.failed', error: { message: 'usage limit' } },
          { type: 'item.started', item: COMMAND },
        ],
        v1: [PROMPT, { type: 'item.started', item: COMMAND }],
        'from-an-older-run': [PROMPT],
      },
    );
    await stale(path.join(dir, 'agent-v1', 'events.jsonl'));

    const store = await loaded(projects);
    const { nodes, edges } = store.view(false).graph;
    const cards = nodes.map(({ id, label, status, model, effort }) => ({ id, label, status, model, effort }));

    expect(cards).toContainEqual({ id: 'workflow:run1', label: 'review-code · codex', status: 'running' });
    expect(cards).toContainEqual({ id: 'agent:r1', label: 'Review:r1', status: 'done', model: 'gpt-6.2-sol', effort: 'high' });
    expect(cards).toContainEqual({ id: 'agent:r2', label: 'Review:r2', status: 'error', model: 'gpt-6-luna', effort: 'high' });
    expect(cards).toContainEqual({ id: 'agent:v1', label: 'Verify:v1', status: 'running', model: 'gpt-6.2-sol', effort: 'high' });
    expect(nodes.find((node) => node.id === 'agent:v1')?.waiting).toBe('waiting on shell · 2h');
    expect(nodes.find((node) => node.id === 'agent:r2')?.waiting).toBeUndefined();
    expect(nodes.map((node) => node.id)).not.toContain('agent:from-an-older-run');
    expect(edges.filter((edge) => edge.to === 'workflow:run1').map((edge) => edge.from)).toEqual([`session:${SESSION_ID}`]);
    expect(edges.filter((edge) => edge.from.startsWith('phase:')).map((edge) => [edge.from, edge.to])).toEqual([
      ['phase:run1:Review', 'agent:r1'],
      ['phase:run1:Review', 'agent:r2'],
      ['phase:run1:Verify', 'agent:v1'],
    ]);
    expect(store.detail('agent:r2')?.events.map((event) => event.text ?? event.name)).toEqual([PROMPT.text, 'usage limit', 'shell']);
    expect(store.watchTargets()).toContain(path.join(dir, 'run.json'));
    expect(store.watchTargets()).toContain(path.join(dir, 'agent-v1', 'events.jsonl'));
  });

  it('is failed, with the reviewers it left running, once its process is gone', async () => {
    const { projects } = await fixture();
    await reviewRun(
      projects,
      'run2',
      {
        sessionId: SESSION_ID,
        pid: NO_SUCH_PID,
        status: 'running',
        phases: REVIEW_PHASES,
        workflowProgress: [reviewer('r1', 'Review', 'done'), reviewer('r2', 'Review', 'progress')],
      },
      { r1: [PROMPT], r2: [PROMPT, { type: 'item.started', item: COMMAND }] },
    );

    const { nodes } = (await loaded(projects)).view(false).graph;

    expect(nodes.filter((node) => node.id !== `session:${SESSION_ID}`).map((node) => [node.id, node.status])).toEqual([
      ['workflow:run2', 'error'],
      ['phase:run2:Review', 'error'],
      ['agent:r1', 'done'],
      ['agent:r2', 'error'],
    ]);
    const [finished, left] = ['agent:r1', 'agent:r2'].map((id) => nodes.find((node) => node.id === id));
    expect(finished).toMatchObject({ model: 'gpt-6.2-sol', effort: 'high' });
    expect(left?.waiting).toBeUndefined();
  });

  it('is failed when its record is older than the last restart, whoever has its process number now', async () => {
    const { projects } = await fixture();
    const record = { sessionId: SESSION_ID, pid: process.pid, status: 'running', phases: REVIEW_PHASES };
    const dir = await reviewRun(projects, 'run3', { ...record, workflowProgress: [reviewer('r1', 'Review', 'progress')] });
    const beforeBoot = new Date(Date.now() - os.uptime() * 1000 - 60_000);
    await fs.utimes(path.join(dir, 'run.json'), beforeBoot, beforeBoot);

    const { nodes } = (await loaded(projects)).view(false).graph;

    expect(nodes.find((node) => node.id === 'workflow:run3')?.status).toBe('error');
  });

  it('stays done after its process has gone', async () => {
    const { projects } = await fixture();
    await reviewRun(
      projects,
      'run4',
      {
        sessionId: SESSION_ID,
        pid: NO_SUCH_PID,
        status: 'completed',
        phases: REVIEW_PHASES,
        workflowProgress: [reviewer('r1', 'Review', 'done'), reviewer('v1', 'Verify', 'done')],
      },
      { r1: [PROMPT], v1: [PROMPT] },
    );

    const { nodes } = (await loaded(projects)).view(false).graph;

    expect(nodes.filter((node) => node.id !== `session:${SESSION_ID}`).map((node) => [node.id, node.status])).toEqual([
      ['workflow:run4', 'done'],
      ['phase:run4:Review', 'done'],
      ['phase:run4:Verify', 'done'],
      ['agent:r1', 'done'],
      ['agent:v1', 'done'],
    ]);
  });

  it('lights the chip of a repo you are not looking at while a reviewer writes there', async () => {
    const { projects } = await fixture();
    const sessionId = 'dddddddd-0000-0000-0000-000000000004';
    const transcript = path.join(projects, '-tmp-elsewhere', `${sessionId}.jsonl`);
    await fs.mkdir(path.dirname(transcript));
    await fs.writeFile(
      transcript,
      `${JSON.stringify({ type: 'user', cwd: '/tmp/elsewhere', message: { content: [{ type: 'text', text: 'hi' }] } })}\n`,
    );
    const dir = await reviewRun(
      projects,
      'run5',
      {
        sessionId,
        pid: process.pid,
        status: 'running',
        phases: REVIEW_PHASES,
        workflowProgress: [reviewer('r1', 'Review', 'progress')],
      },
      { r1: [PROMPT] },
    );
    const quiet = new Date(Date.now() - 300_000);
    for (const file of [transcript, path.join(dir, 'run.json')]) await fs.utimes(file, quiet, quiet);

    const store = new Store({ ...settings(projects), liveWindowSeconds: 60 });
    store.setOnlyThisWindow(false);
    const liveElsewhere = async (): Promise<number | undefined> => {
      await store.discover();
      store.selectRepo('-tmp-repo');
      await store.loadSelected();
      return store.view(false).repos.find((repo) => repo.slug === '-tmp-elsewhere')?.liveCount;
    };

    expect(await liveElsewhere()).toBe(1);
    await fs.utimes(path.join(dir, 'agent-r1', 'events.jsonl'), quiet, quiet);
    expect(await liveElsewhere()).toBe(0);
  });

  it('is left out when its record names no session, cannot be read, or is older than the window', async () => {
    const { projects } = await fixture();
    const record = { pid: process.pid, status: 'completed', phases: REVIEW_PHASES, workflowProgress: [] };
    await reviewRun(projects, 'no-session', record);
    const broken = await reviewRun(projects, 'broken', record);
    await fs.writeFile(path.join(broken, 'run.json'), '{"runId": "bro');
    await fs.mkdir(path.join(path.dirname(projects), 'review-runs', 'from-before'));
    const old = await reviewRun(projects, 'old', { ...record, sessionId: SESSION_ID });
    await fs.utimes(path.join(old, 'run.json'), new Date(0), new Date(0));

    const { nodes } = (await loaded(projects)).view(false).graph;

    expect(nodes.map((node) => node.id)).toEqual([`session:${SESSION_ID}`]);
  });
});

describe('watch coverage', () => {
  it('watches each subagent transcript, not just the directory holding them', async () => {
    const { projects, subagents } = await fixture();
    await fs.writeFile(
      path.join(subagents, 'agent-a1.meta.json'),
      JSON.stringify({ agentType: 'Explore', description: 'look', spawnDepth: 1 }),
    );
    const agentTranscript = path.join(subagents, 'agent-a1.jsonl');
    await fs.writeFile(agentTranscript, `${JSON.stringify({ type: 'assistant', message: { content: [] } })}\n`);

    const store = new Store(settings(projects));
    await store.discover();
    await store.loadSelected();

    expect(store.watchTargets()).toContain(agentTranscript);
  });

  it('sees an existing subagent transcript grow, with no new files added', async () => {
    const { projects, subagents } = await fixture();
    await fs.writeFile(path.join(subagents, 'agent-a1.meta.json'), JSON.stringify({ description: 'look' }));
    const agentTranscript = path.join(subagents, 'agent-a1.jsonl');
    await fs.writeFile(agentTranscript, `${JSON.stringify({ type: 'assistant', message: { content: [] } })}\n`);

    const store = new Store(settings(projects));
    await store.discover();
    await store.loadSelected();
    const before = store.view(false).graph.nodes.find((node) => node.label === 'look')?.eventCount;

    await fs.appendFile(
      agentTranscript,
      `${JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', id: 'x', name: 'Grep', input: { pattern: 'p' } }] } })}\n`,
    );
    await store.loadSelected();

    const after = store.view(false).graph.nodes.find((node) => node.label === 'look')?.eventCount;
    expect(after).toBe((before ?? 0) + 1);
  });
});

describe('progressive expansion', () => {
  async function wideFixture(): Promise<string> {
    const root = await fs.mkdtemp(path.join(os.tmpdir(), 'agent-watch-wide-'));
    temps.push(root);
    const sessionId = 'cccccccc-1111-2222-3333-444444444444';
    const dir = path.join(root, 'projects', '-tmp-repo');
    const subagents = path.join(dir, sessionId, 'subagents');
    await fs.mkdir(subagents, { recursive: true });
    await fs.writeFile(
      path.join(dir, `${sessionId}.jsonl`),
      `${JSON.stringify({ type: 'user', cwd: '/tmp/repo', message: { content: [] } })}\n`,
    );
    for (let index = 0; index < 30; index += 1) {
      await fs.writeFile(
        path.join(subagents, `agent-a${index}.meta.json`),
        JSON.stringify({ description: `worker ${index}`, spawnDepth: 1 }),
      );
      await fs.writeFile(path.join(subagents, `agent-a${index}.jsonl`), '');
    }
    return path.join(root, 'projects');
  }

  it('starts a wide layer collapsed and opens it on toggle', async () => {
    const projects = await wideFixture();
    const store = new Store(settings(projects));
    await store.discover();
    await store.loadSelected();

    const collapsed = store.view(false).graph.nodes;
    expect(collapsed).toHaveLength(1);
    expect(collapsed[0]?.expanded).toBe(false);
    expect(collapsed[0]?.totalChildren).toBe(30);

    store.toggleNode(collapsed[0]!.id);
    const expanded = store.view(false).graph.nodes;
    expect(expanded).toHaveLength(31);

    store.toggleNode(collapsed[0]!.id);
    expect(store.view(false).graph.nodes).toHaveLength(1);
  });

  it('ignores a toggle on a leaf node', async () => {
    const { projects } = await fixture();
    const store = new Store(settings(projects));
    await store.discover();
    await store.loadSelected();

    const leaf = store.view(false).graph.nodes[0]!;
    expect(store.toggleNode(leaf.id)).toBe(false);
    expect(store.view(false).graph.nodes).toHaveLength(1);
  });

  it('forgets expansion when the repo changes', async () => {
    const projects = await wideFixture();
    const store = new Store(settings(projects));
    await store.discover();
    await store.loadSelected();

    const id = store.view(false).graph.nodes[0]!.id;
    store.toggleNode(id);
    expect(store.view(false).graph.nodes).toHaveLength(31);

    store.selectRepo('something-else');
    store.selectRepo('-tmp-repo');
    await store.loadSelected();
    expect(store.view(false).graph.nodes).toHaveLength(1);
  });

  it('reports a scope key that changes with the selected repo and worktree', async () => {
    const { projects } = await fixture();
    const store = new Store(settings(projects));
    await store.discover();
    await store.loadSelected();

    const before = store.view(false).scopeKey;
    store.selectRepo('other');
    expect(store.view(false).scopeKey).not.toBe(before);
  });
});
