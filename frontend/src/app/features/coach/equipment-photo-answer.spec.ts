import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { type GymEquipment, toGymEquipment } from '../../core/gyms/equipment';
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
import { EquipmentPhotoAnswer } from './equipment-photo-answer';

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
  devices: [
    {
      position: 'vorne',
      explanation:
        'Beinpresse im 45°-Winkel: Du drückst den Schlitten mit den Füßen nach oben. Sie trainiert vor allem Oberschenkel und Gesäß.',
      candidates: [
        {
          deviceTypeId: 'eq-leg-press-45',
          typeModelId: 'type-model-eq-leg-press-45',
          confidence: 0.82,
          manufacturer: null,
          model: null,
          features: [],
          catalogModel: null,
        },
        {
          deviceTypeId: 'eq-hack-squat',
          typeModelId: 'type-model-eq-hack-squat',
          confidence: 0.2,
          manufacturer: null,
          model: null,
          features: [],
          catalogModel: null,
        },
      ],
    },
  ],
};

async function open({ gymId = 'g1' as string | null, inventory = [] as GymEquipment[] } = {}) {
  const adopt = vi.fn(async () => 'new-item');
  const update = vi.fn(async () => undefined);
  const openChoice = vi.fn(async () => undefined);
  // Die Erkennung startet beim Anzeigen; Verkleinern über das Canvas gibt es in jsdom nicht
  vi.spyOn(EquipmentPhotoService.prototype, 'prepare').mockImplementation(
    async (file: Blob) => new Blob([await file.arrayBuffer()], { type: 'image/jpeg' }),
  );
  const { container } = await render(EquipmentPhotoAnswer, {
    inputs: { photo: new Blob([new Uint8Array([0xff, 0xd8])], { type: 'image/jpeg' }) },
    providers: [
      provideTestTranslations(),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      {
        provide: EquipmentCatalogService,
        useValue: { catalog: () => CATALOG, refresh: vi.fn(async () => undefined) },
      },
      {
        provide: ExerciseLibraryService,
        useValue: {
          exercises: signal([
            libraryExercise({ id: 'x1', nameDe: 'Beinpresse', nameEn: 'Leg Press' }),
            libraryExercise({ id: 'x2', nameDe: 'Wadenheben an der Beinpresse' }),
          ]),
        },
      },
      {
        provide: ConnectivityService,
        useValue: { online: signal(true), offline: signal(false), markUnreachable: vi.fn() },
      },
      { provide: SettingsService, useValue: { aiEnabled: signal(true) } },
      {
        provide: EquipmentStore,
        useValue: {
          inGym: () => inventory,
          refresh: vi.fn(async () => true),
          model: vi.fn(async () => null),
          adopt,
          update,
        },
      },
      {
        provide: CurrentGymService,
        useValue: {
          current: signal(gymId ? { gymId } : { gymId: null }),
          gym: signal(gymId ? { id: gymId, name: 'Studio Mitte', kind: 'public' } : null),
          name: signal(gymId ? 'Studio Mitte' : null),
          openChoice,
        },
      },
    ],
  });
  const http = TestBed.inject(HttpTestingController);
  return { container, adopt, update, openChoice, http };
}

describe('EquipmentPhotoAnswer', () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn().mockReturnValue('blob:preview');
    URL.revokeObjectURL = vi.fn();
  });

  it('explains the device on the photo and adds it to the active gym after yes', async () => {
    const { container, adopt, http } = await open();
    (await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'))).flush(RESULT);

    expect(await screen.findByRole('heading', { name: 'Beinpresse 45°' })).toBeTruthy();
    expect(screen.getByTestId('equipment-chat-explanation').textContent).toContain(
      'Oberschenkel und Gesäß',
    );
    expect(screen.getByText(/Übungen daran: Beinpresse, Wadenheben/)).toBeTruthy();
    expect(screen.getByTestId('equipment-chat-question').textContent).toContain(
      'Soll ich es zu „Studio Mitte“ hinzufügen?',
    );
    await expectNoA11yViolations(container);

    screen.getByTestId('equipment-chat-yes').click();
    expect((await screen.findByTestId('equipment-chat-added')).textContent).toContain(
      'Zu „Studio Mitte“ hinzugefügt, jetzt 1 im Gym.',
    );
    expect(adopt).toHaveBeenCalledWith(
      'g1',
      expect.objectContaining({
        id: 'type-model-eq-leg-press-45',
        deviceTypeId: 'eq-leg-press-45',
      }),
      expect.objectContaining({ quantity: 1, weightMin: 0, weightMax: 400 }),
    );
  });

  it('asks for one more when the device is already in the gym and counts it', async () => {
    const item = toGymEquipment({
      id: 'lp',
      gymId: 'g1',
      modelId: 'type-model-eq-leg-press-45',
      deviceTypeId: 'eq-leg-press-45',
      quantity: 2,
      name: 'Beinpresse',
    });
    const { adopt, update, http } = await open({ inventory: [item] });
    (await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'))).flush(RESULT);

    expect((await screen.findByTestId('equipment-chat-question')).textContent).toContain(
      'In „Studio Mitte“ ist dieses Gerät schon hinterlegt (2 Geräte). Soll eines dazukommen?',
    );
    screen.getByRole('button', { name: 'Ja, eines mehr (dann 3)' }).click();
    expect((await screen.findByTestId('equipment-chat-added')).textContent).toContain(
      'jetzt 3 im Gym',
    );
    expect(update).toHaveBeenCalledWith(item, { quantity: 3 });
    expect(adopt).not.toHaveBeenCalled();
  });

  it('adds nothing on no and asks for a gym when none is active', async () => {
    const { adopt, http, openChoice } = await open({ gymId: null });
    (await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'))).flush(RESULT);

    expect(await screen.findByText(/Wähle dein aktives Gym/)).toBeTruthy();
    screen.getByRole('button', { name: 'Gym wählen' }).click();
    await vi.waitFor(() => expect(openChoice).toHaveBeenCalled());
    expect(screen.queryByTestId('equipment-chat-yes')).toBeNull();
    expect(adopt).not.toHaveBeenCalled();
  });

  it('lets the person switch to another candidate and decline', async () => {
    const { adopt, http } = await open();
    (await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'))).flush(RESULT);

    (await screen.findByRole('button', { name: 'Hackenschmidt-Maschine' })).click();
    expect(await screen.findByRole('heading', { name: 'Hackenschmidt-Maschine' })).toBeTruthy();
    screen.getByTestId('equipment-chat-no').click();
    expect(await screen.findByText('Okay, ich habe nichts hinzugefügt.')).toBeTruthy();
    expect(adopt).not.toHaveBeenCalled();
  });

  it('says so when no device is on the photo', async () => {
    const { http } = await open();
    (await vi.waitFor(() => http.expectOne('/api/ai/equipment-photo'))).flush({ devices: [] });
    expect(await screen.findByTestId('equipment-chat-none')).toBeTruthy();
  });
});
