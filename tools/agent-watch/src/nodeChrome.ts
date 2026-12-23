import { NODE_HEIGHT, NODE_WIDTH } from './graphLayout';
import type { NodeKind, NodeStatus } from './model';

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

export const PAD = 14;
export const KICKER_BASELINE = 22;
export const KICKER_FONT = 10;
export const TITLE_BASELINE = 43;
export const TITLE_FONT = 13;
export const META_BASELINE = 61;
export const META_FONT = 11;
export const ACTION_BASELINE = 87;
export const ACTION_FONT = 10;
export const MARK_RADIUS = 7;

const MARK_HALO = 3;
const MARK_Y = 18;
const WORD_GAP = 6;
const KICKER_GAP = 10;
const PROGRESS_Y = 70;
const PROGRESS_HEIGHT = 3;
const ACTION_Y = 74;
const ACTION_HEIGHT = 20;
const ACTION_INSET = 6;
const CHEVRON_WIDTH = 12;
const OPEN_WIDTH = 22;
const MONO_ADVANCE = 0.6;
const TITLE_ADVANCE = 0.6;
const META_ADVANCE = 0.55;

const STATUS_WORDS: Record<NodeStatus, string> = {
  live: 'WORKING',
  running: 'WAITING',
  done: 'DONE',
  error: 'FAILED',
  idle: 'IDLE',
};

const KIND_WORDS: Record<NodeKind, string> = {
  session: 'SESSION',
  agent: 'AGENT',
  workflow: 'WORKFLOW',
  phase: 'PHASE',
  advisor: 'ADVISOR',
};

export function statusWord(status: NodeStatus): string {
  return STATUS_WORDS[status];
}

export function kindWord(kind: NodeKind): string {
  return KIND_WORDS[kind];
}

export function monoWidth(text: string, fontSize: number): number {
  return Math.ceil(text.length * fontSize * MONO_ADVANCE);
}

function charsForWidth(width: number, fontSize: number, advance: number): number {
  return Math.max(4, Math.floor(width / (fontSize * advance)));
}

export function markCenter(): { x: number; y: number } {
  return { x: NODE_WIDTH - PAD - MARK_RADIUS, y: MARK_Y };
}

export function markBox(): Box {
  const center = markCenter();
  const reach = MARK_RADIUS + MARK_HALO;
  return { x: center.x - reach, y: center.y - reach, width: reach * 2, height: reach * 2 };
}

export function wordRight(): number {
  return markCenter().x - MARK_RADIUS - WORD_GAP;
}

export function wordBox(word: string): Box {
  const width = monoWidth(word, KICKER_FONT);
  return { x: wordRight() - width, y: KICKER_BASELINE - KICKER_FONT, width, height: KICKER_FONT + 2 };
}

export function textRowBox(baseline: number, fontSize: number, right = NODE_WIDTH - PAD): Box {
  return { x: PAD, y: baseline - fontSize, width: right - PAD, height: fontSize + 2 };
}

export function kickerCapacity(word: string): number {
  return charsForWidth(wordBox(word).x - KICKER_GAP - PAD, KICKER_FONT, MONO_ADVANCE);
}

export function kickerBox(word: string, text: string): Box {
  const shown = Math.min(text.length, kickerCapacity(word));
  return {
    x: PAD,
    y: KICKER_BASELINE - KICKER_FONT,
    width: Math.ceil(shown * KICKER_FONT * MONO_ADVANCE),
    height: KICKER_FONT + 2,
  };
}

export function titleCapacity(): number {
  return charsForWidth(NODE_WIDTH - PAD * 2, TITLE_FONT, TITLE_ADVANCE);
}

export function metaCapacity(): number {
  return charsForWidth(NODE_WIDTH - PAD * 2, META_FONT, META_ADVANCE);
}

export function progressBox(): Box {
  return { x: PAD, y: PROGRESS_Y, width: NODE_WIDTH - PAD * 2, height: PROGRESS_HEIGHT };
}

export function actionLabel(expanded: boolean, count: number): string {
  return `${expanded ? 'HIDE' : 'SHOW'} CHILDREN · ${count}`;
}

export function actionBox(label: string): Box {
  return {
    x: PAD - ACTION_INSET,
    y: ACTION_Y,
    width: ACTION_INSET * 2 + CHEVRON_WIDTH + monoWidth(label, ACTION_FONT),
    height: ACTION_HEIGHT,
  };
}

export function chevronX(): number {
  return ACTION_INSET + CHEVRON_WIDTH / 2 - 2;
}

export function actionTextX(): number {
  return ACTION_INSET + CHEVRON_WIDTH;
}

export function openBox(): Box {
  return {
    x: NODE_WIDTH - PAD - OPEN_WIDTH + ACTION_INSET / 2,
    y: ACTION_Y,
    width: OPEN_WIDTH,
    height: ACTION_HEIGHT,
  };
}

export function overlaps(left: Box, right: Box): boolean {
  return (
    left.x < right.x + right.width &&
    right.x < left.x + left.width &&
    left.y < right.y + right.height &&
    right.y < left.y + left.height
  );
}

const MODEL_SUFFIX = /\[[^\]]*\]$/;
const MODEL_DATE = /^\d{8}$/;
const MODEL_VERSION = /^\d{1,2}$/;

export function modelLabel(model: string): string {
  if (model.startsWith('gpt-')) return model;
  const tokens = model
    .replace(MODEL_SUFFIX, '')
    .split('-')
    .filter((token) => token.length > 0 && token !== 'claude' && !MODEL_DATE.test(token));
  const names = tokens.filter((token) => /^[a-z]+$/i.test(token));
  const versions = tokens.filter((token) => MODEL_VERSION.test(token));
  if (names.length === 0 || names.length + versions.length !== tokens.length) return model;
  const name = names.map((token) => token.charAt(0).toUpperCase() + token.slice(1).toLowerCase()).join(' ');
  return versions.length > 0 ? `${name} ${versions.join('.')}` : name;
}

export function runtimeLabel(model: string | undefined, effort: string | undefined): string | undefined {
  if (!model) return undefined;
  const name = modelLabel(model);
  return effort ? `${name} · ${effort}` : name;
}

export function kickerLabel(kind: NodeKind, model: string | undefined, effort: string | undefined): string {
  const runtime = runtimeLabel(model, effort);
  return (runtime ? `${kindWord(kind)} · ${runtime}` : kindWord(kind)).toUpperCase();
}

export function nodeBounds(): Box {
  return { x: 0, y: 0, width: NODE_WIDTH, height: NODE_HEIGHT };
}

export function edgeClass(toStatus: NodeStatus): string {
  return toStatus === 'live' || toStatus === 'running' ? `edge ${toStatus}` : 'edge';
}

export function countsLabel(eventCount: number, childCount: number): string {
  if (eventCount > 0 || childCount === 0) {
    return `${eventCount} event${eventCount === 1 ? '' : 's'}`;
  }
  return `${childCount} agent${childCount === 1 ? '' : 's'}`;
}
