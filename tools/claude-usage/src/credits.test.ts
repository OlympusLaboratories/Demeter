import { describe, expect, it } from 'vitest';
import { Meter } from './format';
import {
  creditMeter,
  parseClaudeCodeOrganizationId,
  parseCredits,
  parseOrganizationId,
  prepaidCreditsUrl,
  withCredits,
} from './credits';

const spend: Meter = {
  id: 'spend',
  group: 'spend',
  label: 'Credit',
  shortLabel: '$',
  title: 'Extra usage credits',
  percent: 0,
  severity: 'normal',
  valueText: '$11.60 spent',
};

const response = {
  amount: 8840,
  currency: 'USD',
  balance: { money: null, credits: { amount_minor: 8840, exponent: 2 } },
  tranches: [{ remaining_amount_minor_units: 8840, granted_amount_minor_units: 10000 }],
};

describe('parseCredits', () => {
  it('reads what is left and what was granted', () => {
    expect(parseCredits(response)).toEqual({ remainingMinor: 8840, grantedMinor: 10000, currency: 'USD', exponent: 2 });
  });

  it('leaves a spent tranche out of the grant', () => {
    const reloaded = {
      ...response,
      amount: 5000,
      tranches: [
        { remaining_amount_minor_units: 0, granted_amount_minor_units: 10000 },
        { remaining_amount_minor_units: 5000, granted_amount_minor_units: 5000 },
      ],
    };
    expect(parseCredits(reloaded)?.grantedMinor).toBe(5000);
  });

  it('reports no grant when the tranches do not say', () => {
    expect(parseCredits({ amount: 8840 })?.grantedMinor).toBeUndefined();
    expect(
      parseCredits({ amount: 8840, tranches: [{ remaining_amount_minor_units: 8840 }] })?.grantedMinor,
    ).toBeUndefined();
    expect(
      parseCredits({ amount: 8840, tranches: [{ remaining_amount_minor_units: 10, granted_amount_minor_units: 10 }] })
        ?.grantedMinor,
    ).toBeUndefined();
  });

  it('rejects a response with no balance', () => {
    expect(parseCredits({})).toBeUndefined();
    expect(parseCredits(null)).toBeUndefined();
    expect(parseCredits({ amount: 'lots' })).toBeUndefined();
  });
});

describe('creditMeter', () => {
  it('turns 11.60 used of 100 into 12 percent, not zero', () => {
    const meter = creditMeter(spend, parseCredits(response)!);
    expect(Math.round(meter.percent)).toBe(12);
    expect(meter.detail).toBe('$88.40 left of $100.00');
    expect(meter.valueText).toBeUndefined();
  });

  it('falls back to the amount left when the grant is unknown', () => {
    const meter = creditMeter(spend, { remainingMinor: 8840, currency: 'USD', exponent: 2 });
    expect(meter.valueText).toBe('$88.40 left');
    expect(meter.detail).toBeUndefined();
  });
});

describe('withCredits', () => {
  it('replaces only the credit meter', () => {
    const weekly: Meter = { ...spend, id: 'weekly', group: 'weekly', percent: 100, valueText: undefined };
    const snapshot = withCredits({ meters: [spend, weekly], fetchedAt: 1 }, parseCredits(response));
    expect(snapshot.meters[0]!.detail).toBe('$88.40 left of $100.00');
    expect(snapshot.meters[1]).toBe(weekly);
  });

  it('keeps the reading as it is with no balance', () => {
    const snapshot = { meters: [spend], fetchedAt: 1 };
    expect(withCredits(snapshot, undefined)).toBe(snapshot);
  });
});

describe('the organization id', () => {
  it('comes from the profile response', () => {
    expect(parseOrganizationId({ organization: { uuid: 'org-1' } })).toBe('org-1');
    expect(parseOrganizationId({ organization: {} })).toBeUndefined();
    expect(parseOrganizationId(null)).toBeUndefined();
  });

  it('comes from the Claude Code account record as a fallback', () => {
    expect(parseClaudeCodeOrganizationId(JSON.stringify({ oauthAccount: { organizationUuid: 'org-2' } }))).toBe('org-2');
    expect(parseClaudeCodeOrganizationId('{}')).toBeUndefined();
    expect(parseClaudeCodeOrganizationId('not json')).toBeUndefined();
  });

  it('is escaped into the balance url', () => {
    expect(prepaidCreditsUrl('a/b')).toBe('https://api.anthropic.com/api/oauth/organizations/a%2Fb/prepaid/credits');
  });
});
