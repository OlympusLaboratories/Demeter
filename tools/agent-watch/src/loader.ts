import type { Dirent } from 'node:fs';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import { type CodexRun, loadCodexRun } from './codex';
import type { ProjectDir, SessionFile } from './discovery';
import { manifestPathFor, readManifest } from './manifest';
import {
  type AgentNode,
  type JournalEntry,
  type SubagentInput,
  type WorkflowInput,
  buildSessionTree,
} from './model';
import type { TranscriptCache } from './tail';
import { type SubagentMeta, firstCwd, latestBranch, parseJsonl } from './transcript';

const PEEK_BYTES = 65_536;
const SCAN_LIMIT_BYTES = PEEK_BYTES * 64;

export interface LoadOptions {
  liveWindowSeconds: number;
  nowMs: number;
  cache?: TranscriptCache;
  codexRuns?: CodexRun[];
}

export interface LoadedSession {
  sessionId: string;
  transcriptPath: string;
  mtimeMs: number;
  cwd?: string;
  branch?: string;
  tree: AgentNode;
  watchPaths: string[];
}

async function readText(filePath: string): Promise<string> {
  try {
    return await fs.readFile(filePath, 'utf8');
  } catch {
    return '';
  }
}

async function readJson<T>(filePath: string): Promise<T | undefined> {
  const text = await readText(filePath);
  if (!text) return undefined;
  try {
    return JSON.parse(text) as T;
  } catch {
    return undefined;
  }
}

export async function peekProjectPath(project: ProjectDir): Promise<string | undefined> {
  for (const session of project.sessions.slice(0, 3)) {
    let handle;
    try {
      handle = await fs.open(session.transcriptPath, 'r');
      const buffer = Buffer.alloc(PEEK_BYTES);
      const { bytesRead } = await handle.read(buffer, 0, PEEK_BYTES, 0);
      const lines = parseJsonl(buffer.subarray(0, bytesRead).toString('utf8'));
      const cwd = firstCwd(lines);
      if (cwd) return cwd;
    } catch {
      continue;
    } finally {
      await handle?.close().catch(() => undefined);
    }
  }
  return undefined;
}

export async function newestCwd(
  { transcriptPath, size }: SessionFile,
  from: number,
  accept: (cwd: string) => Promise<boolean>,
): Promise<{ cwd?: string; branch?: string; end: number }> {
  const refused = new Set<string>();
  const floor = Math.max(from, size - SCAN_LIMIT_BYTES);
  let handle;
  try {
    handle = await fs.open(transcriptPath, 'r');
    for (let bytes = PEEK_BYTES; ; bytes *= 4) {
      const start = Math.max(floor, size - bytes);
      const buffer = Buffer.alloc(size - start);
      const { bytesRead } = await handle.read(buffer, 0, buffer.length, start);
      const read = buffer.subarray(0, bytesRead);
      const end = start + read.lastIndexOf('\n') + 1;
      for (const line of parseJsonl(read.toString('utf8')).reverse()) {
        const { cwd } = line;
        if (!cwd || refused.has(cwd)) continue;
        if (await accept(cwd)) return { cwd, branch: latestBranch([line]), end };
        refused.add(cwd);
      }
      if (start === floor) return { end };
    }
  } catch {
    return { end: from };
  } finally {
    await handle?.close().catch(() => undefined);
  }
}

async function loadSubagentDir(dir: string, cache?: TranscriptCache): Promise<SubagentInput[]> {
  let entries: Dirent[];
  try {
    entries = await fs.readdir(dir, { withFileTypes: true });
  } catch {
    return [];
  }

  const agents: SubagentInput[] = [];
  for (const entry of entries) {
    if (!entry.isFile() || !entry.name.startsWith('agent-') || !entry.name.endsWith('.jsonl')) continue;
    const agentId = entry.name.slice('agent-'.length, -'.jsonl'.length);
    const meta = (await readJson<SubagentMeta>(path.join(dir, `agent-${agentId}.meta.json`))) ?? {};
    const transcript = path.join(dir, entry.name);
    const lines = cache ? await cache.read(transcript) : parseJsonl(await readText(transcript));
    let mtimeMs: number | undefined;
    try {
      mtimeMs = (await fs.stat(transcript)).mtimeMs;
    } catch {
      mtimeMs = undefined;
    }
    agents.push({ agentId, meta, lines, transcriptPath: transcript, mtimeMs });
  }
  return agents;
}

async function loadWorkflows(
  subagentsDir: string,
  sessionDir: string,
  cache?: TranscriptCache,
): Promise<WorkflowInput[]> {
  const workflowsDir = path.join(subagentsDir, 'workflows');
  let entries: Dirent[];
  try {
    entries = await fs.readdir(workflowsDir, { withFileTypes: true });
  } catch {
    return [];
  }

  const workflows: WorkflowInput[] = [];
  for (const entry of entries) {
    if (!entry.isDirectory()) continue;
    const runDir = path.join(workflowsDir, entry.name);
    const journal = parseJsonl(await readText(path.join(runDir, 'journal.jsonl'))) as JournalEntry[];
    const agents = await loadSubagentDir(runDir, cache);
    if (journal.length === 0 && agents.length === 0) continue;
    const manifest = await readManifest(sessionDir, entry.name);
    workflows.push({ runId: entry.name, journal, agents, dir: runDir, manifest });
  }
  return workflows;
}

export async function loadSession(session: SessionFile, options: LoadOptions): Promise<LoadedSession> {
  const lines = options.cache
    ? await options.cache.read(session.transcriptPath)
    : parseJsonl(await readText(session.transcriptPath));
  const sessionDir = path.join(path.dirname(session.transcriptPath), session.sessionId);
  const subagentsDir = path.join(sessionDir, 'subagents');
  const subagents = await loadSubagentDir(subagentsDir, options.cache);
  const workflows = await loadWorkflows(subagentsDir, sessionDir, options.cache);
  const ownCodexRuns = (options.codexRuns ?? []).filter((run) => run.sessionId === session.sessionId);
  const codexReviews = await Promise.all(ownCodexRuns.map((run) => loadCodexRun(run, options.cache)));

  const tree = buildSessionTree({
    sessionId: session.sessionId,
    lines,
    mtimeMs: session.mtimeMs,
    subagents,
    workflows: [...workflows, ...codexReviews],
    liveWindowSeconds: options.liveWindowSeconds,
    nowMs: options.nowMs,
  });

  const watchPaths = [session.transcriptPath, subagentsDir];
  for (const agent of subagents) {
    if (agent.transcriptPath) watchPaths.push(agent.transcriptPath);
  }
  for (const workflow of workflows) {
    watchPaths.push(manifestPathFor(sessionDir, workflow.runId));
    if (workflow.dir) watchPaths.push(workflow.dir, path.join(workflow.dir, 'journal.jsonl'));
    for (const agent of workflow.agents) {
      if (agent.transcriptPath) watchPaths.push(agent.transcriptPath);
    }
  }

  for (const review of codexReviews) {
    if (review.dir) watchPaths.push(path.join(review.dir, 'run.json'));
    for (const agent of review.agents) {
      if (agent.transcriptPath) watchPaths.push(agent.transcriptPath);
    }
  }

  return {
    sessionId: session.sessionId,
    transcriptPath: session.transcriptPath,
    mtimeMs: session.mtimeMs,
    tree,
    watchPaths,
  };
}
