import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';
import { UsageSnapshot } from './cache';
import { Meter, formatMoney } from './format';
import { OAUTH_BETA } from './usage';

export const PROFILE_URL = 'https://api.anthropic.com/api/oauth/profile';

export function prepaidCreditsUrl(organizationId: string): string {
  return `https://api.anthropic.com/api/oauth/organizations/${encodeURIComponent(organizationId)}/prepaid/credits`;
}

export interface CreditBalance {
  remainingMinor: number;
  grantedMinor?: number;
  currency: string;
  exponent: number;
}

function asRecord(value: unknown): Record<string, unknown> | undefined {
  return typeof value === 'object' && value !== null ? (value as Record<string, unknown>) : undefined;
}

function asAmount(value: unknown): number | undefined {
  return typeof value === 'number' && Number.isFinite(value) && value >= 0 ? value : undefined;
}

function grantedWhileFunded(tranches: unknown): number | undefined {
  if (!Array.isArray(tranches)) {
    return undefined;
  }
  let granted = 0;
  for (const item of tranches) {
    const tranche = asRecord(item);
    const remaining = asAmount(tranche?.['remaining_amount_minor_units']);
    const grant = asAmount(tranche?.['granted_amount_minor_units']);
    if (remaining === undefined || remaining === 0) {
      continue;
    }
    if (grant === undefined) {
      return undefined;
    }
    granted += grant;
  }
  return granted > 0 ? granted : undefined;
}

export function parseCredits(raw: unknown): CreditBalance | undefined {
  const body = asRecord(raw);
  const remainingMinor = asAmount(body?.['amount']);
  if (body === undefined || remainingMinor === undefined) {
    return undefined;
  }
  const credits = asRecord(asRecord(body['balance'])?.['credits']);
  const granted = grantedWhileFunded(body['tranches']);
  return {
    remainingMinor,
    grantedMinor: granted !== undefined && granted >= remainingMinor ? granted : undefined,
    currency: typeof body['currency'] === 'string' ? (body['currency'] as string) : 'USD',
    exponent: typeof credits?.['exponent'] === 'number' ? (credits['exponent'] as number) : 2,
  };
}

export function parseOrganizationId(raw: unknown): string | undefined {
  const id = asRecord(asRecord(raw)?.['organization'])?.['uuid'];
  return typeof id === 'string' && id.length > 0 ? id : undefined;
}

export function parseClaudeCodeOrganizationId(text: string): string | undefined {
  try {
    const id = asRecord(asRecord(JSON.parse(text))?.['oauthAccount'])?.['organizationUuid'];
    return typeof id === 'string' && id.length > 0 ? id : undefined;
  } catch {
    return undefined;
  }
}

export function creditMeter(base: Meter, balance: CreditBalance): Meter {
  const money = (minor: number) =>
    formatMoney({ amount_minor: minor, currency: balance.currency, exponent: balance.exponent }) ?? String(minor);
  const left = money(balance.remainingMinor);
  if (balance.grantedMinor === undefined) {
    return { ...base, percent: 0, severity: 'normal', detail: undefined, valueText: `${left} left` };
  }
  const used = balance.grantedMinor - balance.remainingMinor;
  return {
    ...base,
    percent: Math.max(0, Math.min(100, (used / balance.grantedMinor) * 100)),
    severity: 'normal',
    detail: `${left} left of ${money(balance.grantedMinor)}`,
    valueText: undefined,
  };
}

export function withCredits(snapshot: UsageSnapshot, balance: CreditBalance | undefined): UsageSnapshot {
  if (balance === undefined) {
    return snapshot;
  }
  return {
    ...snapshot,
    meters: snapshot.meters.map((meter) => (meter.group === 'spend' ? creditMeter(meter, balance) : meter)),
  };
}

export const CREDITS_TIMEOUT_MS = 10_000;

async function getJson(url: string, accessToken: string): Promise<unknown> {
  const response = await fetch(url, {
    headers: {
      Authorization: `Bearer ${accessToken}`,
      'anthropic-beta': OAUTH_BETA,
      Accept: 'application/json',
    },
    signal: AbortSignal.timeout(CREDITS_TIMEOUT_MS),
  });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  return response.json();
}

async function claudeCodeOrganizationId(): Promise<string | undefined> {
  try {
    return parseClaudeCodeOrganizationId(await fs.readFile(path.join(os.homedir(), '.claude.json'), 'utf8'));
  } catch {
    return undefined;
  }
}

export class CreditsClient {
  private organization: { accessToken: string; id: string } | undefined;

  private async organizationId(accessToken: string, fromClaudeCode: boolean): Promise<string | undefined> {
    if (this.organization?.accessToken === accessToken) {
      return this.organization.id;
    }
    let id: string | undefined;
    try {
      id = parseOrganizationId(await getJson(PROFILE_URL, accessToken));
    } catch {
      id = undefined;
    }
    if (id === undefined && fromClaudeCode) {
      id = await claudeCodeOrganizationId();
    }
    if (id !== undefined) {
      this.organization = { accessToken, id };
    }
    return id;
  }

  async fetch(accessToken: string, fromClaudeCode: boolean): Promise<CreditBalance | string> {
    const id = await this.organizationId(accessToken, fromClaudeCode);
    if (id === undefined) {
      return 'no organization id for this login';
    }
    try {
      return parseCredits(await getJson(prepaidCreditsUrl(id), accessToken)) ?? 'no balance in the response';
    } catch (error) {
      return error instanceof Error ? error.message : String(error);
    }
  }
}
