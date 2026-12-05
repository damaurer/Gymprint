import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { render, screen } from '@testing-library/angular';

import type { ExerciseSource } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { LocalStore } from '../../core/offline/local-store.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { About } from './about';

const SOURCES: ExerciseSource[] = [
  {
    source: 'locallift',
    name: 'LOCALlift (eigener Bestand)',
    url: null,
    license: 'eigen',
    exercises: 133,
    licenses: [{ license: 'eigen', exercises: 133 }],
  },
  {
    source: 'wger',
    name: 'wger Workout Manager',
    url: 'https://github.com/wger-project/wger',
    license: 'CC-BY-SA 3.0/4.0 je Eintrag',
    exercises: 534,
    licenses: [
      { license: 'CC-BY-SA 4.0', exercises: 437 },
      { license: 'CC-BY-SA 3.0', exercises: 86 },
      { license: 'CC0', exercises: 11 },
    ],
  },
];

async function setup(cached: ExerciseSource[] | undefined) {
  const store = {
    cached: vi.fn(() => Promise.resolve(cached)),
    cache: vi.fn(() => Promise.resolve()),
  };
  const view = await render(About, {
    providers: [
      provideTestTranslations(),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: LocalStore, useValue: store },
      {
        provide: ExerciseLibraryService,
        useValue: {
          mirror: signal({
            version: '2026-11-13.7815',
            dataVersion: '2026-11-13',
            checkedAt: '',
            count: 1520,
          }),
        },
      },
    ],
  });
  return { ...view, store, http: TestBed.inject(HttpTestingController) };
}

describe('About', () => {
  it('lists sources with licenses and counts, fonts and icons', async () => {
    const { container, http, store, detectChanges } = await setup(undefined);
    http.expectOne('/api/exercises/sources').flush(SOURCES);
    await Promise.resolve();
    detectChanges();

    expect(await screen.findByRole('heading', { name: 'wger Workout Manager' })).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'LOCALlift (eigener Bestand)' })).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Lizenztext CC-BY-SA 4.0' }).getAttribute('href')).toBe(
      'https://creativecommons.org/licenses/by-sa/4.0/',
    );
    expect(screen.getByText(/437 Übungen/)).toBeTruthy();
    expect(screen.getByText(/eigener Bestand · 133 Übungen/)).toBeTruthy();
    expect(screen.getByText(/Beschreibungstexte wurden nicht übernommen/)).toBeTruthy();
    expect(screen.getByRole('link', { name: /Website von wger Workout Manager/ })).toBeTruthy();
    expect(screen.getByText(/Inter von Rasmus Andersson/)).toBeTruthy();
    expect(screen.getByText(/Space Grotesk von Florian Karsten/)).toBeTruthy();
    expect(screen.getByText(/eigene Gestaltung für Gymprint/)).toBeTruthy();
    expect(screen.getByText(/2026-11-13\.7815/)).toBeTruthy();
    expect(store.cache).toHaveBeenCalledWith('exercise-sources', SOURCES, expect.any(Number));
    await expectNoA11yViolations(container);
  });

  it('shows the cached sources offline', async () => {
    const { http } = await setup(SOURCES);
    http.expectOne('/api/exercises/sources').error(new ProgressEvent('error'));

    expect(await screen.findByRole('heading', { name: 'wger Workout Manager' })).toBeTruthy();
  });

  it('explains that sources need a connection once', async () => {
    const { http } = await setup(undefined);
    http.expectOne('/api/exercises/sources').error(new ProgressEvent('error'));

    expect(await screen.findByText(/mit Verbindung geladen/)).toBeTruthy();
  });
});
