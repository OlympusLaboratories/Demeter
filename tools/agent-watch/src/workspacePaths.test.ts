import { describe, expect, it } from 'vitest';
import { isInWindow } from './workspacePaths';

function repos(map: Record<string, string>): ((dir: string) => Promise<string | undefined>) & { asked: string[] } {
  const asked: string[] = [];
  const lookup = async (dir: string): Promise<string | undefined> => {
    asked.push(dir);
    return map[dir];
  };
  return Object.assign(lookup, { asked });
}

describe('isInWindow', () => {
  it('keeps a cwd inside an open folder without asking git', async () => {
    const repoOf = repos({});
    expect(await isInWindow(['/code/app'], '/code/app/src', repoOf)).toBe(true);
    expect(repoOf.asked).toEqual([]);
  });

  it('keeps a sibling worktree of the repo the window has open', async () => {
    const repoOf = repos({ '/code/app': '/code/app', '/code/app-feature': '/code/app' });
    expect(await isInWindow(['/code/app'], '/code/app-feature', repoOf)).toBe(true);
  });

  it('keeps the main checkout when the window has a worktree open', async () => {
    const repoOf = repos({ '/code/app': '/code/app', '/code/app/.claude/worktrees/me/x': '/code/app' });
    expect(await isInWindow(['/code/app/.claude/worktrees/me/x'], '/code/app', repoOf)).toBe(true);
  });

  it('hides a cwd in a different repo', async () => {
    const repoOf = repos({ '/code/app': '/code/app', '/code/other': '/code/other' });
    expect(await isInWindow(['/code/app'], '/code/other', repoOf)).toBe(false);
  });

  it('keeps a nested repo under the open folder although git names another repo', async () => {
    const repoOf = repos({ '/code/app': '/code/app', '/code/app/vendor/lib': '/code/app/vendor/lib' });
    expect(await isInWindow(['/code/app'], '/code/app/vendor/lib', repoOf)).toBe(true);
  });

  it('falls back to the folder path when git cannot place the cwd', async () => {
    const repoOf = repos({ '/code/app': '/code/app' });
    expect(await isInWindow(['/code/app'], '/code/app-deleted', repoOf)).toBe(false);
    expect(await isInWindow(['/code/app'], '/code/app/.claude/worktrees/me/gone', repoOf)).toBe(true);
    expect(repoOf.asked).toEqual(['/code/app-deleted']);
  });

  it('falls back to the folder path when the open folder is not a git repo', async () => {
    const repoOf = repos({ '/code/elsewhere': '/code/elsewhere' });
    expect(await isInWindow(['/code/scratch'], '/code/elsewhere', repoOf)).toBe(false);
    expect(await isInWindow(['/code/scratch'], '/code/scratch/notes', repoOf)).toBe(true);
  });

  it('hides a session that recorded no cwd', async () => {
    const repoOf = repos({});
    expect(await isInWindow(['/code/app'], undefined, repoOf)).toBe(false);
    expect(repoOf.asked).toEqual([]);
  });
});
