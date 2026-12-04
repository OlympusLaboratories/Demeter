import * as vscode from 'vscode';
import { Logger } from './log';

export const OPEN_CHAT_COMMAND = 'claude-vscode.editor.open';
export const LOCK_GROUP_COMMAND = 'workbench.action.lockEditorGroup';
export const SESSION_HISTORY_COMMAND = 'workbench.view.extension.claude-sessions-sidebar';
export const LOGOUT_COMMAND = 'claude-vscode.logout';
export const LOGOUT_CONFIRM = 'Log Out';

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
    return true;
  } catch (error) {
    logger.info(`Logging out of Claude Code failed: ${reason(error)}`);
    void vscode.window.showWarningMessage(`Could not log out of Claude Code: ${reason(error)}`);
    return false;
  }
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
