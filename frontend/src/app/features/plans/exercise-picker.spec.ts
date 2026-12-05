import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { ExercisePicker, type ExercisePickerData } from './exercise-picker';

const SQUAT = libraryExercise();
const ROW = libraryExercise({
  id: 'e2',
  slug: 'ex-rudern-kabel',
  nameDe: 'Rudern am Kabel',
  nameEn: 'Cable row',
  equipment: 'cable',
  muscleGroups: ['upper_back'],
});
const PULLDOWN = libraryExercise({
  id: 'e3',
  slug: 'ex-latzug',
  nameDe: 'Latzug breit',
  nameEn: 'Wide lat pulldown',
  equipment: 'cable',
  muscleGroups: ['lats'],
});

async function setup(data: ExercisePickerData = { inPlan: ['e1'], remaining: 50 }) {
  const close = vi.fn();
  const result = await render(ExercisePicker, {
    providers: [
      provideTestTranslations(),
      { provide: DIALOG_DATA, useValue: data },
      { provide: DialogRef, useValue: { close } },
      {
        provide: ExerciseLibraryService,
        useValue: { exercises: signal([SQUAT, ROW, PULLDOWN]), refresh: vi.fn() },
      },
    ],
  });
  // Virtuelle Liste: jsdom misst nichts, also Größe der Ansicht melden
  await result.fixture.whenStable();
  return { ...result, close };
}

const row = (name: RegExp) => screen.getByRole('button', { name });

describe('ExercisePicker', () => {
  it('selects several exercises and returns them in the order chosen', async () => {
    const { container, close } = await setup();
    expect(screen.getByTestId('picker-count').textContent).toContain('Noch keine Übung ausgewählt');
    expect(row(/Kniebeuge/).textContent).toContain('im Plan');

    fireEvent.click(row(/Rudern am Kabel/));
    fireEvent.click(row(/Latzug breit/));
    expect(row(/Rudern am Kabel/).getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByTestId('picker-count').textContent).toContain('2 Übungen ausgewählt');
    await expectNoA11yViolations(container);

    fireEvent.click(row(/Rudern am Kabel/));
    fireEvent.click(row(/Rudern am Kabel/));
    fireEvent.click(screen.getByRole('button', { name: '2 hinzufügen' }));
    expect(close).toHaveBeenCalledWith(['e3', 'e2']);
  });

  it('filters by muscle group and equipment and searches', async () => {
    await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Rücken' }));
    expect(screen.queryByRole('button', { name: /Kniebeuge/ })).toBeNull();
    expect(screen.getByTestId('picker-results').textContent).toContain('2 Treffer');
    fireEvent.input(screen.getByRole('searchbox', { name: 'Übungen suchen' }), {
      target: { value: 'latzug' },
    });
    expect(screen.getByTestId('picker-results').textContent).toContain('1 Treffer');
    fireEvent.click(screen.getByRole('button', { name: 'Langhantel' }));
    expect(screen.getByTestId('picker-empty')).toBeTruthy();
  });

  it('stops at the plan limit', async () => {
    const { close } = await setup({ inPlan: [], remaining: 1 });
    fireEvent.click(row(/Rudern am Kabel/));
    expect((row(/Latzug breit/) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByTestId('picker-results').textContent).toContain('Der Plan ist voll');
    fireEvent.click(screen.getByRole('button', { name: '1 hinzufügen' }));
    expect(close).toHaveBeenCalledWith(['e2']);
  });
});
