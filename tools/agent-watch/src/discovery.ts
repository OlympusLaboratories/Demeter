import type { Dirent } from 'node:fs';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';

export interface SessionFile {
  sessionId: string;
  transcriptPath: string;
  mtimeMs: number;
  size: number;
  activityMs: number;
}

export interface ProjectDir {
  slug: string;
  dir: string;
  newestMtimeMs: number;
  sessions: SessionFile[];
}

export async function scanProjects(
  projectsDir: string,
  reviewActivity: ReadonlyMap<string, number> = new Map(),
): Promise<ProjectDir[]> {
  let entries: Dirent[];
  try {
    entries = await fs.readdir(projectsDir, { withFileTypes: true });
  } catch {
    return [];
  }

  const projects: ProjectDir[] = [];
  for (const entry of entries) {
    if (!entry.isDirectory() || entry.isSymbolicLink()) continue;
    const dir = path.join(projectsDir, entry.name);
    const sessions = await scanSessions(dir);
    if (sessions.length === 0) continue;
    await addAgentActivity(sessions);
    for (const session of sessions) {
      session.activityMs = Math.max(session.activityMs, reviewActivity.get(session.sessionId) ?? 0);
    }
    const newestMtimeMs = sessions.reduce((newest, session) => Math.max(newest, session.activityMs), 0);
    projects.push({ slug: entry.name, dir, newestMtimeMs, sessions });
  }

  projects.sort((left, right) => right.newestMtimeMs - left.newestMtimeMs);
  return projects;
}

async function scanSessions(dir: string): Promise<SessionFile[]> {
  let entries: Dirent[];
  try {
    entries = await fs.readdir(dir, { withFileTypes: true });
  } catch {
    return [];
  }

  const sessions: SessionFile[] = [];
  for (const entry of entries) {
    if (!entry.isFile() || !entry.name.endsWith('.jsonl')) continue;
    const transcriptPath = path.join(dir, entry.name);
    try {
      const stats = await fs.stat(transcriptPath);
      sessions.push({
        sessionId: entry.name.replace(/\.jsonl$/, ''),
        transcriptPath,
        mtimeMs: stats.mtimeMs,
        size: stats.size,
        activityMs: stats.mtimeMs,
      });
    } catch {
      continue;
    }
  }

  sessions.sort((left, right) => right.mtimeMs - left.mtimeMs);
  return sessions;
}

const ACTIVITY_SAMPLE = 5;

async function newestFileMs(dir: string, depth: number): Promise<number> {
  if (depth < 0) return 0;
  let entries: Dirent[];
  try {
    entries = await fs.readdir(dir, { withFileTypes: true });
  } catch {
    return 0;
  }

  let newest = 0;
  for (const entry of entries) {
    const target = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      newest = Math.max(newest, await newestFileMs(target, depth - 1));
    } else if (entry.isFile() && entry.name.endsWith('.jsonl')) {
      try {
        newest = Math.max(newest, (await fs.stat(target)).mtimeMs);
      } catch {
        continue;
      }
    }
  }
  return newest;
}

export async function addAgentActivity(newestFirst: SessionFile[]): Promise<void> {
  for (const session of newestFirst.slice(0, ACTIVITY_SAMPLE)) {
    const sessionDir = session.transcriptPath.replace(/\.jsonl$/, '');
    session.activityMs = Math.max(session.activityMs, await newestFileMs(path.join(sessionDir, 'subagents'), 2));
  }
}

export function withinDays(mtimeMs: number, days: number, nowMs: number): boolean {
  return nowMs - mtimeMs <= days * 86_400_000;
}
