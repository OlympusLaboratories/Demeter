export interface ContentBlock {
  type?: string;
  text?: string;
  thinking?: string;
  signature?: string;
  name?: string;
  id?: string;
  input?: Record<string, unknown>;
  tool_use_id?: string;
  content?: unknown;
  is_error?: boolean;
}

export interface TranscriptLine {
  type?: string;
  sessionId?: string;
  timestamp?: string;
  cwd?: string;
  gitBranch?: string;
  version?: string;
  isMeta?: boolean;
  aiTitle?: string;
  customTitle?: string;
  effort?: string;
  advisorModel?: string;
  message?: {
    id?: string;
    role?: string;
    model?: string;
    content?: ContentBlock[] | string;
    usage?: { iterations?: UsageIteration[] };
  };
}

export interface UsageIteration {
  type?: string;
  model?: string;
  input_tokens?: number;
  output_tokens?: number;
  cache_read_input_tokens?: number;
  cache_creation_input_tokens?: number;
}

export type SpeakerRole = 'user' | 'assistant' | 'meta';

export interface SubagentMeta {
  agentType?: string;
  description?: string;
  toolUseId?: string;
  spawnDepth?: number;
}

export function parseJsonl(text: string): TranscriptLine[] {
  const lines: TranscriptLine[] = [];
  for (const raw of text.split('\n')) {
    const trimmed = raw.trim();
    if (!trimmed) continue;
    try {
      lines.push(JSON.parse(trimmed) as TranscriptLine);
    } catch {
      continue;
    }
  }
  return lines;
}

export function blocksOf(line: TranscriptLine): ContentBlock[] {
  const content = line.message?.content;
  if (Array.isArray(content)) return content;
  if (typeof content === 'string' && content.length > 0) return [{ type: 'text', text: content }];
  return [];
}

export function speakerOf(line: TranscriptLine): SpeakerRole {
  if (line.isMeta === true) return 'meta';
  const role = line.message?.role ?? line.type;
  return role === 'user' ? 'user' : 'assistant';
}

function lastDefined(lines: TranscriptLine[], pick: (line: TranscriptLine) => string | undefined): string | undefined {
  for (let index = lines.length - 1; index >= 0; index -= 1) {
    const line = lines[index];
    const value = line ? pick(line) : undefined;
    if (value) return value;
  }
  return undefined;
}

export function latestCwd(lines: TranscriptLine[]): string | undefined {
  return lastDefined(lines, (line) => line.cwd);
}

export function latestBranch(lines: TranscriptLine[]): string | undefined {
  const branch = lastDefined(lines, (line) => line.gitBranch);
  return branch === 'HEAD' ? undefined : branch;
}

export interface Runtime {
  model?: string;
  effort?: string;
}

const SYNTHETIC_MODEL = '<synthetic>';

export function latestRuntime(lines: TranscriptLine[]): Runtime {
  for (let index = lines.length - 1; index >= 0; index -= 1) {
    const line = lines[index];
    if (!line || line.type !== 'assistant') continue;
    const model = line.message?.model;
    if (typeof model !== 'string' || model.length === 0 || model === SYNTHETIC_MODEL) continue;
    const effort = typeof line.effort === 'string' && line.effort.length > 0 ? line.effort : undefined;
    return { model, effort };
  }
  return {};
}

export function sessionTitle(lines: TranscriptLine[]): string | undefined {
  let generated: string | undefined;
  let chosen: string | undefined;
  for (const line of lines) {
    if (line.type === 'custom-title') {
      const value = line.customTitle?.trim();
      if (value) chosen = value;
    } else if (line.type === 'ai-title') {
      const value = line.aiTitle?.trim();
      if (value) generated = value;
    }
  }
  return chosen ?? generated;
}

export function firstCwd(lines: TranscriptLine[]): string | undefined {
  for (const line of lines) {
    if (line.cwd) return line.cwd;
  }
  return undefined;
}

export function isAgentSpawn(block: ContentBlock): boolean {
  return block.type === 'tool_use' && (block.name === 'Agent' || block.name === 'Task');
}
