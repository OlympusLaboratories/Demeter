import * as fs from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { claudeSettingsPath, parseSelectedModel, readSelectedModel } from './claudeModel';

afterEach(() => {
  delete process.env['CLAUDE_CONFIG_DIR'];
});

describe('parseSelectedModel', () => {
  it('reads the model key', () => {
    expect(parseSelectedModel(JSON.stringify({ model: 'fable' }))).toBe('fable');
  });

  it('reports nothing for a default, a malformed file or a wrong type', () => {
    expect(parseSelectedModel('{}')).toBeUndefined();
    expect(parseSelectedModel(JSON.stringify({ model: null }))).toBeUndefined();
    expect(parseSelectedModel(JSON.stringify({ model: '' }))).toBeUndefined();
    expect(parseSelectedModel('not json')).toBeUndefined();
    expect(parseSelectedModel('[]')).toBeUndefined();
  });
});

describe('readSelectedModel', () => {
  it('reads the settings file in the Claude config directory', async () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'claude-usage-model-'));
    process.env['CLAUDE_CONFIG_DIR'] = dir;
    fs.writeFileSync(path.join(dir, 'settings.json'), JSON.stringify({ model: 'opus' }));

    expect(claudeSettingsPath()).toBe(path.join(dir, 'settings.json'));
    expect(await readSelectedModel()).toBe('opus');
    fs.rmSync(dir, { recursive: true, force: true });
  });

  it('reports nothing when the file is missing', async () => {
    expect(await readSelectedModel(path.join(os.tmpdir(), 'claude-usage-no-such-settings.json'))).toBeUndefined();
  });
});
