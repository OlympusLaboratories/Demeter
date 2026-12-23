import { EventEmitter } from 'node:events';
import { PassThrough } from 'node:stream';

export type Reply = { result: unknown } | { error: { code: number; message: string } };

export const NOW_SECONDS = Math.floor(Date.now() / 1000);

export function rateLimits(session = 32, weekly = 53, extra: Record<string, unknown> = {}, others: Record<string, unknown> = {}) {
  const codex = {
    limitId: 'codex',
    limitName: null,
    primary: { usedPercent: session, windowDurationMins: 300, resetsAt: NOW_SECONDS + 4830 },
    secondary: { usedPercent: weekly, windowDurationMins: 10080, resetsAt: NOW_SECONDS + 5 * 86_400 + 30 },
    credits: { hasCredits: false, unlimited: false, balance: null },
    individualLimit: null,
    ...extra,
  };
  return { rateLimits: codex, rateLimitsByLimitId: { codex, ...others } };
}

export function answers(limits: Reply, model: string | null = null): Record<string, Reply> {
  return {
    initialize: { result: {} },
    'account/rateLimits/read': limits,
    'config/read': { result: { config: { model } } },
    'model/list': {
      result: {
        data: [
          { id: 'big', model: 'gpt-big', displayName: 'GPT Big', isDefault: true },
          { id: 'spark', model: 'gpt-spark', displayName: 'GPT Spark', isDefault: false },
        ],
      },
    },
  };
}

export class FakeCodex extends EventEmitter {
  readonly stdin = new PassThrough();
  readonly stdout = new PassThrough();
  readonly asked: Record<string, unknown>[] = [];
  killed = false;
  pid: number | undefined;

  constructor(replies: Record<string, Reply>, pieces = 1) {
    super();
    this.stdin.setEncoding('utf8');
    this.stdin.on('data', (text: string) => {
      const requests = text
        .trim()
        .split('\n')
        .map((line) => JSON.parse(line) as Record<string, unknown>);
      this.asked.push(...requests);
      const output = requests
        .filter((request) => replies[String(request['method'])] !== undefined)
        .map((request) => `${JSON.stringify({ id: request['id'], ...replies[String(request['method'])] })}\n`)
        .reverse()
        .join('');
      const size = Math.ceil(output.length / pieces) || 1;
      for (let at = 0; at < output.length; at += size) {
        this.stdout.write(output.slice(at, at + size));
      }
    });
    this.stdin.on('end', () => this.emit('close', 0));
  }

  kill(): boolean {
    this.killed = true;
    return true;
  }
}
