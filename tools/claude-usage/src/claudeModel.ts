import * as fs from 'node:fs/promises';
import * as os from 'node:os';
import * as path from 'node:path';

export function claudeSettingsPath(): string {
  const configDir = process.env['CLAUDE_CONFIG_DIR'];
  return path.join(configDir && configDir.length > 0 ? configDir : path.join(os.homedir(), '.claude'), 'settings.json');
}

function parseSetting(text: string, key: string): string | undefined {
  try {
    const body: unknown = JSON.parse(text);
    if (typeof body !== 'object' || body === null) {
      return undefined;
    }
    const value = (body as Record<string, unknown>)[key];
    return typeof value === 'string' && value.length > 0 ? value : undefined;
  } catch {
    return undefined;
  }
}

async function readSetting(key: string, file: string): Promise<string | undefined> {
  try {
    return parseSetting(await fs.readFile(file, 'utf8'), key);
  } catch {
    return undefined;
  }
}

export function parseSelectedModel(text: string): string | undefined {
  return parseSetting(text, 'model');
}

export async function readSelectedModel(file: string = claudeSettingsPath()): Promise<string | undefined> {
  return readSetting('model', file);
}

export function parseAdvisorModel(text: string): string | undefined {
  return parseSetting(text, 'advisorModel');
}

export async function readAdvisorModel(file: string = claudeSettingsPath()): Promise<string | undefined> {
  return readSetting('advisorModel', file);
}
