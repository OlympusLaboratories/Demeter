import { ChildProcess, execFile, spawn } from 'node:child_process';
import * as fs from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';
import { Meter, formatMoney, orderMeters } from './format';
import { Outcome } from './reading';

export const READ_TIMEOUT_MS = 20_000;
const EXIT_GRACE_MS = 2_000;
const DAY_MINUTES = 24 * 60;
const LIMITS = 2;
const CONFIG = 3;
const MODELS = 4;
const LIKE_A_TOKEN = /[\w.-]{25,}/g;
const REQUESTS = [
  { id: 1, method: 'initialize', params: { clientInfo: { name: 'codex-usage', title: null, version: '1' }, capabilities: null } },
  { method: 'initialized' },
  { id: LIMITS, method: 'account/rateLimits/read', params: { excludeResetCreditDetails: true } },
  { id: CONFIG, method: 'config/read', params: { includeLayers: false } },
  { id: MODELS, method: 'model/list', params: {} },
];

export interface CodexMeter extends Meter {
  selected?: boolean;
}

type Json = Record<string, unknown>;

function asRecord(value: unknown): Json | undefined {
  return typeof value === 'object' && value !== null ? (value as Json) : undefined;
}

function asText(value: unknown): string | undefined {
  return typeof value === 'string' && value.length > 0 ? value : undefined;
}

function asNumber(value: unknown): number | undefined {
  const number = typeof value === 'string' && value.trim().length > 0 ? Number(value) : value;
  return typeof number === 'number' && Number.isFinite(number) ? number : undefined;
}

function asPercent(value: unknown): number | undefined {
  const number = asNumber(value);
  return number === undefined ? undefined : Math.max(0, Math.min(100, number));
}

function asResetsAt(seconds: unknown): number | undefined {
  const number = asNumber(seconds);
  return number === undefined ? undefined : number * 1000;
}

function durationLabel(minutes: number): string {
  if (minutes >= DAY_MINUTES) {
    return `${Math.round(minutes / DAY_MINUTES)}d`;
  }
  return minutes >= 60 ? `${Math.round(minutes / 60)}h` : `${minutes}m`;
}

function windowMeters(limit: Json, scope: string | undefined, selected: boolean): CodexMeter[] {
  return ['primary', 'secondary'].flatMap((key) => {
    const window = asRecord(limit[key]);
    const percent = asPercent(window?.['usedPercent']);
    const minutes = asNumber(window?.['windowDurationMins']);
    if (window === undefined || percent === undefined || minutes === undefined) {
      return [];
    }
    const duration = durationLabel(minutes);
    const group = minutes < DAY_MINUTES ? ('session' as const) : ('weekly' as const);
    return [
      {
        id: scope === undefined ? `${group}:${duration}` : `scoped:${scope}:${duration}`,
        group: scope === undefined ? group : ('scoped' as const),
        label: `${scope ?? 'Codex'} ${duration}`,
        shortLabel: `${scope ?? 'Cx'} ${duration}`,
        title: scope === undefined ? `Codex, ${duration} window` : `${scope}, ${duration} window`,
        percent,
        severity: 'normal' as const,
        resetsAt: asResetsAt(window['resetsAt']),
        ...(selected ? { selected } : {}),
      },
    ];
  });
}

function amount(value: number, unit: unknown): string {
  return unit === 'usd'
    ? (formatMoney({ amount_minor: value * 100, currency: 'USD', exponent: 2 }) ?? String(value))
    : `${value.toLocaleString()} credits`;
}

function spendMeters(limit: Json): CodexMeter[] {
  const base = { group: 'spend' as const, shortLabel: 'Cx $', severity: 'normal' as const };
  const meters: CodexMeter[] = [];
  const cap = asRecord(limit['individualLimit']);
  const most = asNumber(cap?.['limit']);
  const used = asNumber(cap?.['used']);
  if (cap !== undefined && most !== undefined && most > 0 && used !== undefined) {
    meters.push({
      ...base,
      id: 'spend:cap',
      label: 'Codex cap',
      title: 'Codex spending cap',
      percent: Math.min(100, (used / most) * 100),
      severity: limit['spendControlReached'] === true ? 'critical' : 'normal',
      resetsAt: asResetsAt(cap['resetsAt']),
      detail: `${amount(used, cap['unit'])} of ${amount(most, cap['unit'])}`,
    });
  }
  const credits = asRecord(limit['credits']);
  const balance = asNumber(credits?.['balance']);
  if (credits?.['hasCredits'] === true && credits['unlimited'] !== true && balance !== undefined) {
    meters.push({
      ...base,
      id: 'spend:credits',
      label: 'Codex credit',
      title: 'Codex credits',
      percent: 0,
      valueText: `${amount(balance, 'credit')} left`,
    });
  }
  return meters;
}

function modelNames(config: unknown, models: unknown): Set<string> {
  const listed = asRecord(models)?.['data'];
  const entries = (Array.isArray(listed) ? listed : []).map(asRecord);
  const configured = asText(asRecord(asRecord(config)?.['config'])?.['model']);
  const entry = entries.find((each) => (configured === undefined ? each?.['isDefault'] === true : each?.['model'] === configured));
  return new Set(
    [configured, entry?.['model'], entry?.['id'], entry?.['displayName']]
      .map(asText)
      .filter((name): name is string => name !== undefined)
      .map((name) => name.toLowerCase()),
  );
}

export function parseLimits(limits: unknown, config?: unknown, models?: unknown): CodexMeter[] {
  const body = asRecord(limits);
  const byId = asRecord(body?.['rateLimitsByLimitId']) ?? {};
  const main = asRecord(byId['codex']) ?? asRecord(body?.['rateLimits']);
  if (main === undefined) {
    return [];
  }
  const selected = modelNames(config, models);
  const scoped = Object.entries(byId).flatMap(([id, value]) => {
    const limit = asRecord(value);
    if (limit === undefined || limit === main) {
      return [];
    }
    const names = [limit['limitName'], limit['normalModelSlug'], id].map(asText).filter((name): name is string => name !== undefined);
    return windowMeters(limit, names[0], names.some((name) => selected.has(name.toLowerCase())));
  });
  return orderMeters([...windowMeters(main, undefined, false), ...scoped, ...spendMeters(main)]);
}

export function codexEnv(env: NodeJS.ProcessEnv = process.env, home: string = os.homedir()): NodeJS.ProcessEnv {
  const shims = path.join(env['MISE_DATA_DIR'] ?? path.join(home, '.local', 'share', 'mise'), 'shims');
  return { ...env, PATH: [env['PATH'], shims].filter(Boolean).join(path.delimiter) };
}

export function loginChangedAt(env: NodeJS.ProcessEnv = process.env, home: string = os.homedir()): number | undefined {
  try {
    return fs.statSync(path.join(env['CODEX_HOME'] ?? path.join(home, '.codex'), 'auth.json')).mtimeMs;
  } catch {
    return undefined;
  }
}

function failure(message: string): Outcome {
  if (message.includes('chatgpt authentication required')) {
    return { kind: 'missing', notice: 'Codex is logged in with an API key, which has no plan limits to show.', signIn: false, asked: true };
  }
  if (message.includes('authentication required')) {
    return { kind: 'missing', notice: 'Sign in to Codex to show its usage.', signIn: true, asked: true };
  }
  if (/\b401\b/.test(message)) {
    return { kind: 'missing', notice: 'The Codex login expired. Sign in again.', signIn: true, asked: true };
  }
  if (/\b429\b/.test(message)) {
    return { kind: 'failed', notice: 'Rate limited; backing off.' };
  }
  return { kind: 'failed', notice: message.replace(LIKE_A_TOKEN, '…').replace(/\s+/g, ' ').trim().slice(0, 200) };
}

function start(args: string[]): ChildProcess {
  return spawn('codex', args, {
    cwd: path.parse(os.homedir()).root,
    env: codexEnv(),
    shell: process.platform === 'win32',
    detached: process.platform !== 'win32',
    stdio: ['pipe', 'pipe', 'ignore'],
  });
}

function killGroup(child: ChildProcess): void {
  try {
    process.kill(-(child.pid ?? NaN), 'SIGKILL');
  } catch {
    child.kill();
  }
}

export function readUsage(timeoutMs: number = READ_TIMEOUT_MS): Promise<Outcome> {
  return new Promise((resolve) => {
    const child = start(['app-server', '--disable', 'plugins']);
    const answers = new Map<unknown, Json>();
    let unfinished = '';
    let settled = false;

    const finish = (outcome: Outcome) => {
      if (settled) {
        return;
      }
      settled = true;
      clearTimeout(timer);
      child.stdin?.end();
      const kill = setTimeout(() => killGroup(child), EXIT_GRACE_MS);
      kill.unref?.();
      child.once('close', () => clearTimeout(kill));
      resolve(outcome);
    };

    const answer = (whenSilent: string): Outcome => {
      const limits = answers.get(LIMITS);
      if (limits === undefined) {
        return { kind: 'failed', notice: whenSilent };
      }
      const error = asRecord(limits['error']);
      if (error !== undefined) {
        return failure(asText(error['message']) ?? 'Codex gave an error with no message.');
      }
      const meters = parseLimits(limits['result'], answers.get(CONFIG)?.['result'], answers.get(MODELS)?.['result']);
      return meters.length > 0
        ? { kind: 'read', snapshot: { meters, fetchedAt: Date.now() } }
        : { kind: 'failed', notice: 'Codex reported no limits.' };
    };

    const timer = setTimeout(
      () => finish(answer(`Codex gave no answer in ${Math.round(timeoutMs / 1000)} seconds.`)),
      timeoutMs,
    );

    child.on('error', (error: NodeJS.ErrnoException) =>
      finish(
        error.code === 'ENOENT'
          ? { kind: 'missing', notice: 'Codex is not installed, or this window cannot find it.', signIn: false, asked: false }
          : { kind: 'failed', notice: `Codex does not start (${error.code ?? error.name}).` },
      ),
    );
    child.on('close', () => finish(answer('Codex ended before it answered.')));
    child.stdin?.on('error', () => undefined);
    child.stdout?.setEncoding('utf8');
    child.stdout?.on('data', (text: string) => {
      const lines = (unfinished + text).split('\n');
      unfinished = lines.pop() ?? '';
      for (const line of lines) {
        try {
          const message = asRecord(JSON.parse(line));
          if (message !== undefined && !('method' in message)) {
            answers.set(message['id'], message);
          }
        } catch {
          continue;
        }
      }
      if (answers.get(LIMITS)?.['error'] !== undefined || [LIMITS, CONFIG, MODELS].every((id) => answers.has(id))) {
        finish(answer(''));
      }
    });
    child.stdin?.write(REQUESTS.map((request) => `${JSON.stringify(request)}\n`).join(''));
  });
}

export function logOut(): Promise<string | undefined> {
  return new Promise((resolve) => {
    const options = { env: codexEnv(), shell: process.platform === 'win32', timeout: 30_000 };
    execFile('codex', ['logout'], options, (error) => resolve(error?.message.replace(LIKE_A_TOKEN, '…')));
  });
}
