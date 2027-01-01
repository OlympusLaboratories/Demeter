import * as vscode from 'vscode';
import type { HostMessage, NodeDetail, ViewMessage } from './protocol';
import type { Store } from './store';
import { PathWatcher, debounce } from './watch';
import { isInAnyFolder } from './workspacePaths';

const VIEW_TYPE = 'agentWatch.graph';
const OPEN_SESSION_COMMAND = 'claude-vscode.editor.open';

export class AgentWatchPanel {
  private static current: AgentWatchPanel | undefined;

  static readonly viewType = VIEW_TYPE;

  static restore(
    context: vscode.ExtensionContext,
    store: Store,
    panel: vscode.WebviewPanel,
    preferredPath?: string,
  ): AgentWatchPanel {
    AgentWatchPanel.current?.dispose();
    panel.webview.options = {
      enableScripts: true,
      localResourceRoots: [vscode.Uri.joinPath(context.extensionUri, 'dist')],
    };
    AgentWatchPanel.current = new AgentWatchPanel(context, panel, store, preferredPath);
    return AgentWatchPanel.current;
  }

  static show(context: vscode.ExtensionContext, store: Store, preferredPath?: string): AgentWatchPanel {
    if (AgentWatchPanel.current) {
      const existing = AgentWatchPanel.current;
      existing.panel.reveal(existing.panel.viewColumn, false);
      void existing.refresh(preferredPath);
      return existing;
    }

    const panel = vscode.window.createWebviewPanel(
      VIEW_TYPE,
      'Agent Watch',
      vscode.ViewColumn.Active,
      {
        enableScripts: true,
        retainContextWhenHidden: true,
        localResourceRoots: [vscode.Uri.joinPath(context.extensionUri, 'dist')],
      },
    );

    AgentWatchPanel.current = new AgentWatchPanel(context, panel, store, preferredPath);
    return AgentWatchPanel.current;
  }

  private disposables: vscode.Disposable[] = [];
  private watcher: PathWatcher | undefined;
  private heartbeat: ReturnType<typeof setInterval> | undefined;
  private pending = debounce(() => undefined, 0);
  private refreshing = false;
  private queued = false;
  private disposed = false;
  private openNodeId: string | undefined;
  private openDetailRevision: string | undefined;

  private constructor(
    private readonly context: vscode.ExtensionContext,
    private readonly panel: vscode.WebviewPanel,
    private readonly store: Store,
    private preferredPath: string | undefined,
  ) {
    this.store.resetWorktree();
    this.panel.iconPath = {
      light: vscode.Uri.joinPath(context.extensionUri, 'media', 'graph-light.svg'),
      dark: vscode.Uri.joinPath(context.extensionUri, 'media', 'graph-dark.svg'),
    };
    this.panel.webview.html = this.html();
    this.watcher = new PathWatcher(() => this.pending.call(), { pollMs: store.pollMs() });
    this.pending = debounce(() => {
      void this.reload();
    }, 300);
    this.panel.onDidDispose(() => this.dispose(), undefined, this.disposables);
    this.panel.onDidChangeViewState(
      () => this.syncWatcherToVisibility(),
      undefined,
      this.disposables,
    );
    this.panel.webview.onDidReceiveMessage(
      (message: ViewMessage) => {
        void this.handle(message);
      },
      undefined,
      this.disposables,
    );
  }

  private startHeartbeat(): void {
    if (this.heartbeat || this.disposed) return;
    this.heartbeat = setInterval(() => this.tick(), this.store.pollMs());
    if (typeof this.heartbeat === 'object' && 'unref' in this.heartbeat) this.heartbeat.unref();
  }

  private tick(): void {
    if (this.refreshing || this.disposed) return;
    void this.reload();
  }

  private stopHeartbeat(): void {
    if (this.heartbeat) clearInterval(this.heartbeat);
    this.heartbeat = undefined;
  }

  private syncWatcherToVisibility(): void {
    if (!this.watcher) return;
    if (this.panel.visible) {
      if (!this.watcher.started) {
        this.watcher.start();
        this.startHeartbeat();
        void this.reload();
      }
      return;
    }
    this.watcher.stop();
    this.stopHeartbeat();
  }

  async refresh(preferredPath?: string): Promise<void> {
    if (this.disposed) return;
    if (preferredPath) this.preferredPath = preferredPath;
    this.store.invalidateGit();
    this.postState(true);
    await this.reload();
  }

  private async reload(): Promise<void> {
    if (this.disposed) return;
    if (this.refreshing) {
      this.queued = true;
      return;
    }
    this.refreshing = true;
    try {
      do {
        this.queued = false;
        if (this.disposed) return;
        await this.store.discover(this.preferredPath);
        await this.store.loadSelected();
        await this.watcher?.setTargets(this.store.watchTargets());
        if (this.disposed) return;
        if (this.panel.visible) {
          this.watcher?.start();
          this.startHeartbeat();
        } else {
          this.watcher?.stop();
          this.stopHeartbeat();
        }
        this.postState(this.queued);
      } while (this.queued);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      this.postState(false, message);
    } finally {
      this.refreshing = false;
    }
  }

  private async handle(message: ViewMessage): Promise<void> {
    switch (message.type) {
      case 'ready':
      case 'refresh':
        await this.refresh();
        return;
      case 'selectRepo':
        this.store.selectRepo(message.slug);
        this.openNodeId = undefined;
        this.openDetailRevision = undefined;
        this.postState(true);
        await this.reload();
        return;
      case 'selectWorktree':
        this.store.selectWorktree(message.key);
        this.openNodeId = undefined;
        this.openDetailRevision = undefined;
        this.postState(false);
        return;
      case 'selectNode': {
        const detail = this.store.detail(message.id);
        if (!detail) return;
        this.openNodeId = message.id;
        this.openDetailRevision = detailRevision(detail);
        this.post({ type: 'detail', detail, refreshed: false });
        return;
      }
      case 'closeDetail':
        this.openNodeId = undefined;
        this.openDetailRevision = undefined;
        return;
      case 'toggleNode':
        this.store.toggleNode(message.id);
        this.postState(false);
        return;
      case 'openSession':
        await this.openSession(message.id);
        return;
      case 'setAllExpanded':
        this.store.setAllExpanded(message.value);
        this.postState(false);
        return;
      case 'setActiveOnly':
        this.store.setActiveOnly(message.value);
        this.postState(false);
        return;
      case 'setOnlyThisWindow':
        this.store.setOnlyThisWindow(message.value);
        this.postState(true);
        await this.reload();
        return;
    }
  }

  private async openSession(id: string): Promise<void> {
    const target = this.store.sessionTarget(id);
    if (!target) return;

    const available = await vscode.commands.getCommands(true);
    if (!available.includes(OPEN_SESSION_COMMAND)) {
      void vscode.window.showWarningMessage(
        `Cannot open the chat: the Claude Code extension did not register ${OPEN_SESSION_COMMAND}. Check that it is installed and enabled.`,
      );
      return;
    }

    const folders = (vscode.workspace.workspaceFolders ?? []).map((folder) => folder.uri.fsPath);
    if (!isInAnyFolder(folders, target.cwd)) {
      const open = 'Open Folder in New Window';
      const where = target.cwd
        ? `That session ran in ${target.cwd}, outside this window.`
        : 'That session never recorded a working directory, so there is no way to tell which repo it belongs to.';
      const choice = await vscode.window.showWarningMessage(
        `${where} Resuming it here would attach it to this workspace instead.`,
        ...(target.cwd ? [open] : []),
      );
      if (choice === open && target.cwd) {
        await vscode.commands.executeCommand('vscode.openFolder', vscode.Uri.file(target.cwd), {
          forceNewWindow: true,
        });
      }
      return;
    }

    try {
      await vscode.commands.executeCommand(
        OPEN_SESSION_COMMAND,
        target.sessionId,
        undefined,
        vscode.ViewColumn.Beside,
      );
    } catch (error) {
      void vscode.window.showErrorMessage(
        `Cannot open the chat: ${OPEN_SESSION_COMMAND} failed: ${error instanceof Error ? error.message : String(error)}`,
      );
    }
  }

  private post(message: HostMessage): void {
    if (this.disposed) return;
    void this.panel.webview.postMessage(message);
  }

  private postState(loading: boolean, message?: string): void {
    this.post({ type: 'state', state: this.store.view(loading, message) });
    if (loading || !this.openNodeId) return;
    const detail = this.store.detail(this.openNodeId);
    if (!detail) {
      this.openNodeId = undefined;
      this.openDetailRevision = undefined;
      this.post({ type: 'detailClosed' });
      return;
    }
    const revision = detailRevision(detail);
    if (revision === this.openDetailRevision) return;
    this.openDetailRevision = revision;
    this.post({ type: 'detail', detail, refreshed: true });
  }

  private html(): string {
    const webview = this.panel.webview;
    const script = webview.asWebviewUri(vscode.Uri.joinPath(this.context.extensionUri, 'dist', 'webview.js'));
    const nonce = createNonce();
    return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${webview.cspSource} 'unsafe-inline'; script-src 'nonce-${nonce}';">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Agent Watch</title>
<style>${styles()}</style>
</head>
<body>
<header id="scope">
  <div class="scope-row" id="repo-row"><span class="caption">repo</span><div class="chips" id="repos"></div></div>
  <div class="scope-row" id="branch-row"><span class="caption">branch</span><div class="chips" id="worktrees"></div></div>
  <div class="row status" id="status">
    <span class="pill" id="pulse"><span class="halo"></span><span id="pulse-text">Watching</span></span>
    <span id="status-text"></span>
    <span class="spacer"></span>
    <button class="chip" id="only-window" type="button" title="Show only sessions that ran in the repo this window has open">this repo</button>
    <button class="chip" id="active-only" type="button" title="Show only live or running sessions and agents, and the path to them — everything else is hidden, failures included">active only</button>
    <button class="chip" id="expand-all" type="button" title="Expand every branch">expand all</button>
    <button class="chip" id="collapse-all" type="button" title="Collapse every branch, leaving one card per session">collapse all</button>
  </div>
</header>
<main>
  <div id="canvas"><svg id="graph" xmlns="http://www.w3.org/2000/svg"></svg></div>
  <div id="toolbar" class="float" role="toolbar" aria-label="Zoom">
    <button id="zoom-out" type="button" title="Zoom out" aria-label="Zoom out"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 8h8"/></svg></button>
    <span id="zoom-level">100%</span>
    <button id="zoom-in" type="button" title="Zoom in" aria-label="Zoom in"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 8h8M8 4v8"/></svg></button>
    <span class="divider"></span>
    <button id="fit" type="button" title="Fit the whole graph in view">Fit</button>
  </div>
  <button id="live-card" class="float gone" type="button">
    <span class="lc-head">
      <svg class="lc-mark" viewBox="-10 -10 20 20" aria-hidden="true"><circle class="track" r="7"/><circle class="arc" r="7"/><circle class="core" r="2.5"/></svg>
      <span id="lc-session"></span>
      <span id="lc-elapsed"></span>
    </span>
    <span id="lc-title"></span>
    <span id="lc-tool"></span>
  </button>
  <div id="hints" class="float" aria-hidden="true">
    <span><kbd>click</kbd>details</span>
    <span><kbd>drag</kbd>pan</span>
    <span><kbd>scroll</kbd>zoom</span>
  </div>
  <div id="empty" class="hidden"></div>
</main>
<div id="overlay" class="hidden">
  <section id="modal">
    <header>
      <h2 id="modal-title"></h2>
      <button id="modal-close" type="button">Close</button>
    </header>
    <div id="modal-body"></div>
    <button id="jump" class="hidden" type="button">↓ Jump to latest</button>
  </section>
</div>
<script nonce="${nonce}" src="${script.toString()}"></script>
</body>
</html>`;
  }

  private dispose(): void {
    this.disposed = true;
    AgentWatchPanel.current = undefined;
    this.pending.cancel();
    this.stopHeartbeat();
    this.watcher?.dispose();
    this.watcher = undefined;
    this.panel.dispose();
    for (const disposable of this.disposables) disposable.dispose();
    this.disposables = [];
  }
}

function detailRevision(detail: NodeDetail): string {
  let chars = 0;
  for (const event of detail.events) {
    chars += (event.text?.length ?? 0) + (event.result?.length ?? 0) + (event.detail?.length ?? 0);
  }
  return `${detail.id}|${detail.status}|${detail.events.length}|${chars}`;
}

function createNonce(): string {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
  let value = '';
  for (let index = 0; index < 32; index += 1) {
    value += alphabet.charAt(Math.floor(Math.random() * alphabet.length));
  }
  return value;
}

function styles(): string {
  return `
:root {
  color-scheme: light dark;
  --aw-live: var(--vscode-charts-orange, #d18616);
  --aw-run: var(--vscode-charts-blue);
  --aw-done: var(--vscode-charts-green);
  --aw-err: var(--vscode-errorForeground);
  --aw-fg: var(--vscode-foreground);
  --aw-dim: var(--vscode-descriptionForeground);
  --aw-bg: var(--vscode-editor-background);
  --aw-card: var(--vscode-editorWidget-background);
  --aw-line: var(--vscode-editorWidget-border, var(--vscode-panel-border));
  --aw-hover: var(--vscode-toolbar-hoverBackground);
  --aw-mono: var(--vscode-editor-font-family, ui-monospace, monospace);
  --aw-live-text: color-mix(in srgb, var(--aw-live) 55%, var(--aw-fg));
  --aw-run-text: color-mix(in srgb, var(--aw-run) 55%, var(--aw-fg));
  --aw-done-text: color-mix(in srgb, var(--aw-done) 55%, var(--aw-fg));
  --aw-err-text: color-mix(in srgb, var(--aw-err) 55%, var(--aw-fg));
  --aw-dim-strong: color-mix(in srgb, var(--aw-dim) 70%, var(--aw-fg));
  --aw-grid: color-mix(in srgb, var(--aw-fg) 16%, transparent);
  --aw-ease: cubic-bezier(0.32, 0.72, 0, 1);
  --aw-ease-out: cubic-bezier(0.23, 1, 0.32, 1);
}
body { margin: 0; font-family: var(--vscode-font-family); font-size: var(--vscode-font-size); color: var(--aw-fg); background: var(--aw-bg); height: 100vh; display: flex; flex-direction: column; }
::selection { background: var(--vscode-editor-selectionBackground); }
button { font: inherit; }
:focus-visible { outline: 1px solid var(--vscode-focusBorder); outline-offset: 2px; }
header#scope { padding: 10px 14px 8px; border-bottom: 1px solid var(--aw-line); display: flex; flex-direction: column; gap: 7px; }
.row { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
.scope-row { display: grid; grid-template-columns: 3.6em 1fr; gap: 8px; align-items: start; }
.scope-row.hidden { display: none; }
.scope-row + .scope-row:not(.hidden) { border-top: 1px solid var(--aw-line); padding-top: 7px; }
.scope-row .caption { font-family: var(--aw-mono); font-size: 0.72em; color: var(--aw-dim); text-align: right; padding-top: 5px; user-select: none; }
.scope-row .chips { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; min-width: 0; }
.chip { display: inline-flex; align-items: center; gap: 6px; border: 1px solid var(--aw-line); background: transparent; color: var(--aw-fg); border-radius: 999px; padding: 2px 10px; cursor: pointer; font-size: 0.85em; line-height: 1.5; transition: background-color 250ms var(--aw-ease-out), border-color 250ms var(--aw-ease-out), color 250ms var(--aw-ease-out); }
.chip:hover { background: var(--aw-hover); }
.chip.selected, .row.status .chip.on { background: var(--vscode-button-background); color: var(--vscode-button-foreground); border-color: transparent; }
.chip .live { display: inline-flex; align-items: center; gap: 4px; font-family: var(--aw-mono); font-size: 0.9em; font-variant-numeric: tabular-nums; color: var(--aw-live-text); }
.chip.selected .live { color: inherit; }
.chip .beat { width: 6px; height: 6px; border-radius: 50%; background: var(--aw-live); box-shadow: 0 0 0 2px color-mix(in srgb, var(--aw-live) 25%, transparent); }
.chip.repo { border-radius: 6px; font-weight: 600; }
.chip.repo.home::before { content: ''; display: inline-block; width: 5px; height: 5px; border-radius: 50%; background: var(--vscode-focusBorder); }
.chip.repo.home.selected::before { background: var(--vscode-button-foreground); }
.chip.worktree { border-radius: 999px; }
.row.status { color: var(--aw-dim); font-size: 0.8em; gap: 10px; }
.row.status .spacer { flex: 1; }
.row.status #status-text { display: flex; gap: 10px; align-items: center; font-variant-numeric: tabular-nums; }
.row.status .hidden-count, .row.status .watched { color: var(--aw-dim); border-bottom: 1px dotted currentColor; cursor: help; }
.pill { display: inline-flex; align-items: center; gap: 8px; padding: 2px 10px 2px 9px; border: 1px solid var(--aw-line); border-radius: 999px; color: var(--aw-fg); font-variant-numeric: tabular-nums; transition: border-color 700ms var(--aw-ease); }
.pill .halo { width: 7px; height: 7px; border-radius: 50%; background: var(--aw-dim); box-shadow: 0 0 0 3px color-mix(in srgb, var(--aw-dim) 22%, transparent); transition: background-color 700ms var(--aw-ease), box-shadow 700ms var(--aw-ease); }
.pill.working { border-color: color-mix(in srgb, var(--aw-live) 50%, var(--aw-line)); }
.pill.working .halo { background: var(--aw-live); box-shadow: 0 0 0 3px color-mix(in srgb, var(--aw-live) 28%, transparent); }
main { flex: 1; position: relative; overflow: hidden; }
#canvas { position: absolute; inset: 0; overflow: hidden; cursor: grab; user-select: none; -webkit-user-select: none; background-image: radial-gradient(circle at 1px 1px, var(--aw-grid) 1px, transparent 1.5px); }
#canvas.grabbing { cursor: grabbing; }
#canvas.glide { transition: background-position 650ms var(--aw-ease), background-size 650ms var(--aw-ease); }
svg { display: block; }
#viewport { transform-origin: 0 0; }
#viewport.glide { transition: transform 650ms var(--aw-ease); }
.float { position: absolute; z-index: 2; background: color-mix(in srgb, var(--aw-card) 94%, transparent); border: 1px solid var(--aw-line); border-radius: 10px; box-shadow: 0 6px 20px -8px var(--vscode-widget-shadow, transparent); backdrop-filter: blur(8px); transition: opacity 300ms var(--aw-ease-out), transform 300ms var(--aw-ease-out), visibility 0s; }
.float.gone { opacity: 0; transform: translateY(-6px); pointer-events: none; visibility: hidden; transition: opacity 250ms var(--aw-ease-out), transform 250ms var(--aw-ease-out), visibility 0s 250ms; }
body.is-empty #hints, body.is-empty #toolbar { opacity: 0; pointer-events: none; }
#toolbar { top: 12px; left: 12px; display: flex; align-items: center; gap: 2px; padding: 3px; }
#toolbar button { height: 26px; min-width: 26px; display: inline-flex; align-items: center; justify-content: center; border: none; border-radius: 7px; background: transparent; color: var(--aw-fg); cursor: pointer; padding: 0 6px; transition: background-color 200ms var(--aw-ease-out); }
#toolbar button:hover { background: var(--aw-hover); }
#toolbar svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; }
#toolbar #fit { padding: 0 10px; font-size: 0.85em; }
#zoom-level { min-width: 44px; text-align: center; font-family: var(--aw-mono); font-size: 0.78em; color: var(--aw-dim); font-variant-numeric: tabular-nums; }
#toolbar .divider { width: 1px; height: 16px; background: var(--aw-line); margin: 0 4px; }
#live-card { top: 12px; right: 12px; width: min(300px, calc(100% - 220px)); display: grid; gap: 3px; padding: 10px 12px 11px; text-align: left; color: var(--aw-fg); cursor: pointer; border-color: color-mix(in srgb, var(--aw-live) 55%, var(--aw-line)); }
#live-card:hover { background: color-mix(in srgb, var(--aw-live) 6%, var(--aw-card)); }
#live-card .lc-head { display: flex; align-items: center; gap: 8px; font-size: 0.78em; color: var(--aw-dim); min-width: 0; }
#live-card .lc-mark { width: 16px; height: 16px; flex: none; color: var(--aw-live); overflow: visible; }
#lc-session { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#lc-elapsed { font-family: var(--aw-mono); font-variant-numeric: tabular-nums; color: var(--aw-live-text); }
#lc-title { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#lc-tool { font-family: var(--aw-mono); font-size: 0.8em; color: var(--aw-dim); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#hints { left: 12px; bottom: 12px; display: flex; gap: 12px; padding: 5px 10px; font-size: 0.76em; color: var(--aw-dim); pointer-events: none; }
#hints span { display: inline-flex; align-items: center; gap: 5px; }
#hints kbd { font-family: var(--aw-mono); font-size: 0.95em; padding: 0 5px; border: 1px solid var(--aw-line); border-radius: 4px; background: var(--aw-bg); color: var(--aw-fg); }
.node { cursor: pointer; transition: transform 520ms var(--aw-ease-out); outline: none; }
#graph.still .node, #graph.still path, #graph.still .fill { transition: none !important; }
.node .card { transform-box: fill-box; transform-origin: left center; transition: opacity 280ms var(--aw-ease-out); }
.node .card.enter { animation: reveal 520ms var(--aw-ease-out) both; }
.node.leaving { pointer-events: none; }
.node.leaving .card { opacity: 0; }
.node .box { fill: var(--aw-card); stroke: var(--aw-line); stroke-width: 1; transition: fill 700ms var(--aw-ease), stroke 700ms var(--aw-ease), stroke-width 700ms var(--aw-ease); }
.node:hover .box { fill: color-mix(in srgb, var(--aw-fg) 5%, var(--aw-card)); }
.node:focus-visible .box { stroke: var(--vscode-focusBorder); stroke-width: 2; }
.node.live .box { stroke: var(--aw-live); stroke-width: 1.5; fill: color-mix(in srgb, var(--aw-live) 8%, var(--aw-card)); }
.node.running .box { stroke: color-mix(in srgb, var(--aw-run) 70%, var(--aw-line)); }
.node.error .box { stroke: var(--aw-err); stroke-width: 1.5; }
.node.beacon .box { animation: beacon 1500ms var(--aw-ease-out); }
.node text { pointer-events: none; }
.node .kicker { font-family: var(--aw-mono); font-size: 10px; fill: var(--aw-dim); }
.node .word { font-family: var(--aw-mono); font-size: 10px; font-weight: 600; fill: var(--aw-dim); }
.node.live .word { fill: var(--aw-live-text); }
.node.running .word { fill: var(--aw-run-text); }
.node.done .word { fill: var(--aw-done-text); }
.node.error .word { fill: var(--aw-err-text); }
.node.live .kicker, .node.live .meta { fill: var(--aw-dim-strong); }
.node .title { font-size: 13px; font-weight: 600; fill: var(--aw-fg); }
.node .meta { font-size: 11px; fill: var(--aw-dim); font-variant-numeric: tabular-nums; }
.node .meta.waiting { fill: var(--aw-run-text); }
.node .mark { color: var(--aw-dim); }
.node.live .mark { color: var(--aw-live); }
.node.running .mark { color: var(--aw-run); }
.node.done .mark { color: var(--aw-done); }
.node.error .mark { color: var(--aw-err); }
.mark .track, .lc-mark .track { fill: none; stroke: currentColor; stroke-opacity: 0.22; stroke-width: 2; }
.mark .arc, .lc-mark .arc { fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-dasharray: 12 32; transform-box: fill-box; transform-origin: center; animation: spin 1300ms linear infinite; }
.mark .core, .lc-mark .core { fill: currentColor; }
.mark .disc { fill: currentColor; }
.mark .glyph { fill: none; stroke: var(--aw-card); stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
.mark .arc, .mark .disc, .mark .glyph { display: none; }
.node.live .mark .arc, .node.running .mark .arc { display: inline; }
.node.running .mark .arc { animation-duration: 2600ms; }
.node.done .mark .disc, .node.error .mark .disc { display: inline; }
.node.done .mark .track, .node.done .mark .core, .node.error .mark .track, .node.error .mark .core { display: none; }
.node.done .mark .check, .node.error .mark .bang { display: inline; }
.node.settled .mark .disc, .node.settled .mark .check { animation: pop 320ms var(--aw-ease-out); transform-box: fill-box; transform-origin: center; }
.node .progress .rail { fill: color-mix(in srgb, var(--aw-fg) 12%, transparent); }
.node .progress .fill { fill: var(--aw-done); transform-box: fill-box; transform-origin: left center; transition: transform 700ms var(--aw-ease); }
.node .action, .node .open-chat { cursor: pointer; color: var(--aw-dim); outline: none; }
.node .action .plate, .node .open-chat .plate { fill: transparent; transition: fill 200ms var(--aw-ease-out); }
.node .action:hover .plate, .node .open-chat:hover .plate { fill: var(--aw-hover); }
.node .action:focus-visible .plate, .node .open-chat:focus-visible .plate { stroke: var(--vscode-focusBorder); }
.node .action:hover, .node .open-chat:hover { color: var(--aw-fg); }
.node .action text { font-family: var(--aw-mono); font-size: 10px; font-weight: 500; fill: currentColor; }
.node .action .chev { fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; transition: transform 300ms var(--aw-ease-out); transform-box: fill-box; transform-origin: center; }
.node .action.expanded .chev { transform: rotate(90deg); }
.node .open-chat path { fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
.node .port { fill: var(--aw-bg); stroke: var(--aw-line); stroke-width: 1; }
.node.live .port { stroke: var(--aw-live); }
.node .off { display: none; }
path.edge { fill: none; stroke: var(--aw-line); stroke-width: 1; vector-effect: non-scaling-stroke; transition: d 520ms var(--aw-ease-out), opacity 280ms var(--aw-ease-out), stroke 700ms var(--aw-ease); }
path.edge.live { stroke: var(--aw-live); stroke-width: 1.5; stroke-dasharray: 5 8; animation: travel 1800ms linear infinite; }
path.edge.running { stroke: var(--aw-run); stroke-width: 1.5; }
path.tether { fill: none; stroke: var(--aw-dim); stroke-opacity: 0.7; stroke-width: 2; stroke-dasharray: 0 5; stroke-linecap: round; vector-effect: non-scaling-stroke; transition: d 520ms var(--aw-ease-out), opacity 280ms var(--aw-ease-out); }
path.leaving { opacity: 0; }
@keyframes spin { to { transform: rotate(360deg); } }
@keyframes travel { to { stroke-dashoffset: -26; } }
@keyframes reveal { from { opacity: 0; transform: scale(0.94); } }
@keyframes pop { from { transform: scale(0.4); opacity: 0; } }
@keyframes beacon { 0%, 35% { stroke-width: 4; } }
@keyframes fade { from { opacity: 0; } }
@keyframes rise { from { opacity: 0; transform: translateY(10px) scale(0.985); } }
#empty { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: var(--aw-dim); text-align: center; padding: 24px; pointer-events: none; }
.hidden { display: none !important; }
#overlay { position: absolute; inset: 0; background: color-mix(in srgb, var(--aw-bg) 55%, transparent); backdrop-filter: blur(3px); display: flex; align-items: center; justify-content: center; z-index: 10; animation: fade 200ms var(--aw-ease-out); }
#modal { background: var(--aw-card); border: 1px solid var(--aw-line); border-radius: 12px; width: min(820px, 92vw); max-height: 82vh; display: flex; flex-direction: column; position: relative; box-shadow: 0 18px 48px -12px var(--vscode-widget-shadow, transparent); animation: rise 320ms var(--aw-ease-out); }
#modal[data-status="live"] { border-color: color-mix(in srgb, var(--aw-live) 55%, var(--aw-line)); }
#jump { position: absolute; bottom: 14px; left: 50%; transform: translateX(-50%); background: var(--vscode-button-background); color: var(--vscode-button-foreground); border: none; padding: 5px 12px; border-radius: 999px; cursor: pointer; box-shadow: 0 4px 12px -4px var(--vscode-widget-shadow, transparent); }
#modal header { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 12px 16px; border-bottom: 1px solid var(--aw-line); }
#modal h2 { margin: 0; font-size: 1em; font-weight: 600; }
#modal button { background: var(--vscode-button-secondaryBackground); color: var(--vscode-button-secondaryForeground); border: none; padding: 4px 10px; border-radius: 6px; cursor: pointer; }
#modal-body { overflow: auto; padding: 8px 16px 14px; }
#modal-body .none { color: var(--aw-dim); }
#modal-body details { margin-top: 4px; }
#modal-body summary { cursor: pointer; color: var(--vscode-textLink-foreground); font-size: 0.85em; }
#modal-body details[open] summary { margin-bottom: 4px; }
.event { border-bottom: 1px solid var(--aw-line); padding: 8px 0; }
.event:last-child { border-bottom: none; }
.event .head { display: flex; gap: 8px; align-items: baseline; }
.event .tool { font-family: var(--aw-mono); font-size: 0.85em; font-weight: 600; }
.event .summary { color: var(--aw-dim); overflow-wrap: anywhere; }
.event .summary.muted { opacity: 0.7; font-style: italic; }
.event pre { background: var(--vscode-textCodeBlock-background); padding: 8px 10px; border-radius: 6px; overflow-x: auto; margin: 4px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; font-family: var(--aw-mono); font-size: 0.9em; }
.event.thinking .summary { font-style: italic; }
.event.user { background: color-mix(in srgb, var(--vscode-textLink-foreground) 7%, transparent); border: 1px solid color-mix(in srgb, var(--vscode-textLink-foreground) 22%, transparent); border-radius: 8px; padding: 8px 10px; margin: 6px 0; }
.event.user .tool { color: var(--vscode-textLink-foreground); }
.event.meta .tool { color: var(--aw-dim); font-weight: 500; }
.event button.more { margin-top: 4px; background: transparent; border: 1px solid var(--aw-line); color: var(--vscode-textLink-foreground); border-radius: 6px; padding: 1px 8px; cursor: pointer; font-size: 0.85em; font-family: inherit; }
.event button.more:hover { background: var(--aw-hover); }
.event.err .tool { color: var(--aw-err); }
body.vscode-high-contrast .node .box, body.vscode-high-contrast-light .node .box { fill: var(--aw-bg); stroke: var(--vscode-contrastBorder, var(--aw-line)); }
body.vscode-high-contrast .node.live .box, body.vscode-high-contrast-light .node.live .box { stroke: var(--vscode-contrastActiveBorder, var(--aw-live)); stroke-width: 2; }
body.vscode-high-contrast .float, body.vscode-high-contrast-light .float { background: var(--aw-bg); border-color: var(--vscode-contrastBorder, var(--aw-line)); backdrop-filter: none; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { transition: none !important; animation: none !important; }
}
`;
}
