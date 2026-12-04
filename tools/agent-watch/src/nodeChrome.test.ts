import { describe, expect, it } from 'vitest';
import {
  LABEL_BASELINE,
  LABEL_FONT,
  SUBLABEL_BASELINE,
  SUBLABEL_FONT,
  badgeBox,
  countsLabel,
  labelCapacity,
  modelLabel,
  nodeBounds,
  openBox,
  overlaps,
  runtimeBox,
  runtimeCapacity,
  runtimeLabel,
  sublabelCapacity,
  textRowBox,
} from './nodeChrome';

describe('node chrome geometry', () => {
  it('keeps the expand badge clear of the sublabel row', () => {
    expect(overlaps(badgeBox(), textRowBox(SUBLABEL_BASELINE, SUBLABEL_FONT))).toBe(false);
  });

  it('keeps the badge inside the node', () => {
    const badge = badgeBox();
    const node = nodeBounds();
    expect(badge.x).toBeGreaterThanOrEqual(0);
    expect(badge.y).toBeGreaterThanOrEqual(0);
    expect(badge.x + badge.width).toBeLessThanOrEqual(node.width);
    expect(badge.y + badge.height).toBeLessThanOrEqual(node.height);
  });

  it('shortens the label when a badge shares its row', () => {
    expect(labelCapacity(true)).toBeLessThan(labelCapacity(false));
    expect(overlaps(badgeBox(), textRowBox(LABEL_BASELINE, LABEL_FONT))).toBe(true);
  });

  it('gives the sublabel the full width, since the badge sits above it', () => {
    expect(sublabelCapacity(true)).toBe(sublabelCapacity(false));
  });

  it('never returns a capacity too small to show anything', () => {
    expect(labelCapacity(true)).toBeGreaterThanOrEqual(4);
    expect(sublabelCapacity(true)).toBeGreaterThanOrEqual(4);
  });
});

describe('the open-chat button', () => {
  it('sits in the node, clear of the expand badge and the label row', () => {
    const box = openBox();
    const bounds = nodeBounds();

    expect(box.x).toBeGreaterThanOrEqual(bounds.x);
    expect(box.y).toBeGreaterThanOrEqual(bounds.y);
    expect(box.x + box.width).toBeLessThanOrEqual(bounds.x + bounds.width);
    expect(box.y + box.height).toBeLessThanOrEqual(bounds.y + bounds.height);
    expect(overlaps(box, badgeBox())).toBe(false);
    expect(overlaps(box, textRowBox(LABEL_BASELINE, LABEL_FONT))).toBe(false);
  });

  it('shortens the sublabel, which it does overlap, and leaves the label alone', () => {
    expect(sublabelCapacity({ open: true })).toBeLessThan(sublabelCapacity({}));
    expect(labelCapacity({ open: true })).toBe(labelCapacity({}));
    expect(overlaps(openBox(), textRowBox(SUBLABEL_BASELINE, SUBLABEL_FONT))).toBe(true);
  });

  it('shortens both rows when a session also has children to expand', () => {
    const both = { badge: true, open: true };
    expect(labelCapacity(both)).toBe(labelCapacity({ badge: true }));
    expect(sublabelCapacity(both)).toBeLessThan(sublabelCapacity({ badge: true }));
    expect(sublabelCapacity(both)).toBeGreaterThan(0);
  });
});

describe('countsLabel', () => {
  it('keeps reporting events even when the badge already reports the children', () => {
    expect(countsLabel(112, 6)).toBe('112 events');
    expect(countsLabel(43, 0)).toBe('43 events');
  });

  it('falls back to children only for a node that has no events of its own', () => {
    expect(countsLabel(0, 6)).toBe('6 agents');
    expect(countsLabel(0, 1)).toBe('1 agent');
  });

  it('says events, not agents, for a node with neither', () => {
    expect(countsLabel(0, 0)).toBe('0 events');
  });

  it('counts one thing in the singular', () => {
    expect(countsLabel(1, 0)).toBe('1 event');
  });
});

describe('modelLabel', () => {
  it('turns a model id into a family and a version', () => {
    expect(modelLabel('claude-fable-5-2')).toBe('Fable 5.2');
    expect(modelLabel('claude-sonnet-5-5')).toBe('Sonnet 5.5');
    expect(modelLabel('claude-opus-5')).toBe('Opus 5');
  });

  it('drops a release date and a context-window suffix', () => {
    expect(modelLabel('claude-haiku-4-5-20251001')).toBe('Haiku 4.5');
    expect(modelLabel('claude-opus-5[1m]')).toBe('Opus 5');
  });

  it('reads the older order with the version first', () => {
    expect(modelLabel('claude-3-5-sonnet-20241022')).toBe('Sonnet 3.5');
  });

  it('names a bare alias', () => {
    expect(modelLabel('fable')).toBe('Fable');
  });

  it('leaves an id it does not recognise alone', () => {
    expect(modelLabel('gpt-4o')).toBe('gpt-4o');
    expect(modelLabel('')).toBe('');
  });
});

describe('runtimeLabel', () => {
  it('joins the model and the effort with a middle dot', () => {
    expect(runtimeLabel('claude-fable-5-2', 'high')).toBe('Fable 5.2 · high');
  });

  it('shows the model alone when no effort was recorded', () => {
    expect(runtimeLabel('claude-haiku-4-5-20251001', undefined)).toBe('Haiku 4.5');
  });

  it('is nothing without a model', () => {
    expect(runtimeLabel(undefined, 'high')).toBeUndefined();
  });
});

describe('the runtime pill', () => {
  const pill = runtimeBox('Sonnet 5.5 · medium');

  it('sits on its own row, below the sublabel and the open button', () => {
    expect(overlaps(pill, textRowBox(SUBLABEL_BASELINE, SUBLABEL_FONT))).toBe(false);
    expect(overlaps(pill, textRowBox(LABEL_BASELINE, LABEL_FONT))).toBe(false);
    expect(overlaps(pill, openBox())).toBe(false);
    expect(overlaps(pill, badgeBox())).toBe(false);
  });

  it('stays inside the node however long the label is', () => {
    const node = nodeBounds();
    for (const label of ['Fable', 'Sonnet 5.5 · medium', 'x'.repeat(200)]) {
      const box = runtimeBox(label);
      expect(box.x).toBeGreaterThanOrEqual(0);
      expect(box.x + box.width).toBeLessThanOrEqual(node.width);
      expect(box.y + box.height).toBeLessThanOrEqual(node.height);
    }
  });

  it('has room for the longest label a current model produces', () => {
    expect(runtimeCapacity()).toBeGreaterThanOrEqual('Sonnet 5.5 · medium'.length);
  });
});
