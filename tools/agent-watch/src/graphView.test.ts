import { describe, expect, it } from 'vitest';
import { NODE_HEIGHT, NODE_WIDTH, type GraphLayout, type PositionedNode } from './graphLayout';
import {
  MIN_BEND,
  SNAP_THRESHOLD,
  TETHER_INSET,
  changedKeys,
  diffKeys,
  edgePath,
  enterOrigin,
  graphViews,
  lastActivityMs,
  liveFocus,
  nodeView,
  shouldSnap,
} from './graphView';

function positioned(id: string, x: number, y: number, extra: Partial<PositionedNode> = {}): PositionedNode {
  return {
    id,
    kind: 'agent',
    status: 'done',
    label: id,
    eventCount: 3,
    childCount: 0,
    x,
    y,
    hiddenChildren: 0,
    expanded: true,
    totalChildren: 0,
    finishedChildren: 0,
    ...extra,
  };
}

function layoutOf(nodes: PositionedNode[], links: Array<[string, string]>): GraphLayout {
  const byId = new Map(nodes.map((node) => [node.id, node]));
  return {
    nodes,
    edges: links.map(([from, to]) => {
      const parent = byId.get(from)!;
      const child = byId.get(to)!;
      return {
        from,
        to,
        fromX: parent.x + NODE_WIDTH,
        fromY: parent.y + NODE_HEIGHT / 2,
        toX: child.x,
        toY: child.y + NODE_HEIGHT / 2,
        toStatus: child.status,
      };
    }),
    width: 0,
    height: 0,
  };
}

const swarm = layoutOf(
  [
    positioned('session', 0, 100, { kind: 'session', status: 'live', totalChildren: 3, finishedChildren: 1, activityMs: 10 }),
    positioned('a', 324, 0, { status: 'done', activityMs: 5 }),
    positioned('b', 324, 112, { status: 'live', activityMs: 30, tool: 'Bash npm test' }),
    positioned('c', 324, 224, { status: 'live', activityMs: 20 }),
  ],
  [
    ['session', 'a'],
    ['session', 'b'],
    ['session', 'c'],
  ],
);

describe('a node card', () => {
  it('reports the share of children that finished, and nothing for a leaf', () => {
    const views = graphViews(swarm);
    expect(views.nodes.find((view) => view.id === 'session')?.progress).toBeCloseTo(1 / 3);
    expect(views.nodes.find((view) => view.id === 'a')?.progress).toBeUndefined();
  });

  it('offers the children action only on a node that has children', () => {
    const views = graphViews(swarm);
    expect(views.nodes.find((view) => view.id === 'session')?.action).toBe('HIDE CHILDREN · 3');
    expect(views.nodes.find((view) => view.id === 'a')?.action).toBeUndefined();
  });

  it('draws an incoming port only where an edge arrives', () => {
    const views = graphViews(swarm);
    expect(views.nodes.find((view) => view.id === 'session')?.portIn).toBe(false);
    expect(views.nodes.find((view) => view.id === 'b')?.portIn).toBe(true);
  });

  it('puts the wait in the meta line', () => {
    const view = nodeView(positioned('w', 0, 0, { status: 'running', waiting: 'waiting on Bash · 4m' }), false);
    expect(view.meta).toBe('waiting on Bash · 4m');
    expect(view.waiting).toBe(true);
    expect(view.word).toBe('WAITING');
  });
});

describe('a heartbeat that changes nothing', () => {
  it('produces identical views, so the webview writes nothing', () => {
    const first = graphViews(swarm);
    const second = graphViews(structuredClone(swarm));
    first.nodes.forEach((view, index) => {
      expect(changedKeys(view, second.nodes[index]!).size).toBe(0);
    });
    expect(second.edges).toEqual(first.edges);
    expect(second.tethers).toEqual(first.tethers);
  });

  it('reports only the field that moved when one node changes status', () => {
    const before = nodeView(positioned('n', 0, 0, { status: 'live' }), true);
    const after = nodeView(positioned('n', 0, 0, { status: 'done' }), true);
    expect([...changedKeys(before, after)].sort()).toEqual(['status', 'tooltip', 'word']);
  });
});

describe('diffKeys', () => {
  it('keeps a node that only moved, rather than replacing it', () => {
    const diff = diffKeys(['a', 'b'], ['b', 'a', 'c']);
    expect(diff.stay).toEqual(['b', 'a']);
    expect(diff.enter).toEqual(['c']);
    expect(diff.exit).toEqual([]);
  });

  it('names what left', () => {
    expect(diffKeys(['a', 'b', 'c'], ['a']).exit).toEqual(['b', 'c']);
  });
});

describe('shouldSnap', () => {
  const quiet = { enter: [], stay: ['a'], exit: [] };

  it('animates an ordinary update', () => {
    expect(shouldSnap({ first: false, scopeChanged: false, diff: quiet, reducedMotion: false })).toBe(false);
  });

  it('snaps on the first paint, a scope change, reduced motion and a flood', () => {
    expect(shouldSnap({ first: true, scopeChanged: false, diff: quiet, reducedMotion: false })).toBe(true);
    expect(shouldSnap({ first: false, scopeChanged: true, diff: quiet, reducedMotion: false })).toBe(true);
    expect(shouldSnap({ first: false, scopeChanged: false, diff: quiet, reducedMotion: true })).toBe(true);
    const flood = { enter: Array.from({ length: SNAP_THRESHOLD + 1 }, (_u, i) => `n${i}`), stay: [], exit: [] };
    expect(shouldSnap({ first: false, scopeChanged: false, diff: flood, reducedMotion: false })).toBe(true);
  });
});

describe('enterOrigin', () => {
  it('starts a new child where its parent was', () => {
    const parents = new Map([['child', 'parent']]);
    const previous = new Map([['parent', { x: 10, y: 20 }]]);
    expect(enterOrigin('child', parents, previous, { x: 99, y: 99 })).toEqual({ x: 10, y: 20 });
  });

  it('walks up to the nearest ancestor that was on screen', () => {
    const parents = new Map([
      ['grandchild', 'child'],
      ['child', 'parent'],
    ]);
    const previous = new Map([['parent', { x: 1, y: 2 }]]);
    expect(enterOrigin('grandchild', parents, previous, { x: 99, y: 99 })).toEqual({ x: 1, y: 2 });
  });

  it('falls back to the node itself when nothing above it was shown', () => {
    expect(enterOrigin('root', new Map(), new Map(), { x: 5, y: 6 })).toEqual({ x: 5, y: 6 });
  });
});

describe('edges and tethers', () => {
  it('bends at least MIN_BEND even across a short gap', () => {
    expect(edgePath(0, 0, 40, 10)).toBe(`M0,0 C${MIN_BEND},0 ${40 - MIN_BEND},10 40,10`);
    expect(edgePath(0, 0, 200, 10)).toBe('M0,0 C100,0 100,10 200,10');
  });

  it('keys an edge by both ends, so it survives a re-layout', () => {
    expect(graphViews(swarm).edges.map((edge) => edge.id)).toEqual(['session>a', 'session>b', 'session>c']);
  });

  it('runs a rail just left of the ports of an expanded row, and draws nothing for a single child', () => {
    const [tether] = graphViews(swarm).tethers;
    expect(tether?.d).toBe(`M${324 - TETHER_INSET},${NODE_HEIGHT / 2} L${324 - TETHER_INSET},${224 + NODE_HEIGHT / 2}`);
    const lone = layoutOf([positioned('p', 0, 0), positioned('q', 324, 0)], [['p', 'q']]);
    expect(graphViews(lone).tethers).toEqual([]);
  });
});

describe('the live card', () => {
  it('follows the most recently active live node and names its session', () => {
    const focus = liveFocus(swarm);
    expect(focus?.node.id).toBe('b');
    expect(focus?.session?.id).toBe('session');
  });

  it('is absent when nothing is live', () => {
    const quiet = layoutOf([positioned('done', 0, 0)], []);
    expect(liveFocus(quiet)).toBeUndefined();
  });

  it('reads the newest activity across the graph for the header', () => {
    expect(lastActivityMs(swarm)).toBe(30);
    expect(lastActivityMs(layoutOf([], []))).toBeUndefined();
  });
});
