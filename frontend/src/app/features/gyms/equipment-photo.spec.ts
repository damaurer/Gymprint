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

const RESULT: PhotoResult = {
  candidates: [
    {
      deviceTypeId: 'eq-leg-press-45',
      typeModelId: 'type-model-leg-press',
      confidence: 0.82,
      manufacturer: null,
      model: null,
      features: ['Schlitten im 45°-Winkel'],
      catalogModel: null,
    },
    {
      deviceTypeId: 'eq-hack-squat',
      typeModelId: 'type-model-hack',
      confidence: 0.2,
      manufacturer: null,
      model: null,
      features: [],
      catalogModel: null,
    },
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

function fakeStore() {
  return {
    search: vi.fn(async () => ({ models: [], offline: false })),
    model: vi.fn(async () => null),
    adopt: vi.fn(async () => 'e-new'),
  };
}

async function photo(name = 'beinpresse.jpg'): Promise<void> {
  const input = screen.getByTestId('photo-file') as HTMLInputElement;
  const file = new File([new Uint8Array([0xff, 0xd8, 0xff, 0xd9])], name, { type: 'image/jpeg' });
  Object.defineProperty(input, 'files', { value: [file], configurable: true });
  fireEvent.change(input);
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
    await expectNoA11yViolations(container);
    expect(store.adopt).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: 'Beinpresse 45° wählen' }));
    await vi.waitFor(() => expect(screen.getByTestId('equipment-chosen')).toBeTruthy());
    expect(store.adopt).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await vi.waitFor(() => expect(close).toHaveBeenCalledWith({ kind: 'adopted', id: 'e-new' }));
    expect(store.adopt).toHaveBeenCalledWith(
      'g1',
      expect.objectContaining({
        id: 'type-model-leg-press',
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
