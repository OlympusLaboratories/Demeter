import { type GraphLayout, type PositionedNode } from './graphLayout';
import type { NodeKind, NodeStatus } from './model';
import {
  actionLabel,
  countsLabel,
  edgeClass,
  kickerCapacity,
  kickerLabel,
  metaCapacity,
  runtimeLabel,
  statusWord,
  titleCapacity,
} from './nodeChrome';

export const MIN_BEND = 48;
export const SNAP_THRESHOLD = 60;
export const TETHER_INSET = 12;

export interface NodeView {
  id: string;
  x: number;
  y: number;
  status: NodeStatus;
  kind: NodeKind;
  kicker: string;
  word: string;
  title: string;
  meta: string;
  waiting: boolean;
  tooltip: string;
  progress?: number;
  action?: string;
  expanded: boolean;
  open: boolean;
  portIn: boolean;
  portOut: boolean;
}

export interface PathView {
  id: string;
  d: string;
  className: string;
  from: string;
}

export interface GraphViews {
  nodes: NodeView[];
  edges: PathView[];
  tethers: PathView[];
}

export interface KeyedDiff {
  enter: string[];
  stay: string[];
  exit: string[];
}

export function truncate(value: string, max: number): string {
  return value.length > max ? `${value.slice(0, max - 1)}…` : value;
}

export function edgePath(fromX: number, fromY: number, toX: number, toY: number): string {
  const bend = Math.max(MIN_BEND, (toX - fromX) / 2);
  return `M${fromX},${fromY} C${fromX + bend},${fromY} ${toX - bend},${toY} ${toX},${toY}`;
}

export function pointPath(x: number, y: number): string {
  return `M${x},${y} C${x},${y} ${x},${y} ${x},${y}`;
}

export function tetherPath(x: number, top: number, bottom: number): string {
  return `M${x},${top} L${x},${bottom}`;
}

function metaLine(node: PositionedNode): string {
  if (node.waiting) return node.waiting;
  if (node.kind === 'advisor') return node.sublabel ?? '';
  const counts = countsLabel(node.eventCount, node.childCount);
  return node.sublabel ? `${node.sublabel} · ${counts}` : counts;
}

export function nodeView(node: PositionedNode, hasParent: boolean): NodeView {
  const word = statusWord(node.status);
  const runtime = runtimeLabel(node.model, node.effort);
  const showsChildren = node.expanded && node.totalChildren > 0;
  return {
    id: node.id,
    x: node.x,
    y: node.y,
    status: node.status,
    kind: node.kind,
    kicker: truncate(kickerLabel(node.kind, node.model, node.effort), kickerCapacity(word)),
    word,
    title: truncate(node.label, titleCapacity()),
    meta: truncate(metaLine(node), metaCapacity()),
    waiting: node.waiting !== undefined,
    tooltip: [node.label, node.sublabel, node.waiting, runtime, word.toLowerCase()].filter(Boolean).join('\n'),
    progress: node.totalChildren > 0 ? node.finishedChildren / node.totalChildren : undefined,
    action: node.totalChildren > 0 ? actionLabel(node.expanded, node.totalChildren) : undefined,
    expanded: node.expanded,
    open: node.kind === 'session',
    portIn: hasParent,
    portOut: showsChildren,
  };
}

export function parentMap(layout: GraphLayout): Map<string, string> {
  return new Map(layout.edges.map((edge) => [edge.to, edge.from]));
}

export function edgeId(from: string, to: string): string {
  return `${from}>${to}`;
}

export function graphViews(layout: GraphLayout): GraphViews {
  const parents = parentMap(layout);
  const nodes = layout.nodes.map((node) => nodeView(node, parents.has(node.id)));

  const edges = layout.edges.map((edge) => ({
    id: edgeId(edge.from, edge.to),
    d: edgePath(edge.fromX, edge.fromY, edge.toX, edge.toY),
    className: edgeClass(edge.toStatus),
    from: edge.from,
  }));

  const rows = new Map<string, { x: number; top: number; bottom: number; count: number }>();
  for (const edge of layout.edges) {
    const row = rows.get(edge.from);
    if (!row) {
      rows.set(edge.from, { x: edge.toX, top: edge.toY, bottom: edge.toY, count: 1 });
      continue;
    }
    row.x = Math.min(row.x, edge.toX);
    row.top = Math.min(row.top, edge.toY);
    row.bottom = Math.max(row.bottom, edge.toY);
    row.count += 1;
  }
  const tethers: PathView[] = [];
  for (const [from, row] of rows) {
    if (row.count < 2) continue;
    tethers.push({ id: `tether:${from}`, d: tetherPath(row.x - TETHER_INSET, row.top, row.bottom), className: 'tether', from });
  }

  return { nodes, edges, tethers };
}

export function diffKeys(previous: Iterable<string>, next: readonly string[]): KeyedDiff {
  const before = new Set(previous);
  const after = new Set(next);
  const enter: string[] = [];
  const stay: string[] = [];
  for (const id of next) (before.has(id) ? stay : enter).push(id);
  const exit = [...before].filter((id) => !after.has(id));
  return { enter, stay, exit };
}

export function changedKeys<T extends object>(previous: T | undefined, next: T): Set<keyof T> {
  const keys = Object.keys(next) as Array<keyof T>;
  if (!previous) return new Set(keys);
  const changed = new Set<keyof T>();
  for (const key of new Set([...keys, ...(Object.keys(previous) as Array<keyof T>)])) {
    if (previous[key] !== next[key]) changed.add(key);
  }
  return changed;
}

export interface SnapInput {
  first: boolean;
  scopeChanged: boolean;
  diff: KeyedDiff;
  reducedMotion: boolean;
}

export function shouldSnap(input: SnapInput): boolean {
  if (input.first || input.scopeChanged || input.reducedMotion) return true;
  return input.diff.enter.length + input.diff.exit.length > SNAP_THRESHOLD;
}

export function enterOrigin(
  id: string,
  parents: ReadonlyMap<string, string>,
  previous: ReadonlyMap<string, { x: number; y: number }>,
  fallback: { x: number; y: number },
): { x: number; y: number } {
  let cursor = parents.get(id);
  while (cursor !== undefined) {
    const seen = previous.get(cursor);
    if (seen) return seen;
    cursor = parents.get(cursor);
  }
  return fallback;
}

export interface LiveFocus {
  node: PositionedNode;
  session?: PositionedNode;
}

export function liveFocus(layout: GraphLayout): LiveFocus | undefined {
  let best: PositionedNode | undefined;
  for (const node of layout.nodes) {
    if (node.status !== 'live') continue;
    if (
      !best ||
      (node.activityMs ?? 0) > (best.activityMs ?? 0) ||
      ((node.activityMs ?? 0) === (best.activityMs ?? 0) && node.x > best.x)
    ) {
      best = node;
    }
  }
  if (!best) return undefined;

  const parents = parentMap(layout);
  let rootId = best.id;
  for (let parent = parents.get(rootId); parent !== undefined; parent = parents.get(rootId)) rootId = parent;
  const session = rootId === best.id ? undefined : layout.nodes.find((node) => node.id === rootId);
  return { node: best, session };
}

export function lastActivityMs(layout: GraphLayout): number | undefined {
  let newest: number | undefined;
  for (const node of layout.nodes) {
    if (node.activityMs !== undefined && (newest === undefined || node.activityMs > newest)) newest = node.activityMs;
  }
  return newest;
}
