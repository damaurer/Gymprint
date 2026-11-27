import {
  AT_GYM_RADIUS_METERS,
  CHOICE_VALID_MS,
  type GymDistance,
  atGym,
  currentGym,
  decide,
  defaultGym,
  distances,
  readStoredGym,
} from './current-gym';
import type { Gym, GymPreference } from './gym';

function gym(id: string, overrides: Partial<Gym> = {}): Gym {
  return { id, name: id, status: 'active', providerId: null, ...overrides } as Gym;
}

function hit(id: string, distanceMeters: number, overrides: Partial<Gym> = {}): GymDistance {
  return { gym: gym(id, overrides), distanceMeters };
}

function preference(overrides: Partial<GymPreference> = {}): GymPreference {
  return {
    homeGymId: null,
    providerId: null,
    favorites: [],
    lastUsed: {},
    ...overrides,
  } as GymPreference;
}

describe('Aktuelles Gym (#86)', () => {
  describe('atGym (FR-22)', () => {
    it.each([
      [150, 0, true],
      [151, 0, false],
      [200, 60, true],
      [300, 500, true],
      [301, 500, false],
      [100, -5, true],
    ])('%i m bei Genauigkeit %i m → %s', (distance, accuracy, expected) => {
      expect(atGym(distance, accuracy)).toBe(expected);
    });

    it('beginnt mit 150 m (E-21)', () => {
      expect(AT_GYM_RADIUS_METERS).toBe(150);
    });
  });

  describe('decide (FA-GYM-22/23)', () => {
    const home = preference({ homeGymId: 'home' });
    const provider = preference({ providerId: 'p1' });

    it('setzt das feste Gym am Standort ohne Rückfrage, auch wenn ein anderes näher liegt', () => {
      expect(decide([hit('other', 20), hit('home', 90)], 20, home)).toEqual({
        kind: 'known',
        gym: gym('home'),
      });
    });

    it('setzt einen eindeutigen Standort des Anbieters ohne Rückfrage', () => {
      const result = decide([hit('a', 10), hit('b', 40, { providerId: 'p1' })], 20, provider);
      expect(result).toMatchObject({ kind: 'known', gym: { id: 'b' } });
    });

    it('bietet bei mehreren Standorten des Anbieters nur diese an', () => {
      const result = decide(
        [hit('a', 10), hit('b', 40, { providerId: 'p1' }), hit('c', 60, { providerId: 'p1' })],
        20,
        provider,
      );
      expect(result.kind).toBe('choice');
      expect(result.kind === 'choice' && result.hits.map((item) => item.gym.id)).toEqual([
        'b',
        'c',
      ]);
    });

    it('setzt ein anderes eindeutiges Gym mit Hinweis', () => {
      expect(decide([hit('a', 80), hit('far', 900)], 10, home)).toMatchObject({
        kind: 'other',
        gym: { id: 'a' },
      });
    });

    it('bietet mehrere Treffer zur Auswahl an, nächstes zuerst', () => {
      const result = decide([hit('b', 120), hit('a', 30)], 10, null);
      expect(result.kind === 'choice' && result.hits.map((item) => item.gym.id)).toEqual([
        'a',
        'b',
      ]);
    });

    it('behält ein zuvor gewähltes Gym unter mehreren ohne erneute Auswahl', () => {
      const hits = [hit('a', 30), hit('b', 120)];
      expect(decide(hits, 10, null, 'b')).toMatchObject({ kind: 'known', gym: { id: 'b' } });
      expect(decide(hits, 10, null, 'elsewhere').kind).toBe('choice');
      expect(decide(hits, 800, null, 'a')).toMatchObject({ kind: 'known', gym: { id: 'a' } });
      // Ein eindeutiges anderes Gym wird trotzdem gesetzt
      expect(decide([hit('a', 30)], 10, null, 'b')).toMatchObject({ kind: 'other' });
    });

    it('meldet ohne Treffer `none`', () => {
      expect(decide([hit('far', 400)], 10, home)).toEqual({ kind: 'none' });
      expect(decide([], 10, null)).toEqual({ kind: 'none' });
    });

    it('bietet bei unsicherer Ortung die Gyms bis 2 km an (höchstens fünf), auch das feste', () => {
      const hits = [1, 2, 3, 4, 5, 6].map((n) => hit(`g${n}`, n * 100)).concat(hit('far', 2500));
      const result = decide(hits, 800, preference({ homeGymId: 'g1' }));
      expect(result.kind === 'choice' && result.hits.map((item) => item.gym.id)).toEqual([
        'g1',
        'g2',
        'g3',
        'g4',
        'g5',
      ]);
      expect(decide([hit('far', 2500)], 800, null)).toEqual({ kind: 'none' });
      expect(decide([hit('a', 10)], Number.NaN, null).kind).toBe('choice');
    });
  });

  describe('distances', () => {
    it('lässt zusammengeführte und Gyms ohne Koordinaten weg und sortiert nach Entfernung', () => {
      const from = { latitude: 52.52, longitude: 13.405 };
      const result = distances(
        [
          gym('far', { latitude: 52.53, longitude: 13.405 }),
          gym('near', { latitude: 52.5201, longitude: 13.405 }),
          gym('merged', { latitude: 52.52, longitude: 13.405, status: 'merged' }),
          gym('none', { latitude: null, longitude: null }),
        ],
        from,
      );
      expect(result.map((item) => item.gym.id)).toEqual(['near', 'far']);
      expect(result[0]!.distanceMeters).toBeGreaterThan(5);
      expect(result[0]!.distanceMeters).toBeLessThan(20);
    });
  });

  describe('Vorauswahl ohne Bestimmung (FA-GYM-24)', () => {
    it('nimmt das feste Gym, sonst den zuletzt genutzten Standort des Anbieters, sonst ohne Gym', () => {
      expect(defaultGym(preference({ homeGymId: 'home' }))).toEqual({
        gymId: 'home',
        source: 'fixed',
      });
      expect(defaultGym(preference({ providerId: 'p1', lastUsed: { p1: 'last' } }))).toEqual({
        gymId: 'last',
        source: 'fixed',
      });
      expect(defaultGym(preference({ providerId: 'p1' }))).toEqual({ gymId: null, source: 'none' });
      expect(defaultGym(null)).toEqual({ gymId: null, source: 'none' });
    });

    it('lässt eine gespeicherte Wahl sechs Stunden gelten, auch „ohne Gym“', () => {
      const at = '2026-11-27T08:00:00.000Z';
      const now = Date.parse(at);
      const stored = { gymId: null, source: 'none' as const, name: null, at };
      const pref = preference({ homeGymId: 'home' });
      expect(currentGym(stored, pref, now + 60_000)).toEqual({ gymId: null, source: 'none' });
      expect(currentGym(stored, pref, now + CHOICE_VALID_MS)).toEqual({
        gymId: 'home',
        source: 'fixed',
      });
      // Uhr zurückgestellt: die Wahl gilt nicht mehr
      expect(currentGym(stored, pref, now - 2 * 60_000).gymId).toBe('home');
    });
  });

  describe('readStoredGym', () => {
    it('liest gültige Werte und verwirft Unbekanntes', () => {
      const at = '2026-11-27T08:00:00.000Z';
      expect(readStoredGym({ gymId: 'g', source: 'location', name: 'Studio', at })).toEqual({
        gymId: 'g',
        source: 'location',
        name: 'Studio',
        at,
      });
      expect(readStoredGym({ gymId: 7, source: 'chosen', at })).toEqual({
        gymId: null,
        source: 'none',
        name: null,
        at,
      });
      expect(readStoredGym({ gymId: 'g', source: 'gps', at })).toBeNull();
      expect(readStoredGym({ gymId: 'g', source: 'chosen', at: 'gestern' })).toBeNull();
      expect(readStoredGym(null)).toBeNull();
    });
  });
});
