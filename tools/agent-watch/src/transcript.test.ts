import { describe, expect, it } from 'vitest';
import { latestBranch, latestRuntime } from './transcript';
import type { TranscriptLine } from './transcript';

function assistant(model: string, effort?: string): TranscriptLine {
  return { type: 'assistant', effort, message: { role: 'assistant', model, content: [] } };
}

describe('latestRuntime', () => {
  it('reads the model and the effort from the newest assistant line', () => {
    expect(latestRuntime([assistant('claude-sonnet-5-5', 'medium'), assistant('claude-fable-5-2', 'high')])).toEqual({
      model: 'claude-fable-5-2',
      effort: 'high',
    });
  });

  it('skips the placeholder model an API error line carries', () => {
    expect(latestRuntime([assistant('claude-fable-5-2', 'high'), assistant('<synthetic>')])).toEqual({
      model: 'claude-fable-5-2',
      effort: 'high',
    });
  });

  it('reports no effort when the newest line does not record one', () => {
    expect(latestRuntime([assistant('claude-fable-5-2', 'high'), assistant('claude-haiku-4-5-20251001')])).toEqual({
      model: 'claude-haiku-4-5-20251001',
      effort: undefined,
    });
  });

  it('ignores a line that is not an assistant turn', () => {
    const request: TranscriptLine = { type: 'api-request', effort: 'medium', message: { model: 'claude-sonnet-5-5' } };
    expect(latestRuntime([assistant('claude-fable-5-2', 'high'), request]).model).toBe('claude-fable-5-2');
  });

  it('reports nothing before the first assistant turn', () => {
    expect(latestRuntime([{ type: 'user', message: { role: 'user', content: 'hi' } }])).toEqual({});
    expect(latestRuntime([])).toEqual({});
  });
});

describe('latestBranch', () => {
  it('reads HEAD as no branch rather than as an older one', () => {
    expect(latestBranch([{ gitBranch: 'feature' }, { cwd: '/repo' }])).toBe('feature');
    expect(latestBranch([{ gitBranch: 'feature' }, { gitBranch: 'HEAD' }])).toBeUndefined();
  });
});
