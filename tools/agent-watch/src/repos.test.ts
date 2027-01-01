import { execFile } from 'node:child_process';
import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { promisify } from 'node:util';
import { describe, expect, it } from 'vitest';
import {
  GitFacts,
  type GitProbe,
  defaultGroup,
  groupByWorktree,
  labelForWorktree,
  partitionSessions,
  removalReasonFor,
  repoRootFor,
  worktreeRootFor,
} from './repos';
import type { LoadedSession } from './loader';
import type { AgentNode, NodeStatus } from './model';

function session(
  id: string,
  cwd: string,
  status: NodeStatus = 'done',
  mtimeMs = 0,
  branch?: string,
): LoadedSession {
  const tree: AgentNode = { id, kind: 'session', label: id, status, events: [], children: [] };
  return { sessionId: id, transcriptPath: `/t/${id}.jsonl`, mtimeMs, cwd, branch, tree, watchPaths: [] };
}

describe('worktreeRootFor', () => {
  it('matches the longest known worktree root rather than the first', () => {
    const roots = ['/repo', '/repo/.claude/worktrees/dylan/PLAT-1'];
    expect(worktreeRootFor('/repo/.claude/worktrees/dylan/PLAT-1/apps/portal', roots)).toBe(
      '/repo/.claude/worktrees/dylan/PLAT-1',
    );
  });

  it('falls back to the worktree path pattern when git roots are unavailable', () => {
    expect(worktreeRootFor('/repo/.claude/worktrees/dylan/PLAT-3138/apps/portal', [])).toBe(
      '/repo/.claude/worktrees/dylan/PLAT-3138',
    );
  });

  it('returns undefined for a plain checkout', () => {
    expect(worktreeRootFor('/repo/apps/iam', [])).toBeUndefined();
  });

  it('keeps a removed worktree out of the enclosing checkout it sits inside', () => {
    const roots = ['/repo', '/repo/.claude/worktrees/dylan/PLAT-1'];
    expect(worktreeRootFor('/repo/.claude/worktrees/dylan/GONE/apps/iam', roots)).toBe(
      '/repo/.claude/worktrees/dylan/GONE',
    );
  });
});

describe('removalReasonFor', () => {
  const state = {
    knownRoots: ['/repo', '/repo/.claude/worktrees/dylan/PLAT-1'],
    branches: new Set(['main', 'dylan/PLAT-1']),
  };

  it('keeps a session in a worktree git still lists', () => {
    expect(
      removalReasonFor({ cwd: '/repo/.claude/worktrees/dylan/PLAT-1', branch: 'dylan/PLAT-1' }, state),
    ).toBeUndefined();
  });

  it('drops a session whose worktree has been removed', () => {
    expect(
      removalReasonFor({ cwd: '/repo/.claude/worktrees/dylan/PLAT-9/apps/iam', branch: 'main' }, state),
    ).toBe('worktree');
  });

  it('drops a session left in the main checkout on a branch since deleted', () => {
    expect(removalReasonFor({ cwd: '/repo/apps/iam', branch: 'dylan/PLAT-9' }, state)).toBe('branch');
  });

  it('judges nothing when git told us nothing', () => {
    const blind = { knownRoots: [], branches: new Set<string>() };
    expect(
      removalReasonFor({ cwd: '/repo/.claude/worktrees/dylan/PLAT-9', branch: 'dylan/PLAT-9' }, blind),
    ).toBeUndefined();
  });

  it('keeps a session that recorded no branch at all', () => {
    expect(removalReasonFor({ cwd: '/repo/apps/iam', branch: undefined }, state)).toBeUndefined();
  });
});

describe('partitionSessions', () => {
  it('splits the sessions you still have from the ones you cleaned up', () => {
    const { live, removed } = partitionSessions(
      [
        session('keep', '/repo/apps/iam', 'done', 0, 'main'),
        session('gone-branch', '/repo/apps/iam', 'done', 0, 'dylan/PLAT-9'),
        session('gone-worktree', '/repo/.claude/worktrees/dylan/PLAT-9', 'done', 0, 'main'),
      ],
      { knownRoots: ['/repo'], branches: new Set(['main']) },
    );

    expect(live.map((entry) => entry.sessionId)).toEqual(['keep']);
    expect(removed.map((entry) => entry.sessionId)).toEqual(['gone-branch', 'gone-worktree']);
  });
});

describe('labelForWorktree', () => {
  it('names the main checkout and uses the last segment for a worktree', () => {
    expect(labelForWorktree(undefined)).toBe('main');
    expect(labelForWorktree('/repo/.claude/worktrees/dylan/PLAT-1')).toBe('PLAT-1');
  });
});

describe('groupByWorktree', () => {
  it('separates worktree sessions from the main checkout and counts live ones', () => {
    const groups = groupByWorktree(
      [
        session('s1', '/repo'),
        session('s2', '/repo/.claude/worktrees/dylan/PLAT-1', 'live', 50),
        session('s3', '/repo/.claude/worktrees/dylan/PLAT-1/apps', 'done', 10),
      ],
      [],
    );

    expect(groups).toHaveLength(2);
    expect(groups[0]?.key).toBe('main');
    const worktree = groups[1];
    expect(worktree?.sessions).toHaveLength(2);
    expect(worktree?.liveCount).toBe(1);
    expect(worktree?.sessions[0]?.sessionId).toBe('s2');
  });

  it('groups a session by its latest cwd, not the project directory it is filed under', () => {
    const groups = groupByWorktree([session('s1', '/repo/.claude/worktrees/dylan/PLAT-3138')], []);
    expect(groups[0]?.key).toBe('/repo/.claude/worktrees/dylan/PLAT-3138');
  });
});

describe('branch order', () => {
  const roots = ['/repo/.claude/worktrees/dylan/b', '/repo/.claude/worktrees/dylan/a', '/repo/.claude/worktrees/dylan/c'];
  const sessions = [
    session('newest', '/repo/.claude/worktrees/dylan/b', 'done', 300, 'dylan/PLAT-10'),
    session('middle', '/repo/.claude/worktrees/dylan/a', 'done', 200, 'dylan/plat-9'),
    session('oldest', '/repo/.claude/worktrees/dylan/c', 'done', 100, 'dylan/Alpha'),
  ];

  it('sorts the branches by name, not by which was touched last', () => {
    const labels = groupByWorktree(sessions, roots).map((group) => group.label);
    expect(labels).toEqual(['dylan/Alpha', 'dylan/plat-9', 'dylan/PLAT-10']);
  });

  it('keeps the unrooted group first', () => {
    const groups = groupByWorktree([...sessions, session('loose', '/elsewhere', 'done', 1)], roots);
    expect(groups[0]?.key).toBe('main');
  });

  it('still opens on the branch touched last', () => {
    expect(defaultGroup(groupByWorktree(sessions, roots))?.label).toBe('dylan/PLAT-10');
    expect(defaultGroup([])).toBeUndefined();
  });

  it('opens on the unrooted group when there is one', () => {
    const groups = groupByWorktree([...sessions, session('loose', '/elsewhere', 'done', 1)], roots);
    expect(defaultGroup(groups)?.key).toBe('main');
  });

  it('opens on the first working branch by name, ahead of a quiet main and of a newer one', () => {
    const working = [
      session('b', '/repo/.claude/worktrees/dylan/b', 'live', 300, 'dylan/PLAT-10'),
      session('a', '/repo/.claude/worktrees/dylan/a', 'running', 200, 'dylan/plat-9'),
    ];
    const quietMain = session('loose', '/elsewhere', 'done', 400);
    expect(defaultGroup(groupByWorktree([...working, quietMain], roots))?.label).toBe('dylan/plat-9');

    const workingMain = session('loose', '/elsewhere', 'live', 1);
    expect(defaultGroup(groupByWorktree([...working, workingMain], roots))?.key).toBe('main');
  });

  it('passes over a branch whose only work is too old to be drawn', () => {
    const stuck = session('a', '/repo/.claude/worktrees/dylan/a', 'running', 10, 'dylan/a');
    stuck.tree.activityMs = 10;
    const fresh = session('b', '/repo/.claude/worktrees/dylan/b', 'running', 200, 'dylan/b');
    fresh.tree.activityMs = 200;
    const counted = (workedSinceMs?: number): [string, number][] =>
      groupByWorktree([stuck, fresh], roots, undefined, workedSinceMs).map((group) => [group.label, group.liveCount]);

    expect(counted()).toEqual([
      ['dylan/a', 1],
      ['dylan/b', 1],
    ]);
    expect(counted(100)).toEqual([
      ['dylan/a', 0],
      ['dylan/b', 1],
    ]);
    expect(defaultGroup(groupByWorktree([stuck, fresh], roots, undefined, 100))?.label).toBe('dylan/b');
  });

  it('stays on the branch it is given until another one is the only one working', () => {
    const a = '/repo/.claude/worktrees/dylan/a';
    const b = '/repo/.claude/worktrees/dylan/b';
    const pick = (first: NodeStatus, second: NodeStatus): string | undefined => {
      const groups = groupByWorktree([session('a', a, first), session('b', b, second)], roots);
      return defaultGroup(groups, groups[1])?.key;
    };

    expect(pick('live', 'live')).toBe(b);
    expect(pick('done', 'done')).toBe(b);
    expect(pick('live', 'done')).toBe(a);
  });
});

describe('the main checkout tab', () => {
  const roots = ['/repo', '/repo/.claude/worktrees/dylan/a'];

  it('shares one main tab with sessions outside every root', () => {
    const groups = groupByWorktree(
      [
        session('checkout', '/repo/apps', 'done', 300, 'main'),
        session('loose', '/elsewhere', 'done', 200),
        { ...session('nowhere', '', 'done', 100), cwd: undefined },
        session('worktree', '/repo/.claude/worktrees/dylan/a', 'done', 50, 'dylan/a'),
      ],
      roots,
      '/repo',
    );

    expect(groups.map((group) => [group.key, group.label])).toEqual([
      ['main', 'main'],
      ['/repo/.claude/worktrees/dylan/a', 'dylan/a'],
    ]);
    expect(groups[0]?.sessions.map((entry) => entry.sessionId)).toEqual(['checkout', 'loose', 'nowhere']);
  });

  it('labels the main checkout main even when it is on another branch', () => {
    const groups = groupByWorktree([session('checkout', '/repo', 'done', 0, 'dylan/feature')], roots, '/repo');
    expect(groups.map((group) => [group.key, group.label])).toEqual([['main', 'main']]);
  });
});

describe('GitFacts', () => {
  function counting(): GitProbe & { calls: number } {
    const probe = {
      calls: 0,
      async isInsideWorkTree(): Promise<boolean> {
        probe.calls += 1;
        return true;
      },
      async worktreeRoots(): Promise<string[]> {
        probe.calls += 1;
        return ['/repo'];
      },
      async branchNames(): Promise<Set<string>> {
        probe.calls += 1;
        return new Set(['main']);
      },
      async repoRootFor(dir: string): Promise<string | undefined> {
        probe.calls += 1;
        return dir === '/gone' ? undefined : '/repo';
      },
    };
    return probe;
  }

  it('asks git once per path and serves the poll from memory', async () => {
    const probe = counting();
    let clock = 0;
    const facts = new GitFacts(probe, 15_000, () => clock);

    for (let tick = 0; tick < 8; tick += 1) {
      await facts.isInsideWorkTree('/repo');
      await facts.branchNames('/repo');
      clock += 2_000;
    }

    expect(probe.calls).toBe(2);
  });

  it('asks again once the answer has gone stale', async () => {
    const probe = counting();
    let clock = 0;
    const facts = new GitFacts(probe, 15_000, () => clock);

    await facts.worktreeRoots('/repo');
    clock = 14_999;
    await facts.worktreeRoots('/repo');
    expect(probe.calls).toBe(1);

    clock = 15_000;
    await facts.worktreeRoots('/repo');
    expect(probe.calls).toBe(2);
  });

  it('holds on to whether a path is a repo far longer than its branches', async () => {
    const probe = counting();
    let clock = 0;
    const facts = new GitFacts(probe, 15_000, () => clock, 300_000);

    await facts.isInsideWorkTree('/repo');
    await facts.branchNames('/repo');
    expect(probe.calls).toBe(2);

    clock = 20_000;
    await facts.isInsideWorkTree('/repo');
    await facts.branchNames('/repo');
    expect(probe.calls).toBe(3);

    clock = 300_000;
    await facts.isInsideWorkTree('/repo');
    expect(probe.calls).toBe(4);
  });

  it('remembers which repo a path belongs to as long as whether it is a repo', async () => {
    const probe = counting();
    let clock = 0;
    const facts = new GitFacts(probe, 15_000, () => clock, 300_000);

    for (let tick = 0; tick < 8; tick += 1) {
      expect(await facts.repoRootFor('/repo-sibling')).toBe('/repo');
      expect(await facts.repoRootFor('/gone')).toBeUndefined();
      clock += 20_000;
    }
    expect(probe.calls).toBe(2);

    clock = 300_000;
    await facts.repoRootFor('/repo-sibling');
    expect(probe.calls).toBe(3);
  });

  it('keeps separate answers for separate repos, and forgets them on demand', async () => {
    const probe = counting();
    const facts = new GitFacts(probe, 15_000, () => 0);

    await facts.isInsideWorkTree('/one');
    await facts.isInsideWorkTree('/two');
    expect(probe.calls).toBe(2);

    facts.invalidate();
    await facts.isInsideWorkTree('/one');
    expect(probe.calls).toBe(3);
  });
});

describe('repoRootFor', () => {
  it('places a submodule in the repo that holds it', async () => {
    const root = await fs.realpath(await fs.mkdtemp(path.join(os.tmpdir(), 'agent-watch-submodule-')));
    const env = { ...process.env, GIT_CONFIG_GLOBAL: '/dev/null', GIT_CONFIG_NOSYSTEM: '1' };
    const git = (...args: string[]): Promise<unknown> => promisify(execFile)('git', args, { cwd: root, env });
    try {
      await git('init', '-q', 'lib');
      await git('-C', 'lib', '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '--allow-empty', '-m', 'x');
      await git('init', '-q', 'app');
      await git('-C', 'app', '-c', 'protocol.file.allow=always', 'submodule', '--quiet', 'add', path.join(root, 'lib'), 'lib');
      expect(await repoRootFor(path.join(root, 'app', 'lib'))).toBe(path.join(root, 'app'));
    } finally {
      await fs.rm(root, { recursive: true, force: true });
    }
  });
});
