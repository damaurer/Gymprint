import { HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseMediaService } from '../../core/exercises/exercise-media.service';
import { OwnExerciseService } from '../../core/exercises/own-exercise.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { ExerciseDetail } from './exercise-detail';

const WGER = libraryExercise({
  id: 'w1',
  slug: 'ex-rudern-kabel',
  nameDe: 'Rudern am Kabel',
  nameEn: 'Seated Cable Row',
  aliases: ['Kabelrudern'],
  descriptionDe: null,
  descriptionEn: 'Sit upright, pull the handle to your belly.',
  equipment: 'cable',
  movementPattern: 'horizontal_pull',
  category: 'pull',
  muscleGroups: ['upper_back', 'biceps', 'rear_delts'],
  difficulty: null,
  defaultTrackingType: 'reps_weight',
  trackingTypes: ['reps_weight', 'reps_bodyweight'],
  unilateral: true,
  reviewStatus: 'unreviewed',
  source: 'wger',
  license: 'CC-BY-SA 4.0',
  licenseAuthor: 'Jane Doe',
});

async function setup(
  id: string,
  exercises: LibraryExercise[] | null,
  {
    offline = false,
    fetch = vi.fn(),
    own = [],
    remove = vi.fn(),
  }: {
    offline?: boolean;
    fetch?: ReturnType<typeof vi.fn>;
    own?: string[];
    remove?: ReturnType<typeof vi.fn>;
  } = {},
) {
  return render(ExerciseDetail, {
    inputs: { id },
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      {
        provide: ExerciseLibraryService,
        useValue: { exercises: signal(exercises), fetch, ownIds: () => new Set(own) },
      },
      { provide: OwnExerciseService, useValue: { remove } },
      {
        provide: ExerciseMediaService,
        useValue: { media: () => null, autoplay: () => false, loaded: signal(true) },
      },
      {
        provide: ConnectivityService,
        useValue: { offline: signal(offline), online: signal(!offline) },
      },
    ],
  });
}

describe('ExerciseDetail', () => {
  it('shows all facts, the primary muscle and source with license and author', async () => {
    const { container } = await setup('w1', [libraryExercise(), WGER]);

    expect(screen.getByRole('heading', { level: 2, name: 'Rudern am Kabel' })).toBeTruthy();
    expect(screen.getByText('oberer Rücken, Bizeps · Kabelzug')).toBeTruthy();
    expect(screen.getByText(/Seated Cable Row, Kabelrudern/)).toBeTruthy();
    // Beschreibung nur englisch: Rückfall mit Kennzeichnung und Sprache für Screenreader
    expect(screen.getByText('Nur auf Englisch verfügbar.')).toBeTruthy();
    expect(
      screen.getByText('Sit upright, pull the handle to your belly.').getAttribute('lang'),
    ).toBe('en');
    const primary = screen.getByText(/oberer Rücken/, { selector: '.muscle' });
    expect(primary.textContent).toContain('Hauptmuskel');
    expect(screen.getByText('Horizontales Ziehen')).toBeTruthy();
    expect(screen.getByText('nicht angegeben')).toBeTruthy();
    expect(screen.getByText(/Wiederholungen und Gewicht \(Standard\)/)).toBeTruthy();
    expect(screen.getByText('ja, je Seite')).toBeTruthy();
    expect(screen.getByText(/Grundbestand · Noch nicht fachlich geprüft/)).toBeTruthy();
    expect(screen.getByText('wger Workout Manager')).toBeTruthy();
    expect(screen.getByText(/CC-BY-SA 4.0/).textContent).toContain('Urheber: Jane Doe');
    expect(screen.getByText('ungeprüft')).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('shows the German description and own content in German', async () => {
    await setup('e1', [libraryExercise()]);

    expect(screen.getByText('Füße schulterbreit, Hüfte nach hinten unten.')).toBeTruthy();
    expect(screen.queryByText('Nur auf Englisch verfügbar.')).toBeNull();
    expect(screen.getByText('Eigener Bestand von Gymprint')).toBeTruthy();
  });

  it('marks automatic descriptions until the administration reviews them (#104)', async () => {
    const translated = libraryExercise({
      id: 't1',
      descriptionDe: 'Stell dich schulterbreit hin und beuge die Knie.',
      descriptionDeOrigin: 'translated',
      descriptionEn: 'Stand shoulder-width apart and bend your knees.',
      descriptionEnOrigin: 'source',
    });
    const { container, fixture } = await setup('t1', [translated]);
    expect(screen.getByTestId('description-note').textContent).toContain(
      'Automatisch übersetzt, noch nicht geprüft.',
    );
    await expectNoA11yViolations(container);

    // Englisch: Text der Quelle, kein Hinweis
    fixture.debugElement.injector.get(PreferencesService).language.set('en');
    fixture.detectChanges();
    expect(screen.queryByTestId('description-note')).toBeNull();
  });

  it('marks texts written by the coach and drops the note once reviewed (#104)', async () => {
    const generated = libraryExercise({
      id: 'g1',
      descriptionDe: 'Stütz dich auf die Unterarme und halte den Rumpf gerade.',
      descriptionDeOrigin: 'generated',
    });
    const reviewed = libraryExercise({
      id: 'g2',
      descriptionDe: 'Stütz dich auf die Unterarme und halte den Rumpf gerade.',
      descriptionDeOrigin: 'generated',
      descriptionDeReviewed: true,
    });
    await setup('g1', [generated, reviewed]);
    expect(screen.getByTestId('description-note').textContent).toContain(
      'Vom Trainer verfasst, noch nicht geprüft.',
    );
  });

  it('shows no note for a reviewed text (#104)', async () => {
    await setup('g2', [
      libraryExercise({
        id: 'g2',
        descriptionDe: 'Stütz dich auf die Unterarme und halte den Rumpf gerade.',
        descriptionDeOrigin: 'generated',
        descriptionDeReviewed: true,
      }),
    ]);
    expect(screen.queryByTestId('description-note')).toBeNull();
  });

  it('follows the app language', async () => {
    const { fixture } = await setup('w1', [WGER]);
    fixture.debugElement.injector.get(PreferencesService).language.set('en');
    fixture.detectChanges();

    expect(screen.getByRole('heading', { level: 2, name: 'Seated Cable Row' })).toBeTruthy();
    expect(screen.queryByText('Nur auf Englisch verfügbar.')).toBeNull();
  });

  it('asks the server for an exercise that is not mirrored yet', async () => {
    const fetch = vi.fn(() => Promise.resolve(WGER));
    await setup('w1', [libraryExercise()], { fetch });

    expect(await screen.findByRole('heading', { name: 'Rudern am Kabel' })).toBeTruthy();
    expect(fetch).toHaveBeenCalledWith('w1');
  });

  it('says so when the exercise is unknown or not on the device while offline', async () => {
    const fetch = vi.fn(() => Promise.reject(new HttpErrorResponse({ status: 404 })));
    await setup('x', [libraryExercise()], { fetch });
    expect((await screen.findByTestId('exercise-missing')).textContent).toContain(
      'Diese Übung gibt es nicht oder nicht mehr.',
    );
  });

  it('does not call an exercise unknown when the server fails', async () => {
    const fetch = vi.fn(() => Promise.reject(new HttpErrorResponse({ status: 503 })));
    await setup('x', [libraryExercise()], { fetch });
    expect((await screen.findByTestId('exercise-missing')).textContent).toContain(
      'nach dem nächsten Abgleich',
    );
  });

  it('explains a missing exercise offline without asking the server', async () => {
    const fetch = vi.fn();
    await setup('x', [libraryExercise()], { offline: true, fetch });
    expect((await screen.findByTestId('exercise-missing')).textContent).toContain(
      'nach dem nächsten Abgleich',
    );
    expect(fetch).not.toHaveBeenCalled();
  });

  it('offers copying as an own variant for exercises of the library', async () => {
    const { container } = await setup('w1', [WGER]);
    const actions = screen.getByTestId('exercise-actions');
    expect(actions.textContent).toContain('Als eigene Variante kopieren');
    expect(actions.textContent).not.toContain('Bearbeiten');
    await expectNoA11yViolations(container);
  });

  it('lets the person edit, propose and delete an own exercise and names its use', async () => {
    const own = libraryExercise({
      id: 'o1',
      nameDe: 'Meine Kniebeuge',
      origin: 'member',
      visibility: 'private',
      reviewStatus: 'unreviewed',
      source: 'member',
      license: 'member',
    });
    const remove = vi.fn().mockResolvedValue({
      removed: false,
      uses: [{ area: 'plans', names: ['Push A', 'Beine'] }],
    });
    const { container, fixture } = await setup('o1', [own], { own: ['o1'], remove });
    expect(screen.getByText('eigen')).toBeTruthy();
    expect(screen.getByText('Beitrag eines Mitglieds')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Bearbeiten' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Für alle vorschlagen' })).toBeTruthy();

    // Löschen trotz Verwendung: Hinweis nennt sie, nichts wird gelöscht
    const confirm = TestBed.inject(ConfirmService);
    vi.spyOn(confirm, 'confirm').mockResolvedValue(true);
    screen.getByRole('button', { name: 'Löschen' }).click();
    await vi.waitFor(() => expect(remove).toHaveBeenCalledWith('o1'));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(screen.getByTestId('exercise-in-use').textContent).toContain('Pläne: Push A, Beine');
    await expectNoA11yViolations(container);
  });

  it('shows that an own exercise was proposed and no longer offers editing', async () => {
    const proposed = libraryExercise({
      id: 'o2',
      origin: 'member',
      visibility: 'public',
      reviewStatus: 'unreviewed',
    });
    await setup('o2', [proposed], { own: ['o2'] });
    expect(screen.getByTestId('exercise-proposed').textContent).toContain('für alle vorgeschlagen');
    expect(screen.getByText('Mitglieder, ungeprüft')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Bearbeiten' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Als eigene Variante kopieren' })).toBeTruthy();
  });

  it('marks an exercise found by the coach as unreviewed and links its sources (#102)', async () => {
    const found = libraryExercise({
      id: 'o3',
      origin: 'agent',
      visibility: 'public',
      reviewStatus: 'unreviewed',
      source: 'agent',
      license: 'agent',
      sourceLinks: ['https://www.muskelguide.example.de/jefferson-curl'],
    });
    const { container } = await setup('o3', [found], { own: ['o3'] });
    expect(screen.getByTestId('exercise-proposed').textContent).toContain('im Web gefunden');
    expect(screen.getAllByText('vom Trainer ergänzt, ungeprüft').length).toBeGreaterThan(0);
    expect(screen.getByText('Vom KI-Trainer aus Webquellen zusammengefasst')).toBeTruthy();
    const link = screen.getByRole('link', { name: 'muskelguide.example.de' });
    expect(link.getAttribute('href')).toBe('https://www.muskelguide.example.de/jefferson-curl');
    expect(link.getAttribute('rel')).toContain('noopener');
    await expectNoA11yViolations(container);
  });
});
