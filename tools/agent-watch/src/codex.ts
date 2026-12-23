import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { type WorkflowManifest, firstJsonValue, parseManifest, statusFromState } from './manifest';
import type { JournalEntry, SubagentInput, WorkflowInput } from './model';
import { TranscriptCache } from './tail';
import type { ContentBlock, Runtime, TranscriptLine } from './transcript';

interface CodexItem extends Record<string, unknown> {
  id?: string;
  type?: string;
  text?: string;
  message?: string;
  tool?: string;
  command?: string;
  aggregated_output?: string;
  status?: string;
}

export interface CodexEvent {
  type?: string;
  text?: string;
  message?: string;
  item?: CodexItem;
}

export interface CodexRun {
  sessionId: string;
  dir: string;
  activityMs: number;
  manifest: WorkflowManifest;
}

const REROUTED = /^model rerouted: \S+ -> (\S+)/;
const COMMAND_WRAPPER = 'exec';
const UNFINISHED = 'No result: the reviewer ended before this did.';
const FAILED = new Set<string | undefined>(['failed', 'declined']);

function toolUse({ id, type, tool, command, ...rest }: CodexItem): ContentBlock {
  if (type === 'command_execution') return { type: 'tool_use', id, name: 'shell', input: { command } };
  return { type: 'tool_use', id, name: tool ?? type, input: rest };
}

function toolResult({ id, type, tool, command, aggregated_output, ...rest }: CodexItem): ContentBlock {
  const content = type === 'command_execution' ? aggregated_output : JSON.stringify(rest);
  return { type: 'tool_result', tool_use_id: id, content: content ?? '', is_error: FAILED.has(rest.status) };
}

export function codexLines(
  events: CodexEvent[],
  { model, effort }: Runtime,
  { writtenMs, settled = false }: { writtenMs?: number; settled?: boolean } = {},
): TranscriptLine[] {
  const lines: TranscriptLine[] = [];
  const open = new Set<string | undefined>();
  let current = model;
  const fromUser = (content: ContentBlock[]) => lines.push({ type: 'user', message: { role: 'user', content } });
  const fromModel = (block: ContentBlock) =>
    lines.push({ type: 'assistant', effort, message: { role: 'assistant', model: current, content: [block] } });

  for (const { type, text, message, item } of events) {
    if (type === 'prompt') fromUser([{ type: 'text', text }]);
    if (type === 'error') fromModel({ type: 'text', text: message });
    if (!item || (type !== 'item.started' && type !== 'item.completed')) continue;

    const completed = type === 'item.completed';
    if (item.type === 'error') {
      current = REROUTED.exec(item.message ?? '')?.[1] ?? current;
      fromModel({ type: 'text', text: item.message });
    } else if (item.type === 'agent_message') {
      if (completed) fromModel({ type: 'text', text: item.text });
    } else if (item.type === 'reasoning') {
      if (completed) fromModel({ type: 'thinking', thinking: item.text });
    } else if (item.type !== 'tool_call' || item.tool !== COMMAND_WRAPPER) {
      if (!open.delete(item.id)) fromModel(toolUse(item));
      if (completed) fromUser([toolResult(item)]);
      else open.add(item.id);
    }
  }
  for (const id of settled ? open : []) {
    fromUser([{ type: 'tool_result', tool_use_id: id, content: UNFINISHED, is_error: true }]);
  }

  const last = lines.at(-1);
  if (last && writtenMs !== undefined) last.timestamp = new Date(writtenMs).toISOString();
  return lines;
}

function isRunning(pid: unknown): boolean {
  if (typeof pid !== 'number') return false;
  try {
    return process.kill(pid, 0);
  } catch (error) {
    return (error as NodeJS.ErrnoException).code === 'EPERM';
  }
}

async function writtenAt(file: string): Promise<number | undefined> {
  try {
    return (await fs.stat(file)).mtimeMs;
  } catch {
    return undefined;
  }
}

function eventsFile(dir: string, agentId: string): string {
  return path.join(dir, `agent-${agentId}`, 'events.jsonl');
}

async function newestWrite(dir: string, manifest: WorkflowManifest, writtenMs: number): Promise<number> {
  if (manifest.status !== 'running') return writtenMs;
  const working = [...manifest.agents.values()].filter((agent) => statusFromState(agent.state) === 'running');
  const writes = await Promise.all(working.map((agent) => writtenAt(eventsFile(dir, agent.agentId))));
  return Math.max(writtenMs, ...writes.map((ms) => ms ?? 0));
}

async function readRun(dir: string, writtenMs: number): Promise<CodexRun | undefined> {
  const text = await fs.readFile(path.join(dir, 'run.json'), 'utf8').catch(() => '');
  const record = firstJsonValue(text) as { sessionId?: unknown; pid?: unknown } | undefined;
  const manifest = parseManifest(record);
  if (!manifest || typeof record?.sessionId !== 'string') return undefined;
  const bootedMs = Date.now() - os.uptime() * 1000;
  if (manifest.status === 'running' && (writtenMs < bootedMs || !isRunning(record.pid))) manifest.status = 'failed';
  return { sessionId: record.sessionId, dir, activityMs: await newestWrite(dir, manifest, writtenMs), manifest };
}

export async function findCodexRuns(reviewRunsDir: string, sinceMs: number): Promise<CodexRun[]> {
  const runs: CodexRun[] = [];
  for (const name of await fs.readdir(reviewRunsDir).catch(() => [])) {
    const dir = path.join(reviewRunsDir, name);
    const writtenMs = (await writtenAt(path.join(dir, 'run.json'))) ?? 0;
    if (writtenMs < sinceMs) continue;
    const run = await readRun(dir, writtenMs);
    if (run) runs.push(run);
  }
  return runs;
}

export function activityBySession(runs: CodexRun[]): Map<string, number> {
  const newest = new Map<string, number>();
  for (const { sessionId, activityMs } of runs) {
    newest.set(sessionId, Math.max(activityMs, newest.get(sessionId) ?? 0));
  }
  return newest;
}

export async function loadCodexRun({ dir, manifest }: CodexRun, cache = new TranscriptCache()): Promise<WorkflowInput> {
  const agents: SubagentInput[] = [];
  const journal: JournalEntry[] = [];
  for (const { agentId, state, ...runtime } of manifest.agents.values()) {
    const transcriptPath = eventsFile(dir, agentId);
    const mtimeMs = await writtenAt(transcriptPath);
    const finished = statusFromState(state) !== 'running';
    const lines = codexLines((await cache.read(transcriptPath)) as CodexEvent[], runtime, {
      writtenMs: mtimeMs,
      settled: finished || manifest.status !== 'running',
    });
    agents.push({ agentId, meta: {}, lines, transcriptPath, mtimeMs });
    journal.push({ type: 'started', agentId });
    if (finished) journal.push({ type: 'result', agentId });
  }
  return { runId: manifest.runId, journal, agents, dir, manifest };
}
