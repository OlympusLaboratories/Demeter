import * as fs from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { CacheRecord, UsageCache, UsageSnapshot } from './cache';
import { Outcome, SharedReading } from './reading';

const PACE = { activeMs: 60_000, idleMs: 600_000, steadyAfter: 2 };
const MINUTE = 60_000;
const HOUR = 60 * MINUTE;

let dir: string;
let reads: number;
let refusals: number[];
let answer: () => Outcome | Promise<Outcome>;
let windows: SharedReading[];

function snapshot(percent = 40, resetsAt = Date.now() + HOUR, fetchedAt = Date.now()): UsageSnapshot {
  return {
    fetchedAt,
    meters: [
      { id: 'session', group: 'session', label: 'Session', shortLabel: '5h', title: 'Session', percent, severity: 'normal', resetsAt },
    ],
  };
}

function openWindow(): SharedReading {
  return new SharedReading(
    new UsageCache(dir),
    {
      read: async () => {
        reads += 1;
        await new Promise((resolve) => setTimeout(resolve, 5));
        return answer();
      },
      refuse: (login) => refusals.push(login),
    },
    () => undefined,
    PACE,
  );
}

function plant(record: CacheRecord): void {
  fs.writeFileSync(path.join(dir, 'usage.json'), JSON.stringify(record));
}

function record(): CacheRecord {
  return JSON.parse(fs.readFileSync(path.join(dir, 'usage.json'), 'utf8')) as CacheRecord;
}

function hold(outcome: Outcome): () => void {
  let release = () => undefined as void;
  const released = new Promise<void>((resolve) => (release = resolve));
  answer = async () => {
    await released;
    return outcome;
  };
  return release;
}

const tick = () => new Promise((resolve) => setTimeout(resolve, 20));
const started = (count: number) => vi.waitFor(() => expect(reads).toBe(count));

function expireBackoff(): void {
  plant({ ...record(), retryUntil: Date.now() - 1 });
}

const all = (reason: 'timer' | 'focus' | 'manual', loginChangedAt?: number) =>
  Promise.all(windows.map((each) => each.refresh(reason, loginChangedAt)));

beforeEach(() => {
  dir = fs.mkdtempSync(path.join(os.tmpdir(), 'usage-reading-'));
  reads = 0;
  refusals = [];
  answer = () => ({ kind: 'read', snapshot: snapshot() });
  windows = Array.from({ length: 10 }, openWindow);
});

afterEach(() => {
  vi.restoreAllMocks();
  fs.rmSync(dir, { recursive: true, force: true });
});

describe('ten windows on one shared reading', () => {
  it('make one read on a cold start, and none while it is fresh', async () => {
    await all('timer');
    expect(reads).toBe(1);
    await all('timer');
    await all('focus');
    expect(reads).toBe(1);
    expect(windows.map((each) => each.snapshot?.meters[0]?.percent)).toEqual(Array(10).fill(40));
  });

  it('make one read when the reading is due', async () => {
    plant({ updatedAt: Date.now() - 2 * MINUTE, intervalMs: MINUTE, snapshot: snapshot(10) });
    await all('timer');
    expect(reads).toBe(1);
  });

  it('make one read when a limit has reset, however slow the pace is', async () => {
    const now = Date.now();
    plant({ updatedAt: now - 20_000, intervalMs: 600_000, snapshot: snapshot(100, now - 5_000, now - 20_000) });
    await all('timer');
    expect(reads).toBe(1);
    expect(record().snapshot?.meters[0]?.percent).toBe(40);
  });

  it('do not read again when the answer still carries the old reset time', async () => {
    const past = Date.now() - 5_000;
    plant({ updatedAt: past - 15_000, intervalMs: 600_000, snapshot: snapshot(100, past, past - 15_000) });
    answer = () => ({ kind: 'read', snapshot: snapshot(100, past) });
    await all('timer');
    await all('timer');
    expect(reads).toBe(1);
  });

  it('make one read behind a lock that a crashed window left', async () => {
    const lock = path.join(dir, 'usage.lock');
    fs.writeFileSync(lock, '99999');
    const old = Date.now() / 1000 - 120;
    fs.utimesSync(lock, old, old);
    await all('timer');
    expect(reads).toBe(1);
  });

  it('make one read when all of them are refreshed by hand at once, and one for each later click', async () => {
    await all('timer');
    await new Promise((resolve) => setTimeout(resolve, 5));
    await all('manual');
    expect(reads).toBe(2);
    await new Promise((resolve) => setTimeout(resolve, 5));
    await windows[3]!.refresh('manual');
    expect(reads).toBe(3);
  });

  it('wait together after an error, for twice as long each time', async () => {
    answer = () => ({ kind: 'failed', notice: 'HTTP 500' });
    const waits: number[] = [];
    for (let round = 0; round < 6; round += 1) {
      const before = Date.now();
      await Promise.all([...windows.slice(round), ...windows.slice(0, round)].map((each) => each.refresh('timer')));
      waits.push(Math.round((record().retryUntil! - before) / MINUTE));
      await all('manual');
      expireBackoff();
    }
    expect(reads).toBe(6);
    expect(waits).toEqual([1, 2, 4, 8, 15, 15]);
  });

  it('start the wait over once a read succeeds', async () => {
    plant({ updatedAt: Date.now() - HOUR, failures: 4, retryUntil: Date.now() - 1 });
    await all('timer');
    expect(record().failures).toBe(0);
    expect(record().retryUntil).toBeUndefined();
  });

  it('wait the whole hour that a server asks for', async () => {
    answer = () => ({ kind: 'failed', notice: 'Rate limited', retryAfterMs: HOUR });
    await all('timer');
    expect(reads).toBe(1);
    expect(record().retryUntil! - Date.now()).toBeGreaterThan(59 * MINUTE);
    await all('manual');
    expect(reads).toBe(1);
    expect(windows[7]!.nextDelay()).toBeGreaterThan(59 * MINUTE);
  });

  it('all learn of a login that was refused', async () => {
    answer = () => ({ kind: 'refused', notice: 'Rejected', signIn: true, login: 1234 });
    await windows[0]!.refresh('timer');
    await Promise.all(windows.map((each) => each.follow()));
    expect(refusals).toEqual(Array(10).fill(1234));
    expect(windows[9]!.signIn).toBe(true);
    expect(record().retryUntil).toBeUndefined();
  });

  it('all skip a refused login after another login was read, also a window opened later', async () => {
    answer = () => ({ kind: 'refused', notice: 'Rejected', signIn: true, login: 1234 });
    await windows[0]!.refresh('timer');
    answer = () => ({ kind: 'read', snapshot: snapshot() });
    await windows[0]!.refresh('manual');
    answer = () => ({ kind: 'refused', notice: 'Expired', signIn: true });
    await tick();
    await windows[0]!.refresh('manual');
    refusals = [];
    await openWindow().refresh('timer');
    expect(refusals).toContain(1234);
  });

  it('keep the numbers they show when a new window cannot read', async () => {
    const old = Date.now() - 3 * MINUTE;
    plant({ updatedAt: old, intervalMs: MINUTE, snapshot: snapshot(95, Date.now() + HOUR, old) });
    await windows[0]!.follow();
    answer = () => ({ kind: 'failed', notice: 'offline' });
    const late = openWindow();
    await late.refresh('startup');
    await windows[0]!.follow();
    expect([late, windows[0]!].map((each) => [each.snapshot?.meters[0]?.percent, each.notice])).toEqual(Array(2).fill([95, 'offline']));
    expect(record().snapshot?.meters[0]?.percent).toBe(95);
  });

  it('read again when the login changes while one of them is reading', async () => {
    const release = hold({ kind: 'missing', notice: 'Sign in', signIn: true, asked: true });
    const before = windows[1]!.refresh('focus');
    await started(1);
    const changedAt = Date.now();
    await tick();
    const here = windows[1]!.refresh('focus', changedAt);
    const elsewhere = windows[0]!.refresh('manual', changedAt);
    await tick();
    answer = () => ({ kind: 'read', snapshot: snapshot(7) });
    release();
    await Promise.all([before, here, elsewhere]);
    expect(windows.slice(0, 2).map((each) => [each.snapshot?.meters[0]?.percent, each.signIn])).toEqual(Array(2).fill([7, false]));
    expect(record().retryUntil).toBeUndefined();
  });

  it('all drop a reading that another window began before a logout, with no login left to ask', async () => {
    const release = hold({ kind: 'read', snapshot: snapshot() });
    const elsewhere = windows[1]!.refresh('focus');
    await started(1);
    await windows[0]!.forget();
    const checked = windows[0]!.refresh('manual', Date.now());
    await tick();
    answer = () => ({ kind: 'missing', notice: 'Sign in', signIn: true, asked: false });
    release();
    await Promise.all([elsewhere, checked]);
    await Promise.all(windows.map((each) => each.follow()));
    expect(windows.map((each) => each.snapshot)).toEqual(Array(10).fill(undefined));
  });

  it('ask once, at once, after a new login ends a wait', async () => {
    plant({ updatedAt: Date.now() - 1_000, retryUntil: Date.now() + HOUR, signIn: true });
    await all('focus');
    expect(reads).toBe(0);
    await all('focus', Date.now() - 500);
    expect(reads).toBe(1);
    expect(record().signIn).toBe(false);
  });
});

describe('one window', () => {
  it('turns a read that throws into a failure, and keeps the text of the error to itself', async () => {
    answer = () => Promise.reject(new TypeError('"Bearer planted-token" is an invalid header value'));
    await windows[0]!.refresh('timer');
    expect(windows[0]!.notice).toBe('The reading failed (TypeError).');
    expect(JSON.stringify(record())).not.toContain('planted-token');
    expect(fs.existsSync(path.join(dir, 'usage.lock'))).toBe(false);
  });

  it('keeps the last reading through a failure and drops it when the login is gone', async () => {
    await windows[0]!.refresh('timer');
    answer = () => ({ kind: 'failed', notice: 'offline' });
    await windows[0]!.refresh('manual');
    expect(windows[0]!.snapshot).toBeDefined();
    expireBackoff();
    answer = () => ({ kind: 'missing', notice: 'Sign in', signIn: true, asked: true });
    await windows[0]!.refresh('manual');
    expect(windows[0]!.snapshot).toBeUndefined();
  });

  it('keeps the numbers, and tries again at the next chance, when there was nobody to ask', async () => {
    const old = Date.now() - 3 * MINUTE;
    plant({ updatedAt: old, intervalMs: MINUTE, snapshot: snapshot(40, Date.now() + HOUR, old) });
    const shared = record();
    answer = () => ({ kind: 'missing', notice: 'Sign in', signIn: true, asked: false });
    await windows[0]!.refresh('timer');
    expect(windows[0]).toMatchObject({ notice: 'Sign in', signIn: true, retryUntil: undefined });
    expect(windows[0]!.snapshot?.meters[0]?.percent).toBe(40);
    expect(record()).toEqual(shared);

    answer = () => ({ kind: 'read', snapshot: snapshot(41) });
    await windows[0]!.refresh('focus');
    expect(windows[0]).toMatchObject({ notice: undefined, signIn: false });
    expect(windows[0]!.snapshot?.meters[0]?.percent).toBe(41);
  });

  it('never brings back a reading that began before a logout', async () => {
    await windows[0]!.refresh('timer');
    const release = hold({ kind: 'read', snapshot: snapshot(40) });
    const before = windows[0]!.refresh('manual');
    await started(2);
    const published = vi.spyOn(UsageCache.prototype, 'write');
    await windows[0]!.forget();
    const after = windows[0]!.refresh('manual', Date.now());
    await tick();
    answer = () => ({ kind: 'missing', notice: 'Sign in', signIn: true, asked: true });
    release();
    await Promise.all([before, after]);
    expect(reads).toBe(3);
    expect(windows[0]!.signIn).toBe(true);
    expect(published.mock.calls.map(([written]) => written.snapshot)).toEqual([undefined, undefined]);
  });

  it('drops the numbers from before a login change when the new login cannot be read', async () => {
    await windows[0]!.refresh('timer');
    await tick();
    answer = () => ({ kind: 'failed', notice: 'offline' });
    await windows[0]!.refresh('focus', Date.now());
    expect(windows[0]!.snapshot).toBeUndefined();
    expect(record().snapshot).toBeUndefined();
  });

  it('dates a reading from when it was asked for, so that a login change during it counts', async () => {
    const release = hold({ kind: 'missing', notice: 'Sign in', signIn: true, asked: true });
    const reading = windows[0]!.refresh('timer');
    await started(1);
    const changedAt = Date.now();
    await tick();
    release();
    await reading;
    await windows[1]!.follow();
    expect(windows[1]!.updatedAt).toBeLessThanOrEqual(changedAt);
    answer = () => ({ kind: 'read', snapshot: snapshot() });
    await windows[1]!.refresh('focus', changedAt);
    expect(windows[1]!.signIn).toBe(false);
  });

  it('goes back to its own pace when it follows a healthy reading', async () => {
    plant({ updatedAt: Date.now(), retryUntil: Date.now() + 5 * MINUTE });
    await windows[0]!.follow();
    expect(windows[0]!.nextDelay()).toBeGreaterThan(4 * MINUTE);

    plant({ updatedAt: Date.now() + 1, snapshot: snapshot() });
    await windows[0]!.follow();
    expect(windows[0]!.retryUntil).toBeUndefined();
    expect(windows[0]!.nextDelay()).toBeLessThan(1.2 * MINUTE);
  });

  it('never sleeps past the soonest reset', async () => {
    answer = () => ({ kind: 'read', snapshot: snapshot(40, Date.now() + 20_000) });
    await windows[0]!.refresh('timer');
    expect(windows[0]!.nextDelay()).toBeLessThanOrEqual(25_000);
  });
});
