import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { computed, signal } from '@angular/core';
import { DeferBlockState, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import type { DuplicateCandidate, Gym, GymPreference } from '../../core/gyms/gym';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { GymStore, type LocalGymState } from '../../core/gyms/gym.service';
import type { EndedHomegym } from '../../core/gyms/homegym';
import { HomegymShareService } from '../../core/gyms/homegym.service';
import { GymHistoryStore } from '../../core/gyms/gym-history.service';
import { CURRENT_LOCATION, LocationError } from '../../core/gyms/location';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { ConflictChoiceService } from '../../layout/conflict-choice.service';
import { ShellStateService } from '../../layout/shell-state.service';
import { LocalStore } from '../../core/offline/local-store.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { fakeExecutability, provideFakeExecutability } from '../../../testing/executability';
import { provideTestTranslations } from '../../../testing/translations';
import { MyGym } from '../settings/my-gym';
import { GymNew } from './gym-new';
import { GymPage } from './gym-page';
import { GymSearch } from './gym-search';
import { HomegymNewSheet } from './homegym-new-sheet';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';

const MITTE: Gym = {
  id: 'g1',
  version: 2,
  name: 'Studio Mitte',
  providerId: 'p1',
  providerName: 'FitKette',
  address: 'Hohenzollernring 2',
  postalCode: '50672',
  city: 'Köln',
  country: 'DE',
  latitude: 50.94,
  longitude: 6.94,
  status: 'active',
  updatedAt: '2026-11-24T08:00:00Z',
};
const NORD: Gym = {
  ...MITTE,
  id: 'g2',
  name: 'Kraftraum Nord',
  providerId: null,
  providerName: null,
  status: 'blocked',
};

/** GymStore mit Signals statt IndexedDB; Methoden als Spione. */
function fakeStore({
  gyms = [MITTE, NORD],
  preference = null,
  states = new Map(),
}: {
  gyms?: Gym[];
  preference?: Partial<GymPreference> | null;
  states?: Map<string, LocalGymState>;
} = {}) {
  const pref = signal(preference);
  const store = {
    gyms: signal(gyms),
    preference: pref,
    localStates: signal(states),
    homeGymId: computed(() => pref()?.homeGymId ?? null),
    providerId: computed(() => pref()?.providerId ?? null),
    favorites: computed(() => pref()?.favorites ?? []),
    mirrored: (id: string) => store.gyms().find((gym) => gym.id === id) ?? null,
    isHome: (gym: Gym) => pref()?.homeGymId === gym.id,
    isProvider: (gym: Gym) => gym.providerId !== null && pref()?.providerId === gym.providerId,
    isFavorite: (gym: Gym) => (pref()?.favorites ?? []).includes(gym.id),
    search: vi.fn(),
    nearby: vi.fn(),
    load: vi.fn(async (id: string) => {
      const gym = store.gyms().find((item) => item.id === id);
      return gym ? { gym, fromMirror: false } : null;
    }),
    duplicates: vi.fn(async (): Promise<DuplicateCandidate[] | null> => []),
    create: vi.fn(async () => 'new-id'),
    setHomeGym: vi.fn(async (id: string | null) =>
      pref.set({ ...pref(), homeGymId: id, providerId: null }),
    ),
    setProvider: vi.fn(async (id: string | null) =>
      pref.set({ ...pref(), providerId: id, homeGymId: null }),
    ),
    toggleFavorite: vi.fn(async () => true),
    resolveDuplicate: vi.fn(),
    createHome: vi.fn(async () => 'home-new'),
    deleteHome: vi.fn(async () => undefined),
  };
  return store;
}

/** Aktuelles Gym (#86) ohne IndexedDB und Standort. */
function fakeCurrentGym({ consent = false, blocked = false } = {}) {
  const on = signal(consent);
  return {
    consent: on,
    blocked: signal(blocked),
    setConsent: vi.fn(async (value: boolean) => on.set(value)),
    takeHere: vi.fn((): unknown => null),
    choose: vi.fn(async () => undefined),
  };
}

/** Teilen und Mitnutzen (#89) ohne IndexedDB. */
function fakeHomegyms(ended: EndedHomegym[] = []) {
  return {
    links: signal([]),
    ended: signal(ended),
    leave: vi.fn(async () => undefined),
    copy: vi.fn(async () => 'copy-id'),
    dismiss: vi.fn(async () => undefined),
    memberCount: vi.fn(async () => 0),
  };
}

function providers(
  store: ReturnType<typeof fakeStore>,
  {
    offline = false,
    locate = vi.fn(),
    currentGym = fakeCurrentGym(),
    confirm = vi.fn(async () => true),
    homegyms = fakeHomegyms(),
  } = {},
) {
  const library = signal([PUSH_UP, SQUAT, OWN_PLANK]);
  return [
    provideTestTranslations(),
    provideRouter([{ path: '**', children: [] }]),
    provideHttpClient(),
    provideHttpClientTesting(),
    { provide: GymStore, useValue: store },
    {
      provide: ConnectivityService,
      useValue: { offline: signal(offline), online: signal(!offline) },
    },
    { provide: CURRENT_LOCATION, useValue: locate },
    { provide: CurrentGymService, useValue: currentGym },
    { provide: ConfirmService, useValue: { confirm } },
    { provide: HomegymShareService, useValue: homegyms },
    { provide: LocalStore, useValue: { database: vi.fn() } },
    { provide: ConflictChoiceService, useValue: { choose: vi.fn() } },
    {
      provide: EquipmentStore,
      useValue: {
        items: signal([]),
        localStates: signal(new Map()),
        inGym: () => [],
        refresh: vi.fn(async () => true),
      },
    },
    { provide: ExerciseLibraryService, useValue: { exercises: library, refresh: vi.fn() } },
    // Menü der Kopfzeile (#88)
    { provide: ShellStateService, useValue: { headerAction: signal(null) } },
    // Verlauf (#88) als dritte Spalte auf dem Desktop
    {
      provide: GymHistoryStore,
      useValue: {
        reverts: signal(new Map()),
        inGym: () => [],
        refresh: vi.fn(async () => null),
        laterThan: () => [],
      },
    },
    provideFakeExecutability(fakeExecutability({ inGym: () => [], exercises: library })),
  ];
}

/** Homegyms (#89): eigenes, mitgenutzt zum Ansehen. */
const HOME: Gym = {
  ...MITTE,
  id: 'h1',
  name: 'Garage',
  kind: 'home',
  access: 'owner',
  providerId: null,
  providerName: null,
  address: null,
  postalCode: null,
  city: null,
  country: null,
  latitude: null,
  longitude: null,
};
const SHARED_HOME: Gym = { ...HOME, id: 'h2', name: 'Kellergym', access: 'view' };

const PUSH_UP = libraryExercise({ id: 'x-push', nameDe: 'Liegestütze', equipment: 'bodyweight' });
const SQUAT = libraryExercise({ id: 'x-squat', nameDe: 'Kniebeuge' });
const OWN_PLANK = libraryExercise({
  id: 'x-own-plank',
  nameDe: 'Eigene Planke',
  equipment: 'bodyweight',
  origin: 'member',
  visibility: 'private',
});

describe('GymSearch', () => {
  it('lists the own gyms without a query and searches by name, provider and place', async () => {
    const store = fakeStore({ preference: { homeGymId: 'g1', favorites: ['g2'] } });
    store.search.mockResolvedValue({
      hits: [{ gym: NORD, distanceMeters: null }],
      total: 1,
      offline: false,
    });
    const { container, fixture } = await render(GymSearch, { providers: providers(store) });

    expect(screen.getByRole('heading', { name: 'Deine Gyms' })).toBeTruthy();
    const mine = screen.getByTestId('gym-results');
    expect(mine.textContent).toContain('Studio Mitte');
    expect(mine.textContent).toContain('festes Gym');
    expect(mine.textContent).toContain('Favorit');
    expect(mine.textContent).toContain('gesperrt');
    await expectNoA11yViolations(container);

    fireEvent.input(screen.getByRole('searchbox', { name: 'Gym oder Ort' }), {
      target: { value: 'kraft' },
    });
    await vi.waitFor(() => expect(store.search).toHaveBeenCalledWith('kraft', null));
    await fixture.whenStable();
    expect(screen.getByRole('heading', { name: 'Treffer' })).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Kraftraum Nord' }).getAttribute('href')).toBe(
      '/gyms/g2',
    );
    expect(screen.getByRole('link', { name: /Gym hinzufügen/ }).getAttribute('href')).toBe(
      '/gyms/new?name=kraft',
    );
  });

  it('shows distances nearby without storing the location and explains a denied permission', async () => {
    const store = fakeStore();
    const locate = vi
      .fn()
      .mockResolvedValueOnce({ latitude: 50.9, longitude: 6.9, accuracy: 30 })
      .mockRejectedValueOnce(new LocationError('denied'));
    store.nearby.mockResolvedValue({
      hits: [{ gym: MITTE, distanceMeters: 350 }],
      total: 1,
      offline: false,
    });
    const { fixture } = await render(GymSearch, { providers: providers(store, { locate }) });

    const nearby = screen.getByRole('button', { name: 'In der Nähe' });
    fireEvent.click(nearby);
    await vi.waitFor(() => expect(store.nearby).toHaveBeenCalled());
    await fixture.whenStable();
    expect(nearby.getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByTestId('gym-results').textContent).toContain('350 m');

    fireEvent.click(nearby); // aus
    fireEvent.click(nearby); // erneut, jetzt verweigert
    await fixture.whenStable();
    expect(await screen.findByText(/Ohne Freigabe des Standorts/)).toBeTruthy();
  });

  it('says that offline only the mirrored gyms are searched', async () => {
    const store = fakeStore();
    await render(GymSearch, { providers: providers(store, { offline: true }) });
    expect(screen.getByTestId('gym-search-offline').textContent).toContain('Ohne Verbindung');
  });
});

describe('Homegyms (#89)', () => {
  it('lists own and shared home gyms, creates one by name and offers a copy of an ended one', async () => {
    const store = fakeStore({ gyms: [HOME, SHARED_HOME, MITTE] });
    const homegyms = fakeHomegyms([
      { gymId: 'h3', name: 'Altes Kellergym', endedAt: '2026-11-26T10:00:00Z', devices: [] },
    ]);
    const { container } = await render(GymSearch, { providers: providers(store, { homegyms }) });
    const mine = screen.getByTestId('gym-results');
    expect(mine.textContent).toContain('Garage');
    expect(mine.textContent).toContain('Homegym, geteilt mit dir');
    expect(mine.textContent).not.toContain('Studio Mitte');
    expect(screen.getByTestId('ended-homegym').textContent).toContain('Altes Kellergym');
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Eigenes Homegym als Kopie anlegen' }));
    await vi.waitFor(() => expect(homegyms.copy).toHaveBeenCalled());

    const open = vi
      .spyOn(TestBed.inject(SheetService), 'open')
      .mockReturnValue({ result: Promise.resolve('Garage 2') } as never);
    fireEvent.click(screen.getByRole('button', { name: 'Homegym anlegen' }));
    expect(open).toHaveBeenCalledWith(HomegymNewSheet, expect.anything());
    await vi.waitFor(() => expect(store.createHome).toHaveBeenCalledWith('Garage 2'));
    await vi.waitFor(() => expect(TestBed.inject(Router).url).toBe('/gyms/home-new/template'));
  });

  it('shows an own home gym without address and with “Teilen”', async () => {
    const store = fakeStore({ gyms: [HOME] });
    const { container, fixture } = await render(GymPage, {
      inputs: { id: 'h1' },
      providers: providers(store),
    });
    await fixture.whenStable();
    expect(await screen.findByRole('heading', { level: 2, name: 'Garage' })).toBeTruthy();
    expect(screen.getByText('Homegym')).toBeTruthy();
    expect(screen.getByTestId('gym-share')).toBeTruthy();
    expect(screen.queryByTestId('gym-shared')).toBeNull();
    expect(screen.getByTestId('equipment-add')).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('marks a view-only shared home gym and offers no maintenance', async () => {
    const store = fakeStore({ gyms: [SHARED_HOME] });
    const { container, fixture } = await render(GymPage, {
      inputs: { id: 'h2' },
      providers: providers(store),
    });
    await fixture.whenStable();
    expect(await screen.findByTestId('gym-shared')).toBeTruthy();
    expect(screen.getByText('Homegym, geteilt mit dir')).toBeTruthy();
    expect(screen.getByTestId('gym-view-only')).toBeTruthy();
    expect(screen.queryByTestId('gym-share')).toBeNull();
    expect(screen.queryByTestId('equipment-add')).toBeNull();
    await expectNoA11yViolations(container);
  });

  it('shows the ended notice instead of “not found” after access ended', async () => {
    const homegyms = fakeHomegyms([
      { gymId: 'h9', name: 'Kellergym', endedAt: '2026-11-26T10:00:00Z', devices: [] },
    ]);
    await render(GymPage, {
      inputs: { id: 'h9' },
      providers: providers(fakeStore(), { homegyms }),
    });
    expect(await screen.findByTestId('ended-homegym')).toBeTruthy();
    expect(screen.queryByRole('heading', { name: 'Gym nicht gefunden' })).toBeNull();
  });
});

describe('HomegymNewSheet', () => {
  it('suggests “Homegym” and returns the trimmed name', async () => {
    const close = vi.fn();
    const { container } = await render(HomegymNewSheet, {
      providers: [provideTestTranslations(), { provide: SheetRef, useValue: { close } }],
    });
    const name = screen.getByRole('textbox', { name: /Name/ });
    expect((name as HTMLInputElement).value).toBe('Homegym');
    await expectNoA11yViolations(container);
    fireEvent.input(name, { target: { value: '   ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Anlegen und Geräte erfassen' }));
    expect(close).not.toHaveBeenCalled();
    fireEvent.input(name, { target: { value: ' Garage ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Anlegen und Geräte erfassen' }));
    expect(close).toHaveBeenCalledWith('Garage');
  });
});

describe('GymPage', () => {
  it('shows head, counters and tabs and sets fixed gym, provider and favourite', async () => {
    const store = fakeStore();
    const { container, fixture } = await render(GymPage, {
      inputs: { id: 'g1' },
      providers: providers(store),
    });
    await fixture.whenStable();

    expect(await screen.findByRole('heading', { level: 2, name: 'Studio Mitte' })).toBeTruthy();
    expect(screen.getByText('FitKette · Hohenzollernring 2, 50672 Köln')).toBeTruthy();
    expect(screen.getByText(/zuletzt aktualisiert/)).toBeTruthy();
    expect(screen.getByRole('tab', { name: 'Geräte' }).getAttribute('aria-selected')).toBe('true');
    expect(screen.getByRole('tab', { name: 'Ausführbare Übungen' })).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Als festes Gym hinterlegen' }));
    await vi.waitFor(() => expect(store.setHomeGym).toHaveBeenCalledWith('g1'));
    await fixture.whenStable();
    expect(screen.getByTestId('gym-is-home').textContent).toContain('Festes Gym');

    fireEvent.click(screen.getByRole('button', { name: 'Anbieter hinterlegen' }));
    await vi.waitFor(() => expect(store.setProvider).toHaveBeenCalledWith('p1'));
    fireEvent.click(screen.getByRole('button', { name: 'Favorit' }));
    await vi.waitFor(() => expect(store.toggleFavorite).toHaveBeenCalledWith('g1'));
  });

  it('marks blocked gyms, hides the provider action without provider and explains a local duplicate', async () => {
    const store = fakeStore({
      states: new Map([['g2', { kind: 'duplicate', conflictId: 'c1', existingId: 'g1' }]]),
    });
    const { container, fixture } = await render(GymPage, {
      inputs: { id: 'g2' },
      providers: providers(store),
    });
    await fixture.whenStable();

    expect(await screen.findByText(/Dieses Gym ist gesperrt/)).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Anbieter hinterlegen' })).toBeNull();
    expect(screen.getByTestId('gym-local-state').textContent).toContain('Dieses Gym gibt es schon');
    expect(screen.getByRole('button', { name: 'Klären' })).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('lists the exercises possible here and excludes one for the whole gym', async () => {
    const { container, fixture } = await render(GymPage, {
      inputs: { id: 'g1' },
      providers: providers(fakeStore()),
    });
    await fixture.whenStable();
    expect((await screen.findByTestId('gym-exercise-count')).textContent).toBe('2');
    fireEvent.click(screen.getByRole('tab', { name: 'Ausführbare Übungen' }));
    await fixture.whenStable();
    // Die Liste ist nachgeladen (#280)
    for (const block of await fixture.getDeferBlocks())
      await block.render(DeferBlockState.Complete);
    expect(await screen.findByText('Liegestütze')).toBeTruthy();
    expect(screen.getAllByText('ohne Gerät')).toHaveLength(2);
    expect(screen.queryByText('Kniebeuge')).toBeNull();
    // Eigene, nicht vorgeschlagene Übung: zählt für die Person, lässt sich aber nicht für alle ausschließen
    expect(screen.getByText('Eigene Planke')).toBeTruthy();
    expect(
      screen.queryByRole('button', { name: 'Eigene Planke ist hier nicht möglich' }),
    ).toBeNull();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Liegestütze ist hier nicht möglich' }));
    const executability = TestBed.inject(ExecutabilityService) as unknown as ReturnType<
      typeof fakeExecutability
    >;
    await vi.waitFor(() =>
      expect(executability.setOverride).toHaveBeenCalledWith('g1', 'x-push', null, 'excluded'),
    );
    await vi.waitFor(() => expect(screen.getByTestId('gym-exercise-count').textContent).toBe('1'));
    expect(screen.getByText('Ausgeschlossen · 1')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Liegestütze wieder zulassen' }));
    await vi.waitFor(() => expect(screen.getByTestId('gym-exercise-count').textContent).toBe('2'));
  });

  it('says when a gym does not exist', async () => {
    await render(GymPage, { inputs: { id: 'nope' }, providers: providers(fakeStore()) });
    expect(await screen.findByRole('heading', { name: 'Gym nicht gefunden' })).toBeTruthy();
  });
});

describe('GymNew', () => {
  afterEach(() => vi.useRealTimers());

  it('shows similar gyms while typing and leads to the existing one', async () => {
    vi.useFakeTimers();
    const store = fakeStore();
    store.duplicates.mockResolvedValue([
      {
        gym: NORD,
        similarity: 0.6,
        reasons: ['similarName', 'sameCity', 'nearby'],
        distanceMeters: 120,
      },
    ]);
    const { fixture } = await render(GymNew, { providers: providers(store) });

    fireEvent.input(screen.getByRole('textbox', { name: /Name/ }), {
      target: { value: 'Kraftraum' },
    });
    fireEvent.input(screen.getByRole('textbox', { name: /Ort/ }), { target: { value: 'Köln' } });
    await vi.advanceTimersByTimeAsync(500);
    await fixture.whenStable();

    expect(store.duplicates).toHaveBeenLastCalledWith(
      expect.objectContaining({ name: 'Kraftraum', city: 'Köln', country: 'DE' }),
    );
    const similar = screen.getByTestId('gym-similar');
    expect(similar.textContent).toContain('ähnlicher Name · im selben Ort · 120 m entfernt');
    expect(screen.getByRole('link', { name: 'Das ist es' }).getAttribute('href')).toBe(
      '/gyms/g2?offer=1',
    );
    expect(screen.getByRole('button', { name: 'Trotzdem neu anlegen' })).toBeTruthy();
    vi.useRealTimers();
    await expectNoA11yViolations(fixture.nativeElement);
  });

  it('requires name and town, creates the gym and continues to the equipment list', async () => {
    const store = fakeStore();
    const { fixture } = await render(GymNew, { providers: providers(store) });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);

    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    await fixture.whenStable();
    expect(screen.getByText('Gib den Namen des Gyms ein.')).toBeTruthy();
    expect(screen.getByText('Gib den Ort ein.')).toBeTruthy();
    expect(store.create).not.toHaveBeenCalled();

    fireEvent.input(screen.getByRole('textbox', { name: /Name/ }), {
      target: { value: 'Kraftraum Süd' },
    });
    fireEvent.input(screen.getByRole('textbox', { name: /Ort/ }), { target: { value: 'Köln' } });
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    await vi.waitFor(() => expect(store.create).toHaveBeenCalled());
    expect(store.create).toHaveBeenCalledWith(
      expect.objectContaining({
        name: 'Kraftraum Süd',
        city: 'Köln',
        createDespiteDuplicates: false,
      }),
    );
    await vi.waitFor(() =>
      expect(navigate).toHaveBeenCalledWith(['/gyms', 'new-id', 'manufacturers'], {
        replaceUrl: true,
      }),
    );
  });
});

describe('GymNew aus „Gym hier anlegen“ (#86)', () => {
  it('übernimmt den Standort der Bestimmung als Koordinaten und setzt das neue Gym als aktuelles', async () => {
    const store = fakeStore();
    const currentGym = fakeCurrentGym();
    const here = { latitude: 50.940_123, longitude: 6.940_249, accuracy: 20 };
    currentGym.takeHere.mockReturnValue(here);
    const locate = vi.fn();
    await render(GymNew, {
      providers: [
        ...providers(store, { currentGym, locate }),
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { queryParamMap: convertToParamMap({ here: '1' }) } },
        },
      ],
    });
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    expect(await screen.findByText(/Standort übernommen/)).toBeTruthy();
    expect(locate).not.toHaveBeenCalled();

    fireEvent.input(screen.getByRole('textbox', { name: /Name/ }), {
      target: { value: 'Kraftraum Süd' },
    });
    fireEvent.input(screen.getByRole('textbox', { name: /Ort/ }), { target: { value: 'Köln' } });
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    await vi.waitFor(() =>
      expect(store.create).toHaveBeenCalledWith(
        expect.objectContaining({ latitude: 50.9401, longitude: 6.9402, address: '' }),
      ),
    );
    await vi.waitFor(() =>
      expect(currentGym.choose).toHaveBeenCalledWith(
        { id: 'new-id', name: 'Kraftraum Süd' },
        'location',
      ),
    );
  });

  it('nimmt den Standort auf Wunsch wieder heraus', async () => {
    const store = fakeStore();
    const locate = vi.fn(async () => ({ latitude: 48.1, longitude: 11.5, accuracy: 30 }));
    await render(GymNew, { providers: providers(store, { locate }) });
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);

    fireEvent.click(screen.getByRole('button', { name: 'Meinen Standort verwenden' }));
    fireEvent.click(await screen.findByRole('button', { name: 'Standort nicht verwenden' }));
    fireEvent.input(screen.getByRole('textbox', { name: /Name/ }), {
      target: { value: 'Kraftraum Nord' },
    });
    fireEvent.input(screen.getByRole('textbox', { name: /Ort/ }), {
      target: { value: 'München' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    await vi.waitFor(() =>
      expect(store.create).toHaveBeenCalledWith(
        expect.objectContaining({ latitude: null, longitude: null }),
      ),
    );
  });
});

describe('MyGym: Gym-Erkennung (#86)', () => {
  it('schaltet erst nach dem Erklärtext ein und bleibt nach „Abbrechen“ aus', async () => {
    const store = fakeStore();
    const currentGym = fakeCurrentGym();
    const confirm = vi.fn(async () => false);
    const { container, fixture } = await render(MyGym, {
      providers: providers(store, { currentGym, confirm }),
    });
    const toggle = () =>
      screen.getByRole('switch', { name: /Gym automatisch erkennen/ }) as HTMLInputElement;
    expect(toggle().checked).toBe(false);
    await expectNoA11yViolations(container);

    fireEvent.click(toggle());
    await fixture.whenStable();
    expect(confirm).toHaveBeenCalledWith(
      expect.objectContaining({ title: 'Gym automatisch erkennen?', confirmLabel: 'Zustimmen' }),
    );
    expect(currentGym.setConsent).not.toHaveBeenCalled();
    fixture.detectChanges();
    await vi.waitFor(() => expect(toggle().checked).toBe(false));

    confirm.mockResolvedValue(true);
    fireEvent.click(toggle());
    await vi.waitFor(() => expect(currentGym.setConsent).toHaveBeenCalledWith(true));
    fixture.detectChanges();
    expect(toggle().checked).toBe(true);

    // Widerruf wirkt sofort, ohne Rückfrage
    confirm.mockClear();
    fireEvent.click(toggle());
    await vi.waitFor(() => expect(currentGym.setConsent).toHaveBeenLastCalledWith(false));
    expect(confirm).not.toHaveBeenCalled();
  });

  it('erklärt eine abgelehnte Browserfreigabe', async () => {
    const store = fakeStore();
    const { container } = await render(MyGym, {
      providers: providers(store, { currentGym: fakeCurrentGym({ consent: true, blocked: true }) }),
    });
    expect(screen.getByTestId('gym-detect-blocked').textContent).toContain(
      'Standortfreigabe abgelehnt',
    );
    await expectNoA11yViolations(container);
  });
});

describe('MyGym', () => {
  it('shows fixed gym and favourites and removes them', async () => {
    const store = fakeStore({ preference: { homeGymId: 'g1', favorites: ['g2'] } });
    const { container } = await render(MyGym, { providers: providers(store) });

    expect(screen.getByTestId('my-gym-home').textContent).toContain('Studio Mitte');
    expect(screen.getByTestId('my-gym-favorites').textContent).toContain('Kraftraum Nord');
    await expectNoA11yViolations(container);

    fireEvent.click(
      screen.getByRole('button', { name: 'Kraftraum Nord aus den Favoriten entfernen' }),
    );
    expect(store.toggleFavorite).toHaveBeenCalledWith('g2');
    fireEvent.click(screen.getAllByRole('button', { name: 'Entfernen' })[0]);
    expect(store.setHomeGym).toHaveBeenCalledWith(null);
  });

  it('shows the own contribution online only (#90)', async () => {
    const store = fakeStore({ preference: { homeGymId: 'g1', favorites: [] } });
    const { fixture } = await render(MyGym, { providers: providers(store) });
    TestBed.inject(HttpTestingController)
      .expectOne('/api/account/gym-contribution')
      .flush({ confirmed: 12, maintained: 3 });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(screen.getByTestId('my-gym-contribution').textContent).toContain(
      '12 Geräte bestätigt · 3 Geräte gepflegt',
    );
    expect(screen.getByText('Nur du siehst diese Zahlen.')).toBeTruthy();
  });

  it('explains that the contribution needs a connection (#90)', async () => {
    const store = fakeStore({ preference: { homeGymId: null, favorites: [] } });
    await render(MyGym, { providers: providers(store, { offline: true }) });
    TestBed.inject(HttpTestingController).expectNone('/api/account/gym-contribution');
    expect(screen.getByTestId('my-gym-contribution').textContent).toContain(
      'nur mit Verbindung abrufbar',
    );
  });
});
