import {
  MANUAL_LIMIT,
  manualTriggersLeft,
  regularOtherGym,
  toSettings,
  type ProgramSettings,
} from './program';

function settings(patch: Partial<ProgramSettings>): ProgramSettings {
  return {
    id: 'p',
    autoUpdate: false,
    lastDecision: null,
    lastDecisionOutcome: null,
    lastDecisionSignals: [],
    lastDecisionAt: null,
    manualTriggers: 0,
    manualTriggersOn: null,
    gymId: null,
    ...patch,
  };
}

describe('Programm-Aktualisierung (#109)', () => {
  it('zählt manuelle Anforderungen nur am selben Tag (FR-32)', () => {
    expect(manualTriggersLeft(null, '2026-11-28')).toBe(MANUAL_LIMIT);
    expect(
      manualTriggersLeft(
        settings({ manualTriggers: 3, manualTriggersOn: '2026-11-28' }),
        '2026-11-28',
      ),
    ).toBe(7);
    expect(
      manualTriggersLeft(
        settings({ manualTriggers: 10, manualTriggersOn: '2026-11-28' }),
        '2026-11-28',
      ),
    ).toBe(0);
    // nach Mitternacht wieder frei
    expect(
      manualTriggersLeft(
        settings({ manualTriggers: 10, manualTriggersOn: '2026-11-28' }),
        '2026-11-29',
      ),
    ).toBe(MANUAL_LIMIT);
  });

  it('liest die letzte Entscheidung und den Schalter (Standard aus)', () => {
    const read = toSettings({
      id: 'p',
      fieldClock: {},
      lastDecisionOutcome: 'none',
      lastDecisionSignals: 'stagnation,low_acceptance',
      lastDecision: 'Noch keine Veränderung nötig.',
      gymId: 'g1',
    });
    expect(read?.autoUpdate).toBe(false);
    expect(read?.lastDecisionOutcome).toBe('none');
    expect(read?.lastDecisionSignals).toEqual(['stagnation', 'low_acceptance']);
    expect(read?.gymId).toBe('g1');
    expect(
      toSettings({ id: 'p', fieldClock: {}, lastDecisionOutcome: 'x' })?.lastDecisionOutcome,
    ).toBeNull();
  });

  it('erkennt regelmäßiges Training in einem anderen Gym (FA-GYM-29)', () => {
    const at = (day: number) => `2026-11-${String(day).padStart(2, '0')}T18:00:00Z`;
    const sessions = [
      { gymId: 'b', endedAt: at(20) },
      { gymId: 'b', endedAt: at(22) },
      { gymId: 'a', endedAt: at(24) },
      { gymId: 'b', endedAt: at(26) },
    ];
    expect(regularOtherGym(sessions, 'a')).toBe('b');
    expect(regularOtherGym(sessions, 'b')).toBeNull();
    // weniger als vier Einheiten: noch kein Angebot
    expect(regularOtherGym(sessions.slice(1), 'a')).toBeNull();
    // nur die letzten vier zählen
    expect(regularOtherGym([...sessions, { gymId: 'a', endedAt: at(27) }], 'a')).toBeNull();
    expect(regularOtherGym([...sessions, { gymId: null, endedAt: at(27) }], 'a')).toBeNull();
  });
});
