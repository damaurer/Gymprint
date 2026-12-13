import { signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import type { GymEquipment } from '../../core/gyms/equipment';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { fakeExecutability, provideFakeExecutability } from '../../../testing/executability';
import { provideTestTranslations } from '../../../testing/translations';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { HowToSheet } from '../exercises/how-to-sheet';
import { ExercisePicker, type ExercisePickerData } from './exercise-picker';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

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

/** Kabelturm im festen Gym `g1` mit „Rudern am Kabel“. */
const TOWER = { id: 'q1', status: 'available', exerciseIds: ['e2'] } as unknown as GymEquipment;

async function setup(
  data: ExercisePickerData = { inPlan: ['e1'], remaining: 50 },
  { myGymId = null as string | null } = {},
) {
  const close = vi.fn();
  const open = vi.fn();
  const exercises = signal([SQUAT, ROW, PULLDOWN]);
  const result = await render(ExercisePicker, {
    providers: [
      provideFakeExecutability(
        fakeExecutability({ inGym: (id) => (id === 'g1' ? [TOWER] : []), exercises, myGymId }),
      ),
      provideTestTranslations(),
      { provide: SHEET_DATA, useValue: data },
      { provide: SheetRef, useValue: { close } },
      { provide: SheetService, useValue: { open } },
      {
        provide: ExerciseLibraryService,
        useValue: { exercises, refresh: vi.fn() },
      },
    ],
  });
  // Virtuelle Liste: jsdom misst nichts, also Größe der Ansicht melden
  await result.fixture.whenStable();
  return { ...result, close, open };
}

/** Zeile zum Auswählen; ihr Name beginnt mit dem der Übung (davor steht das Vorschaubild „Ausführung ansehen“). */
const row = (name: RegExp) => screen.getByRole('button', { name: new RegExp('^' + name.source) });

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

  it('filters to the exercises possible in the home gym as first chip', async () => {
    const { container } = await setup(undefined, { myGymId: 'g1' });
    expect(screen.queryByTestId('picker-no-gym')).toBeNull();
    const chip = screen.getByRole('button', { name: 'In meinem Gym ausführbar' });
    fireEvent.click(chip);
    expect(chip.getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByTestId('picker-results').textContent).toContain('1 Treffer');
    expect(row(/Rudern am Kabel/)).toBeTruthy();
    expect(screen.queryByRole('button', { name: /Latzug breit/ })).toBeNull();
    await expectNoA11yViolations(container);
  });

  it('hides the gym chip with a hint without current gym', async () => {
    await setup();
    expect(screen.queryByRole('button', { name: 'In meinem Gym ausführbar' })).toBeNull();
    expect(screen.getByTestId('picker-no-gym').textContent).toContain('Wähle ein Gym');
  });

  it('shows the technique of an exercise before choosing it', async () => {
    const { open } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Ausführung ansehen: Rudern am Kabel' }));
    expect(open).toHaveBeenCalledWith(HowToSheet, {
      data: expect.objectContaining({ name: 'Rudern am Kabel', exercise: ROW }),
      label: 'Rudern am Kabel',
    });
    expect(row(/Rudern am Kabel/).getAttribute('aria-pressed')).toBe('false');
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
