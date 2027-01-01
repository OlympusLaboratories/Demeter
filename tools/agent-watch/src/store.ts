import { realpathSync } from 'node:fs';
import * as path from 'node:path';
import { type CodexRun, activityBySession, findCodexRuns } from './codex';
import type { AgentNode } from './model';
import { type ProjectDir, type SessionFile, scanProjects, withinDays } from './discovery';
import { type LoadedSession, loadSession, newestCwd, peekProjectPath } from './loader';
import { slugForPath } from './paths';
import { type Place, placeByRepo } from './placement';
import {
  type RepoState,
  type WorktreeGroup,
  GitFacts,
  byName,
  defaultGroup,
  groupByWorktree,
  isWorking,
  removalReasonFor,
} from './repos';
import { DEFAULT_AUTO_COLLAPSE, layoutForest, spawnedChildren } from './graphLayout';
import { TranscriptCache } from './tail';
import type { NodeDetail, RepoSummary, ViewState, WorktreeSummary } from './protocol';
import { FirstChildrenWatch } from './firstChildren';
import { pruneInactive } from './activeOnly';
import { pruneStale } from './staleness';
import { isInWindow, isWithin } from './workspacePaths';

export interface StoreSettings {
  projectsDir: string;
  liveWindowSeconds: number;
  recentDays: number;
  maxSessionsPerRepo: number;
  pollSeconds: number;
  statusBarPriority: number;
  initialDepth: number;
  zoomSensitivity: number;
  hideDeletedWork: boolean;
  hideIdleHours: number;
  workspaceFolders: string[];
}

interface RepoEntry {
  project: ProjectDir;
  label: string;
  path?: string;
}

export class Store {
  private repos: RepoEntry[] = [];
  private codexRuns: CodexRun[] = [];
  private groups: WorktreeGroup[] = [];
  private nodesById: Map<string, AgentNode> = new Map();
  private selectedRepo?: string;
  private loadedRepo?: string;
  private selectedWorktree?: string;
  private worktreePicked = false;
  private repoPicked = false;
  private readonly work = new Map<string, { size: number; end: number; cwd?: string; branch?: string }>();
  private readonly cache = new TranscriptCache();
  private targets: string[] = [];
  private overrides = new Map<string, boolean>();
  private renderedExpansion = new Map<string, boolean>();
  private removedCount = 0;
  private readonly git = new GitFacts();
  private readonly firstChildren = new FirstChildrenWatch();
  private workspaceSlug?: string;
  private workspaceFor?: string;
  private emptyRepos = new Map<string, string>();
  private readonly rechecked = new Set<string>();
  private readonly quietSince = new Map<string, number>();
  private onlyThisWindow = true;
  private activeOnly = true;

  constructor(private settings: StoreSettings) {}

  updateSettings(settings: StoreSettings): void {
    this.settings = settings;
  }

  invalidateGit(): void {
    this.git.invalidate();
    for (const seen of this.work.values()) Object.assign(seen, { size: -1, end: 0 });
  }

  async discover(preferredPath?: string, hold = false): Promise<void> {
    const nowMs = Date.now();
    this.codexRuns = await findCodexRuns(
      path.join(path.dirname(this.settings.projectsDir), 'review-runs'),
      nowMs - this.settings.recentDays * 86_400_000,
    );
    const projects = await scanProjects(this.settings.projectsDir, activityBySession(this.codexRuns));
    const recent = projects.filter((project) =>
      withinDays(project.newestMtimeMs, this.settings.recentDays, nowMs),
    );
    const chosen = recent.length > 0 ? recent : projects.slice(0, 1);

    const repos: RepoEntry[] = [];
    const hiding = this.hidingOtherWindows();
    for (const { project, path: resolved } of await this.placesFor(chosen, nowMs)) {
      if (this.settings.hideDeletedWork && !(await this.isListable(resolved))) continue;
      if (hiding && !(await this.inThisWindow(resolved))) continue;
      repos.push({ project, label: labelFor(resolved, project.slug), path: resolved });
    }
    this.repos = repos;

    this.workspaceFor = preferredPath ?? this.workspaceFor;
    this.workspaceSlug = await this.matchRepo(this.workspaceFor);

    this.settleRepo(hold);
  }

  private async placesFor(projects: ProjectDir[], nowMs: number): Promise<Place[]> {
    const found: Place[] = [];
    for (const project of projects) {
      const resolved = await peekProjectPath(project);
      const exists = resolved !== undefined && (await this.git.isInsideWorkTree(resolved));
      found.push({ project, path: resolved, root: exists ? await this.repoOf(resolved) : undefined });
    }
    return placeByRepo(found, async (session) =>
      withinDays(session.mtimeMs, this.settings.recentDays, nowMs)
        ? this.repoOf(await this.workCwdOf(session))
        : undefined,
    );
  }

  private async workCwdOf(session: SessionFile): Promise<string | undefined> {
    const { transcriptPath, size } = session;
    const seen = this.work.get(transcriptPath);
    if (seen?.size === size) return seen.cwd;
    const known = seen && seen.size < size ? seen : { end: 0, cwd: undefined, branch: undefined };
    const inRepo = async (dir: string): Promise<boolean> => (await this.repoOf(dir)) !== undefined;
    const found = await newestCwd(session, known.end, inRepo);
    const { cwd, branch } = found.cwd ? found : known;
    this.work.set(transcriptPath, { size, end: found.end, cwd, branch });
    return cwd;
  }

  private async repoOf(dir: string | undefined): Promise<string | undefined> {
    if (!dir) return undefined;
    return (await this.git.repoRootFor(dir)) ?? this.git.repoRootFor(dir.replace(/\/\.claude\/worktrees\/.*$/, ''));
  }

  private async isListable(dir: string | undefined): Promise<boolean> {
    if (!dir) return false;
    return this.settings.workspaceFolders.includes(dir) || this.git.isInsideWorkTree(dir);
  }

  private placeKey({ transcriptPath }: Pick<SessionFile, 'transcriptPath'>): string {
    const { cwd, branch } = this.work.get(transcriptPath) ?? {};
    return `${transcriptPath} ${cwd} ${branch}`;
  }

  private contentsOf({ project }: RepoEntry): string {
    return project.sessions.map((session) => this.placeKey(session)).sort().join('\n');
  }

  private isKnownEmpty(repo: RepoEntry): boolean {
    const found = this.emptyRepos.get(repo.project.slug);
    return found !== undefined && found === this.contentsOf(repo);
  }

  private settleRepo(hold: boolean): void {
    const current = this.repos.find((repo) => repo.project.slug === this.selectedRepo);
    if (!current) this.repoPicked = false;
    const settled = hold || this.repoPicked || this.workspaceSlug || !this.activeOnly;
    if (current && (settled || this.liveCountOf(current) > 0)) return;
    const working = this.repos.find((repo) => this.liveCountOf(repo) > 0 && !this.isKnownEmpty(repo))?.project.slug;
    const next = current ? working : (this.workspaceSlug ?? working ?? this.repos[0]?.project.slug);
    if (current && !next) return;
    this.selectedRepo = next;
    this.selectedWorktree = undefined;
  }

  private liveCountOf({ project }: RepoEntry): number {
    if (project.slug === this.loadedRepo) return this.groups.reduce((total, group) => total + group.liveCount, 0);
    const liveCutoff = this.liveCutoffMs();
    return project.sessions.filter(
      (session) => session.activityMs >= Math.max(liveCutoff, this.quietSince.get(this.placeKey(session)) ?? 0),
    ).length;
  }

  private liveCutoffMs(): number {
    return Date.now() - this.settings.liveWindowSeconds * 1000;
  }

  private async matchRepo(preferredPath?: string): Promise<string | undefined> {
    if (!preferredPath) return undefined;
    const repoRoot = await this.git.repoRootFor(preferredPath);
    const holdsRepos = this.repos.some(({ path: dir }) => dir && dir !== preferredPath && isWithin(preferredPath, dir));
    if (!repoRoot && holdsRepos) return undefined;
    const own = this.repos
      .filter((repo) => repo.path && isWithin(preferredPath, repo.path))
      .sort((left, right) => (right.path?.length ?? 0) - (left.path?.length ?? 0))[0];
    if (own) return own.project.slug;
    const root = repoRoot ?? preferredPath;
    let best: RepoEntry | undefined;
    for (const repo of this.repos) {
      if (!repo.path) continue;
      if (repo.path === root || repo.path.startsWith(`${root}/`) || root.startsWith(`${repo.path}/`)) {
        if (!best || (repo.path.length > (best.path?.length ?? 0))) best = repo;
      }
    }
    return best?.project.slug;
  }

  async loadSelected(attempt = 0): Promise<void> {
    const repo = this.repos.find((entry) => entry.project.slug === this.selectedRepo);
    if (!repo) {
      this.groups = [];
      this.loadedRepo = undefined;
      this.nodesById.clear();
      this.removedCount = 0;
      return;
    }

    const nowMs = Date.now();
    const sessions: LoadedSession[] = [];
    const candidates = repo.project.sessions
      .filter((session) => withinDays(session.mtimeMs, this.settings.recentDays, nowMs))
      .slice(0, this.settings.maxSessionsPerRepo);

    for (const session of candidates) {
      const loaded = await loadSession(session, {
        liveWindowSeconds: this.settings.liveWindowSeconds,
        nowMs,
        cache: this.cache,
        codexRuns: this.codexRuns,
      });
      const { cwd = loaded.tree.startedIn, branch } = this.work.get(session.transcriptPath) ?? {};
      sessions.push({ ...loaded, cwd, branch });
    }

    let state = await this.repoState(repo.path);
    const liveCutoff = this.liveCutoffMs();
    const doubtful = sessions
      .filter((session) => session.mtimeMs >= liveCutoff && removalReasonFor(session, state))
      .map(({ sessionId, cwd, branch }) => `${sessionId} ${cwd} ${branch}`)
      .filter((key) => !this.rechecked.has(key));
    if (repo.path && doubtful.length > 0) {
      for (const key of doubtful) this.rechecked.add(key);
      this.git.forgetLists(repo.path);
      state = await this.repoState(repo.path);
    }
    const roots = state.knownRoots;
    const kept: LoadedSession[] = [];
    for (const session of sessions) {
      if (!(await this.isCleanedUp(session, state))) kept.push(session);
    }
    const live = this.hidingOtherWindows() ? await this.inWindowOnly(kept) : kept;
    for (const session of sessions) {
      const shown = live.includes(session);
      if (shown && isWorking(session, this.idleCutoffMs())) this.quietSince.delete(this.placeKey(session));
      else this.quietSince.set(this.placeKey(session), shown ? nowMs : Infinity);
    }
    if (this.selectedRepo !== repo.project.slug) return;
    const groups = groupByWorktree(live, roots, roots[0], this.idleCutoffMs());
    const nodesById = new Map<string, AgentNode>();
    for (const group of groups) {
      for (const session of group.sessions) index(session.tree, nodesById);
    }

    if (groups.length > 0) this.emptyRepos.delete(repo.project.slug);
    else {
      this.emptyRepos.set(repo.project.slug, this.contentsOf(repo));
      const next = this.repos.find(
        (entry) => entry.project.slug !== repo.project.slug && !this.isKnownEmpty(entry),
      );
      if (next && attempt < this.repos.length) {
        this.selectedRepo = next.project.slug;
        this.selectedWorktree = undefined;
        this.overrides.clear();
        this.firstChildren.clear();
        await this.loadSelected(attempt + 1);
        return;
      }
    }

    this.removedCount = sessions.length - kept.length;
    this.groups = groups;
    this.loadedRepo = repo.project.slug;
    this.nodesById = nodesById;
    this.targets = [repo.project.dir, ...live.flatMap((entry) => entry.watchPaths)];

    this.settleWorktree();

    const onScreen = new Map<string, AgentNode>();
    const shown = this.groups.find((group) => group.key === this.selectedWorktree);
    for (const session of shown?.sessions ?? []) index(session.tree, onScreen);

    const arrivals = this.firstChildren.claim(
      [...onScreen.values()].map((node) => ({ id: node.id, childCount: spawnedChildren(node).length })),
    );
    for (const id of arrivals) {
      const node = onScreen.get(id);
      if (!node || spawnedChildren(node).length > DEFAULT_AUTO_COLLAPSE) continue;
      if (!this.overrides.has(id)) this.overrides.set(id, true);
    }
  }

  private async repoState(dir: string | undefined): Promise<RepoState> {
    return {
      knownRoots: dir ? await this.git.worktreeRoots(dir) : [],
      branches: dir && this.settings.hideDeletedWork ? await this.git.branchNames(dir) : new Set(),
    };
  }

  private async isCleanedUp(session: LoadedSession, state: RepoState): Promise<boolean> {
    if (!this.settings.hideDeletedWork) return false;
    const reason = removalReasonFor(session, state);
    if (reason !== 'branch' || !session.cwd || !session.branch) return reason !== undefined;
    return !(await this.git.branchNames(session.cwd)).has(session.branch);
  }

  private settleWorktree(): void {
    const current = this.groups.find((group) => group.key === this.selectedWorktree);
    if (!current) this.worktreePicked = false;
    if (!this.worktreePicked && (this.activeOnly || !current)) {
      this.selectedWorktree = defaultGroup(this.groups, current)?.key;
    }
  }

  watchTargets(): string[] {
    return this.targets;
  }

  pollMs(): number {
    return Math.max(1, this.settings.pollSeconds) * 1000;
  }

  selectRepo(slug: string): void {
    this.repoPicked = true;
    if (this.selectedRepo === slug) return;
    this.emptyRepos.delete(slug);
    this.selectedRepo = slug;
    this.selectedWorktree = undefined;
    this.overrides.clear();
    this.firstChildren.clear();
    this.cache.clear();
  }

  selectWorktree(key: string): void {
    this.selectedWorktree = key;
    this.worktreePicked = true;
  }

  resetWorktree(): void {
    this.selectedWorktree = undefined;
    this.repoPicked = false;
  }

  private idleCutoffMs(): number | undefined {
    const hours = this.settings.hideIdleHours;
    return hours > 0 ? Date.now() - hours * 3_600_000 : undefined;
  }

  private hidingOtherWindows(): boolean {
    return this.onlyThisWindow && this.settings.workspaceFolders.length > 0;
  }

  private inThisWindow(dir: string | undefined): Promise<boolean> {
    return isInWindow(this.settings.workspaceFolders, dir, (path) => this.git.repoRootFor(path));
  }

  private async inWindowOnly(sessions: LoadedSession[]): Promise<LoadedSession[]> {
    const verdicts = new Map<string | undefined, Promise<boolean>>();
    for (const { cwd } of sessions) {
      if (!verdicts.has(cwd)) verdicts.set(cwd, this.inThisWindow(cwd));
    }
    const resolved = new Map(
      await Promise.all([...verdicts].map(async ([cwd, verdict]) => [cwd, await verdict] as const)),
    );
    return sessions.filter((session) => resolved.get(session.cwd));
  }

  setOnlyThisWindow(value: boolean): void {
    if (this.onlyThisWindow === value) return;
    this.onlyThisWindow = value;
    this.emptyRepos.clear();
    this.selectedWorktree = undefined;
  }

  setActiveOnly(value: boolean): void {
    this.activeOnly = value;
    if (this.loadedRepo === this.selectedRepo) this.settleWorktree();
  }

  setAllExpanded(value: boolean): void {
    for (const node of this.nodesById.values()) {
      if (node.children.length > 0) this.overrides.set(node.id, value);
    }
  }

  toggleNode(id: string): boolean {
    const node = this.nodesById.get(id);
    if (!node || node.children.length === 0) return false;
    const current = this.renderedExpansion.get(id) ?? false;
    this.overrides.set(id, !current);
    return !current;
  }

  scopeKey(): string {
    return `${this.selectedRepo ?? ''}::${this.selectedWorktree ?? ''}`;
  }

  sessionTarget(id: string, folders: string[]): { sessionId: string; dir?: string; opensHere: boolean } | undefined {
    const session = this.groups.flatMap((group) => group.sessions).find(({ tree }) => tree.id === id);
    if (!session) return undefined;
    const { sessionId, transcriptPath } = session;
    const dir = session.tree.startedIn;
    const opensHere = folders.some(
      (folder) => dir && (folder === dir || (isWithin(folder, dir) && this.holdsTranscript(folder, transcriptPath))),
    );
    return { sessionId, dir, opensHere };
  }

  private holdsTranscript(folder: string, transcriptPath: string): boolean {
    try {
      const own = realpathSync(path.join(this.settings.projectsDir, slugForPath(folder)));
      return own === realpathSync(path.dirname(transcriptPath));
    } catch {
      return false;
    }
  }

  detail(id: string): NodeDetail | undefined {
    const node = this.nodesById.get(id);
    if (!node) return undefined;
    return {
      id: node.id,
      kind: node.kind,
      status: node.status,
      label: node.label,
      sublabel: node.sublabel,
      events: node.events,
    };
  }

  view(loading: boolean, message?: string): ViewState {
    const repos: RepoSummary[] = this.repos
      .filter((entry) => entry.project.slug === this.selectedRepo || !this.isKnownEmpty(entry))
      .map((entry) => ({
        slug: entry.project.slug,
        label: entry.label,
        isWorkspace: entry.project.slug === this.workspaceSlug,
        liveCount: this.liveCountOf(entry),
        sessionCount: entry.project.sessions.length,
      }))
      .sort(
        (left, right) =>
          Number(right.liveCount > 0) - Number(left.liveCount > 0) ||
          byName(left.label, right.label) ||
          left.slug.localeCompare(right.slug, 'en'),
      );

    const worktrees: WorktreeSummary[] = this.groups.map((group) => ({
      key: group.key,
      label: group.label,
      liveCount: group.liveCount,
      sessionCount: group.sessions.length,
    }));

    const active = this.groups.find((group) => group.key === this.selectedWorktree);
    const trees = (active?.sessions ?? []).map((session) => session.tree);
    const fresh = this.idleCutoffMs();
    const recent = fresh === undefined ? { roots: trees, hidden: 0 } : pruneStale(trees, fresh);
    const shown = this.activeOnly ? pruneInactive(recent.roots) : { roots: recent.roots, hidden: 0 };
    const graph = layoutForest(shown.roots, {
      overrides: this.overrides,
      initialDepth: this.settings.initialDepth,
    });
    this.renderedExpansion = new Map(graph.nodes.map((node) => [node.id, node.expanded]));

    return {
      loading,
      repos,
      selectedRepo: this.selectedRepo,
      worktrees,
      selectedWorktree: this.selectedWorktree,
      graph,
      message,
      watchedCount: this.targets.length,
      updatedAtMs: Date.now(),
      recentDays: this.settings.recentDays,
      onlyThisWindow: this.onlyThisWindow,
      activeOnly: this.activeOnly,
      inactiveHidden: shown.hidden,
      staleHidden: recent.hidden,
      hideIdleHours: this.settings.hideIdleHours,
      scopeKey: this.scopeKey(),
      zoomSensitivity: this.settings.zoomSensitivity,
      removedCount: this.removedCount,
    };
  }
}

function labelFor(resolvedPath: string | undefined, slug: string): string {
  if (resolvedPath) {
    const parts = resolvedPath.split('/').filter((part) => part.length > 0);
    return parts[parts.length - 1] ?? slug;
  }
  return slug.replace(/^-/, '').split('-').pop() ?? slug;
}

function index(node: AgentNode, into: Map<string, AgentNode>): void {
  into.set(node.id, node);
  for (const child of node.children) index(child, into);
}
