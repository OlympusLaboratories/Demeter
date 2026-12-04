import { execFile } from 'node:child_process';
import * as path from 'node:path';
import * as vscode from 'vscode';
import { Logger } from './log';

export const OPEN_CHAT_COMMAND = 'claude-vscode.editor.open';
export const LOCK_GROUP_COMMAND = 'workbench.action.lockEditorGroup';
export const SESSION_HISTORY_COMMAND = 'workbench.view.extension.claude-sessions-sidebar';
export const LOGOUT_COMMAND = 'claude-vscode.logout';
export const LOGOUT_CONFIRM = 'Log Out';
export const CLAUDE_CODE_EXTENSION = 'anthropic.claude-code';

function reason(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export async function openChatInLockedGroup(logger: Logger): Promise<void> {
  const available = new Set(await vscode.commands.getCommands(true));

  if (!available.has(OPEN_CHAT_COMMAND)) {
    logger.info(`${OPEN_CHAT_COMMAND} is not registered; this window has no Claude Code extension.`);
    void vscode.window.showWarningMessage(
      'The Claude Code extension is not available in this window, so there is no chat to open.',
    );
    return;
  }

  try {
    await vscode.commands.executeCommand(OPEN_CHAT_COMMAND);
  } catch (error) {
    logger.info(`Opening a Claude chat failed: ${reason(error)}`);
    void vscode.window.showWarningMessage(`Could not open a Claude chat: ${reason(error)}`);
    return;
  }

  if (!available.has(LOCK_GROUP_COMMAND)) {
    logger.info(`${LOCK_GROUP_COMMAND} is not registered; the chat opened in an unlocked group.`);
    return;
  }

  try {
    await vscode.commands.executeCommand(LOCK_GROUP_COMMAND);
  } catch (error) {
    logger.info(`Could not lock the group the chat opened in: ${reason(error)}`);
  }
}

export async function logOutOfClaudeCode(logger: Logger): Promise<boolean> {
  const available = new Set(await vscode.commands.getCommands(true));

  if (!available.has(LOGOUT_COMMAND)) {
    logger.info(`${LOGOUT_COMMAND} is not registered; this window has no Claude Code extension.`);
    void vscode.window.showWarningMessage(
      'The Claude Code extension is not available in this window, so there is no login to end.',
    );
    return false;
  }

  const confirmed = await vscode.window.showWarningMessage(
    'Log out of Claude Code?',
    { modal: true, detail: 'Every Claude Code session on this machine loses its login until you sign in again.' },
    LOGOUT_CONFIRM,
  );
  if (confirmed !== LOGOUT_CONFIRM) {
    return false;
  }

  try {
    await vscode.commands.executeCommand(LOGOUT_COMMAND);
  } catch (error) {
    logger.info(`${LOGOUT_COMMAND} failed: ${reason(error)}`);
  }

  const claude = bundledClaude();
  if (claude === undefined) {
    logger.info(`${CLAUDE_CODE_EXTENSION} is not installed here, so there is no binary to check the login with.`);
  }
  let status = claude === undefined ? undefined : await authStatus(claude, logger);
  if (claude !== undefined && status?.loggedIn) {
    logger.info(`A login remains after ${LOGOUT_COMMAND}; running claude auth logout directly.`);
    await runClaude(claude, ['auth', 'logout']);
    status = await authStatus(claude, logger);
  }

  if (status?.loggedIn === false) {
    void vscode.window.showInformationMessage(
      'Logged out of Claude Code. Checked: no login remains on this computer.',
    );
  } else if (status?.loggedIn) {
    void vscode.window.showWarningMessage(
      `Claude Code is still logged in on this computer (${status.authMethod}). Logging out cannot remove a token set in the environment.`,
    );
  } else {
    void vscode.window.showWarningMessage(
      'Could not confirm the logout: the Claude Code binary gave no readable login status. See Claude Usage: Show Details.',
    );
  }
  return true;
}

interface AuthStatus {
  loggedIn: boolean;
  authMethod: string;
}

interface ClaudeRun {
  ran: boolean;
  stdout: string;
  error?: string;
}

function bundledClaude(): string | undefined {
  const root = vscode.extensions.getExtension(CLAUDE_CODE_EXTENSION)?.extensionPath;
  if (root === undefined) {
    return undefined;
  }
  return path.join(root, 'resources', 'native-binary', process.platform === 'win32' ? 'claude.exe' : 'claude');
}

function runClaude(binary: string, args: string[]): Promise<ClaudeRun> {
  const env = { ...process.env };
  delete env['ANTHROPIC_API_KEY'];
  return new Promise((resolve) => {
    execFile(binary, args, { env, timeout: 60_000, maxBuffer: 1024 * 1024 }, (error, stdout) => {
      const code = (error as { code?: unknown } | null)?.code;
      resolve({
        ran: error === null || typeof code === 'number',
        stdout: String(stdout ?? ''),
        error: error === null ? undefined : error.message,
      });
    });
  });
}

async function authStatus(binary: string, logger: Logger): Promise<AuthStatus | undefined> {
  const result = await runClaude(binary, ['auth', 'status', '--json']);
  if (!result.ran) {
    logger.info(`Could not run ${binary}: ${result.error}`);
    return undefined;
  }
  try {
    const body = JSON.parse(result.stdout) as Record<string, unknown>;
    if (typeof body['loggedIn'] === 'boolean') {
      return { loggedIn: body['loggedIn'], authMethod: String(body['authMethod'] ?? 'unknown') };
    }
  } catch {
    logger.info(`claude auth status gave unreadable output: ${result.stdout.slice(0, 200)}`);
  }
  return undefined;
}

export async function openSessionHistory(logger: Logger): Promise<void> {
  const available = new Set(await vscode.commands.getCommands(true));

  if (!available.has(SESSION_HISTORY_COMMAND)) {
    logger.info(`${SESSION_HISTORY_COMMAND} is not registered; this window has no Claude Code extension.`);
    void vscode.window.showWarningMessage(
      'The Claude Code extension is not available in this window, so there is no session history to open.',
    );
    return;
  }

  try {
    await vscode.commands.executeCommand(SESSION_HISTORY_COMMAND);
  } catch (error) {
    logger.info(`Opening the Claude session history failed: ${reason(error)}`);
    void vscode.window.showWarningMessage(`Could not open the Claude session history: ${reason(error)}`);
  }
}
