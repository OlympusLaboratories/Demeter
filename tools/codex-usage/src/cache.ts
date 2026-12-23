import * as fs from 'node:fs';
import * as fsp from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { Meter } from './format';

export interface UsageSnapshot {
  meters: Meter[];
  fetchedAt: number;
}

export interface CacheRecord {
  updatedAt: number;
  askedAt?: number;
  snapshot?: UsageSnapshot;
  source?: string;
  notice?: string;
  signIn?: boolean;
  retryUntil?: number;
  failures?: number;
  refused?: number;
  intervalMs?: number;
}

const NUMBERS = ['askedAt', 'retryUntil', 'failures', 'refused', 'intervalMs'] as const;

export function defaultCacheDir(
  name: string,
  overrideVariable: string,
  platform: NodeJS.Platform = process.platform,
  env: NodeJS.ProcessEnv = process.env,
  home: string = os.homedir(),
): string {
  const override = env[overrideVariable];
  if (override !== undefined && override.length > 0) {
    return override;
  }
  if (platform === 'darwin') {
    return path.join(home, 'Library', 'Caches', name);
  }
  if (platform === 'win32') {
    return path.join(env['LOCALAPPDATA'] ?? path.join(home, 'AppData', 'Local'), name);
  }
  return path.join(env['XDG_CACHE_HOME'] ?? path.join(home, '.cache'), name);
}

function isMeter(value: unknown): value is Meter {
  const meter = value as Record<string, unknown> | null;
  return (
    typeof meter === 'object' &&
    meter !== null &&
    typeof meter['id'] === 'string' &&
    typeof meter['group'] === 'string' &&
    typeof meter['label'] === 'string' &&
    typeof meter['percent'] === 'number'
  );
}

export function parseRecord(text: string): CacheRecord | undefined {
  let body: unknown;
  try {
    body = JSON.parse(text);
  } catch {
    return undefined;
  }
  if (typeof body !== 'object' || body === null) {
    return undefined;
  }
  const record = body as Record<string, unknown>;
  if (typeof record['updatedAt'] !== 'number') {
    return undefined;
  }
  const result: CacheRecord = { updatedAt: record['updatedAt'] as number };
  const snapshot = record['snapshot'] as Record<string, unknown> | undefined;
  if (snapshot && Array.isArray(snapshot['meters']) && snapshot['meters'].every(isMeter)) {
    result.snapshot = {
      meters: snapshot['meters'] as Meter[],
      fetchedAt: typeof snapshot['fetchedAt'] === 'number' ? (snapshot['fetchedAt'] as number) : result.updatedAt,
    };
  }
  if (typeof record['source'] === 'string') {
    result.source = record['source'] as string;
  }
  if (typeof record['notice'] === 'string') {
    result.notice = record['notice'] as string;
  }
  if (typeof record['signIn'] === 'boolean') {
    result.signIn = record['signIn'] as boolean;
  }
  for (const key of NUMBERS) {
    if (typeof record[key] === 'number') {
      result[key] = record[key] as number;
    }
  }
  return result;
}

export const DEFAULT_WATCH_POLL_MS = 5_000;

export class UsageCache {
  private readonly file: string;
  private readonly lockFile: string;

  constructor(private readonly dir: string) {
    this.file = path.join(dir, 'usage.json');
    this.lockFile = path.join(dir, 'usage.lock');
  }

  async read(): Promise<CacheRecord | undefined> {
    try {
      return parseRecord(await fsp.readFile(this.file, 'utf8'));
    } catch {
      return undefined;
    }
  }

  async write(record: CacheRecord): Promise<void> {
    const temp = `${this.file}.${process.pid}.${Math.random().toString(36).slice(2)}.tmp`;
    try {
      await fsp.mkdir(this.dir, { recursive: true });
      await fsp.writeFile(temp, JSON.stringify(record), { mode: 0o600 });
      await fsp.rename(temp, this.file);
    } catch {
      await fsp.rm(temp, { force: true }).catch(() => undefined);
    }
  }

  private async create(file: string, owner: string): Promise<boolean> {
    try {
      await fsp.writeFile(file, owner, { flag: 'wx' });
      return true;
    } catch {
      return false;
    }
  }

  private async isStale(file: string, staleMs: number): Promise<boolean> {
    try {
      return Date.now() - (await fsp.stat(file)).mtimeMs > staleMs;
    } catch {
      return false;
    }
  }

  private async clearStaleLock(staleMs: number, owner: string): Promise<void> {
    if (!(await this.isStale(this.lockFile, staleMs))) {
      return;
    }
    const guard = `${this.lockFile}.clearing`;
    if (await this.isStale(guard, staleMs)) {
      await fsp.rm(guard, { force: true });
    }
    if (!(await this.create(guard, owner))) {
      return;
    }
    try {
      if (await this.isStale(this.lockFile, staleMs)) {
        await fsp.rm(this.lockFile, { force: true });
      }
    } finally {
      await fsp.rm(guard, { force: true });
    }
  }

  private async release(owner: string): Promise<void> {
    try {
      if ((await fsp.readFile(this.lockFile, 'utf8')) === owner) {
        await fsp.rm(this.lockFile, { force: true });
      }
    } catch {
      return;
    }
  }

  async withLock<T>(staleMs: number, task: () => Promise<T>): Promise<T | undefined> {
    await fsp.mkdir(this.dir, { recursive: true }).catch(() => undefined);
    const owner = `${process.pid}.${Math.random().toString(36).slice(2)}`;
    if (!(await this.create(this.lockFile, owner))) {
      await this.clearStaleLock(staleMs, owner).catch(() => undefined);
      if (!(await this.create(this.lockFile, owner))) {
        return undefined;
      }
    }
    try {
      return await task();
    } finally {
      await this.release(owner);
    }
  }

  watch(onChange: () => void, options: { pollMs?: number } = {}): { dispose(): void } {
    const pollMs = options.pollMs ?? DEFAULT_WATCH_POLL_MS;
    let watcher: fs.FSWatcher | undefined;
    let debounce: NodeJS.Timeout | undefined;
    let stamp = this.stampOf();

    const fire = () => {
      const next = this.stampOf();
      if (next === stamp) {
        return;
      }
      stamp = next;
      onChange();
    };

    const schedule = () => {
      if (debounce) {
        clearTimeout(debounce);
      }
      debounce = setTimeout(fire, 50);
      debounce.unref?.();
    };

    try {
      fs.mkdirSync(this.dir, { recursive: true });
      watcher = fs.watch(this.dir, (_event, filename) => {
        if (filename !== null && !filename.toString().startsWith('usage.json')) {
          return;
        }
        schedule();
      });
      watcher.on('error', () => {
        watcher?.close();
        watcher = undefined;
      });
    } catch {
      watcher = undefined;
    }

    const ticker = setInterval(fire, pollMs);
    ticker.unref?.();

    return {
      dispose() {
        if (debounce) {
          clearTimeout(debounce);
        }
        clearInterval(ticker);
        watcher?.close();
        watcher = undefined;
      },
    };
  }

  private stampOf(): string {
    try {
      const stats = fs.statSync(this.file);
      return `${stats.mtimeMs}:${stats.size}`;
    } catch {
      return '';
    }
  }
}
