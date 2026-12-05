import type { LocalRecord } from '../offline/local-db';
import { endedHomegym, gymLinkState, gymShareUrl, toGymShareLink } from './homegym';

describe('homegym (#89)', () => {
  const now = new Date('2026-11-27T12:00:00Z');

  it('derives the state of a link', () => {
    const base = toGymShareLink({
      id: 's1',
      version: 1,
      gymId: 'h1',
      permission: 'edit',
      expiresAt: null,
      revoked: false,
      createdAt: '2026-11-20T08:00:00Z',
      fieldClock: {},
    } as LocalRecord);
    expect(base.permission).toBe('edit');
    expect(gymLinkState(base, now)).toBe('active');
    expect(gymLinkState({ ...base, pending: true }, now)).toBe('pending');
    expect(gymLinkState({ ...base, expiresAt: '2026-11-26T00:00:00Z' }, now)).toBe('expired');
    expect(gymLinkState({ ...base, revoked: true }, now)).toBe('revoked');
    // Unbekannte Berechtigung: wie der Standard „Nur ansehen“
    expect(toGymShareLink({ id: 's2', fieldClock: {} } as LocalRecord).permission).toBe('view');
  });

  it('builds the link under /share/gym', () => {
    expect(gymShareUrl('https://gymprint.app', 'abc')).toBe('https://gymprint.app/share/gym/abc');
  });

  it('keeps only devices still there and marks deviating weights for the copy', () => {
    const ended = endedHomegym(
      { id: 'h1', name: 'Keller' } as never,
      [
        {
          id: 'e1',
          gymId: 'h1',
          modelId: 'm1',
          name: 'Kurzhanteln',
          typeId: 'dumbbells',
          quantity: 1,
          area: null,
          status: 'available',
          weightMin: 2,
          weightMax: 24,
          weightStep: 2,
          weightMaxCustom: true,
          fieldClock: {},
        },
        { id: 'e2', gymId: 'h1', modelId: 'm2', status: 'removed', fieldClock: {} },
      ] as LocalRecord[],
      '2026-11-27T12:00:00Z',
    );
    expect(ended.devices).toHaveLength(1);
    expect(ended.devices[0]).toMatchObject({
      modelId: 'm1',
      weightMax: 24,
      weightMaxCustom: true,
      weightMinCustom: false,
    });
  });
});
