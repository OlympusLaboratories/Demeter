import * as fs from 'node:fs/promises';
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
  manifest: WorkflowManifest;
}

const REROUTED = /^model rerouted: \S+ -> (\S+)/;
const COMMAND_WRAPPER = 'exec';
const FAILED = new Set<string | undefined>(['failed', 'declined']);

function toolUse({ id, type, tool, command, ...rest }: CodexItem): ContentBlock {
  if (type === 'command_execution') return { type: 'tool_use', id, name: 'shell', input: { command } };
  return { type: 'tool_use', id, name: tool ?? type, input: rest };
}

function toolResult({ id, type, tool, command, aggregated_output, ...rest }: CodexItem): ContentBlock {
  const content = type === 'command_execution' ? aggregated_output : JSON.stringify(rest);
  return { type: 'tool_result', tool_use_id: id, content: content ?? '', is_error: FAILED.has(rest.status) };
}

export function codexLines(events: CodexEvent[], { model, effort }: Runtime, writtenMs?: number): TranscriptLine[] {
  const lines: TranscriptLine[] = [];
  const opened = new Set<string | undefined>();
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
      if (!opened.has(item.id)) fromModel(toolUse(item));
      opened.add(item.id);
      if (completed) fromUser([toolResult(item)]);
    }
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

async function readRun(dir: string): Promise<CodexRun | undefined> {
  const text = await fs.readFile(path.join(dir, 'run.json'), 'utf8').catch(() => '');
  const record = firstJsonValue(text) as { sessionId?: unknown; pid?: unknown } | undefined;
  const manifest = parseManifest(record);
  if (!manifest || typeof record?.sessionId !== 'string') return undefined;
  if (manifest.status === 'running' && !isRunning(record.pid)) manifest.status = 'failed';
  return { sessionId: record.sessionId, dir, manifest };
}

export async function findCodexRuns(reviewRunsDir: string, sinceMs: number): Promise<CodexRun[]> {
  const runs: CodexRun[] = [];
  for (const name of await fs.readdir(reviewRunsDir).catch(() => [])) {
    const dir = path.join(reviewRunsDir, name);
    if (((await writtenAt(path.join(dir, 'run.json'))) ?? 0) < sinceMs) continue;
    const run = await readRun(dir);
    if (run) runs.push(run);
  }
  return runs;
}

export async function loadCodexRun({ dir, manifest }: CodexRun, cache = new TranscriptCache()): Promise<WorkflowInput> {
  const agents: SubagentInput[] = [];
  const journal: JournalEntry[] = [];
  for (const { agentId, state, ...runtime } of manifest.agents.values()) {
    const transcriptPath = path.join(dir, `agent-${agentId}`, 'events.jsonl');
    const mtimeMs = await writtenAt(transcriptPath);
    const lines = codexLines((await cache.read(transcriptPath)) as CodexEvent[], runtime, mtimeMs);
    agents.push({ agentId, meta: {}, lines, transcriptPath, mtimeMs });
    journal.push({ type: 'started', agentId });
    if (statusFromState(state) !== 'running') journal.push({ type: 'result', agentId });
  }
  return { runId: manifest.runId, journal, agents, dir, manifest };
}
