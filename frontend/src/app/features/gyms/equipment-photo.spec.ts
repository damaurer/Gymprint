import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import type { EquipmentCatalog } from '../../core/gyms/equipment-catalog';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import type { PhotoResult } from '../../core/gyms/equipment-photo';
import { EquipmentPhotoService } from '../../core/gyms/equipment-photo.service';
import { type GymEquipment, toGymEquipment } from '../../core/gyms/equipment';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SettingsService } from '../../core/settings/settings.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { EquipmentAddSheet, type EquipmentAddData } from './equipment-add-sheet';
import { EquipmentPhotoSheet } from './equipment-photo';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

const CATALOG: EquipmentCatalog = {
  revision: 1,
  version: '1/1',
  deviceTypes: [
    {
      id: 'eq-leg-press-45',
      kindId: 'eq-machine',
      nameDe: 'Beinpresse 45°',
      nameEn: 'Leg press 45°',
      libraryEquipment: ['machine'],
      weightKind: 'plates',
      weightMin: 0,
      weightMax: 400,
      weightStep: 1.25,
      adjustments: [],
      synonyms: [],
    },
    {
      id: 'eq-hack-squat',
      kindId: 'eq-machine',
      nameDe: 'Hackenschmidt-Maschine',
      nameEn: 'Hack squat',
      libraryEquipment: ['machine'],
      weightKind: 'plates',
      weightMin: null,
      weightMax: null,
      weightStep: null,
      adjustments: [],
      synonyms: [],
    },
  ],
  required: { 'eq-leg-press-45': ['x1', 'x2'], 'eq-hack-squat': ['x3'] },
  optional: {},
};

function candidate(
  deviceTypeId: string,
  confidence: number,
  features: string[] = [],
): PhotoResult['devices'][number]['candidates'][number] {
  return {
    deviceTypeId,
    typeModelId: `type-model-${deviceTypeId}`,
    confidence,
    manufacturer: null,
    model: null,
    features,
    catalogModel: null,
  };
}

const RESULT: PhotoResult = {
  devices: [
    {
      position: 'vorne',
      candidates: [
        candidate('eq-leg-press-45', 0.82, ['Schlitten im 45°-Winkel']),
        candidate('eq-hack-squat', 0.2),
      ],
    },
  ],
};

/** Zwei Geräte auf einem Foto: Beinpresse sicher, Hackenschmidt nur unsicher. */
const TWO_DEVICES: PhotoResult = {
  devices: [
    { position: 'vorne', candidates: [candidate('eq-leg-press-45', 0.9)] },
    { position: 'hinten', candidates: [candidate('eq-hack-squat', 0.3)] },
  ],
};

function providers({
  online = true,
  aiEnabled = true,
  catalog = {
    catalog: (): EquipmentCatalog | null => CATALOG,
    refresh: vi.fn(async (): Promise<void> => undefined),
  },
} = {}) {
  const prepare = vi.fn(
    async (file: Blob) => new Blob([await file.arrayBuffer()], { type: 'image/jpeg' }),
  );
  return {
    prepare,
    list: [
      provideTestTranslations(),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: EquipmentCatalogService, useValue: catalog },
      {
        provide: ExerciseLibraryService,
        useValue: {
          exercises: signal([
            libraryExercise({ id: 'x1', nameDe: 'Beinpresse' }),
            libraryExercise({ id: 'x2', nameDe: 'Wadenheben an der Beinpresse' }),
            libraryExercise({ id: 'x3', nameDe: 'Hackenschmidt-Kniebeuge' }),
          ]),
          refresh: vi.fn(),
        },
      },
      {
        provide: ConnectivityService,
        useValue: { online: signal(online), offline: signal(!online), markUnreachable: vi.fn() },
      },
      { provide: SettingsService, useValue: { aiEnabled: signal(aiEnabled) } },
    ],
  };
}

function fakeStore(inventory: readonly GymEquipment[] = []) {
  return {
    inGym: vi.fn(() => inventory),
    update: vi.fn(async () => undefined),
    search: vi.fn(async () => ({ models: [], offline: false })),
    model: vi.fn(async () => null),
    adopt: vi.fn(async () => 'e-new'),
    adoptAll: vi.fn(async (_gym: string, entries: readonly unknown[]) => ({
      kind: 'saved' as const,
      adopted: entries.length,
      failed: 0,
    })),
  };
}

async function photo(...names: string[]): Promise<void> {
  const input = screen.getByTestId('photo-file') as HTMLInputElement;
  const files = (names.length > 0 ? names : ['beinpresse.jpg']).map(
    (name) => new File([new Uint8Array([0xff, 0xd8, 0xff, 0xd9])], name, { type: 'image/jpeg' }),
  );
  Object.defineProperty(input, 'files', { value: files, configurable: true });
  fireEvent.change(input);
}

async function openPhoto(
  data: EquipmentAddData,
  store = fakeStore(),
  close = vi.fn(),
): Promise<{
  store: ReturnType<typeof fakeStore>;
  close: typeof close;
  http: HttpTestingController;
}> {
  const { list, prepare } = providers();
  await render(EquipmentAddSheet, {
    providers: [
      ...list,
      { provide: EquipmentStore, useValue: store },
      { provide: SHEET_DATA, useValue: data },
      { provide: SheetRef, useValue: { close } },
    ],
  });
  vi.spyOn(TestBed.inject(EquipmentPhotoService), 'prepare').mockImplementation(prepare);
  fireEvent.click(screen.getByRole('button', { name: 'Per Foto erkennen' }));
  return { store, close, http: TestBed.inject(HttpTestingController) };
}

describe('EquipmentAddSheet with photo', () => {
  it('recognizes a device from a photo and adopts the chosen type only after saving', async () => {
    const { list, prepare } = providers();
    const store = fakeStore();
    const close = vi.fn();
    const { container } = await render(EquipmentAddSheet, {
      providers: [
        ...list,
        { provide: EquipmentStore, useValue: store },
        { provide: SHEET_DATA, useValue: { gymId: 'g1' } satisfies EquipmentAddData },
        { provide: SheetRef, useValue: { close } },
      ],
    });
    vi.spyOn(TestBed.inject(EquipmentPhotoService), 'prepare').mockImplementation(prepare);
    const http = TestBed.inject(HttpTestingController);

    fireEvent.click(screen.getByRole('button', { name: 'Per Foto erkennen' }));
    expect(screen.getByText(/keine Personen, Gesichter oder Namensschilder/)).toBeTruthy();
    // Die Kamera startet nur über das Dateifeld nach Antippen, nie von selbst
    expect(screen.getByRole('button', { name: 'Foto aufnehmen' })).toBeTruthy();
    await expectNoA11yViolations(container);

    await photo();
    await vi.waitFor(() => expect(prepare).toHaveBeenCalled());
    const request = await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'));
    expect(request.request.method).toBe('POST');
    expect(request.request.headers.get('Content-Type')).toBe('image/jpeg');
    expect(request.request.body).toBeInstanceOf(Blob);
    request.flush(RESULT);

    await vi.waitFor(() => expect(screen.getAllByTestId('photo-candidate')).toHaveLength(2));
    expect(screen.getByText('Wahrscheinlich')).toBeTruthy();
    expect(screen.getByText('Unsicher')).toBeTruthy();
    expect(screen.getByText(/Schlitten im 45°-Winkel/)).toBeTruthy();
    expect(screen.getByText('2 Übungen an diesem Gerät')).toBeTruthy();
    expect(screen.getByRole('group', { name: 'Gerät 1 · vorne' })).toBeTruthy();
    // Der wahrscheinlichste Kandidat ist vorausgewählt
    expect(
      (screen.getByRole('radio', { name: /Beinpresse 45°/ }) as HTMLInputElement).checked,
    ).toBe(true);
    await expectNoA11yViolations(container);
    expect(store.adopt).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: 'Gerät übernehmen' }));
    await vi.waitFor(() => expect(screen.getByTestId('equipment-chosen')).toBeTruthy());
    expect(store.adopt).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await vi.waitFor(() => expect(close).toHaveBeenCalledWith({ kind: 'adopted', id: 'e-new' }));
    expect(store.adopt).toHaveBeenCalledWith(
      'g1',
      expect.objectContaining({
        id: 'type-model-eq-leg-press-45',
        deviceTypeId: 'eq-leg-press-45',
        origin: 'type',
      }),
      expect.objectContaining({ quantity: 1 }),
    );
    http.verify();
  });

  it('reloads the catalog mirror when it does not know a recognized type yet', async () => {
    const mirror = signal<EquipmentCatalog | null>(null);
    const catalog = {
      catalog: () => mirror(),
      refresh: vi.fn(async () => mirror.set(CATALOG)),
    };
    const { list, prepare } = providers({ catalog });
    await render(EquipmentAddSheet, {
      providers: [
        ...list,
        { provide: EquipmentStore, useValue: fakeStore() },
        { provide: SHEET_DATA, useValue: { gymId: 'g1' } },
        { provide: SheetRef, useValue: { close: vi.fn() } },
      ],
    });
    vi.spyOn(TestBed.inject(EquipmentPhotoService), 'prepare').mockImplementation(prepare);
    fireEvent.click(screen.getByRole('button', { name: 'Per Foto erkennen' }));
    await photo();
    const request = await vi.waitFor(() =>
      TestBed.inject(HttpTestingController).expectOne('/api/ai/equipment-photo'),
    );
    request.flush(RESULT);

    await vi.waitFor(() => expect(screen.getAllByTestId('photo-candidate')).toHaveLength(2));
    expect(catalog.refresh).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('photo-none')).toBeNull();
  });

  it('recognizes several devices on several photos with a scan animation and adopts them at once', async () => {
    const { store, close, http } = await openPhoto({ gymId: 'g1', area: 'Kraft' });

    await photo('a.jpg', 'b.jpg');
    const first = await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'));
    // Animation: die Fotos als Vorschau, das aktuelle mit Lichtstreifen, dazu der Fortschritt
    const working = screen.getByTestId('photo-working');
    expect(working.textContent).toContain('Foto 1 von 2 wird ausgewertet');
    expect(working.querySelectorAll('.thumb')).toHaveLength(2);
    expect(working.querySelectorAll('.thumb')[0].classList).toContain('gp-scan');
    first.flush(TWO_DEVICES);
    const second = await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'));
    expect(screen.getByTestId('photo-working').textContent).toContain('Foto 2 von 2');
    expect(screen.getByTestId('photo-working').querySelectorAll('.thumb')[1].classList).toContain(
      'gp-scan',
    );
    second.flush(RESULT);

    await vi.waitFor(() => expect(screen.getAllByTestId('photo-device')).toHaveLength(3));
    expect(screen.getByText(/3 Geräte erkannt/)).toBeTruthy();
    expect(screen.getByRole('group', { name: 'Foto 1 · Gerät 1 · vorne' })).toBeTruthy();
    expect(screen.getByRole('group', { name: 'Foto 1 · Gerät 2 · hinten' })).toBeTruthy();
    expect(screen.getByRole('group', { name: 'Foto 2 · Gerät 3 · vorne' })).toBeTruthy();
    // Unsichere Geräte sind nicht vorausgewählt
    expect(screen.getByRole('button', { name: '2 Geräte übernehmen' })).toBeTruthy();
    const hinten = screen.getByRole('group', { name: 'Foto 1 · Gerät 2 · hinten' });
    fireEvent.click(hinten.querySelector('input[type="radio"]') as HTMLInputElement);
    fireEvent.click(screen.getByRole('button', { name: '3 Geräte übernehmen' }));

    await vi.waitFor(() => expect(close).toHaveBeenCalledWith({ kind: 'adoptedMany', count: 3 }));
    expect(store.adopt).not.toHaveBeenCalled();
    const entries = store.adoptAll.mock.calls[0][1] as {
      model: { deviceTypeId: string };
      values: { quantity: number; area: string };
    }[];
    expect(entries.map((entry) => entry.model.deviceTypeId)).toEqual([
      'eq-leg-press-45',
      'eq-hack-squat',
      'eq-leg-press-45',
    ]);
    expect(
      entries.every((entry) => entry.values.quantity === 1 && entry.values.area === 'Kraft'),
    ).toBe(true);
    http.verify();
  });

  it('returns several devices to the checklist and keeps the results of other photos', async () => {
    const { store, close, http } = await openPhoto({ gymId: 'g1', mode: 'pick' });

    await photo('a.jpg', 'b.jpg');
    (await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'))).flush(TWO_DEVICES);
    (await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'))).flush(
      { reason: 'provider_failing' },
      { status: 503, statusText: 'Unavailable' },
    );
    await vi.waitFor(() => expect(screen.getAllByTestId('photo-device')).toHaveLength(2));
    expect(screen.getByTestId('photo-notes').textContent).toContain(
      '1 Foto ließ sich nicht auswerten',
    );
    const hinten = screen.getByRole('group', { name: 'Gerät 2 · hinten' });
    fireEvent.click(hinten.querySelector('input[type="radio"]') as HTMLInputElement);
    fireEvent.click(screen.getByRole('button', { name: '2 Geräte übernehmen' }));

    await vi.waitFor(() =>
      expect(close).toHaveBeenCalledWith(
        expect.objectContaining({
          kind: 'picked',
          items: [
            expect.objectContaining({
              model: expect.objectContaining({ deviceTypeId: 'eq-leg-press-45' }),
            }),
            expect.objectContaining({
              model: expect.objectContaining({ deviceTypeId: 'eq-hack-squat' }),
            }),
          ],
        }),
      ),
    );
    expect(store.adoptAll).not.toHaveBeenCalled();
  });

  it('asks whether to add one more when the recognized device is already in the gym', async () => {
    const legPress = toGymEquipment({
      id: 'e1',
      gymId: 'g1',
      modelId: 'type-model-eq-leg-press-45',
      deviceTypeId: 'eq-leg-press-45',
      name: 'Beinpresse 45°',
      quantity: 2,
    });
    const store = fakeStore([legPress]);
    const close = vi.fn();
    const { http } = await openPhoto({ gymId: 'g1' }, store, close);
    await photo();
    (await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'))).flush(RESULT);
    await vi.waitFor(() => expect(screen.getAllByTestId('photo-device')).toHaveLength(1));

    expect(screen.getByTestId('photo-in-gym').textContent).toContain('Schon im Gym: 2 Geräte');
    const question = screen.getByRole('group', { name: /schon hinterlegt \(2 Geräte\)/ });
    expect(question).toBeTruthy();
    // Ohne Antwort kommt nichts dazu
    expect(
      (screen.getByRole('radio', { name: 'Nein, nichts hinzufügen' }) as HTMLInputElement).checked,
    ).toBe(true);
    expect(
      (screen.getByRole('button', { name: '0 Geräte übernehmen' }) as HTMLButtonElement).disabled,
    ).toBe(true);
    await expectNoA11yViolations(document.body);

    fireEvent.click(screen.getByRole('radio', { name: 'Ja, eines hinzufügen (dann 3)' }));
    fireEvent.click(screen.getByRole('button', { name: 'Gerät übernehmen' }));
    await vi.waitFor(() => expect(close).toHaveBeenCalledWith({ kind: 'adopted', id: 'e1' }));
    expect(store.update).toHaveBeenCalledWith(legPress, { quantity: 3 });
    expect(store.adopt).not.toHaveBeenCalled();
    expect(store.adoptAll).not.toHaveBeenCalled();
  });

  it('lets a device be left out', async () => {
    const { http } = await openPhoto({ gymId: 'g1' });
    await photo();
    (await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'))).flush(RESULT);
    await vi.waitFor(() => expect(screen.getAllByTestId('photo-device')).toHaveLength(1));
    fireEvent.click(screen.getByRole('radio', { name: 'Nicht übernehmen' }));
    expect(
      (screen.getByRole('button', { name: '0 Geräte übernehmen' }) as HTMLButtonElement).disabled,
    ).toBe(true);
  });

  it('shows the limit and keeps the manual search', async () => {
    const { list, prepare } = providers();
    await render(EquipmentAddSheet, {
      providers: [
        ...list,
        { provide: EquipmentStore, useValue: fakeStore() },
        { provide: SHEET_DATA, useValue: { gymId: 'g1' } },
        { provide: SheetRef, useValue: { close: vi.fn() } },
      ],
    });
    vi.spyOn(TestBed.inject(EquipmentPhotoService), 'prepare').mockImplementation(prepare);
    fireEvent.click(screen.getByRole('button', { name: 'Per Foto erkennen' }));
    await photo();
    const request = await vi.waitFor(() =>
      TestBed.inject(HttpTestingController).expectOne('/api/ai/equipment-photo'),
    );
    request.flush({ errorKey: 'error.tooManyRequests' }, { status: 429, statusText: 'Too Many' });
    await vi.waitFor(() =>
      expect(screen.getByRole('alert').textContent).toContain('keine Erkennungen mehr frei'),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Von Hand suchen' }));
    expect(screen.getByRole('searchbox', { name: 'Gerät suchen' })).toBeTruthy();
  });

  it('hides the button without AI and disables it offline', async () => {
    const off = providers({ aiEnabled: false });
    await render(EquipmentAddSheet, {
      providers: [
        ...off.list,
        { provide: EquipmentStore, useValue: fakeStore() },
        { provide: SHEET_DATA, useValue: { gymId: 'g1' } },
        { provide: SheetRef, useValue: { close: vi.fn() } },
      ],
    });
    expect(screen.queryByRole('button', { name: 'Per Foto erkennen' })).toBeNull();
    expect(screen.getByRole('searchbox', { name: 'Gerät suchen' })).toBeTruthy();
  });

  it('is disabled offline', async () => {
    const offline = providers({ online: false });
    await render(EquipmentAddSheet, {
      providers: [
        ...offline.list,
        { provide: EquipmentStore, useValue: fakeStore() },
        { provide: SHEET_DATA, useValue: { gymId: 'g1' } },
        { provide: SheetRef, useValue: { close: vi.fn() } },
      ],
    });
    const button = screen.getByRole('button', { name: 'Per Foto erkennen' }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(screen.getByText(/Die Erkennung braucht eine Verbindung/)).toBeTruthy();
  });
});

describe('EquipmentPhotoSheet', () => {
  it('returns an exercise of the recognized device that is not yet in the workout', async () => {
    const { list, prepare } = providers();
    const close = vi.fn();
    const { container } = await render(EquipmentPhotoSheet, {
      providers: [
        ...list,
        { provide: SHEET_DATA, useValue: { exclude: ['x1'] } },
        { provide: SheetRef, useValue: { close } },
      ],
    });
    vi.spyOn(TestBed.inject(EquipmentPhotoService), 'prepare').mockImplementation(prepare);
    await photo();
    const request = await vi.waitFor(() =>
      TestBed.inject(HttpTestingController).expectOne('/api/ai/equipment-photo'),
    );
    request.flush(RESULT);
    await vi.waitFor(() => expect(screen.getAllByTestId('photo-candidate')).toHaveLength(2));
    expect(screen.queryByRole('button', { name: 'Beinpresse' })).toBeNull();
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: 'Wadenheben an der Beinpresse' }));
    expect(close).toHaveBeenCalledWith('x2');
  });
});
