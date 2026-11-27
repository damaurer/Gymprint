import {
  distanceMeters,
  matchesGym,
  normalizeGymText,
  replaceGymInPreference,
  type Gym,
} from './gym';

const GYM: Gym = {
  id: 'g1',
  name: 'Fitness Park GmbH',
  providerId: 'p1',
  providerName: 'FitKette',
  address: 'Hohenzollernring 2',
  postalCode: '50672',
  city: 'Köln',
  country: 'DE',
  latitude: 50.9381,
  longitude: 6.9395,
};

describe('gym helpers', () => {
  it('normalises like GymSearchText on the server', () => {
    expect(normalizeGymText('Fitness Park GmbH')).toBe('fitness park');
    expect(normalizeGymText('Kraftraum e. V.')).toBe('kraftraum');
    expect(normalizeGymText('Müller-Gym Straße')).toBe('mueller gym strasse');
    // Nur eine Rechtsform bleibt erhalten
    expect(normalizeGymText('GmbH')).toBe('gmbh');
  });

  it('finds mirrored gyms by name, provider, town and postcode', () => {
    expect(matchesGym(GYM, 'park')).toBe(true);
    expect(matchesGym(GYM, 'fitkette koeln')).toBe(true);
    expect(matchesGym(GYM, 'Köln 5067')).toBe(true);
    expect(matchesGym(GYM, 'berlin')).toBe(false);
    expect(matchesGym(GYM, '  ')).toBe(true);
  });

  it('measures distances like the server and needs coordinates on both sides', () => {
    expect(distanceMeters(GYM, { latitude: 50.9381, longitude: 6.9395 })).toBe(0);
    const meters = distanceMeters(GYM, { latitude: 50.9471, longitude: 6.9395 });
    expect(meters).toBeGreaterThan(990);
    expect(meters).toBeLessThan(1010);
    expect(
      distanceMeters({ latitude: null, longitude: null }, { latitude: 1, longitude: 1 }),
    ).toBeNull();
    expect(distanceMeters(GYM, null)).toBeNull();
  });

  it('replaces or removes a gym in all preference fields', () => {
    const preference = {
      homeGymId: 'local',
      favorites: ['a', 'local', 'g1'],
      lastUsed: { p1: 'local', p2: 'b' },
    };
    expect(replaceGymInPreference(preference, 'local', 'g1')).toEqual({
      homeGymId: 'g1',
      favorites: ['a', 'g1'],
      lastUsed: { p1: 'g1', p2: 'b' },
    });
    expect(replaceGymInPreference(preference, 'local', null)).toEqual({
      homeGymId: null,
      favorites: ['a', 'g1'],
      lastUsed: { p2: 'b' },
    });
    expect(replaceGymInPreference({ favorites: ['a'] }, 'local', 'g1')).toBeNull();
  });
});
