import { computed, signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import type { GymChoiceData } from '../../core/gyms/current-gym.service';
import type { Gym } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { GymChoiceSheet } from './gym-choice-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

function gym(id: string, name: string, overrides: Partial<Gym> = {}): Gym {
  return {
    id,
    version: 1,
    name,
    providerId: null,
    providerName: null,
    address: null,
    postalCode: '50672',
    city: 'Köln',
    country: 'DE',
    latitude: 50.94,
    longitude: 6.94,
    status: 'active',
    ...overrides,
  } as Gym;
}

const HOME = gym('home', 'Studio Mitte');
const SUED = gym('sued', 'FitKette Süd', { providerId: 'p1', providerName: 'FitKette' });
const WEST = gym('west', 'FitKette West', { providerId: 'p1', providerName: 'FitKette' });
const FAV = gym('fav', 'Kraftraum Nord');

async function setup(data: GymChoiceData, preference = { homeGymId: 'home', providerId: 'p1' }) {
  const close = vi.fn();
  const gyms = signal([HOME, SUED, WEST, FAV]);
  const search = vi.fn(async () => ({
    hits: [{ gym: gym('found', 'Muckibude'), distanceMeters: null }],
    total: 1,
    offline: false,
  }));
  const result = await render(GymChoiceSheet, {
    providers: [
      provideTestTranslations(),
      { provide: SheetRef, useValue: { close } },
      { provide: SHEET_DATA, useValue: data },
      {
        provide: GymStore,
        useValue: {
          gyms,
          homeGymId: computed(() => preference.homeGymId),
          providerId: computed(() => preference.providerId),
          favorites: signal(['fav', 'home']),
          mirrored: (id: string) => gyms().find((item) => item.id === id) ?? null,
          search,
        },
      },
    ],
  });
  return { ...result, close, search };
}

describe('GymChoiceSheet (#86)', () => {
  it('zeigt festes Gym, Standorte des Anbieters und Favoriten je einmal und markiert das aktuelle', async () => {
    const { container, close } = await setup({ currentId: 'sued' });
    expect(screen.getByRole('heading', { name: 'Festes Gym' })).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'Standorte von FitKette' })).toBeTruthy();
    const options = screen.getAllByTestId('gym-choice-option');
    expect(options.map((item) => item.dataset['gym'])).toEqual(['home', 'sued', 'west', 'fav']);
    expect(options[1]!.getAttribute('aria-pressed')).toBe('true');
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: /FitKette West/ }));
    expect(close).toHaveBeenCalledWith({ gymId: 'west', gym: WEST });
  });

  it('stellt Gyms in der Nähe mit Entfernung voran', async () => {
    await setup({ nearby: [{ gym: WEST, distanceMeters: 80 }], currentId: null });
    const options = screen.getAllByTestId('gym-choice-option');
    expect(options[0]!.dataset['gym']).toBe('west');
    expect(options[0]!.textContent).toContain('80 m');
    expect(screen.getByTestId('gym-choice-none').getAttribute('aria-pressed')).toBe('true');
  });

  it('sucht weitere Gyms und bietet „Ohne Gym“ und „Gym anlegen“ an', async () => {
    const { fixture, close, search } = await setup({});
    fireEvent.input(screen.getByRole('searchbox', { name: 'Gym suchen' }), {
      target: { value: 'Mucki' },
    });
    await vi.waitFor(() => expect(search).toHaveBeenCalledWith('Mucki'));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(screen.getAllByTestId('gym-choice-option').map((item) => item.dataset['gym'])).toEqual([
      'found',
    ]);
    fireEvent.click(screen.getByRole('button', { name: 'Ohne Gym trainieren' }));
    expect(close).toHaveBeenLastCalledWith({ none: true });
    fireEvent.click(screen.getByRole('button', { name: 'Gym anlegen' }));
    expect(close).toHaveBeenLastCalledWith({ create: true });
  });

  it('bietet im Training kein „Gym anlegen“ an', async () => {
    await setup({ withoutCreate: true });
    expect(screen.queryByTestId('gym-choice-create')).toBeNull();
  });
});
