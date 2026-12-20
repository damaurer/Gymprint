import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import type { PlanPhotoResult } from '../../core/coach/plan-photo';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { EquipmentPhotoService } from '../../core/gyms/equipment-photo.service';
import { AreaTranslationLoader } from '../../core/i18n/area-translations';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PlanService } from '../../core/plans/plan.service';
import { SettingsService } from '../../core/settings/settings.service';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { PlanPhotoSheet } from './plan-photo-sheet';

const RESULT: PlanPhotoResult = {
  plans: [
    {
      name: 'Tag A',
      exercises: [
        {
          text: 'Bankdrücken LH',
          sets: [
            { reps: 10, weightKg: 60, durationSeconds: null, distanceMeters: null },
            { reps: 8, weightKg: 65, durationSeconds: null, distanceMeters: null },
          ],
          restSeconds: 90,
          match: 'same',
          exercise: { id: 'bench', nameDe: 'Bankdrücken LH', nameEn: 'Bench Press' },
          alternatives: [],
        },
        {
          text: 'Goblet-Kniebeugen',
          sets: [],
          restSeconds: null,
          match: 'similar',
          exercise: { id: 'goblet', nameDe: 'Goblet-Kniebeuge', nameEn: 'Goblet Squat' },
          alternatives: [],
        },
        {
          text: 'Zzyzx',
          sets: [],
          restSeconds: null,
          match: 'none',
          exercise: null,
          alternatives: [],
        },
      ],
    },
  ],
};

async function open({ online = true } = {}) {
  const close = vi.fn();
  const create =
    vi.fn<(draft: { exercises: { exerciseId: string }[] }, origin: string) => Promise<string>>();
  create.mockResolvedValue('plan-1');
  const pick = vi.fn(async () => ['row']);
  const { container } = await render(PlanPhotoSheet, {
    providers: [
      provideTestTranslations(),
      provideHttpClient(),
      provideHttpClientTesting(),
      {
        provide: ExerciseLibraryService,
        useValue: {
          exercises: signal([
            libraryExercise({ id: 'bench', nameDe: 'Bankdrücken LH', nameEn: 'Bench Press' }),
            libraryExercise({ id: 'goblet', nameDe: 'Goblet-Kniebeuge', nameEn: 'Goblet Squat' }),
            libraryExercise({ id: 'row', nameDe: 'Rudern am Kabel', nameEn: 'Cable Row' }),
          ]),
        },
      },
      {
        provide: ConnectivityService,
        useValue: { online: signal(online), offline: signal(!online), markUnreachable: vi.fn() },
      },
      { provide: SettingsService, useValue: { aiEnabled: signal(true) } },
      { provide: PlanService, useValue: { create } },
      { provide: SheetService, useValue: { open: () => ({ result: pick() }) } },
      { provide: AreaTranslationLoader, useValue: { register: vi.fn(async () => undefined) } },
      { provide: SheetRef, useValue: { close } },
    ],
  });
  vi.spyOn(TestBed.inject(EquipmentPhotoService), 'prepare').mockImplementation(
    async (file: Blob) => new Blob([await file.arrayBuffer()], { type: 'image/jpeg' }),
  );
  return { container, close, create, pick, http: TestBed.inject(HttpTestingController) };
}

function photo(): void {
  const input = screen.getByTestId('plan-photo-file') as HTMLInputElement;
  const file = new File([new Uint8Array([0xff, 0xd8, 0xff, 0xd9])], 'plan.jpg', {
    type: 'image/jpeg',
  });
  Object.defineProperty(input, 'files', { value: [file], configurable: true });
  fireEvent.change(input);
}

describe('PlanPhotoSheet', () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn().mockReturnValue('blob:preview');
    URL.revokeObjectURL = vi.fn();
  });

  it('reads a plan from a photo, lets the person check the exercises and adopts it', async () => {
    const { container, close, create, http } = await open();
    expect(screen.getByText(/Decke Namen und Telefonnummern/)).toBeTruthy();
    // Die Kamera startet nur über das Dateifeld nach Antippen
    expect(screen.getByRole('button', { name: 'Foto aufnehmen' })).toBeTruthy();
    await expectNoA11yViolations(container);

    photo();
    const request = await vi.waitFor(() => http.expectOne('/api/ai/plan-photo'));
    expect(request.request.headers.get('Content-Type')).toBe('image/jpeg');
    request.flush(RESULT);

    await vi.waitFor(() => expect(screen.getAllByTestId('plan-photo-row')).toHaveLength(3));
    expect(
      (screen.getByRole('textbox', { name: 'Name des Plans' }) as HTMLInputElement).value,
    ).toBe('Tag A');
    expect(screen.getByText('Auf dem Foto: Bankdrücken LH')).toBeTruthy();
    expect(screen.getByText(/2 Sätze: 10 Wdh\. × 60/)).toBeTruthy();
    expect(screen.getAllByTestId('plan-photo-review')).toHaveLength(1);
    expect(screen.getByText('Keine passende Übung gefunden')).toBeTruthy();
    expect(screen.getByTestId('plan-photo-skipped').textContent).toContain('1 Übungen');
    await expectNoA11yViolations(container);
    expect(create).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: 'Übernehmen' }));
    await vi.waitFor(() => expect(close).toHaveBeenCalledWith(['plan-1']));
    expect(create).toHaveBeenCalledWith(
      expect.objectContaining({
        name: 'Tag A',
        exercises: [
          expect.objectContaining({
            exerciseId: 'bench',
            sets: [
              { weightKg: 60, reps: 10, restSeconds: 90 },
              { weightKg: 65, reps: 8, restSeconds: 90 },
            ],
          }),
          expect.objectContaining({ exerciseId: 'goblet' }),
        ],
      }),
      'imported',
    );
  });

  it('assigns a chosen exercise and leaves exercises out', async () => {
    const { create, pick, http } = await open();
    photo();
    (await vi.waitFor(() => http.expectOne('/api/ai/plan-photo'))).flush(RESULT);
    await vi.waitFor(() => expect(screen.getAllByTestId('plan-photo-row')).toHaveLength(3));

    fireEvent.click(screen.getByRole('button', { name: 'Übung wählen' }));
    await vi.waitFor(() => expect(pick).toHaveBeenCalled());
    await vi.waitFor(() => expect(screen.getByText('Rudern am Kabel')).toBeTruthy());
    fireEvent.click(screen.getAllByRole('button', { name: 'Weglassen' })[1]!);
    await vi.waitFor(() => expect(screen.getByText('Wird nicht übernommen')).toBeTruthy());

    fireEvent.click(screen.getByRole('button', { name: 'Übernehmen' }));
    await vi.waitFor(() => expect(create).toHaveBeenCalled());
    const draft = create.mock.calls[0]![0];
    expect(draft.exercises.map((exercise) => exercise.exerciseId)).toEqual(['bench', 'row']);
  });

  it('shows why reading failed and nothing when no plan was found', async () => {
    const { http } = await open();
    photo();
    (await vi.waitFor(() => http.expectOne('/api/ai/plan-photo'))).flush(
      { status: 429 },
      { status: 429, statusText: 'Too Many Requests' },
    );
    await vi.waitFor(() =>
      expect(screen.getByTestId('plan-photo-error').textContent).toContain('keine Fotos mehr frei'),
    );
    expect(screen.queryByRole('button', { name: 'Anderes Foto' })).toBeNull();
  });

  it('says so when the photo shows no plan', async () => {
    const { http } = await open();
    photo();
    (await vi.waitFor(() => http.expectOne('/api/ai/plan-photo'))).flush({ plans: [] });
    await vi.waitFor(() => expect(screen.getByTestId('plan-photo-none')).toBeTruthy());
  });
});
