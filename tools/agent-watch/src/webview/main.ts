import { NODE_HEIGHT, NODE_WIDTH } from '../graphLayout';
import {
  ACTION_BASELINE,
  KICKER_BASELINE,
  MARK_RADIUS,
  META_BASELINE,
  PAD,
  TITLE_BASELINE,
  actionBox,
  actionTextX,
  chevronX,
  markCenter,
  openBox,
  progressBox,
  wordRight,
} from '../nodeChrome';
import {
  type KeyedDiff,
  type NodeView,
  type PathView,
  changedKeys,
  diffKeys,
  enterOrigin,
  graphViews,
  lastActivityMs,
  liveFocus,
  parentMap,
  pointPath,
  shouldSnap,
} from '../graphView';
import type { GraphLayout, PositionedNode } from '../graphLayout';
import type { AgentEvent } from '../model';
import type { SpeakerRole } from '../transcript';
import { formatAge } from '../summarize';
import { moreLabel, previewOf } from '../preview';
import type { HostMessage, NodeDetail, ViewMessage, ViewState } from '../protocol';
import { clampZoom, zoomFactorFor } from '../zoom';
import { type Box, type FrameOptions, MIN_FIT_SCALE, expansionBoxes, frameBox, siblingBoxes } from '../focus';

declare function acquireVsCodeApi(): { postMessage(message: ViewMessage): void };

const vscode = acquireVsCodeApi();
const SVG_NS = 'http://www.w3.org/2000/svg';
const SPIN_PERIOD = { live: 1300, running: 2600 } as const;
const ENTER_MS = 520;
const LEAVE_MS = 320;
const GLIDE_MS = 650;
const GRID = 24;
const DRAG_SLOP = 4;
const FLOAT_CLEARANCE = 16;
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className?: string, text?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function svgEl<K extends keyof SVGElementTagNameMap>(
  tag: K,
  attributes: Record<string, string | number> = {},
  className?: string,
): SVGElementTagNameMap[K] {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, String(value));
  if (className) node.setAttribute('class', className);
  return node;
}

function byId<T extends HTMLElement>(id: string): T {
  const found = document.getElementById(id);
  if (!found) throw new Error(`missing element: ${id}`);
  return found as T;
}

function chipFor(
  kind: 'repo' | 'worktree',
  label: string,
  liveCount: number,
  selected: boolean,
  onPick: () => void,
  home = false,
): HTMLButtonElement {
  const classes = ['chip', kind];
  if (selected) classes.push('selected');
  if (home) classes.push('home');
  const chip = el('button', classes.join(' '));
  if (home) chip.title = 'The repo this window has open';
  chip.type = 'button';
  chip.append(document.createTextNode(label));
  if (liveCount > 0) {
    const live = el('span', 'live');
    live.append(el('span', 'beat'), document.createTextNode(String(liveCount)));
    live.title = `${liveCount} working`;
    chip.append(live);
  }
  chip.addEventListener('click', () => {
    pendingFocus = undefined;
    onPick();
  });
  return chip;
}

function fillRow(rowId: string, chipsId: string, chips: HTMLButtonElement[]): void {
  byId(chipsId).replaceChildren(...chips);
  byId(rowId).classList.toggle('hidden', chips.length === 0);
}

let lastScopeSignature = '';

function renderScope(state: ViewState): void {
  const signature = JSON.stringify([
    state.repos.map((repo) => [repo.slug, repo.label, repo.liveCount, repo.isWorkspace]),
    state.selectedRepo,
    state.worktrees.map((tree) => [tree.key, tree.label, tree.liveCount]),
    state.selectedWorktree,
  ]);
  if (signature === lastScopeSignature) return;
  lastScopeSignature = signature;

  fillRow(
    'repo-row',
    'repos',
    state.repos.map((repo) =>
      chipFor(
        'repo',
        repo.label,
        repo.liveCount,
        repo.slug === state.selectedRepo,
        () => vscode.postMessage({ type: 'selectRepo', slug: repo.slug }),
        repo.isWorkspace,
      ),
    ),
  );

  fillRow(
    'branch-row',
    'worktrees',
    state.worktrees.map((tree) =>
      chipFor('worktree', tree.label, tree.liveCount, tree.key === state.selectedWorktree, () =>
        vscode.postMessage({ type: 'selectWorktree', key: tree.key }),
      ),
    ),
  );
}

interface Viewport {
  k: number;
  tx: number;
  ty: number;
}

const view: Viewport = { k: 1, tx: 0, ty: 0 };
let lastLayout: GraphLayout = { nodes: [], edges: [], width: 0, height: 0 };
let userAdjusted = false;
let lastShape = '';
let lastScope: string | undefined;
let zoomSensitivity = 1;
let onlyThisWindow = true;
let activeOnly = true;
let pendingFocus: { id: string; expanding: boolean } | undefined;
let gliding: ReturnType<typeof setTimeout> | undefined;

interface Scene {
  svg: SVGSVGElement;
  viewport: SVGGElement;
  tetherLayer: SVGGElement;
  edgeLayer: SVGGElement;
  nodeLayer: SVGGElement;
}

let scene: Scene | undefined;

function sceneOf(): Scene {
  if (scene) return scene;
  const svg = document.getElementById('graph') as unknown as SVGSVGElement;
  svg.setAttribute('width', '100%');
  svg.setAttribute('height', '100%');
  const viewport = svgEl('g', { id: 'viewport' });
  const tetherLayer = svgEl('g', {}, 'tethers');
  const edgeLayer = svgEl('g', {}, 'edges');
  const nodeLayer = svgEl('g', {}, 'nodes');
  viewport.append(tetherLayer, edgeLayer, nodeLayer);
  svg.append(viewport);
  wireNodeLayer(nodeLayer);
  scene = { svg, viewport, tetherLayer, edgeLayer, nodeLayer };
  return scene;
}

function gridSpacing(k: number): number {
  let spacing = GRID * k;
  while (spacing < 12) spacing *= 2;
  while (spacing >= 48) spacing /= 2;
  return spacing;
}

function applyTransform(): void {
  const { viewport } = sceneOf();
  viewport.style.transform = `translate(${view.tx}px, ${view.ty}px) scale(${view.k})`;
  const canvas = byId('canvas');
  const spacing = gridSpacing(view.k);
  canvas.style.backgroundSize = `${spacing}px ${spacing}px`;
  canvas.style.backgroundPosition = `${view.tx}px ${view.ty}px`;
  byId('zoom-level').textContent = `${Math.round(view.k * 100)}%`;
}

function endGlide(): void {
  if (gliding) clearTimeout(gliding);
  gliding = undefined;
  sceneOf().viewport.classList.remove('glide');
  byId('canvas').classList.remove('glide');
}

function interruptGlide(): void {
  if (!gliding) return;
  const matrix = new DOMMatrixReadOnly(getComputedStyle(sceneOf().viewport).transform);
  view.k = matrix.a;
  view.tx = matrix.e;
  view.ty = matrix.f;
  endGlide();
  applyTransform();
}

function moveCamera(next: Viewport, glide: boolean): void {
  const changed = next.k !== view.k || next.tx !== view.tx || next.ty !== view.ty;
  if (!changed) return;
  if (glide && !reducedMotion.matches) {
    if (gliding) clearTimeout(gliding);
    sceneOf().viewport.classList.add('glide');
    byId('canvas').classList.add('glide');
    gliding = setTimeout(endGlide, GLIDE_MS + 50);
  } else {
    endGlide();
  }
  view.k = next.k;
  view.tx = next.tx;
  view.ty = next.ty;
  applyTransform();
}

function canvasSize(): { width: number; height: number } {
  const canvas = byId('canvas');
  return { width: canvas.clientWidth, height: canvas.clientHeight };
}

function floatingInset(): number {
  let bottom = 0;
  for (const id of ['toolbar', 'live-card']) {
    const float = byId(id);
    if (!float.classList.contains('gone')) bottom = Math.max(bottom, float.offsetTop + float.offsetHeight);
  }
  return Math.max(0, bottom - FLOAT_CLEARANCE);
}

function frameIn(box: Box, options: FrameOptions = {}): Viewport {
  const inset = floatingInset();
  const size = canvasSize();
  const frame = frameBox(box, { width: size.width, height: Math.max(1, size.height - inset) }, options);
  return { k: frame.k, tx: frame.tx, ty: frame.ty + inset };
}

function fitToView(glide: boolean): void {
  if (lastLayout.width <= 0 || lastLayout.height <= 0) return;
  const frame = frameIn(
    { x: 0, y: 0, width: lastLayout.width, height: lastLayout.height },
    { minScale: MIN_FIT_SCALE },
  );
  userAdjusted = false;
  moveCamera(frame, glide);
}

function applyFocus(layout: GraphLayout): boolean {
  const request = pendingFocus;
  if (!request) return false;

  const node = layout.nodes.find((entry) => entry.id === request.id);
  if (!node || node.expanded !== request.expanding) return false;

  const boxes = request.expanding ? expansionBoxes(layout, request.id) : siblingBoxes(layout, request.id);
  if (!boxes) return false;

  const frame = frameIn(boxes.row, {
    context: boxes.withParent,
    anchor: boxes.anchor,
  });
  pendingFocus = undefined;
  userAdjusted = true;
  moveCamera(frame, true);
  return true;
}

function flyTo(id: string): void {
  const node = lastLayout.nodes.find((entry) => entry.id === id);
  if (!node) return;
  const frame = frameIn({ x: node.x, y: node.y, width: NODE_WIDTH, height: NODE_HEIGHT });
  userAdjusted = true;
  moveCamera(frame, true);
  const entry = nodes.get(id);
  if (!entry || reducedMotion.matches) return;
  entry.outer.classList.remove('beacon');
  void entry.outer.getBoundingClientRect();
  entry.outer.classList.add('beacon');
  setTimeout(() => entry.outer.classList.remove('beacon'), 1600);
}

function zoomAt(factor: number, clientX: number, clientY: number, glide: boolean): void {
  interruptGlide();
  const rect = byId('canvas').getBoundingClientRect();
  const x = clientX - rect.left;
  const y = clientY - rect.top;
  const next = clampZoom(view.k * factor);
  if (next === view.k) return;
  userAdjusted = true;
  moveCamera(
    {
      k: next,
      tx: x - ((x - view.tx) / view.k) * next,
      ty: y - ((y - view.ty) / view.k) * next,
    },
    glide,
  );
}

let suppressClick = false;

function wireViewport(): void {
  const canvas = byId('canvas');
  let dragging = false;
  let originX = 0;
  let originY = 0;
  let startX = 0;
  let startY = 0;

  canvas.addEventListener('mousedown', (event) => {
    if (event.button !== 0) return;
    event.preventDefault();
    interruptGlide();
    dragging = true;
    suppressClick = false;
    startX = event.clientX;
    startY = event.clientY;
    originX = event.clientX - view.tx;
    originY = event.clientY - view.ty;
    canvas.classList.add('grabbing');
  });
  window.addEventListener('mousemove', (event) => {
    if (!dragging) return;
    if (Math.abs(event.clientX - startX) + Math.abs(event.clientY - startY) > DRAG_SLOP) suppressClick = true;
    view.tx = event.clientX - originX;
    view.ty = event.clientY - originY;
    userAdjusted = true;
    applyTransform();
  });
  window.addEventListener('mouseup', () => {
    dragging = false;
    canvas.classList.remove('grabbing');
  });
  canvas.addEventListener(
    'wheel',
    (event) => {
      event.preventDefault();
      const factor = zoomFactorFor(
        {
          deltaY: event.deltaY,
          deltaMode: event.deltaMode,
          ctrlKey: event.ctrlKey,
          pageHeight: canvas.clientHeight,
        },
        zoomSensitivity,
      );
      if (factor !== 1) zoomAt(factor, event.clientX, event.clientY, false);
    },
    { passive: false },
  );

  byId('expand-all').addEventListener('click', () => {
    pendingFocus = undefined;
    vscode.postMessage({ type: 'setAllExpanded', value: true });
  });
  byId('collapse-all').addEventListener('click', () => {
    pendingFocus = undefined;
    vscode.postMessage({ type: 'setAllExpanded', value: false });
  });
  byId('only-window').addEventListener('click', () => {
    pendingFocus = undefined;
    vscode.postMessage({ type: 'setOnlyThisWindow', value: !onlyThisWindow });
  });
  byId('active-only').addEventListener('click', () => {
    pendingFocus = undefined;
    vscode.postMessage({ type: 'setActiveOnly', value: !activeOnly });
  });
  byId('fit').addEventListener('click', () => {
    pendingFocus = undefined;
    fitToView(true);
  });
  byId('zoom-in').addEventListener('click', () => {
    const rect = byId('canvas').getBoundingClientRect();
    zoomAt(1.25, rect.left + rect.width / 2, rect.top + rect.height / 2, true);
  });
  byId('zoom-out').addEventListener('click', () => {
    const rect = byId('canvas').getBoundingClientRect();
    zoomAt(1 / 1.25, rect.left + rect.width / 2, rect.top + rect.height / 2, true);
  });
  byId('live-card').addEventListener('click', () => {
    const id = byId('live-card').dataset['id'];
    if (id) flyTo(id);
  });
}

let liveTotal = 0;
let loading = false;

function renderStatus(state: ViewState): void {
  onlyThisWindow = state.onlyThisWindow;
  byId('only-window').classList.toggle('on', state.onlyThisWindow);
  activeOnly = state.activeOnly;
  byId('active-only').classList.toggle('on', state.activeOnly);
  liveTotal = state.worktrees.reduce((total, tree) => total + tree.liveCount, 0);
  loading = state.loading;

  const status = byId('status-text');
  status.replaceChildren();

  if (state.inactiveHidden > 0) {
    const quiet = el('span', 'hidden-count', `${state.inactiveHidden} inactive`);
    quiet.title = `${state.inactiveHidden} node${plural(state.inactiveHidden)} hidden: nothing live or running in them. Turn off "active only" to show them.`;
    status.append(quiet);
  }

  if (state.staleHidden > 0) {
    const idle = el('span', 'hidden-count', `${state.staleHidden} idle`);
    idle.title = `${state.staleHidden} node${plural(state.staleHidden)} hidden: nothing in them has been active for ${state.hideIdleHours}h. Raise agentWatch.hideIdleHours, or set it to 0, to show them.`;
    status.append(idle);
  }

  if (state.removedCount > 0) {
    const hidden = el('span', 'hidden-count', `${state.removedCount} deleted`);
    hidden.title = `${state.removedCount} session${plural(state.removedCount)} hidden: the git worktree or branch it ran on no longer exists. Turn off agentWatch.hideDeletedWork to show them.`;
    status.append(hidden);
  }

  const stamp = new Date(state.updatedAtMs).toLocaleTimeString();
  const watched = el('span', 'watched', `${state.watchedCount} paths`);
  watched.title = `Updated ${stamp}. Watching ${state.watchedCount} paths for new transcript lines.`;
  status.append(watched);
  tick();
}

function tick(): void {
  const pill = byId('pulse');
  const text = byId('pulse-text');
  pill.classList.toggle('working', liveTotal > 0);
  const newest = lastActivityMs(lastLayout);
  const ago = newest === undefined ? '' : ` · ${formatAge(Date.now() - newest)} ago`;
  if (loading) text.textContent = 'Refreshing…';
  else text.textContent = `${liveTotal > 0 ? 'Working' : 'Watching'}${ago}`;
  pill.title = liveTotal > 0 ? `${liveTotal} session${plural(liveTotal)} working` : 'Nothing is working right now';

  const card = byId('live-card');
  const started = Number(card.dataset['started']);
  byId('lc-elapsed').textContent = Number.isFinite(started) && started > 0 ? formatAge(Date.now() - started) : '';
}

function plural(count: number): string {
  return count === 1 ? '' : 's';
}

function emptyText(state: ViewState): string {
  if (state.message) return state.message;
  if (state.loading) return 'Scanning…';
  if (state.repos.length === 0) {
    return 'No Claude Code sessions found. Check agentWatch.projectsDir if your transcripts live elsewhere.';
  }
  if (state.activeOnly && state.inactiveHidden > 0) {
    return `Nothing live or running here. ${state.inactiveHidden} node${plural(state.inactiveHidden)} hidden by "active only".`;
  }
  if (state.staleHidden > 0) {
    return `Nothing active here in the last ${state.hideIdleHours}h. ${state.staleHidden} node${plural(state.staleHidden)} hidden as idle.`;
  }
  if (state.worktrees.length === 0) return `No sessions in the last ${state.recentDays} days for this repo.`;
  return 'No sessions in this worktree.';
}

interface NodeParts {
  box: SVGRectElement;
  kicker: SVGTextElement;
  word: SVGTextElement;
  arc: SVGCircleElement;
  title: SVGTextElement;
  meta: SVGTextElement;
  progress: SVGGElement;
  fill: SVGRectElement;
  action: SVGGElement;
  actionPlate: SVGRectElement;
  actionText: SVGTextElement;
  open: SVGGElement;
  tip: SVGTitleElement;
  portIn: SVGCircleElement;
  portOut: SVGCircleElement;
}

interface NodeEntry {
  outer: SVGGElement;
  inner: SVGGElement;
  parts: NodeParts;
  view?: NodeView;
  x: number;
  y: number;
  leaving?: ReturnType<typeof setTimeout>;
}

interface PathEntry {
  path: SVGPathElement;
  d: string;
  className: string;
  leaving?: ReturnType<typeof setTimeout>;
}

const nodes = new Map<string, NodeEntry>();
const edges = new Map<string, PathEntry>();
const tethers = new Map<string, PathEntry>();

function createMark(): { group: SVGGElement; arc: SVGCircleElement } {
  const center = markCenter();
  const group = svgEl('g', { transform: `translate(${center.x},${center.y})` }, 'mark');
  const arc = svgEl('circle', { r: MARK_RADIUS }, 'arc');
  group.append(
    svgEl('circle', { r: MARK_RADIUS }, 'track'),
    arc,
    svgEl('circle', { r: 2.5 }, 'core'),
    svgEl('circle', { r: MARK_RADIUS }, 'disc'),
    svgEl('path', { d: 'M-3.2,0.2 L-1,2.4 L3.2,-2.2' }, 'glyph check'),
    svgEl('path', { d: 'M0,-3.4 L0,0.6 M0,3 L0,3.05' }, 'glyph bang'),
  );
  return { group, arc };
}

function createNode(id: string): NodeEntry {
  const outer = svgEl('g', { tabindex: 0, role: 'button' }, 'node');
  outer.dataset['id'] = id;
  const inner = svgEl('g', {}, 'card');

  const box = svgEl('rect', { width: NODE_WIDTH, height: NODE_HEIGHT, rx: 10 }, 'box');
  const kicker = svgEl('text', { x: PAD, y: KICKER_BASELINE }, 'kicker');
  const word = svgEl('text', { x: wordRight(), y: KICKER_BASELINE, 'text-anchor': 'end' }, 'word');
  const mark = createMark();
  const title = svgEl('text', { x: PAD, y: TITLE_BASELINE }, 'title');
  const meta = svgEl('text', { x: PAD, y: META_BASELINE }, 'meta');

  const bar = progressBox();
  const progress = svgEl('g', { transform: `translate(${bar.x},${bar.y})` }, 'progress');
  const fill = svgEl('rect', { width: bar.width, height: bar.height, rx: bar.height / 2 }, 'fill');
  progress.append(svgEl('rect', { width: bar.width, height: bar.height, rx: bar.height / 2 }, 'rail'), fill);

  const action = svgEl('g', { tabindex: 0, role: 'button' }, 'action');
  const actionPlate = svgEl('rect', { height: actionBox('').height, rx: 6 }, 'plate');
  const plateY = actionBox('').y;
  action.setAttribute('transform', `translate(${actionBox('').x},${plateY})`);
  const chevron = svgEl('path', { d: 'M-1.8,-3.2 L1.6,0 L-1.8,3.2' }, 'chev');
  const chevronGroup = svgEl('g', { transform: `translate(${chevronX()},${actionBox('').height / 2})` });
  chevronGroup.append(chevron);
  const actionText = svgEl('text', { x: actionTextX(), y: ACTION_BASELINE - plateY });
  action.append(actionPlate, chevronGroup, actionText);

  const openGeometry = openBox();
  const open = svgEl('g', { tabindex: 0, role: 'button', transform: `translate(${openGeometry.x},${openGeometry.y})` }, 'open-chat');
  open.append(
    svgEl('rect', { width: openGeometry.width, height: openGeometry.height, rx: 6 }, 'plate'),
    svgEl('path', {
      d: `M${openGeometry.width / 2 - 3.5},${openGeometry.height / 2 + 3.5} L${openGeometry.width / 2 + 3.5},${openGeometry.height / 2 - 3.5} M${openGeometry.width / 2 - 1.5},${openGeometry.height / 2 - 3.5} L${openGeometry.width / 2 + 3.5},${openGeometry.height / 2 - 3.5} L${openGeometry.width / 2 + 3.5},${openGeometry.height / 2 + 1.5}`,
    }),
  );
  const openTip = svgEl('title');
  openTip.textContent = 'Open this chat session';
  open.append(openTip);

  const portIn = svgEl('circle', { cx: 0, cy: NODE_HEIGHT / 2, r: 3.5 }, 'port');
  const portOut = svgEl('circle', { cx: NODE_WIDTH, cy: NODE_HEIGHT / 2, r: 3.5 }, 'port');
  const tip = svgEl('title');

  inner.append(box, kicker, word, mark.group, title, meta, progress, action, open, portIn, portOut, tip);
  outer.append(inner);

  return {
    outer,
    inner,
    x: Number.NaN,
    y: Number.NaN,
    parts: { box, kicker, word, arc: mark.arc, title, meta, progress, fill, action, actionPlate, actionText, open, tip, portIn, portOut },
  };
}

function show(element: SVGElement, visible: boolean): void {
  element.classList.toggle('off', !visible);
}

function place(entry: NodeEntry, x: number, y: number): void {
  if (entry.x === x && entry.y === y) return;
  entry.x = x;
  entry.y = y;
  entry.outer.style.transform = `translate(${x}px, ${y}px)`;
}

function phaseLock(arc: SVGCircleElement, status: NodeView['status']): void {
  if (status !== 'live' && status !== 'running') return;
  arc.style.animationDelay = `-${Math.round(performance.now() % SPIN_PERIOD[status])}ms`;
}

function patchNode(entry: NodeEntry, next: NodeView, animate: boolean): void {
  const previous = entry.view;
  const changed = changedKeys(previous, next);
  const parts = entry.parts;
  if (changed.size === 0) return;

  if (changed.has('status')) {
    if (previous) entry.outer.classList.remove(previous.status);
    entry.outer.classList.add(next.status);
    phaseLock(parts.arc, next.status);
    if (animate && previous && next.status === 'done' && (previous.status === 'live' || previous.status === 'running')) {
      entry.outer.classList.add('settled');
      setTimeout(() => entry.outer.classList.remove('settled'), 600);
    }
  }
  if (changed.has('kicker')) parts.kicker.textContent = next.kicker;
  if (changed.has('word')) parts.word.textContent = next.word;
  if (changed.has('title')) {
    parts.title.textContent = next.title;
    entry.outer.setAttribute('aria-label', next.title);
  }
  if (changed.has('meta')) parts.meta.textContent = next.meta;
  if (changed.has('waiting')) parts.meta.classList.toggle('waiting', next.waiting);
  if (changed.has('tooltip')) parts.tip.textContent = next.tooltip;
  if (changed.has('progress')) {
    show(parts.progress, next.progress !== undefined);
    parts.fill.style.transform = `scaleX(${next.progress ?? 0})`;
  }
  if (changed.has('action')) {
    show(parts.action, next.action !== undefined);
    if (next.action !== undefined) {
      parts.actionText.textContent = next.action;
      parts.actionPlate.setAttribute('width', String(actionBox(next.action).width));
      parts.action.setAttribute('aria-label', next.action.toLowerCase());
    }
  }
  if (changed.has('expanded')) parts.action.classList.toggle('expanded', next.expanded);
  if (changed.has('open')) show(parts.open, next.open);
  if (changed.has('portIn')) show(parts.portIn, next.portIn);
  if (changed.has('portOut')) show(parts.portOut, next.portOut);
  entry.view = next;
}

function removeLater(element: Element, onGone: () => void, instant: boolean): ReturnType<typeof setTimeout> | undefined {
  if (instant) {
    element.remove();
    onGone();
    return undefined;
  }
  return setTimeout(() => {
    element.remove();
    onGone();
  }, LEAVE_MS);
}

function reconcilePaths(
  layer: SVGGElement,
  entries: Map<string, PathEntry>,
  views: PathView[],
  origin: (view: PathView) => string,
  collapse: (id: string) => string | undefined,
  snap: boolean,
  entering: Array<() => void>,
): void {
  const diff = diffKeys(
    [...entries].filter(([, entry]) => !entry.leaving).map(([id]) => id),
    views.map((view) => view.id),
  );
  for (const view of views) {
    let entry = entries.get(view.id);
    if (entry?.leaving) {
      clearTimeout(entry.leaving);
      entry.leaving = undefined;
      entry.d = '';
      entry.path.classList.remove('leaving');
    }
    const fresh = !entry;
    if (!entry) {
      entry = { path: svgEl('path'), d: '', className: '' };
      entries.set(view.id, entry);
      layer.append(entry.path);
    }
    const path = entry.path;
    if (entry.className !== view.className) {
      entry.className = view.className;
      path.setAttribute('class', view.className);
    }
    if (entry.d === view.d) continue;
    entry.d = view.d;
    if (fresh && !snap) {
      setD(path, origin(view));
      path.classList.add('leaving');
      entering.push(() => {
        path.classList.remove('leaving');
        setD(path, view.d);
      });
    } else {
      setD(path, view.d);
    }
  }
  for (const id of diff.exit) {
    const entry = entries.get(id);
    if (!entry || entry.leaving) continue;
    entry.path.classList.add('leaving');
    const end = collapse(id);
    if (end && !snap) setD(entry.path, end);
    entry.leaving = removeLater(entry.path, () => entries.delete(id), snap);
  }
}

function setD(path: SVGPathElement, d: string): void {
  path.style.setProperty('d', `path("${d}")`);
}

function clearScene(): void {
  for (const entry of nodes.values()) {
    if (entry.leaving) clearTimeout(entry.leaving);
    entry.outer.remove();
  }
  for (const map of [edges, tethers]) {
    for (const entry of map.values()) {
      if (entry.leaving) clearTimeout(entry.leaving);
      entry.path.remove();
    }
    map.clear();
  }
  nodes.clear();
}

function settledIds(): string[] {
  return [...nodes.entries()].filter(([, entry]) => !entry.leaving).map(([id]) => id);
}

function renderGraph(state: ViewState): void {
  const { svg, edgeLayer, tetherLayer, nodeLayer } = sceneOf();
  const empty = byId('empty');
  const scopeChanged = lastScope !== undefined && state.scopeKey !== lastScope;
  lastScope = state.scopeKey;

  if (state.graph.nodes.length === 0) {
    clearScene();
    empty.classList.remove('hidden');
    empty.textContent = emptyText(state);
    lastLayout = state.graph;
    lastShape = '';
    document.body.classList.add('is-empty');
    renderLiveCard(state.graph);
    return;
  }

  empty.classList.add('hidden');
  document.body.classList.remove('is-empty');
  if (scopeChanged) clearScene();

  const first = nodes.size === 0;
  const views = graphViews(state.graph);
  const diff: KeyedDiff = diffKeys(settledIds(), views.nodes.map((node) => node.id));
  const snap = shouldSnap({ first, scopeChanged, diff, reducedMotion: reducedMotion.matches });
  const parents = parentMap(state.graph);
  const previous = new Map<string, { x: number; y: number }>();
  for (const [id, entry] of nodes) if (!entry.leaving) previous.set(id, { x: entry.x, y: entry.y });
  const target = new Map(views.nodes.map((node) => [node.id, node]));
  const entering: Array<() => void> = [];

  if (snap) svg.classList.add('still');

  for (const next of views.nodes) {
    let entry = nodes.get(next.id);
    if (entry?.leaving) {
      clearTimeout(entry.leaving);
      entry.leaving = undefined;
      entry.outer.classList.remove('leaving');
    }
    if (!entry) {
      entry = createNode(next.id);
      nodes.set(next.id, entry);
      nodeLayer.append(entry.outer);
      if (snap) {
        place(entry, next.x, next.y);
      } else {
        const origin = enterOrigin(next.id, parents, previous, next);
        place(entry, origin.x, origin.y);
        const created = entry;
        created.inner.classList.add('enter');
        setTimeout(() => created.inner.classList.remove('enter'), ENTER_MS + 100);
        entering.push(() => place(created, next.x, next.y));
      }
    } else {
      place(entry, next.x, next.y);
    }
    patchNode(entry, next, !snap);
  }

  const oldParents = parentMap(lastLayout);
  for (const id of diff.exit) {
    const entry = nodes.get(id);
    if (!entry || entry.leaving) continue;
    entry.outer.classList.add('leaving');
    const toward = enterOrigin(id, oldParents, target, { x: entry.x, y: entry.y });
    if (!snap) place(entry, toward.x, toward.y);
    entry.leaving = removeLater(entry.outer, () => nodes.delete(id), snap);
  }

  const rightPort = (id: string, positions: ReadonlyMap<string, { x: number; y: number }>): string | undefined => {
    const at = positions.get(id);
    return at ? pointPath(at.x + NODE_WIDTH, at.y + NODE_HEIGHT / 2) : undefined;
  };
  reconcilePaths(
    edgeLayer,
    edges,
    views.edges,
    (edge) => rightPort(edge.from, previous) ?? rightPort(edge.from, target) ?? edge.d,
    (id) => {
      const to = id.slice(id.indexOf('>') + 1);
      const from = oldParents.get(to);
      return from ? rightPort(from, target) : undefined;
    },
    snap,
    entering,
  );
  reconcilePaths(
    tetherLayer,
    tethers,
    views.tethers,
    (tether) => tether.d,
    () => undefined,
    snap,
    entering,
  );

  if (entering.length > 0) {
    void svg.getBoundingClientRect();
    for (const run of entering) run();
  }
  if (snap) {
    void svg.getBoundingClientRect();
    svg.classList.remove('still');
  }

  lastLayout = state.graph;
  renderLiveCard(state.graph);
  const shape = `${state.scopeKey}|${state.graph.nodes.length}|${Math.round(state.graph.width)}x${Math.round(state.graph.height)}`;
  const reshaped = shape !== lastShape;
  lastShape = shape;
  if (applyFocus(state.graph)) return;
  if (reshaped) userAdjusted = false;
  if (!userAdjusted) fitToView(!snap);
  else applyTransform();
}

function nodeAction(target: Element): void {
  if (suppressClick) return;
  const group = target.closest<SVGGElement>('.node');
  const id = group?.dataset['id'];
  if (!id) return;
  const entry = nodes.get(id);
  if (!entry || entry.leaving || !entry.view) return;
  if (target.closest('.action')) {
    pendingFocus = { id, expanding: !entry.view.expanded };
    vscode.postMessage({ type: 'toggleNode', id });
    return;
  }
  if (target.closest('.open-chat')) {
    vscode.postMessage({ type: 'openSession', id });
    return;
  }
  vscode.postMessage({ type: 'selectNode', id });
}

function wireNodeLayer(layer: SVGGElement): void {
  layer.addEventListener('click', (event) => {
    if (event.target instanceof Element) nodeAction(event.target);
  });
  layer.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    if (!(event.target instanceof Element)) return;
    event.preventDefault();
    suppressClick = false;
    nodeAction(event.target);
  });
}

function renderLiveCard(layout: GraphLayout): void {
  const card = byId('live-card');
  const focus = liveFocus(layout);
  card.classList.toggle('gone', !focus);
  if (!focus) {
    delete card.dataset['id'];
    delete card.dataset['started'];
    return;
  }
  const node: PositionedNode = focus.node;
  card.dataset['id'] = node.id;
  card.dataset['started'] = String(node.startedMs ?? 0);
  byId('lc-session').textContent = focus.session ? focus.session.label : 'session';
  byId('lc-title').textContent = node.label;
  byId('lc-tool').textContent = node.tool ?? 'thinking';
  card.title = `Fly to ${node.label}`;
  tick();
}

let following = true;
let openDetailId: string | undefined;

function atBottom(element: HTMLElement, slack = 24): boolean {
  return element.scrollHeight - element.scrollTop - element.clientHeight <= slack;
}

function scrollToLatest(): void {
  const body = byId('modal-body');
  body.scrollTop = body.scrollHeight;
  following = true;
  byId('jump').classList.add('hidden');
}

function renderDetail(detail: NodeDetail, refreshed: boolean): void {
  const body = byId('modal-body');
  const isSameNode = refreshed && openDetailId === detail.id;
  const keepScroll = isSameNode ? body.scrollTop : 0;
  if (!isSameNode) following = true;
  openDetailId = detail.id;

  byId('modal-title').textContent = detail.sublabel ? `${detail.label} — ${detail.sublabel}` : detail.label;
  byId('modal').dataset['status'] = detail.status;

  const open = new Set<number>();
  const revealed = new Set<string>();
  if (isSameNode) {
    body.querySelectorAll('details[open]').forEach((node) => {
      const index = Number((node as HTMLElement).dataset['index']);
      if (!Number.isNaN(index)) open.add(index);
    });
    body.querySelectorAll('[data-revealed="true"]').forEach((node) => {
      const key = (node as HTMLElement).dataset['panel'];
      if (key) revealed.add(key);
    });
  }

  body.replaceChildren();
  if (detail.events.length === 0) {
    body.append(el('p', 'none', 'No recorded activity for this node.'));
  }
  detail.events.forEach((event, index) => body.append(renderEvent(event, index, open, revealed)));

  byId('overlay').classList.remove('hidden');
  if (following) scrollToLatest();
  else {
    body.scrollTop = keepScroll;
    byId('jump').classList.toggle('hidden', atBottom(body));
  }
}

function closeDetail(): void {
  byId('overlay').classList.add('hidden');
  openDetailId = undefined;
  following = true;
  vscode.postMessage({ type: 'closeDetail' });
}

const SPEAKER_LABEL: Record<SpeakerRole, string> = {
  user: 'you',
  assistant: 'said',
  meta: 'context',
};

function renderEvent(
  event: AgentEvent,
  index: number,
  open: ReadonlySet<number>,
  revealed: ReadonlySet<string>,
): HTMLElement {
  const speaker: SpeakerRole = event.role ?? 'assistant';
  const classes = ['event', event.kind];
  if (event.kind === 'text') classes.push(speaker);
  if (event.isError) classes.push('err');

  const wrapper = el('div', classes.join(' '));
  const head = el('div', 'head');

  if (event.kind === 'tool') {
    head.append(el('span', 'tool', event.name ?? 'tool'));
    if (event.summary) head.append(el('span', 'summary', event.summary));
  } else if (event.kind === 'thinking') {
    head.append(el('span', 'tool', 'thought'));
    if (!event.text) head.append(el('span', 'summary muted', 'not recorded'));
  } else {
    head.append(el('span', 'tool', SPEAKER_LABEL[speaker]));
  }
  wrapper.append(head);

  const panels: { label: string; body: string; openByDefault?: boolean }[] = [];
  if (event.kind === 'tool') {
    if (event.detail) panels.push({ label: 'arguments', body: event.detail });
    if (event.result) {
      panels.push({
        label: event.isError ? 'error output' : 'output',
        body: event.result,
        openByDefault: event.name === 'advisor',
      });
    }
  } else if (event.text) {
    const conversational = event.kind === 'thinking' || speaker !== 'meta';
    panels.push({ label: 'text', body: event.text, openByDefault: conversational });
  }

  for (const panel of panels) {
    const key = `${index}:${panel.label}`;
    const details = el('details');
    details.dataset['index'] = String(index);
    details.dataset['panel'] = key;
    const summary = el('summary', undefined, `${panel.label} · ${lineCount(panel.body)}`);
    const pre = el('pre');
    details.append(summary, pre);

    const preview = panel.openByDefault === true ? previewOf(panel.body) : undefined;
    const clipped = preview?.clipped === true ? preview : undefined;
    const more = clipped ? el('button', 'more') : undefined;
    let expanded = revealed.has(key);

    const paint = (): void => {
      pre.textContent = clipped && !expanded ? clipped.head : panel.body;
      if (!clipped || !more) return;
      more.textContent = expanded ? 'Show less' : moreLabel(clipped);
      details.dataset['revealed'] = expanded ? 'true' : 'false';
    };

    let filled = false;
    const fill = (): void => {
      if (filled) return;
      filled = true;
      paint();
    };

    if (more) {
      more.addEventListener('click', () => {
        expanded = !expanded;
        paint();
      });
      details.append(more);
    }

    details.open = open.has(index) || panel.openByDefault === true;
    if (details.open) fill();
    details.addEventListener('toggle', fill);

    wrapper.append(details);
  }
  return wrapper;
}

function lineCount(body: string): string {
  const lines = body.split('\n').length;
  return lines === 1 ? `${body.length} chars` : `${lines} lines`;
}

function wire(): void {
  sceneOf();
  wireViewport();
  byId('modal-close').addEventListener('click', () => closeDetail());
  byId('overlay').addEventListener('click', (event) => {
    if (event.target === byId('overlay')) closeDetail();
  });
  window.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !byId('overlay').classList.contains('hidden')) closeDetail();
  });
  byId('jump').addEventListener('click', () => scrollToLatest());
  byId('modal-body').addEventListener('scroll', () => {
    const body = byId('modal-body');
    following = atBottom(body);
    byId('jump').classList.toggle('hidden', following);
  });
  setInterval(tick, 1000);

  window.addEventListener('message', (event: MessageEvent<HostMessage>) => {
    const message = event.data;
    try {
      if (message.type === 'state') {
        zoomSensitivity = message.state.zoomSensitivity;
        renderScope(message.state);
        renderGraph(message.state);
        renderStatus(message.state);
      } else if (message.type === 'detail') {
        renderDetail(message.detail, message.refreshed);
      } else if (message.type === 'detailClosed') {
        byId('overlay').classList.add('hidden');
        openDetailId = undefined;
      }
    } catch (error) {
      const text = document.getElementById('status-text');
      if (text) text.textContent = `render failed: ${error instanceof Error ? error.message : String(error)}`;
      throw error;
    }
  });

  vscode.postMessage({ type: 'ready' });
}

wire();
