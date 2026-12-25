import * as vscode from 'vscode';
import { AuthManager, CredentialMode, ResolvedToken } from './auth';
import { UsageCache, UsageSnapshot, defaultCacheDir } from './cache';
import { logOutOfClaudeCode, openChatInLockedGroup, openSessionHistory } from './chat';
import { readAdvisorModel, readSelectedModel } from './claudeModel';
import { CreditsClient, withCredits } from './credits';
import {
  AgeMode,
  BAR_STYLES,
  BarStyle,
  LabelStyle,
  Meter,
  MeterGroup,
  RenderOptions,
  Severity,
  advisorBarShown,
  creditsPaying,
  formatAge,
  formatRemaining,
  formatResetClock,
  freshness,
  matchesModel,
  meterSeverity,
  meterSlot,
  meterText,
  meterValue,
  renderBar,
} from './format';
import { Logger } from './log';
import { clockInterval } from './pacing';
import { Outcome, Pace, Reason, SharedReading } from './reading';
import { fetchUsage } from './usage';

const GROUP_ORDER: MeterGroup[] = ['spend', 'session', 'weekly', 'scoped'];
const NEW_CHAT_TOOLTIP = 'New Claude Code chat — opens a session tab in its own locked editor group';
const SESSION_HISTORY_TOOLTIP =
  'Claude Code session history — opens the list of past sessions without starting a new one';

interface Settings {
  enabled: boolean;
  pace: Pace;
  credentials: CredentialMode;
  show: MeterGroup[];
  newChatButton: boolean;
  newChatIcon: string;
  historyButton: boolean;
  historyIcon: string;
  alignment: vscode.StatusBarAlignment;
  priority: number;
  age: AgeMode;
  render: RenderOptions;
}

function readSettings(): Settings {
  const config = vscode.workspace.getConfiguration('claudeUsage');
  const show = config.get<string[]>('show', ['session', 'weekly']);
  return {
    enabled: config.get<boolean>('enabled', true),
    pace: {
      activeMs: Math.max(15, config.get<number>('pollSeconds', 60)) * 1000,
      idleMs: Math.max(15, config.get<number>('idlePollSeconds', 600)) * 1000,
      steadyAfter: Math.max(1, config.get<number>('steadyAfter', 2)),
    },
    credentials: config.get<CredentialMode>('credentials', 'auto'),
    show: GROUP_ORDER.filter((group) => show.includes(group)),
    newChatButton: config.get<boolean>('newChatButton', true),
    newChatIcon: config.get<string>('newChatIcon', 'comment-discussion'),
    historyButton: config.get<boolean>('historyButton', true),
    historyIcon: config.get<string>('historyIcon', 'archive'),
    alignment:
      config.get<string>('alignment', 'right') === 'left'
        ? vscode.StatusBarAlignment.Left
        : vscode.StatusBarAlignment.Right,
    priority: config.get<number>('priority', 100),
    age: config.get<AgeMode>('age', 'always'),
    render: {
      labelStyle: config.get<LabelStyle>('labelStyle', 'long'),
      barWidth: config.get<number>('barWidth', 6),
      barStyle: config.get<BarStyle>('barStyle', 'dots'),
      showReset: config.get<boolean>('showReset', true),
      warnAtPercent: config.get<number>('warnAtPercent', 75),
      criticalAtPercent: config.get<number>('criticalAtPercent', 90),
    },
  };
}

function severityBackground(severity: Severity): vscode.ThemeColor | undefined {
  if (severity === 'critical') {
    return new vscode.ThemeColor('statusBarItem.errorBackground');
  }
  if (severity === 'warning') {
    return new vscode.ThemeColor('statusBarItem.warningBackground');
  }
  return undefined;
}

function named(meter: Meter): Meter {
  const name = meter.group === 'spend' ? 'credit' : meter.shortLabel;
  return { ...meter, label: `Claude ${name}`, shortLabel: `Cl ${meter.shortLabel}` };
}

export class UsageController {
  private readonly items = new Map<string, vscode.StatusBarItem>();
  private readonly noticeItem: vscode.StatusBarItem;
  private readonly freshnessItem: vscode.StatusBarItem;
  private newChatItem: vscode.StatusBarItem | undefined;
  private historyItem: vscode.StatusBarItem | undefined;
  private settings = readSettings();
  private readonly reading: SharedReading;
  private timer: NodeJS.Timeout | undefined;
  private clock: NodeJS.Timeout | undefined;
  private stylePreview: BarStyle | undefined;
  private clockMs = 0;
  private cacheWatch: { dispose(): void } | undefined;
  private selectedModel: string | undefined;
  private advisorModel: string | undefined;
  private readonly credits = new CreditsClient();

  constructor(
    private readonly auth: AuthManager,
    private readonly logger: Logger,
    private readonly cache: UsageCache,
  ) {
    this.reading = new SharedReading(
      cache,
      { read: () => this.readUsage(), refuse: (login) => auth.refuse(login) },
      (message) => logger.info(message),
      this.settings.pace,
    );
    this.noticeItem = vscode.window.createStatusBarItem(this.settings.alignment, this.settings.priority);
    this.freshnessItem = vscode.window.createStatusBarItem(this.settings.alignment, this.settings.priority - 50);
    this.freshnessItem.command = 'claudeUsage.refresh';
  }

  start(): void {
    this.applySettings();
    this.cacheWatch = this.cache.watch(() => void this.followOtherWindow());
    void this.poll('startup');
  }

  applySettings(): void {
    const next = readSettings();
    const alignmentChanged = next.alignment !== this.settings.alignment || next.priority !== this.settings.priority;
    this.settings = next;
    this.reading.pace = next.pace;
    if (alignmentChanged) {
      this.disposeItems();
      this.newChatItem?.dispose();
      this.newChatItem = undefined;
      this.historyItem?.dispose();
      this.historyItem = undefined;
    }
    this.render();
    this.schedule();
  }

  private schedule(): void {
    if (this.timer) {
      clearTimeout(this.timer);
      this.timer = undefined;
    }
    if (!this.settings.enabled) {
      if (this.clock) {
        clearInterval(this.clock);
        this.clock = undefined;
        this.clockMs = 0;
      }
      return;
    }
    this.timer = setTimeout(() => void this.poll('timer'), this.reading.nextDelay());
    this.startClock();
  }

  private startClock(): void {
    const wanted = clockInterval(this.reading.resetTimes, Date.now());
    if (this.clock !== undefined && wanted === this.clockMs) {
      return;
    }
    if (this.clock) {
      clearInterval(this.clock);
    }
    this.clockMs = wanted;
    this.clock = setInterval(() => this.tick(), wanted);
  }

  private tick(): void {
    this.render();
    if (clockInterval(this.reading.resetTimes, Date.now()) !== this.clockMs) {
      this.startClock();
    }
  }

  async refreshNow(): Promise<void> {
    await this.poll('manual');
  }

  async loginChanged(): Promise<void> {
    await this.poll('manual', Date.now());
  }

  async forgetReading(): Promise<void> {
    await this.reading.forget();
    this.render();
  }

  onFocusChanged(focused: boolean): void {
    if (focused && this.settings.enabled) {
      void this.poll('focus');
    }
  }

  private async poll(reason: Reason, loginChangedAt = 0): Promise<void> {
    if (!this.settings.enabled) {
      return;
    }
    if (reason === 'timer' && !vscode.window.state.focused) {
      this.schedule();
      return;
    }
    try {
      [this.selectedModel, this.advisorModel] = await Promise.all([readSelectedModel(), readAdvisorModel()]);
      await this.reading.refresh(reason, loginChangedAt);
    } finally {
      this.render();
      this.schedule();
    }
  }

  private async readUsage(): Promise<Outcome> {
    const token = await this.auth.resolve(this.settings.credentials);
    const signIn = this.settings.credentials !== 'claudeCode';
    if (token === undefined) {
      const notice = signIn
        ? 'Sign in to show Claude usage.'
        : 'No usable Claude Code login found. Open Claude Code and sign in there.';
      this.logger.info(notice);
      return { kind: 'missing', notice, signIn, asked: false };
    }
    const { source } = token;
    const result = await fetchUsage(token.accessToken);
    if (result.ok) {
      const snapshot = await this.withBalance(result.snapshot, token);
      const values = snapshot.meters.map((meter) => `${meter.label} ${meterValue(meter)}`).join(', ');
      this.logger.info(`Usage refreshed via ${source}: ${values}`);
      return { kind: 'read', snapshot, source };
    }
    this.logger.info(`Usage request failed (${result.kind}): ${result.message}`);
    if (result.kind === 'unauthorized') {
      await this.auth.reject(source, token.accessToken);
      const notice =
        source === 'claudeCode'
          ? 'The Claude Code token was rejected. It refreshes the next time you use Claude Code.'
          : 'The browser login expired. Sign in again.';
      return { kind: 'refused', notice, signIn, source, login: source === 'claudeCode' ? token.expiresAt : undefined };
    }
    if (result.kind === 'rateLimited') {
      return { kind: 'failed', notice: 'Rate limited; backing off.', source, retryAfterMs: result.retryAfterMs };
    }
    return { kind: 'failed', notice: result.message, source };
  }

  private async withBalance(snapshot: UsageSnapshot, token: ResolvedToken): Promise<UsageSnapshot> {
    if (!snapshot.meters.some((meter) => meter.group === 'spend')) {
      return snapshot;
    }
    const balance = await this.credits.fetch(token.accessToken, token.source === 'claudeCode');
    if (typeof balance === 'string') {
      this.logger.info(`Credit balance unavailable (${balance}); showing the amount spent.`);
      return snapshot;
    }
    return withCredits(snapshot, balance);
  }

  private async followOtherWindow(): Promise<void> {
    if (await this.reading.follow()) {
      this.render();
    }
  }

  private renderOptions(): RenderOptions {
    return this.stylePreview === undefined
      ? this.settings.render
      : { ...this.settings.render, barStyle: this.stylePreview };
  }

  previewBarStyle(style: BarStyle | undefined): void {
    this.stylePreview = style;
    this.render();
  }

  sampleMeterPercent(): number {
    return this.reading.snapshot?.meters.find((meter) => meter.group !== 'spend')?.percent ?? 35;
  }

  private visibleMeters(): Meter[] {
    if (this.reading.snapshot === undefined) {
      return [];
    }
    const meters = this.reading.snapshot.meters;
    const paying = creditsPaying(meters, this.selectedModel);
    return meters.filter(
      (meter) =>
        this.settings.show.includes(meter.group) ||
        matchesModel(meter, this.selectedModel) ||
        advisorBarShown(meter, this.advisorModel) ||
        (meter.group === 'spend' && paying),
    );
  }

  private render(): void {
    if (!this.settings.enabled) {
      this.disposeItems();
      this.freshnessItem.hide();
      this.noticeItem.hide();
      this.newChatItem?.hide();
      this.historyItem?.hide();
      return;
    }
    this.renderNewChat();
    this.renderHistory();
    const now = Date.now();
    const meters = this.visibleMeters();
    const seen = new Set<string>();

    meters.forEach((meter) => {
      seen.add(meter.id);
      const priority = this.settings.priority - meterSlot(meter, this.reading.snapshot?.meters ?? meters);
      let item = this.items.get(meter.id);
      if (item !== undefined && item.priority !== priority) {
        item.dispose();
        item = undefined;
      }
      if (item === undefined) {
        item = vscode.window.createStatusBarItem(this.settings.alignment, priority);
        item.command = 'claudeUsage.refresh';
        this.items.set(meter.id, item);
      }
      item.text = meterText(named(meter), this.renderOptions(), now);
      item.backgroundColor = severityBackground(meterSeverity(meter, this.renderOptions()));
      item.tooltip = this.tooltip(now);
      item.show();
    });

    for (const [id, item] of this.items) {
      if (!seen.has(id)) {
        item.dispose();
        this.items.delete(id);
      }
    }

    const chip = freshness({
      updatedAt: this.reading.updatedAt,
      retryUntil: this.reading.retryUntil,
      now,
      pollMs: this.reading.intervalMs,
      mode: this.settings.age,
    });
    if (chip && (meters.length > 0 || this.reading.snapshot !== undefined)) {
      this.freshnessItem.text = chip.text;
      this.freshnessItem.backgroundColor = severityBackground(chip.severity);
      this.freshnessItem.tooltip = this.tooltip(now);
      this.freshnessItem.show();
    } else {
      this.freshnessItem.hide();
    }

    if (meters.length === 0 && this.reading.notice !== undefined) {
      this.noticeItem.text = this.reading.signIn ? '$(sign-in) Claude usage' : '$(warning) Claude usage';
      this.noticeItem.command = this.reading.signIn ? 'claudeUsage.signIn' : 'claudeUsage.refresh';
      this.noticeItem.tooltip = this.tooltip(now);
      this.noticeItem.show();
    } else {
      this.noticeItem.hide();
    }
  }

  private renderNewChat(): void {
    if (!this.settings.newChatButton) {
      this.newChatItem?.hide();
      return;
    }
    if (this.newChatItem === undefined) {
      this.newChatItem = vscode.window.createStatusBarItem(this.settings.alignment, this.settings.priority + 1);
      this.newChatItem.command = 'claudeUsage.newChat';
    }
    this.newChatItem.text = `$(${this.settings.newChatIcon})`;
    this.newChatItem.tooltip = NEW_CHAT_TOOLTIP;
    this.newChatItem.show();
  }

  private renderHistory(): void {
    if (!this.settings.historyButton) {
      this.historyItem?.hide();
      return;
    }
    if (this.historyItem === undefined) {
      this.historyItem = vscode.window.createStatusBarItem(this.settings.alignment, this.settings.priority + 2);
      this.historyItem.command = 'claudeUsage.sessionHistory';
    }
    this.historyItem.text = `$(${this.settings.historyIcon})`;
    this.historyItem.tooltip = SESSION_HISTORY_TOOLTIP;
    this.historyItem.show();
  }

  private tooltip(now: number): vscode.MarkdownString {
    const md = new vscode.MarkdownString();
    md.isTrusted = true;
    md.supportThemeIcons = true;

    if (this.reading.snapshot) {
      md.appendMarkdown('**Claude usage**\n\n');
      for (const meter of this.reading.snapshot.meters) {
        md.appendMarkdown(`- ${meter.title}: **${meterValue(meter)}**`);
        if (meter.detail) {
          md.appendMarkdown(` (${meter.detail})`);
        }
        if (meter.resetsAt !== undefined) {
          md.appendMarkdown(` — resets in ${formatRemaining(meter.resetsAt - now)}, at ${formatResetClock(meter.resetsAt, now)}`);
        }
        md.appendMarkdown('\n');
      }
      const age = now - this.reading.snapshot.fetchedAt;
      md.appendMarkdown(`\nUpdated ${age < 15_000 ? 'just now' : `${formatAge(age)} ago`}`);
      if (this.reading.retryUntil !== undefined && this.reading.retryUntil > now) {
        md.appendMarkdown(` · backing off, next try in ${formatRemaining(this.reading.retryUntil - now)}`);
      }
      md.appendMarkdown(` · source: ${this.reading.source === 'browser' ? 'browser login' : 'Claude Code login'}`);
      md.appendMarkdown(` · checking every ${formatRemaining(this.reading.intervalMs)}`);
      if (this.reading.steady) {
        md.appendMarkdown(' (eased off while the numbers are steady)');
      }
      md.appendMarkdown('\n');
    }

    if (this.reading.notice) {
      md.appendMarkdown(`\n$(warning) ${this.reading.notice}\n`);
    }

    md.appendMarkdown('\n[Refresh](command:claudeUsage.refresh)');
    if (this.reading.signIn) {
      md.appendMarkdown(' · [Sign in](command:claudeUsage.signIn)');
    }
    md.appendMarkdown(' · [Log](command:claudeUsage.showDetails)');
    md.appendMarkdown(' · [Log out](command:claudeUsage.logoutClaudeCode)');
    return md;
  }

  private disposeItems(): void {
    for (const item of this.items.values()) {
      item.dispose();
    }
    this.items.clear();
  }

  dispose(): void {
    this.settings = { ...this.settings, enabled: false };
    if (this.timer) {
      clearTimeout(this.timer);
    }
    if (this.clock) {
      clearInterval(this.clock);
    }
    this.cacheWatch?.dispose();
    this.disposeItems();
    this.newChatItem?.dispose();
    this.historyItem?.dispose();
    this.freshnessItem.dispose();
    this.noticeItem.dispose();
  }
}


interface BarStyleItem extends vscode.QuickPickItem {
  style: BarStyle;
}

async function pickBarStyle(controller: UsageController): Promise<void> {
  const config = vscode.workspace.getConfiguration('claudeUsage');
  const original = config.get<BarStyle>('barStyle', 'dots');
  const width = config.get<number>('barWidth', 6);
  const percent = controller.sampleMeterPercent();

  const quickPick = vscode.window.createQuickPick<BarStyleItem>();
  quickPick.title = 'Claude Usage: bar style';
  quickPick.placeholder = 'Move through the list to preview it in the status bar, then press Enter';
  quickPick.items = BAR_STYLES.map((style) => ({
    label: `${renderBar(percent, width, style)}  ${style}`,
    description: style === original ? 'current' : undefined,
    style,
  }));
  const current = quickPick.items.find((item) => item.style === original);
  if (current) {
    quickPick.activeItems = [current];
  }

  let chosen: BarStyle | undefined;
  quickPick.onDidChangeActive((active) => {
    const item = active[0];
    if (item) {
      controller.previewBarStyle(item.style);
    }
  });
  quickPick.onDidAccept(() => {
    chosen = quickPick.activeItems[0]?.style;
    quickPick.hide();
  });
  quickPick.onDidHide(() => {
    controller.previewBarStyle(undefined);
    quickPick.dispose();
    if (chosen !== undefined && chosen !== original) {
      void config.update('barStyle', chosen, vscode.ConfigurationTarget.Global);
    }
  });
  quickPick.show();
}

export function activate(context: vscode.ExtensionContext): void {
  const logger = new Logger();
  const auth = new AuthManager(context.secrets, logger);
  const controller = new UsageController(
    auth,
    logger,
    new UsageCache(defaultCacheDir('claude-usage', 'CLAUDE_USAGE_CACHE_DIR')),
  );

  context.subscriptions.push(
    logger,
    controller,
    vscode.commands.registerCommand('claudeUsage.refresh', () => controller.refreshNow()),
    vscode.commands.registerCommand('claudeUsage.newChat', () => openChatInLockedGroup(logger)),
    vscode.commands.registerCommand('claudeUsage.sessionHistory', () => openSessionHistory(logger)),
    vscode.commands.registerCommand('claudeUsage.signIn', async () => {
      if (await auth.signIn()) {
        await controller.loginChanged();
      }
    }),
    vscode.commands.registerCommand('claudeUsage.signOut', async () => {
      await auth.signOut();
      await controller.loginChanged();
      void vscode.window.showInformationMessage('Claude Usage forgot its browser login.');
    }),
    vscode.commands.registerCommand('claudeUsage.logoutClaudeCode', async () => {
      if (await logOutOfClaudeCode(logger)) {
        await controller.forgetReading();
        await controller.loginChanged();
      }
    }),
    vscode.commands.registerCommand('claudeUsage.showDetails', () => logger.show()),
    vscode.commands.registerCommand('claudeUsage.pickBarStyle', () => pickBarStyle(controller)),
    vscode.workspace.onDidChangeConfiguration((event) => {
      if (event.affectsConfiguration('claudeUsage')) {
        controller.applySettings();
      }
    }),
    vscode.window.onDidChangeWindowState((state) => controller.onFocusChanged(state.focused)),
  );

  controller.start();
}

export function deactivate(): void {}
