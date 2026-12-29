import type { AgentEvent, AgentNode } from './model';
import { formatCount } from './summarize';
import { type ContentBlock, type TranscriptLine, type UsageIteration, blocksOf } from './transcript';

const RESTATEMENT_LINE = /(?<![^\n])[^\w\n]*Advisor said:/g;
const LABEL_ONLY = /^[^\w\n]*Advisor said:[^\w\n]*$/;
const ENCRYPTED_NOTE = 'Advice is encrypted: the advisor model returned it for the agent alone to read.';
const NOT_RESTATED = 'The agent did not restate it.';

interface AdvisorResult {
  type?: string;
  text?: string;
  error_code?: string;
}

interface Consultation {
  id: string;
  messageId?: string;
  lineIndex: number;
  timestamp?: string;
  usage?: UsageIteration;
  result?: AdvisorResult;
  restatement?: string;
  thought?: string;
}

function restatementIn(text: string): string | undefined {
  const last = [...text.matchAll(RESTATEMENT_LINE)].pop();
  if (last?.index === undefined) return undefined;
  const [first = '', next] = text.slice(last.index).split(/\n\s*\n/);
  return LABEL_ONLY.test(first) && next ? `${first}\n\n${next}` : first;
}

function describedRestatement(block: ContentBlock): string | undefined {
  const { command, description } = block.input ?? {};
  if (block.name !== 'Bash' || String(command).trim() !== 'true') return undefined;
  if (typeof description !== 'string' || description.search(RESTATEMENT_LINE) !== 0) return undefined;
  return description.trim();
}

function tokensIn(usage: UsageIteration | undefined): number {
  if (!usage) return 0;
  return (
    (usage.input_tokens ?? 0) + (usage.cache_read_input_tokens ?? 0) + (usage.cache_creation_input_tokens ?? 0)
  );
}

function tokensOut(usage: UsageIteration | undefined): number {
  return usage?.output_tokens ?? 0;
}

function isError(result: AdvisorResult | undefined): boolean {
  return result !== undefined && result.type !== 'advisor_result' && result.type !== 'advisor_redacted_result';
}

function adviceText(call: Consultation): string | undefined {
  const result = call.result;
  if (!result) return undefined;
  if (result.type === 'advisor_result') return result.text ?? '';
  if (result.type !== 'advisor_redacted_result') return `Advisor error: ${result.error_code ?? result.type ?? 'unknown'}`;
  if (call.restatement) return `${ENCRYPTED_NOTE}\n\nThe agent's restatement:\n${call.restatement}`;
  if (!call.thought) return `${ENCRYPTED_NOTE} ${NOT_RESTATED}`;
  return `${ENCRYPTED_NOTE} ${NOT_RESTATED}\n\nThe agent's thinking right after the advice (summarized):\n${call.thought}`;
}

function clockTime(timestamp: string | undefined): string | undefined {
  const ms = timestamp ? Date.parse(timestamp) : Number.NaN;
  if (!Number.isFinite(ms)) return undefined;
  return new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

function tokenSummary(usage: UsageIteration | undefined): string {
  return `${formatCount(tokensIn(usage))} in · ${formatCount(tokensOut(usage))} out`;
}

export function buildAdvisorNode(parentId: string, lines: TranscriptLine[], parentLive: boolean): AgentNode | undefined {
  const calls = new Map<string, Consultation>();
  const usageByMessage = new Map<string, UsageIteration[]>();
  const withClientTools = new Set<string>();
  let advisorModel: string | undefined;
  let lastMessageId: string | undefined;
  let lastUserIndex = -1;
  let restating: Consultation | undefined;
  let justAnswered: Consultation | undefined;

  lines.forEach((line, index) => {
    if (line.type === 'user') lastUserIndex = index;
    if (line.type !== 'assistant') return;
    const messageId = line.message?.id;
    lastMessageId = messageId;
    if (line.advisorModel) advisorModel = line.advisorModel;
    const iterations = line.message?.usage?.iterations;
    if (messageId && iterations) usageByMessage.set(messageId, iterations);

    for (const block of blocksOf(line)) {
      const answered = justAnswered;
      justAnswered = undefined;
      if (answered && block.type === 'thinking' && answered.messageId === messageId && block.thinking?.trim()) {
        answered.thought = block.thinking.trim();
      }
      if (block.type === 'tool_use' && messageId) withClientTools.add(messageId);
      if (block.type === 'server_tool_use' && block.name === 'advisor' && block.id) {
        if (calls.has(block.id)) continue;
        const call: Consultation = { id: block.id, messageId, lineIndex: index, timestamp: line.timestamp };
        calls.set(block.id, call);
        restating = call;
      } else if (block.type === 'advisor_tool_result' && block.tool_use_id) {
        const call = calls.get(block.tool_use_id);
        if (call && typeof block.content === 'object' && block.content !== null) {
          call.result = block.content as AdvisorResult;
          justAnswered = call;
        }
      } else if (block.type === 'text' && restating) {
        restating.restatement ??= restatementIn(block.text ?? '');
      } else if (block.type === 'tool_use' && restating) {
        const restatement = describedRestatement(block);
        if (restatement) {
          restating.restatement = restatement;
          restating = undefined;
        }
      }
    }
  });

  const perMessage = new Map<string, number>();
  for (const call of calls.values()) {
    if (!call.messageId) continue;
    const position = perMessage.get(call.messageId) ?? 0;
    perMessage.set(call.messageId, position + 1);
    const advisorIterations = (usageByMessage.get(call.messageId) ?? []).filter(
      (iteration) => iteration.type === 'advisor_message',
    );
    call.usage = advisorIterations[position];
  }

  const pending = (call: Consultation): boolean =>
    call.result === undefined &&
    call.messageId === lastMessageId &&
    call.lineIndex > lastUserIndex &&
    !withClientTools.has(call.messageId ?? '');
  const consulted = [...calls.values()].filter((call) => call.result !== undefined || pending(call));
  const last = consulted[consulted.length - 1];
  if (!last) return undefined;

  const running = parentLive && pending(last);
  const events: AgentEvent[] = consulted.map((call) => ({
    kind: 'tool',
    name: 'advisor',
    summary: [clockTime(call.timestamp), tokenSummary(call.usage)].filter(Boolean).join(' · '),
    result: adviceText(call) ?? (running ? undefined : 'No result recorded.'),
    isError: isError(call.result),
    timestamp: call.timestamp,
  }));

  const totalIn = consulted.reduce((sum, call) => sum + tokensIn(call.usage), 0);
  const totalOut = consulted.reduce((sum, call) => sum + tokensOut(call.usage), 0);
  const model = [...consulted].reverse().find((call) => call.usage?.model)?.usage?.model ?? advisorModel;

  return {
    id: `${parentId}/advisor`,
    kind: 'advisor',
    label: 'advisor',
    sublabel: `${consulted.length} call${consulted.length === 1 ? '' : 's'} · ${formatCount(totalIn)} in / ${formatCount(totalOut)} out`,
    status: running ? 'running' : isError(last.result) ? 'error' : 'done',
    events,
    children: [],
    model,
  };
}
