import { describe, expect, it } from 'vitest';
import { type CodexEvent, codexLines } from './codex';
import { buildEvents, waitingOn } from './model';
import { latestRuntime } from './transcript';

const RUNTIME = { model: 'gpt-6.2-sol', effort: 'high' };
const WRITTEN_MS = Date.parse('2026-01-02T03:04:05.000Z');

const LIMIT =
  'You’ve hit your usage limit. Upgrade to Pro (https://chatgpt.com/explore/pro), visit https://chatgpt.com/settings/usage to purchase more credits or try again later.';

const STARTED: CodexEvent[] = [
  { type: 'prompt', text: 'You are reviewing a change.' },
  { type: 'thread.started' },
  { type: 'turn.started' },
];

const COMMANDS: CodexEvent[] = [
  ...STARTED,
  { type: 'item.completed', item: { id: 'item_1', type: 'reasoning', text: 'I will look at the file.' } },
  { type: 'item.completed', item: { id: 'item_2', type: 'agent_message', text: 'Looking at the file now.' } },
  { type: 'item.started', item: { id: 'item_3', type: 'tool_call', tool: 'exec' } },
  {
    type: 'item.started',
    item: {
      id: 'item_4',
      type: 'command_execution',
      command: "/bin/zsh -lc 'echo hello'",
      aggregated_output: '',
      exit_code: null,
      status: 'in_progress',
    },
  },
  {
    type: 'item.completed',
    item: {
      id: 'item_4',
      type: 'command_execution',
      command: "/bin/zsh -lc 'echo hello'",
      aggregated_output: 'hello\n',
      exit_code: 0,
      status: 'completed',
    },
  },
  {
    type: 'item.started',
    item: {
      id: 'item_5',
      type: 'command_execution',
      command: "/bin/zsh -lc 'cat /nope'",
      aggregated_output: '',
      exit_code: null,
      status: 'in_progress',
    },
  },
];

const FINISHED: CodexEvent[] = [
  ...COMMANDS,
  {
    type: 'item.completed',
    item: {
      id: 'item_5',
      type: 'command_execution',
      command: "/bin/zsh -lc 'cat /nope'",
      aggregated_output: 'cat: /nope: No such file or directory\n',
      exit_code: 1,
      status: 'failed',
    },
  },
  { type: 'item.completed', item: { id: 'item_3', type: 'tool_call', tool: 'exec' } },
  { type: 'item.completed', item: { id: 'item_6', type: 'agent_message', text: '{"findings":[]}' } },
  { type: 'turn.completed' },
];

describe('codexLines', () => {
  it('turns a Codex stream into the prompt, the thinking, the text and the commands with their results', () => {
    const events = buildEvents(codexLines(FINISHED, RUNTIME));

    expect(events.map(({ kind, role, name, text, summary, result, isError }) => ({ kind, role, name, text, summary, result, isError }))).toEqual([
      { kind: 'text', role: 'user', text: 'You are reviewing a change.' },
      { kind: 'thinking', text: 'I will look at the file.' },
      { kind: 'text', role: 'assistant', text: 'Looking at the file now.' },
      { kind: 'tool', name: 'shell', summary: "/bin/zsh -lc 'echo hello'", result: 'hello\n', isError: false },
      {
        kind: 'tool',
        name: 'shell',
        summary: "/bin/zsh -lc 'cat /nope'",
        result: 'cat: /nope: No such file or directory\n',
        isError: true,
      },
      { kind: 'text', role: 'assistant', text: '{"findings":[]}' },
    ]);
  });

  it('leaves a command that has not ended open, dated by the last write', () => {
    const waiting = waitingOn(buildEvents(codexLines(COMMANDS, RUNTIME, { writtenMs: WRITTEN_MS })));

    expect(waiting?.name).toBe('shell');
    expect(waiting?.timestamp).toBe('2026-01-02T03:04:05.000Z');
  });

  it('closes a command that has not ended once the reviewer has', () => {
    const events = buildEvents(codexLines(COMMANDS, RUNTIME, { writtenMs: WRITTEN_MS, settled: true }));

    expect(waitingOn(events)).toBeUndefined();
    expect(events.slice(-2).map(({ result, isError }) => [result, isError])).toEqual([
      ['hello\n', false],
      ['No result: the reviewer ended before this did.', true],
    ]);
  });

  it('marks a command that Codex refused to run as an error', () => {
    const refused = { id: 'item_1', type: 'command_execution', command: 'rm a.py', aggregated_output: '', status: 'declined' };

    expect(buildEvents(codexLines([...STARTED, { type: 'item.completed', item: refused }], RUNTIME))[1]).toMatchObject({
      name: 'shell',
      summary: 'rm a.py',
      isError: true,
    });
  });

  it('hides only the wrapper around commands, not another tool call', () => {
    const calls = ['exec', 'view_image'].map((tool, index) => ({
      type: 'item.completed',
      item: { id: `item_${index}`, type: 'tool_call', tool },
    }));

    expect(buildEvents(codexLines(calls, RUNTIME)).map((event) => event.name)).toEqual(['view_image']);
  });

  it('carries the model and effort the reviewer was started on', () => {
    expect(latestRuntime(codexLines(FINISHED, RUNTIME))).toEqual(RUNTIME);
  });

  it('shows the model Codex moved the reviewer to', () => {
    const rerouted: CodexEvent[] = [
      ...STARTED,
      { type: 'item.completed', item: { id: 'item_1', type: 'error', message: 'model rerouted: gpt-6.2-sol -> gpt-5.2 (HighRiskCyberActivity)' } },
      { type: 'item.completed', item: { id: 'item_4', type: 'agent_message', text: 'Looking at the file now.' } },
    ];
    const lines = codexLines(rerouted, RUNTIME);

    expect(latestRuntime(lines)).toEqual({ model: 'gpt-5.2', effort: 'high' });
    expect(buildEvents(lines)[1]?.text).toContain('model rerouted');
  });

  it('gives the reason for a failure once, although Codex prints it twice', () => {
    const failed: CodexEvent[] = [...STARTED, { type: 'error', message: LIMIT }, { type: 'turn.failed' }];

    expect(buildEvents(codexLines(failed, RUNTIME)).map((event) => event.text)).toEqual(['You are reviewing a change.', LIMIT]);
  });

  it('shows a tool that is not a command by its own name', () => {
    const search = { id: 'item_1', type: 'web_search', query: 'node kill 0' };
    const events = buildEvents(
      codexLines([...STARTED, { type: 'item.started', item: search }, { type: 'item.completed', item: search }], RUNTIME),
    );

    expect(events).toHaveLength(2);
    expect(events[1]).toMatchObject({ kind: 'tool', name: 'web_search', summary: 'node kill 0', isError: false });
  });
});
