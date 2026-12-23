import { describe, expect, it } from 'vitest';
import {
  ACTION_BASELINE,
  ACTION_FONT,
  KICKER_BASELINE,
  KICKER_FONT,
  META_BASELINE,
  META_FONT,
  TITLE_BASELINE,
  TITLE_FONT,
  actionBox,
  actionLabel,
  countsLabel,
  kickerBox,
  kickerCapacity,
  kickerLabel,
  markBox,
  metaCapacity,
  modelLabel,
  nodeBounds,
  openBox,
  overlaps,
  progressBox,
  runtimeLabel,
  statusWord,
  textRowBox,
  titleCapacity,
  wordBox,
} from './nodeChrome';
import type { NodeStatus } from './model';

const STATUSES: NodeStatus[] = ['live', 'running', 'done', 'error', 'idle'];
const LONGEST_ACTION = actionLabel(true, 999);

function inside(box: { x: number; y: number; width: number; height: number }): boolean {
  const node = nodeBounds();
  return box.x >= 0 && box.y >= 0 && box.x + box.width <= node.width && box.y + box.height <= node.height;
}

describe('node card geometry', () => {
  it('keeps every piece of chrome inside the card', () => {
    expect(inside(markBox())).toBe(true);
    expect(inside(progressBox())).toBe(true);
    expect(inside(actionBox(LONGEST_ACTION))).toBe(true);
    expect(inside(openBox())).toBe(true);
    for (const status of STATUSES) expect(inside(wordBox(statusWord(status)))).toBe(true);
  });

  it('stops the kicker short of the status word for every status, however long the runtime', () => {
    const kicker = 'SESSION · SONNET 5.5 · MEDIUM'.repeat(4);
    for (const status of STATUSES) {
      const word = statusWord(status);
      expect(overlaps(kickerBox(word, kicker), wordBox(word))).toBe(false);
      expect(overlaps(wordBox(word), markBox())).toBe(false);
    }
  });

  it('gives the kicker room for a typical model and effort', () => {
    expect(kickerCapacity(statusWord('live'))).toBeGreaterThanOrEqual('AGENT · SONNET 5.5 · HIGH'.length);
    expect(kickerCapacity(statusWord('live'))).toBeGreaterThanOrEqual('AGENT · GPT-6.2-SOL · HIGH'.length);
  });

  it('keeps the title and meta rows clear of the status mark and each other', () => {
    const title = textRowBox(TITLE_BASELINE, TITLE_FONT);
    const meta = textRowBox(META_BASELINE, META_FONT);
    expect(overlaps(title, markBox())).toBe(false);
    expect(overlaps(title, meta)).toBe(false);
    expect(overlaps(textRowBox(KICKER_BASELINE, KICKER_FONT), title)).toBe(false);
  });

  it('puts the progress bar between the meta row and the action row', () => {
    const bar = progressBox();
    expect(overlaps(bar, textRowBox(META_BASELINE, META_FONT))).toBe(false);
    expect(overlaps(bar, actionBox(LONGEST_ACTION))).toBe(false);
    expect(overlaps(bar, openBox())).toBe(false);
  });

  it('keeps the children action and the open-chat button apart at the largest count', () => {
    expect(overlaps(actionBox(LONGEST_ACTION), openBox())).toBe(false);
    expect(overlaps(textRowBox(ACTION_BASELINE, ACTION_FONT), textRowBox(META_BASELINE, META_FONT))).toBe(false);
  });

  it('never returns a capacity too small to show anything', () => {
    expect(titleCapacity()).toBeGreaterThanOrEqual(20);
    expect(metaCapacity()).toBeGreaterThanOrEqual(20);
  });
});

describe('the card text', () => {
  it('names every status in a word', () => {
    expect(STATUSES.map(statusWord)).toEqual(['WORKING', 'WAITING', 'DONE', 'FAILED', 'IDLE']);
  });

  it('labels the children action by direction and count', () => {
    expect(actionLabel(false, 12)).toBe('SHOW CHILDREN · 12');
    expect(actionLabel(true, 1)).toBe('HIDE CHILDREN · 1');
  });

  it('puts the kind before the runtime in the kicker', () => {
    expect(kickerLabel('agent', 'claude-sonnet-5-5', 'high')).toBe('AGENT · SONNET 5.5 · HIGH');
    expect(kickerLabel('agent', 'gpt-6.2-sol', 'high')).toBe('AGENT · GPT-6.2-SOL · HIGH');
    expect(kickerLabel('workflow', undefined, undefined)).toBe('WORKFLOW');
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
    expect(modelLabel('gpt-6-luna')).toBe('gpt-6-luna');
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

