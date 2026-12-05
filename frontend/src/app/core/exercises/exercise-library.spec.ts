import { resolveMergedId } from './exercise-library';

describe('resolveMergedId', () => {
  const byId = new Map([
    ['a', { id: 'a', reviewStatus: 'merged' as const, mergedIntoId: 'b' }],
    ['b', { id: 'b', reviewStatus: 'merged' as const, mergedIntoId: 'c' }],
    ['c', { id: 'c', reviewStatus: 'reviewed' as const, mergedIntoId: null }],
    ['x', { id: 'x', reviewStatus: 'merged' as const, mergedIntoId: 'y' }],
    ['y', { id: 'y', reviewStatus: 'merged' as const, mergedIntoId: 'x' }],
  ]);

  it('follows merged exercises to the target', () => {
    expect(resolveMergedId('a', byId)).toBe('c');
    expect(resolveMergedId('c', byId)).toBe('c');
  });

  it('keeps unknown ids and stops on cycles of a stale mirror', () => {
    expect(resolveMergedId('unknown', byId)).toBe('unknown');
    expect(['x', 'y']).toContain(resolveMergedId('x', byId));
  });
});
