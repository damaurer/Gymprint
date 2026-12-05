import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { ExerciseLibrary } from './library';
import { ExerciseLibraryView } from './library-view';

const EXERCISES = [
  libraryExercise(),
  libraryExercise({
    id: 'e2',
    slug: 'ex-rudern-kabel',
    nameDe: 'Rudern am Kabel',
    nameEn: 'Seated Cable Row',
    equipment: 'cable',
    category: 'pull',
    muscleGroups: ['upper_back', 'biceps'],
    reviewStatus: 'unreviewed',
  }),
  libraryExercise({
    id: 'e3',
    slug: 'ex-bankdruecken',
    nameDe: 'Bankdrücken',
    nameEn: 'Bench Press',
    muscleGroups: ['chest', 'triceps'],
    category: 'push',
    origin: 'member',
    reviewStatus: 'unreviewed',
  }),
  // Nicht in Suche und Filtern: deaktiviert bzw. zusammengeführt
  libraryExercise({ id: 'e4', slug: 'ex-alt', nameDe: 'Alte Kniebeuge', active: false }),
  libraryExercise({
    id: 'e5',
    slug: 'ex-doppelt',
    nameDe: 'Kniebeuge doppelt',
    reviewStatus: 'merged',
  }),
];

function fakeLibrary(exercises: LibraryExercise[] | null, loading = false) {
  return {
    exercises: signal(exercises),
    loading: signal(loading),
    failed: signal(false),
    mirror: signal(null),
    refresh: vi.fn(() => Promise.resolve('unchanged')),
  };
}

async function setup(library = fakeLibrary(EXERCISES)) {
  const result = await render(ExerciseLibrary, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: ExerciseLibraryService, useValue: library },
    ],
  });
  return { ...result, library, view: TestBed.inject(ExerciseLibraryView) };
}

/** Namen der sichtbaren Zeilen; die virtuelle Liste rendert nach dem Messen, also asynchron. */
async function names(): Promise<(string | undefined)[]> {
  const links = await within(await screen.findByTestId('exercise-list')).findAllByRole('link');
  return links.map((link) => link.querySelector('.name')?.textContent?.trim());
}

describe('ExerciseLibrary', () => {
  afterEach(() => TestBed.inject(ExerciseLibraryView).reset());

  it('lists visible exercises with muscles and origin, and checks for a new version', async () => {
    const { container, library } = await setup();

    expect(await names()).toEqual(['Bankdrücken', 'Kniebeuge', 'Rudern am Kabel']);
    expect(screen.getByTestId('exercise-count').textContent).toContain('3 Übungen');
    const row = await screen.findByRole('link', { name: /Bankdrücken/ });
    expect(row.textContent).toContain('Brust, Trizeps');
    expect(row.textContent).toContain('Mitglieder, ungeprüft');
    expect(screen.getByRole('link', { name: /Kniebeuge/ }).textContent).toContain('geprüft');
    expect(row.getAttribute('href')).toBe('/exercises/e3');
    expect(library.refresh).toHaveBeenCalled();
    expect(screen.getByRole('link', { name: 'Neue Übung' }).getAttribute('href')).toBe(
      '/exercises/new',
    );
    await expectNoA11yViolations(container);
  });

  it('searches while typing, in both languages', async () => {
    await setup();
    const search = screen.getByRole('searchbox', { name: 'Übungen suchen' });

    fireEvent.input(search, { target: { value: 'squat' } });
    expect(await names()).toEqual(['Kniebeuge']);
    fireEvent.input(search, { target: { value: 'bankdrucken' } });
    expect(await names()).toEqual(['Bankdrücken']);
  });

  it('filters by muscle group chips and shows the empty state with a reset', async () => {
    const { container } = await setup();

    fireEvent.click(screen.getByRole('button', { name: 'Rücken' }));
    expect(await names()).toEqual(['Rudern am Kabel']);
    expect(screen.getByRole('button', { name: /Rücken/ }).getAttribute('aria-pressed')).toBe(
      'true',
    );

    fireEvent.input(screen.getByRole('searchbox'), { target: { value: 'Landmine Meadows' } });
    expect(screen.getByTestId('exercise-empty').textContent).toContain(
      'Keine Übung gefunden für „Landmine Meadows“.',
    );
    // „Selbst anlegen“ übernimmt den gesuchten Namen (#56)
    expect(screen.getByRole('link', { name: 'Selbst anlegen' }).getAttribute('href')).toBe(
      '/exercises/new?name=Landmine%20Meadows',
    );
    // „Trainer fragen“ (#102) daneben; ohne eingeschalteten Trainer gesperrt mit Grund
    expect(screen.getByRole('button', { name: 'Trainer fragen' })).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Suche und Filter zurücksetzen' }));
    expect(await names()).toHaveLength(3);
  });

  it('shows other filters as removable chips', async () => {
    const { view, detectChanges } = await setup();
    view.toggle('equipment', 'cable');
    detectChanges();
    await screen.findByRole('button', { name: 'Filter „Kabelzug“ entfernen' });
    expect(await names()).toEqual(['Rudern am Kabel']);
    expect(screen.getByTestId('exercise-filters').textContent).toContain('Filter (1)');

    fireEvent.click(screen.getByRole('button', { name: 'Filter „Kabelzug“ entfernen' }));
    expect(await names()).toHaveLength(3);
  });

  it('explains when the library is not on the device yet', async () => {
    const { container } = await setup(fakeLibrary([]));

    expect(screen.getByRole('heading', { name: 'Bibliothek noch nicht geladen' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Erneut versuchen' })).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('shows progress while the first download runs', async () => {
    await setup(fakeLibrary([], true));
    expect(screen.getByText('Übungsbibliothek wird geladen …')).toBeTruthy();
  });
});
