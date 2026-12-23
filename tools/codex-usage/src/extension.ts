import * as vscode from 'vscode';
import { UsageCache, defaultCacheDir } from './cache';
import { CodexMeter, codexEnv, logOut, loginChangedAt, readUsage } from './codex';
import {
  ADVISOR_BAR_PERCENT,
  AgeMode,
  BAR_STYLES,
  BarStyle,
  LabelStyle,
  MeterGroup,
  RenderOptions,
  Severity,
  creditsPaying,
  formatAge,
  formatRemaining,
  formatResetClock,
  freshness,
  meterSeverity,
  meterSlot,
  meterText,
  meterValue,
  renderBar,
} from './format';
import { Logger } from './log';
import { clockInterval } from './pacing';
import { Outcome, Pace, Reason, SharedReading } from './reading';

const GROUP_ORDER: MeterGroup[] = ['spend', 'session', 'weekly', 'scoped'];
const NEW_CHAT_TOOLTIP = 'New Codex chat';
const SESSION_HISTORY_TOOLTIP = 'Codex session history — opens the list of past sessions without starting a new one';
const NEW_CHAT_COMMAND = 'chatgpt.newCodexPanel';
const SESSION_HISTORY_COMMAND = 'chatgpt.openSidebar';
const LOGOUT_CONFIRM = 'Log Out';

interface Settings {
  enabled: boolean;
  pace: Pace;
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
  const config = vscode.workspace.getConfiguration('codexUsage');
  const show = config.get<string[]>('show', ['session', 'weekly']);
  return {
    enabled: config.get<boolean>('enabled', true),
    pace: {
      activeMs: Math.max(15, config.get<number>('pollSeconds', 120)) * 1000,
      idleMs: Math.max(15, config.get<number>('idlePollSeconds', 600)) * 1000,
      steadyAfter: Math.max(1, config.get<number>('steadyAfter', 2)),
    },
    show: GROUP_ORDER.filter((group) => show.includes(group)),
    newChatButton: config.get<boolean>('newChatButton', true),
    newChatIcon: config.get<string>('newChatIcon', 'comment-discussion'),
    historyButton: config.get<boolean>('historyButton', true),
    historyIcon: config.get<string>('historyIcon', 'archive'),
    alignment:
      config.get<string>('alignment', 'right') === 'left'
        ? vscode.StatusBarAlignment.Left
        : vscode.StatusBarAlignment.Right,
    priority: config.get<number>('priority', 40),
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

function severityColor(severity: Severity): vscode.ThemeColor | undefined {
  if (severity === 'critical') {
    return new vscode.ThemeColor('charts.red');
  }
  if (severity === 'warning') {
    return new vscode.ThemeColor('charts.yellow');
  }
  return undefined;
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

  constructor(
    private readonly logger: Logger,
    private readonly cache: UsageCache,
  ) {
    this.reading = new SharedReading(
      cache,
      { read: () => this.readUsage() },
      (message) => logger.info(message),
      this.settings.pace,
    );
    this.noticeItem = vscode.window.createStatusBarItem(this.settings.alignment, this.settings.priority);
    this.freshnessItem = vscode.window.createStatusBarItem(this.settings.alignment, this.settings.priority - 50);
    this.freshnessItem.command = 'codexUsage.refresh';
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
    if (this.reading.snapshot === undefined && (loginChangedAt() ?? 0) > (this.reading.updatedAt ?? 0)) {
      void this.poll('focus');
    }
    if (clockInterval(this.reading.resetTimes, Date.now()) !== this.clockMs) {
      this.startClock();
    }
  }

  async refreshNow(): Promise<void> {
    await this.poll('manual');
  }

  async confirmLogout(): Promise<boolean> {
    await this.reading.forget();
    this.render();
    await this.reading.refresh('manual', Date.now());
    this.render();
    this.schedule();
    return this.reading.signIn;
  }

  onFocusChanged(focused: boolean): void {
    if (focused && this.settings.enabled) {
      void this.poll('focus');
    }
  }

  private async poll(reason: Reason): Promise<void> {
    if (!this.settings.enabled) {
      return;
    }
    if (reason === 'timer' && !vscode.window.state.focused) {
      this.schedule();
      return;
    }
    try {
      await this.reading.refresh(reason, loginChangedAt());
    } finally {
      this.render();
      this.schedule();
    }
  }

  private async readUsage(): Promise<Outcome> {
    const outcome = await readUsage();
    this.logger.info(
      outcome.kind === 'read'
        ? `Usage refreshed: ${outcome.snapshot.meters.map((meter) => `${meter.label} ${meterValue(meter)}`).join(', ')}`
        : `Usage reading failed (${outcome.kind}): ${outcome.notice}`,
    );
    return outcome;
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

  private visibleMeters(): CodexMeter[] {
    const meters: CodexMeter[] = this.reading.snapshot?.meters ?? [];
    const paying = creditsPaying(meters, undefined) || meters.some((meter) => meter.selected && meter.percent >= 100);
    return meters.filter(
      (meter) =>
        this.settings.show.includes(meter.group) ||
        (meter.group === 'scoped' && (meter.selected || Math.round(meter.percent) >= ADVISOR_BAR_PERCENT)) ||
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
        item.command = 'codexUsage.refresh';
        this.items.set(meter.id, item);
      }
      item.text = meterText(meter, this.renderOptions(), now);
      item.color = severityColor(meterSeverity(meter, this.renderOptions()));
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
      this.freshnessItem.color = severityColor(chip.severity);
      this.freshnessItem.tooltip = this.tooltip(now);
      this.freshnessItem.show();
    } else {
      this.freshnessItem.hide();
    }

    if (meters.length === 0 && this.reading.notice !== undefined) {
      this.noticeItem.text = this.reading.signIn ? '$(sign-in) Codex usage' : '$(warning) Codex usage';
      this.noticeItem.command = this.reading.signIn ? 'codexUsage.signIn' : 'codexUsage.refresh';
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
      this.newChatItem.command = 'codexUsage.newChat';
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
      this.historyItem.command = 'codexUsage.sessionHistory';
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
      md.appendMarkdown('**Codex usage**\n\n');
      for (const meter of this.reading.snapshot.meters) {
        md.appendMarkdown('- ');
        md.appendText(meter.title);
        md.appendMarkdown(`: **${meterValue(meter)}**`);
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
      md.appendMarkdown(` · checking every ${formatRemaining(this.reading.intervalMs)}`);
      if (this.reading.steady) {
        md.appendMarkdown(' (eased off while the numbers are steady)');
      }
      md.appendMarkdown('\n');
    }

    if (this.reading.notice) {
      md.appendMarkdown('\n$(warning) ');
      md.appendText(this.reading.notice);
      md.appendMarkdown('\n');
    }

    md.appendMarkdown('\n[Refresh](command:codexUsage.refresh)');
    if (this.reading.signIn) {
      md.appendMarkdown(' · [Sign in](command:codexUsage.signIn)');
    }
    md.appendMarkdown(' · [Log](command:codexUsage.showDetails)');
    md.appendMarkdown(' · [Log out](command:codexUsage.logout)');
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
  const config = vscode.workspace.getConfiguration('codexUsage');
  const original = config.get<BarStyle>('barStyle', 'dots');
  const width = config.get<number>('barWidth', 6);
  const percent = controller.sampleMeterPercent();

  const quickPick = vscode.window.createQuickPick<BarStyleItem>();
  quickPick.title = 'Codex Usage: bar style';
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

function runInTerminal(command: string): void {
  const terminal = vscode.window.createTerminal({ name: 'Codex', env: { PATH: codexEnv()['PATH'] } });
  terminal.show();
  terminal.sendText(command);
}

async function openCodex(logger: Logger, extensionCommand: string, shellCommand: string): Promise<void> {
  if ((await vscode.commands.getCommands(true)).includes(extensionCommand)) {
    try {
      await vscode.commands.executeCommand(extensionCommand);
      return;
    } catch (error) {
      logger.info(`${extensionCommand} failed: ${error instanceof Error ? error.message : String(error)}`);
    }
  }
  runInTerminal(shellCommand);
}

async function logOutOfCodex(controller: UsageController, logger: Logger): Promise<void> {
  const confirmed = await vscode.window.showWarningMessage(
    'Log out of Codex?',
    { modal: true, detail: 'Every Codex session on this machine loses its login until you sign in again.' },
    LOGOUT_CONFIRM,
  );
  if (confirmed !== LOGOUT_CONFIRM) {
    return;
  }
  const error = await logOut();
  if (error !== undefined) {
    logger.info(`codex logout failed: ${error}`);
  }
  if (await controller.confirmLogout()) {
    void vscode.window.showInformationMessage('Logged out of Codex. Checked: no login remains on this computer.');
  } else {
    void vscode.window.showWarningMessage('Could not confirm the logout. See Codex Usage: Show Details.');
  }
}

export function activate(context: vscode.ExtensionContext): void {
  const logger = new Logger();
  const controller = new UsageController(
    logger,
    new UsageCache(defaultCacheDir('codex-usage', 'CODEX_USAGE_CACHE_DIR')),
  );

  context.subscriptions.push(
    logger,
    controller,
    vscode.commands.registerCommand('codexUsage.refresh', () => controller.refreshNow()),
    vscode.commands.registerCommand('codexUsage.newChat', () => openCodex(logger, NEW_CHAT_COMMAND, 'codex')),
    vscode.commands.registerCommand('codexUsage.sessionHistory', () =>
      openCodex(logger, SESSION_HISTORY_COMMAND, 'codex resume'),
    ),
    vscode.commands.registerCommand('codexUsage.signIn', () =>
      runInTerminal(vscode.env.remoteName === undefined ? 'codex login' : 'codex login --device-auth'),
    ),
    vscode.commands.registerCommand('codexUsage.logout', () => logOutOfCodex(controller, logger)),
    vscode.commands.registerCommand('codexUsage.showDetails', () => logger.show()),
    vscode.commands.registerCommand('codexUsage.pickBarStyle', () => pickBarStyle(controller)),
    vscode.workspace.onDidChangeConfiguration((event) => {
      if (event.affectsConfiguration('codexUsage')) {
        controller.applySettings();
      }
    }),
    vscode.window.onDidChangeWindowState((state) => controller.onFocusChanged(state.focused)),
  );

  controller.start();
}

export function deactivate(): void {}
