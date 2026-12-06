import * as fs from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import {
  claudeSettingsPath,
  parseAdvisorModel,
  parseSelectedModel,
  readAdvisorModel,
  readSelectedModel,
} from './claudeModel';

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

describe('parseAdvisorModel', () => {
  it('reads the advisorModel key and ignores model', () => {
    expect(parseAdvisorModel(JSON.stringify({ model: 'sonnet', advisorModel: 'fable' }))).toBe('fable');
    expect(parseAdvisorModel(JSON.stringify({ model: 'sonnet' }))).toBeUndefined();
  });

  it('reports nothing for a malformed file or a wrong type', () => {
    expect(parseAdvisorModel(JSON.stringify({ advisorModel: 5 }))).toBeUndefined();
    expect(parseAdvisorModel(JSON.stringify({ advisorModel: '' }))).toBeUndefined();
    expect(parseAdvisorModel('not json')).toBeUndefined();
    expect(parseAdvisorModel('null')).toBeUndefined();
  });
});

describe('readAdvisorModel', () => {
  it('reads the settings file in the Claude config directory', async () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'claude-usage-advisor-'));
    process.env['CLAUDE_CONFIG_DIR'] = dir;
    fs.writeFileSync(path.join(dir, 'settings.json'), JSON.stringify({ advisorModel: 'claude-fable-5-2' }));

    expect(await readAdvisorModel()).toBe('claude-fable-5-2');
    fs.rmSync(dir, { recursive: true, force: true });
  });

  it('reports nothing when the file is missing', async () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'claude-usage-advisor-'));
    process.env['CLAUDE_CONFIG_DIR'] = dir;

    expect(await readAdvisorModel()).toBeUndefined();
    fs.rmSync(dir, { recursive: true, force: true });
  });
});
