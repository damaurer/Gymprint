import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseDescriptionService } from '../../core/coach/exercise-description.service';
import { OwnExerciseService } from '../../core/exercises/own-exercise.service';
import { SettingsService } from '../../core/settings/settings.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { ExerciseForm } from './exercise-form';

const BENCH = libraryExercise({
  id: 'b1',
  slug: 'ex-bench-press',
  nameDe: 'Bankdrücken',
  nameEn: 'Bench Press',
  category: 'push',
  movementPattern: 'horizontal_press',
  equipment: 'barbell',
  muscleGroups: ['chest', 'triceps'],
});

const MINE = libraryExercise({
  id: 'm1',
  slug: 'ex-m1',
  nameDe: 'Meadows-Rudern',
  nameEn: 'Meadows row',
  origin: 'member',
  visibility: 'private',
  reviewStatus: 'unreviewed',
  source: 'member',
  license: 'member',
  category: 'pull',
  movementPattern: 'horizontal_pull',
  equipment: 'barbell',
  muscleGroups: ['upper_back'],
});

async function setup(
  inputs: { id?: string; copy?: string; name?: string } = {},
  exercises: LibraryExercise[] | null = [BENCH, MINE],
) {
  const own = {
    create: vi.fn().mockResolvedValue('n1'),
    update: vi.fn().mockResolvedValue(undefined),
  };
  const result = await render(ExerciseForm, {
    inputs,
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: ExerciseLibraryService, useValue: { exercises: signal(exercises) } },
      { provide: OwnExerciseService, useValue: own },
    ],
  });
  const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
  return { ...result, own, navigate };
}

const nameField = () => screen.getByRole('textbox', { name: /^Name\b(?! auf)/ });

describe('ExerciseForm', () => {
  it('suggests existing exercises while typing and uses one instead', async () => {
    const { container, own, navigate } = await setup();
    expect(screen.getByRole('heading', { level: 2, name: 'Neue Übung' })).toBeTruthy();

    fireEvent.input(nameField(), { target: { value: 'Bankdruecken' } });
    const similar = await screen.findByTestId('exercise-similar');
    expect(within(similar).getByRole('heading', { name: 'Meinst du …?' })).toBeTruthy();
    expect(within(similar).getByText('Bankdrücken')).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.click(within(similar).getByRole('button', { name: 'Diese verwenden' }));
    expect(navigate).toHaveBeenCalledWith(['/exercises', 'b1']);
    expect(own.create).not.toHaveBeenCalled();
  });

  it('names missing required fields and saves with the first muscle as primary', async () => {
    const { container, own, navigate, fixture } = await setup({ name: 'Landmine Press' });
    expect((nameField() as HTMLInputElement).value).toBe('Landmine Press');

    fireEvent.click(screen.getByRole('button', { name: 'Übung speichern' }));
    expect(own.create).not.toHaveBeenCalled();
    expect(screen.getAllByText('Bitte ausfüllen.').length).toBe(3);
    expect(screen.getByText('Bitte mindestens eine Muskelgruppe wählen.')).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.change(screen.getByRole('combobox', { name: /Kategorie/ }), {
      target: { value: 'push' },
    });
    fireEvent.change(screen.getByRole('combobox', { name: /Bewegungsmuster/ }), {
      target: { value: 'vertical_press' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Trizeps' }));
    fireEvent.click(screen.getByRole('button', { name: 'Brust' }));
    fireEvent.click(screen.getByRole('button', { name: 'Langhantel' }));
    fireEvent.click(screen.getByRole('switch', { name: /Einseitig/ }));
    expect(screen.getByText(/Hauptmuskel: Trizeps/)).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Übung speichern' }));
    await fixture.whenStable();
    expect(own.create).toHaveBeenCalledWith(
      expect.objectContaining({
        nameDe: 'Landmine Press',
        nameEn: 'Landmine Press',
        category: 'push',
        movementPattern: 'vertical_press',
        equipment: 'barbell',
        muscleGroups: ['triceps', 'chest'],
        defaultTrackingType: 'reps_weight',
        unilateral: true,
      }),
    );
    expect(navigate).toHaveBeenCalledWith(['/exercises', 'n1'], { replaceUrl: true });
  });

  it('copies an exercise as an own variant', async () => {
    const { own, fixture } = await setup({ copy: 'b1' });
    expect(
      screen.getByRole('heading', { level: 2, name: 'Als eigene Variante kopieren' }),
    ).toBeTruthy();
    expect((nameField() as HTMLInputElement).value).toBe('Bankdrücken (Variante)');

    fireEvent.click(screen.getByRole('button', { name: 'Übung speichern' }));
    await fixture.whenStable();
    expect(own.create).toHaveBeenCalledWith(
      expect.objectContaining({
        nameDe: 'Bankdrücken (Variante)',
        nameEn: 'Bench Press',
        muscleGroups: ['chest', 'triceps'],
      }),
    );
  });

  it('edits only own private exercises and saves the changes', async () => {
    const { own, fixture } = await setup({ id: 'm1' });
    expect(screen.queryByTestId('exercise-similar')).toBeNull();
    fireEvent.input(nameField(), { target: { value: 'Meadows-Rudern breit' } });
    fireEvent.click(screen.getByRole('button', { name: 'Übung speichern' }));
    await fixture.whenStable();
    expect(own.update).toHaveBeenCalledWith(
      'm1',
      expect.objectContaining({ nameDe: 'Meadows-Rudern breit', nameEn: 'Meadows row' }),
    );
  });

  it('refuses to edit library exercises', async () => {
    await setup({ id: 'b1' });
    expect(screen.getByTestId('exercise-form-locked').textContent).toContain(
      'Kopiere sie als eigene Variante',
    );
  });

  describe('generate description (#102)', () => {
    async function withCoach(aiEnabled: boolean, describe: ReturnType<typeof vi.fn>) {
      return render(ExerciseForm, {
        providers: [
          provideTestTranslations(),
          provideRouter([]),
          { provide: ExerciseLibraryService, useValue: { exercises: signal([BENCH]) } },
          { provide: OwnExerciseService, useValue: { create: vi.fn(), update: vi.fn() } },
          { provide: SettingsService, useValue: { aiEnabled: signal(aiEnabled) } },
          { provide: ExerciseDescriptionService, useValue: { describe } },
        ],
      });
    }

    it('asks the coach for a suggestion that can be used or discarded', async () => {
      const describe = vi.fn().mockResolvedValue({ description: 'Langsam absenken.' });
      const { container } = await withCoach(true, describe);
      const generate = () =>
        screen.getByRole('button', { name: 'Beschreibung generieren' }) as HTMLButtonElement;
      expect(generate().disabled).toBe(true);
      expect(screen.getByText('Gib zuerst einen Namen ein.')).toBeTruthy();

      fireEvent.input(nameField(), { target: { value: 'Sissy Squat am Gerät' } });
      fireEvent.click(generate());
      const suggestion = await screen.findByRole('region', { name: 'Vorschlag des Trainers' });
      expect(describe).toHaveBeenCalledWith({
        name: 'Sissy Squat am Gerät',
        muscleGroups: [],
        equipment: null,
        language: 'de',
      });
      expect(within(suggestion).getByText('Langsam absenken.')).toBeTruthy();
      await expectNoA11yViolations(container);

      fireEvent.click(within(suggestion).getByRole('button', { name: 'Übernehmen' }));
      expect(
        (screen.getByRole('textbox', { name: 'Beschreibung' }) as HTMLTextAreaElement).value,
      ).toBe('Langsam absenken.');
      expect(screen.queryByRole('region', { name: 'Vorschlag des Trainers' })).toBeNull();
    });

    it('names the reason when the quota is used up', async () => {
      const describe = vi.fn().mockResolvedValue({ error: 'quota' });
      await withCoach(true, describe);
      fireEvent.input(nameField(), { target: { value: 'Sissy Squat' } });
      fireEvent.click(screen.getByRole('button', { name: 'Beschreibung generieren' }));
      expect(
        await screen.findByText('Das Tageskontingent des KI-Trainers ist aufgebraucht.'),
      ).toBeTruthy();
    });

    it('is locked while the coach is switched off', async () => {
      await withCoach(false, vi.fn());
      fireEvent.input(nameField(), { target: { value: 'Sissy Squat' } });
      expect(
        (screen.getByRole('button', { name: 'Beschreibung generieren' }) as HTMLButtonElement)
          .disabled,
      ).toBe(true);
      expect(screen.getByText(/Schalte den KI-Trainer in den Einstellungen ein/)).toBeTruthy();
    });
  });
});
