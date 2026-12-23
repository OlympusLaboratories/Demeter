import { CacheRecord, UsageCache, UsageSnapshot } from './cache';
import { backoffFrom, nextInterval, pollDelay, readingOf } from './pacing';

const MIN_BACKOFF_MS = 60_000;
const MAX_BACKOFF_MS = 15 * 60_000;
const MAX_DELAY_MS = 24 * 60 * 60_000;
const LOCK_STALE_MS = 60_000;
const LOCK_RETRY_MS = 100;
const FRESH_FRACTION = 0.9;

export type Reason = 'startup' | 'timer' | 'focus' | 'manual';

export interface Pace {
  activeMs: number;
  idleMs: number;
  steadyAfter: number;
}

export type Outcome =
  | { kind: 'read'; snapshot: UsageSnapshot; source?: string }
  | { kind: 'missing'; notice: string; signIn: boolean; asked: boolean }
  | { kind: 'refused'; notice: string; signIn: boolean; source?: string; login?: number }
  | { kind: 'failed'; notice: string; source?: string; retryAfterMs?: number };

export interface Provider {
  read(): Promise<Outcome>;
  refuse?(login: number): void;
}

function crossedReset(snapshot: UsageSnapshot, now: number): boolean {
  return snapshot.meters.some(
    ({ resetsAt }) => resetsAt !== undefined && snapshot.fetchedAt < resetsAt && resetsAt <= now,
  );
}

function askedAfter(record: CacheRecord, loginChangedAt: number): boolean {
  return (record.askedAt ?? record.updatedAt) > loginChangedAt;
}

export class SharedReading {
  snapshot: UsageSnapshot | undefined;
  source: string | undefined;
  notice: string | undefined;
  signIn = false;
  retryUntil: number | undefined;
  updatedAt: number | undefined;
  private failures = 0;
  private refused: number | undefined;
  private unchanged = 0;
  private lastReading = '';
  private adoptedAt = 0;
  private busySince: number | undefined;
  private askedAt: number | undefined;
  private logouts = 0;

  constructor(
    private readonly cache: UsageCache,
    private readonly provider: Provider,
    private readonly log: (message: string) => void,
    public pace: Pace,
  ) {}

  get intervalMs(): number {
    return nextInterval({ ...this.pace, unchanged: this.unchanged });
  }

  get steady(): boolean {
    return this.unchanged >= this.pace.steadyAfter;
  }

  get resetTimes(): number[] {
    return (this.snapshot?.meters ?? [])
      .map((meter) => meter.resetsAt)
      .filter((resetsAt): resetsAt is number => resetsAt !== undefined);
  }

  nextDelay(now: number = Date.now()): number {
    const base = Math.max(this.intervalMs, backoffFrom(this.retryUntil, now));
    const jittered = base + Math.floor(Math.random() * Math.min(5_000, base * 0.1));
    return Math.min(MAX_DELAY_MS, pollDelay({ intervalMs: jittered, resetTimes: this.resetTimes, now }));
  }

  async refresh(reason: Reason, loginChangedAt = 0): Promise<void> {
    if (this.busySince !== undefined && loginChangedAt < this.busySince) {
      return;
    }
    const startedAt = Date.now();
    this.busySince = startedAt;
    const reuse = async (): Promise<boolean> => {
      const cached = await this.cache.read();
      if (cached === undefined) {
        return false;
      }
      const sameLogin = askedAfter(cached, loginChangedAt);
      this.adopt(sameLogin ? cached : { ...cached, snapshot: undefined });
      return sameLogin && this.reusable(cached, reason, startedAt);
    };
    const readOnce = async (): Promise<true> => {
      if (!(await reuse())) {
        await this.ask();
      }
      return true;
    };
    try {
      if (await reuse()) {
        return;
      }
      while ((await this.cache.withLock(LOCK_STALE_MS, readOnce)) === undefined && Date.now() - startedAt < LOCK_STALE_MS) {
        const shared = await this.cache.read();
        if (shared !== undefined && askedAfter(shared, loginChangedAt)) {
          this.log(`Another window is fetching (${reason}); using the shared reading.`);
          this.adopt(shared);
          return;
        }
        await new Promise((resolve) => setTimeout(resolve, LOCK_RETRY_MS));
      }
    } finally {
      if (this.busySince === startedAt) {
        this.busySince = undefined;
      }
    }
  }

  async follow(): Promise<boolean> {
    if (this.busySince !== undefined) {
      return false;
    }
    const cached = await this.cache.read();
    if (cached === undefined || cached.updatedAt <= this.adoptedAt) {
      return false;
    }
    this.adoptedAt = cached.updatedAt;
    this.adopt(cached);
    return true;
  }

  async forget(): Promise<void> {
    this.logouts += 1;
    this.snapshot = undefined;
    this.notice = undefined;
    this.signIn = false;
    this.retryUntil = undefined;
    this.updatedAt = undefined;
    this.failures = 0;
    this.unchanged = 0;
    this.lastReading = '';
    await this.publish();
  }

  private async ask(): Promise<void> {
    const { logouts } = this;
    this.askedAt = Date.now();
    const outcome = await this.attempt();
    if (logouts !== this.logouts) {
      return;
    }
    this.settle(outcome);
    if (outcome.kind !== 'missing' || outcome.asked || this.snapshot === undefined) {
      await this.publish();
    }
  }

  private async attempt(): Promise<Outcome> {
    try {
      return await this.provider.read();
    } catch (error) {
      return { kind: 'failed', notice: `The reading failed (${error instanceof Error ? error.name : 'unknown error'}).` };
    }
  }

  private reusable(cached: CacheRecord, reason: Reason, startedAt: number): boolean {
    const now = Date.now();
    if (cached.retryUntil !== undefined && now < cached.retryUntil) {
      return true;
    }
    if (reason === 'manual') {
      return cached.updatedAt > startedAt;
    }
    if (cached.snapshot === undefined || crossedReset(cached.snapshot, now)) {
      return false;
    }
    const interval = Math.max(cached.intervalMs ?? this.pace.activeMs, this.pace.activeMs);
    return now - cached.updatedAt < interval * FRESH_FRACTION;
  }

  private adopt(cached: CacheRecord): void {
    this.failures = cached.failures ?? 0;
    this.refused = cached.refused;
    if (cached.refused !== undefined) {
      this.provider.refuse?.(cached.refused);
    }
    this.snapshot = cached.snapshot;
    this.source = cached.source ?? this.source;
    this.notice = cached.notice;
    this.signIn = cached.signIn ?? false;
    this.retryUntil = cached.retryUntil;
    this.updatedAt = cached.snapshot?.fetchedAt ?? cached.askedAt ?? cached.updatedAt;
    const reading = readingOf(cached.snapshot?.meters);
    if (reading !== this.lastReading) {
      this.unchanged = 0;
      this.lastReading = reading;
    }
  }

  private settle(outcome: Outcome): void {
    if (outcome.kind === 'read') {
      const reading = readingOf(outcome.snapshot.meters);
      this.unchanged = reading === this.lastReading ? this.unchanged + 1 : 0;
      this.lastReading = reading;
      this.snapshot = outcome.snapshot;
      this.source = outcome.source;
      this.updatedAt = outcome.snapshot.fetchedAt;
      this.notice = undefined;
      this.signIn = false;
      this.retryUntil = undefined;
      this.failures = 0;
      return;
    }
    this.notice = outcome.notice;
    if (outcome.kind !== 'missing') {
      this.source = outcome.source ?? this.source;
    } else if (outcome.asked) {
      this.snapshot = undefined;
    }
    this.updatedAt = this.snapshot?.fetchedAt ?? this.askedAt;
    if (outcome.kind !== 'failed') {
      this.signIn = outcome.signIn;
    }
    if (outcome.kind === 'refused') {
      this.refused = outcome.login ?? this.refused;
    }
    if (outcome.kind === 'refused' || (outcome.kind === 'missing' && !outcome.asked)) {
      this.retryUntil = undefined;
      return;
    }
    const doubled = Math.min(MAX_BACKOFF_MS, MIN_BACKOFF_MS * 2 ** Math.min(this.failures, 10));
    this.failures += 1;
    this.retryUntil = Date.now() + ((outcome.kind === 'failed' ? outcome.retryAfterMs : undefined) ?? doubled);
  }

  private async publish(): Promise<void> {
    await this.cache.write({
      updatedAt: Date.now(),
      askedAt: this.askedAt,
      snapshot: this.snapshot,
      source: this.source,
      notice: this.notice,
      signIn: this.signIn,
      retryUntil: this.retryUntil,
      failures: this.failures,
      refused: this.refused,
      intervalMs: this.intervalMs,
    });
  }
}
