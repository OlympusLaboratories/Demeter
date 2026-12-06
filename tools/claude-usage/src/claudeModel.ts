import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';

export function claudeSettingsPath(): string {
  const configDir = process.env['CLAUDE_CONFIG_DIR'];
  return path.join(configDir && configDir.length > 0 ? configDir : path.join(os.homedir(), '.claude'), 'settings.json');
}

export function parseSelectedModel(text: string): string | undefined {
  try {
    const body: unknown = JSON.parse(text);
    if (typeof body !== 'object' || body === null) {
      return undefined;
    }
    const model = (body as Record<string, unknown>)['model'];
    return typeof model === 'string' && model.length > 0 ? model : undefined;
  } catch {
    return undefined;
  }
}

export async function readSelectedModel(file: string = claudeSettingsPath()): Promise<string | undefined> {
  try {
    return parseSelectedModel(await fs.readFile(file, 'utf8'));
  } catch {
    return undefined;
  }
}

export function parseAdvisorModel(text: string): string | undefined {
  try {
    const body: unknown = JSON.parse(text);
    if (typeof body !== 'object' || body === null) {
      return undefined;
    }
    const model = (body as Record<string, unknown>)['advisorModel'];
    return typeof model === 'string' && model.length > 0 ? model : undefined;
  } catch {
    return undefined;
  }
}

export async function readAdvisorModel(file: string = claudeSettingsPath()): Promise<string | undefined> {
  try {
    return parseAdvisorModel(await fs.readFile(file, 'utf8'));
  } catch {
    return undefined;
  }
}
