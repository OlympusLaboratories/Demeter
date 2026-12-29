import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { buildAdvisorNode } from './advisor';
import { type AgentNode, buildSessionTree, buildWorkflowNode } from './model';
import { DEFAULT_AUTO_COLLAPSE, isExpanded } from './graphLayout';
import { parseManifest } from './manifest';
import { pruneInactive } from './activeOnly';
import { Store, type StoreSettings } from './store';
import type { TranscriptLine, UsageIteration } from './transcript';

const ADVISOR = 'claude-opus-5-5';

function usage(advisorIn = 1000, advisorOut = 200): { iterations: UsageIteration[] } {
  return {
    iterations: [
      { type: 'message', input_tokens: 2, output_tokens: 50 },
      {
        type: 'advisor_message',
        model: ADVISOR,
        input_tokens: advisorIn,
        output_tokens: advisorOut,
        cache_read_input_tokens: 0,
        cache_creation_input_tokens: 0,
      },
      { type: 'message', input_tokens: 2, output_tokens: 80 },
    ],
  };
}

function turn(
  messageId: string,
  blocks: unknown[],
  withUsage: { iterations: UsageIteration[] } = usage(),
  timestamp = '2026-01-01T10:00:00Z'): TranscriptLine {
  return {
    type: 'assistant',
    timestamp,
    advisorModel: ADVISOR,
    message: { id: messageId, role: 'assistant', model: 'claude-sonnet-5-5', content: blocks as never, usage: withUsage },
  };
}

const call = (id: string) => ({ type: 'server_tool_use', id, name: 'advisor', input: {} });
const redacted = (id: string) => ({
  type: 'advisor_tool_result',
  tool_use_id: id,
  content: { type: 'advisor_redacted_result', encrypted_content: 'opaque' },
});

function consultation(messageId: string, callId: string, advisorIn?: number, advisorOut?: number): TranscriptLine[] {
  const shared = usage(advisorIn, advisorOut);
  return [
    turn(messageId, [{ type: 'thinking', thinking: '' }], shared),
    turn(messageId, [call(callId)], shared),
    turn(messageId, [redacted(callId)], shared),
    turn(messageId, [{ type: 'tool_use', id: `t-${callId}`, name: 'Bash', input: { command: 'ls' } }], shared),
  ];
}

function userResult(toolUseId: string): TranscriptLine {
  return { type: 'user', message: { role: 'user', content: [{ type: 'tool_result', tool_use_id: toolUseId, content: 'ok' }] as never } };
}

describe('buildAdvisorNode', () => {
  it('counts tokens once per message, however many lines repeat its usage', () => {
    const node = buildAdvisorNode('session:s', consultation('msg_1', 'srv_1', 198_143, 14_498), false);

    expect(node?.kind).toBe('advisor');
    expect(node?.label).toBe('advisor');
    expect(node?.model).toBe(ADVISOR);
    expect(node?.effort).toBeUndefined();
    expect(node?.status).toBe('done');
    expect(node?.sublabel).toBe('1 call · 198k in / 14.5k out');
    expect(node?.events).toHaveLength(1);
    expect(node?.events[0]?.summary).toContain('198k in · 14.5k out');
    expect(node?.events[0]?.result).toMatch(/encrypted/);
  });

  it('aggregates every consultation of one agent into one node', () => {
    const node = buildAdvisorNode('session:s', [
      ...consultation('msg_1', 'srv_1', 1000, 100),
      userResult('t-srv_1'),
      ...consultation('msg_2', 'srv_2', 2000, 300),
    ], false);

    expect(node?.events).toHaveLength(2);
    expect(node?.sublabel).toBe('2 calls · 3k in / 400 out');
  });

  it('creates nothing when the advisor was available but never called', () => {
    const lines = [turn('msg_1', [{ type: 'text', text: 'done' }], { iterations: [{ type: 'message' }] })];
    expect(buildAdvisorNode('session:s', lines, true)).toBeUndefined();
  });

  it('ignores request blobs that echo the same blocks', () => {
    const blob: TranscriptLine = {
      type: 'api-request-blob',
      message: { role: 'assistant', content: [call('srv_9'), redacted('srv_9')] as never },
    };
    expect(buildAdvisorNode('session:s', [blob], false)).toBeUndefined();
  });

  it('shows plaintext advice when the advisor model returns it', () => {
    const lines = [
      turn('msg_1', [call('srv_1')]),
      turn('msg_1', [{ type: 'advisor_tool_result', tool_use_id: 'srv_1', content: { type: 'advisor_result', text: 'Check the lockfile first.' } }]),
    ];
    expect(buildAdvisorNode('session:s', lines, false)?.events[0]?.result).toBe('Check the lockfile first.');
  });

  it('attaches the agent restatement of encrypted advice, and only to the call before it', () => {
    const lines = [
      ...consultation('msg_1', 'srv_1'),
      userResult('t-srv_1'),
      turn('msg_2', [{ type: 'text', text: 'Advisor said: test the parser on real data.' }]),
      ...consultation('msg_3', 'srv_2'),
    ];
    const events = buildAdvisorNode('session:s', lines, false)?.events ?? [];

    expect(events[0]?.result).toContain("The agent's restatement:\nAdvisor said: test the parser on real data.");
    expect(events[1]?.result).not.toContain('restatement');
  });

  const restatedBy = (text: string): string | undefined => {
    const lines = [
      ...consultation('msg_1', 'srv_1'),
      userResult('t-srv_1'),
      turn('msg_2', [{ type: 'text', text }]),
    ];
    return buildAdvisorNode('session:s', lines, false)?.events[0]?.result;
  };

  const describedAs = (description: unknown, name = 'Bash', command = 'true'): string | undefined => {
    const lines = [
      ...consultation('msg_1', 'srv_1'),
      userResult('t-srv_1'),
      turn('msg_2', [{ type: 'tool_use', id: 't1', name, input: { command, description } }]),
    ];
    return buildAdvisorNode('session:s', lines, false)?.events[0]?.result;
  };

  it('shows every paragraph of a restatement carried in a Bash description', () => {
    const advice = `Advisor said: test the parser first.\n\n- keep the fix small\n\n${'It warns about lag. '.repeat(40)}`.trim();

    expect(describedAs(advice)?.endsWith(`The agent's restatement:\n${advice}`)).toBe(true);
  });

  it('prefers the description to a text line on either side of it', () => {
    const lines = [
      ...consultation('msg_1', 'srv_1'),
      userResult('t-srv_1'),
      turn('msg_2', [{ type: 'text', text: 'Advisor said: the short line.' }]),
      turn('msg_2', [{ type: 'tool_use', id: 't1', name: 'Bash', input: { command: 'true', description: 'Advisor said: the full advice.' } }]),
      userResult('t1'),
      turn('msg_3', [{ type: 'text', text: 'Advisor said: the closing line.' }]),
    ];

    expect(buildAdvisorNode('session:s', lines, false)?.events[0]?.result).toContain(
      "The agent's restatement:\nAdvisor said: the full advice.",
    );
  });

  it('keeps the restatement when a later command has a description like one', () => {
    const lines = [
      ...consultation('msg_1', 'srv_1'),
      userResult('t-srv_1'),
      turn('msg_2', [{ type: 'text', text: 'Advisor said: the advice.' }]),
      turn('msg_3', [{ type: 'tool_use', id: 't1', name: 'Bash', input: { command: 'npm test', description: 'Advisor said: run the suite' } }]),
    ];

    expect(buildAdvisorNode('session:s', lines, false)?.events[0]?.result).toContain(
      "The agent's restatement:\nAdvisor said: the advice.",
    );
  });

  it('credits no description that restates nothing', () => {
    for (const description of ['Run the tests', "Implementer's advisor said: x", 'Run the tests.\nAdvisor said: x', 7, undefined]) {
      expect(describedAs(description)).toContain('did not restate');
    }
    expect(describedAs('Advisor said: x', 'Agent')).toContain('did not restate');
    expect(describedAs('Advisor said: x', 'Bash', 'true && npm test')).toContain('did not restate');
    expect(describedAs('Advisor said: x', 'Bash', ' true\n')).toContain('Advisor said: x');
  });

  it('credits a restatement that starts a line inside a text block', () => {
    expect(restatedBy('Done.\n\nAdvisor said: x\n\nNext I run the suite.')).toContain(
      "The agent's restatement:\nAdvisor said: x",
    );
    expect(restatedBy('Done.\n\nAdvisor said: x\n\nNext I run the suite.')).not.toContain('Next I run');
  });

  it('credits a restatement wrapped in markdown', () => {
    expect(restatedBy('**Advisor said:** x')).toContain("The agent's restatement:\n**Advisor said:** x");
  });

  it("never credits a relayed implementer's advice", () => {
    expect(restatedBy("Implementer's advisor said: x")).not.toContain('restatement');
  });

  it('starts a line only after a newline, never after a carriage return or a line separator', () => {
    expect(restatedBy('Done.\rAdvisor said: x')).not.toContain('restatement');
    expect(restatedBy('Done. Advisor said: x')).not.toContain('restatement');
    expect(restatedBy('Done.\r\nAdvisor said: x')).toContain("The agent's restatement:\nAdvisor said: x");
  });

  it('shows the paragraph after a label that stands alone', () => {
    expect(restatedBy('Advisor said:\n\n- test first\n- keep the fix small\n\nNext I run the suite.')).toContain(
      "The agent's restatement:\nAdvisor said:\n\n- test first\n- keep the fix small",
    );
    expect(restatedBy('Advisor said:\n\n- test first\n\nNext I run the suite.')).not.toContain('Next I run');
  });

  it('stops at the blank line when the label line carries the advice', () => {
    const result = restatedBy('Advisor said: test first.\n\n- not part of it');

    expect(result).toContain("The agent's restatement:\nAdvisor said: test first.");
    expect(result).not.toContain('not part of it');
  });

  it('shows the last restatement when one text block holds two', () => {
    const result = restatedBy('Advisor said: an early draft.\nAdvisor said: the advice as given.');

    expect(result).toContain("The agent's restatement:\nAdvisor said: the advice as given.");
    expect(result).not.toContain('an early draft');
  });

  it('shows the thinking written right after unrestated advice', () => {
    const lines = [
      turn('msg_1', [call('srv_1')]),
      turn('msg_1', [redacted('srv_1')]),
      turn('msg_1', [{ type: 'thinking', thinking: 'Advisor wants a failing test first.' }]),
      turn('msg_1', [{ type: 'tool_use', id: 't1', name: 'Bash', input: {} }]),
    ];
    const result = buildAdvisorNode('session:s', lines, false)?.events[0]?.result;

    expect(result).toContain('did not restate');
    expect(result).toContain("The agent's thinking right after the advice (summarized):\nAdvisor wants a failing test first.");
  });

  it('shows no thinking that another block separates from the advice', () => {
    for (const between of [{ type: 'text', text: 'Reading the parser.' }, { type: 'tool_use', id: 't0', name: 'Read', input: {} }]) {
      const lines = [
        turn('msg_1', [call('srv_1')]),
        turn('msg_1', [redacted('srv_1')]),
        turn('msg_1', [between]),
        turn('msg_1', [{ type: 'thinking', thinking: 'Advisor wants a failing test first.' }]),
      ];
      const result = buildAdvisorNode('session:s', lines, false)?.events[0]?.result;

      expect(result).toContain('did not restate');
      expect(result).not.toContain('thinking');
    }
  });

  it('shows no thinking from another message', () => {
    const lines = [
      turn('msg_1', [call('srv_1')]),
      turn('msg_1', [redacted('srv_1')]),
      turn('msg_2', [{ type: 'thinking', thinking: 'Advisor wants a failing test first.' }]),
    ];
    const result = buildAdvisorNode('session:s', lines, false)?.events[0]?.result;

    expect(result).toContain('did not restate');
    expect(result).not.toContain('thinking');
  });

  it('says the agent did not restate encrypted advice when nothing follows it', () => {
    const result = buildAdvisorNode('session:s', consultation('msg_1', 'srv_1'), false)?.events[0]?.result;

    expect(result).toContain('did not restate');
    expect(result).not.toContain('thinking');
  });

  it('runs while the last call has no result and the transcript is live', () => {
    const lines = [turn('msg_1', [call('srv_1')], { iterations: [{ type: 'message' }] })];
    const live = buildAdvisorNode('session:s', lines, true);
    const stale = buildAdvisorNode('session:s', lines, false);

    expect(live?.status).toBe('running');
    expect(live?.events[0]?.result).toBeUndefined();
    expect(stale?.status).toBe('done');
    expect(stale?.events[0]?.result).toBe('No result recorded.');
  });

  it('leaves out a call the turn moved past without running', () => {
    const lines = [
      turn('msg_1', [{ type: 'tool_use', id: 't1', name: 'Bash', input: {} }, call('srv_dropped')], { iterations: [{ type: 'message' }] }),
      userResult('t1'),
      ...consultation('msg_2', 'srv_retry'),
    ];
    const node = buildAdvisorNode('session:s', lines, true);

    expect(node?.events).toHaveLength(1);
    expect(node?.sublabel?.startsWith('1 call ')).toBe(true);
    expect(node?.status).toBe('done');
  });

  it('never shows a call that shares its turn with a client tool as running', () => {
    const before = [...consultation('msg_0', 'srv_0'), userResult('t-srv_0')];
    const midTool = [
      ...before,
      turn('msg_1', [{ type: 'tool_use', id: 't1', name: 'Bash', input: {} }], { iterations: [{ type: 'message' }] }),
      turn('msg_1', [call('srv_dropped')], { iterations: [{ type: 'message' }] }),
    ];
    const afterTool = [...midTool, userResult('t1')];

    expect(buildAdvisorNode('session:s', midTool.slice(before.length), true)).toBeUndefined();
    for (const lines of [midTool, afterTool]) {
      const node = buildAdvisorNode('session:s', lines, true);
      expect(node?.status).toBe('done');
      expect(node?.events).toHaveLength(1);
      expect(node?.events[0]?.result).not.toBe('No result recorded.');
    }
  });

  it('marks the node failed when the last consultation errored', () => {
    const lines = [
      turn('msg_1', [call('srv_1')], { iterations: [{ type: 'message' }] }),
      turn('msg_1', [{ type: 'advisor_tool_result', tool_use_id: 'srv_1', content: { type: 'advisor_tool_result_error', error_code: 'overloaded' } }]),
    ];
    const node = buildAdvisorNode('session:s', lines, false);

    expect(node?.status).toBe('error');
    expect(node?.events[0]?.isError).toBe(true);
    expect(node?.events[0]?.result).toBe('Advisor error: overloaded');
    expect(node?.model).toBe(ADVISOR);
  });
});

describe('advisor nodes in the tree', () => {
  const now = Date.parse('2026-01-01T12:00:00Z');

  it('hangs under the session and under each subagent that consulted it', () => {
    const root = buildSessionTree({
      sessionId: 's1',
      lines: [...consultation('msg_1', 'srv_1'), userResult('t-srv_1')],
      mtimeMs: now - 3_600_000,
      subagents: [
        {
          agentId: 'a1',
          meta: { agentType: 'Explore' },
          lines: [...consultation('msg_2', 'srv_2'), userResult('t-srv_2')],
          mtimeMs: now - 3_600_000,
        },
      ],
      workflows: [],
      liveWindowSeconds: 60,
      nowMs: now,
    });

    expect(root.children.map((child) => child.id)).toEqual(['session:s1/advisor', 'agent:a1']);
    expect(root.children[1]?.children.map((child) => child.id)).toEqual(['agent:a1/advisor']);
    expect(root.status).toBe('done');
  });

  it('never changes the status of the node that consulted it', () => {
    const errored = [
      turn('msg_1', [call('srv_1')], { iterations: [{ type: 'message' }] }),
      turn('msg_1', [{ type: 'advisor_tool_result', tool_use_id: 'srv_1', content: { type: 'advisor_tool_result_error', error_code: 'overloaded' } }]),
    ];
    const pending = [turn('msg_1', [call('srv_1')], { iterations: [{ type: 'message' }] })];

    const failed = buildSessionTree({ sessionId: 's1', lines: errored, mtimeMs: now - 3_600_000, subagents: [], workflows: [], liveWindowSeconds: 60, nowMs: now });
    const live = buildSessionTree({ sessionId: 's2', lines: pending, mtimeMs: now, subagents: [], workflows: [], liveWindowSeconds: 60, nowMs: now });

    expect(failed.status).toBe('done');
    expect(failed.children[0]?.status).toBe('error');
    expect(live.status).toBe('live');
    expect(live.children[0]?.status).toBe('running');
  });

  it('leaves phase membership counts to the agents', () => {
    const manifest = parseManifest({
      runId: 'wf',
      workflowName: 'review',
      phases: [{ title: 'Review' }, { title: 'Verify' }],
      workflowProgress: [
        { type: 'workflow_agent', agentId: 'r0', label: 'r', phaseIndex: 1, phaseTitle: 'Review', state: 'done' },
        { type: 'workflow_agent', agentId: 'v0', label: 'v', phaseIndex: 2, phaseTitle: 'Verify', state: 'done' },
      ],
    });
    const node = buildWorkflowNode({
      runId: 'wf',
      journal: [],
      agents: [
        { agentId: 'r0', meta: {}, lines: consultation('msg_1', 'srv_1') },
        { agentId: 'v0', meta: {}, lines: [] },
      ],
      manifest,
    }, { liveWindowSeconds: 60, nowMs: now });

    expect(node.children[0]?.sublabel).toBe('1 agents');
    expect(node.children[0]?.children[0]?.children[0]?.kind).toBe('advisor');
  });

  it('is hidden by active only once it is done', () => {
    const root = buildSessionTree({ sessionId: 's1', lines: consultation('msg_1', 'srv_1'), mtimeMs: now, subagents: [], workflows: [], liveWindowSeconds: 60, nowMs: now });
    const pruned = pruneInactive([root]);

    expect(pruned.roots[0]?.children).toHaveLength(0);
    expect(pruned.hidden).toBe(1);
  });
});

describe('advisor nodes in the layout', () => {
  it('does not count the advisor toward the auto-collapse threshold', () => {
    const leaf = (id: string, kind: AgentNode['kind'] = 'agent'): AgentNode => ({
      id,
      kind,
      label: id,
      status: 'done',
      events: [],
      children: [],
    });
    const agents = Array.from({ length: DEFAULT_AUTO_COLLAPSE }, (_unused, index) => leaf(`agent:${index}`));
    const parent: AgentNode = { ...leaf('session:s', 'session'), children: [leaf('session:s/advisor', 'advisor'), ...agents] };
    const crowded: AgentNode = { ...parent, children: [...parent.children, leaf('agent:extra')] };

    expect(isExpanded(parent, 0)).toBe(true);
    expect(isExpanded(crowded, 0)).toBe(false);
  });
});

describe('advisor nodes in the store', () => {
  const temps: string[] = [];
  afterEach(async () => {
    for (const dir of temps.splice(0)) await fs.rm(dir, { recursive: true, force: true });
  });

  it('does not auto-expand an agent just because it consulted the advisor', async () => {
    const root = await fs.mkdtemp(path.join(os.tmpdir(), 'agent-watch-advisor-'));
    temps.push(root);
    const projects = path.join(root, 'projects');
    const dir = path.join(projects, '-tmp-repo');
    const subagents = path.join(dir, 'sess', 'subagents');
    await fs.mkdir(subagents, { recursive: true });
    const transcript = path.join(dir, 'sess.jsonl');
    const agent = path.join(subagents, 'agent-a1.jsonl');
    const jsonl = (lines: unknown[]) => lines.map((line) => JSON.stringify(line)).join('\n') + '\n';
    await fs.writeFile(transcript, jsonl([{ type: 'user', cwd: '/tmp/repo', message: { content: 'hi' } }]));
    await fs.writeFile(path.join(subagents, 'agent-a1.meta.json'), JSON.stringify({ agentType: 'Explore', description: 'look' }));
    await fs.writeFile(agent, jsonl([{ type: 'assistant', message: { content: [{ type: 'text', text: 'start' }] } }]));
    const old = new Date(Date.now() - 2 * 3_600_000);
    await fs.utimes(transcript, old, old);
    await fs.utimes(agent, old, old);

    const settings: StoreSettings = {
      projectsDir: projects,
      liveWindowSeconds: 1800,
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
    const store = new Store(settings);
    store.setActiveOnly(false);
    await store.discover();
    await store.loadSelected();

    await fs.appendFile(agent, jsonl(consultation('msg_1', 'srv_1')));
    await fs.utimes(agent, old, old);
    await store.loadSelected();

    const shown = store.view(false).graph.nodes.find((node) => node.id === 'agent:a1');
    expect(shown?.totalChildren).toBe(1);
    expect(shown?.expanded).toBe(false);
  });
});
