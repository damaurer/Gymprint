import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { PreferencesService } from '../preferences/preferences.service';
import { EXERCISE_MEDIA_MANIFEST } from './exercise-media';
import { ExerciseMediaService } from './exercise-media.service';

const CLIP = { bytes: 1, durationMs: 2000, size: 480 };
const MANIFEST = {
  version: 2,
  clips: {
    'ex-squat': {
      ...CLIP,
      webm: 'ex-squat-1.webm',
      video: 'ex-squat-1.mp4',
      poster: 'ex-squat-1.webp',
    },
    'pattern-hinge': {
      ...CLIP,
      webm: 'pattern-hinge-2.webm',
      video: 'pattern-hinge-2.mp4',
      poster: 'pattern-hinge-2.webp',
    },
  },
  patterns: { hinge: { default: 'pattern-hinge' } },
  equipmentClasses: {},
};

function setup() {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: PreferencesService, useValue: { reduceMotion: signal(false) } },
    ],
  });
  return {
    service: TestBed.inject(ExerciseMediaService),
    http: TestBed.inject(HttpTestingController),
  };
}

/** Wartet, bis die nächste Anfrage offen ist (Vorladen läuft nacheinander). */
async function next(http: HttpTestingController, url: string) {
  for (let i = 0; i < 20; i++) {
    const open = http.match(url);
    if (open.length) return open[0];
    await Promise.resolve();
  }
  throw new Error(`keine Anfrage an ${url}`);
}

describe('ExerciseMediaService', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('lädt Standbild und Clip jeder Übung eines Trainings einmal vorab, auch über den Musterclip', async () => {
    const { service, http } = setup();
    const done = service.preload([
      { slug: 'ex-squat', movementPattern: 'squat', equipment: 'barbell' },
      { slug: 'ex-rdl', movementPattern: 'hinge', equipment: 'barbell' },
      { slug: 'ex-squat', movementPattern: 'squat', equipment: 'barbell' },
      undefined,
    ]);
    http.expectOne(EXERCISE_MEDIA_MANIFEST).flush(MANIFEST);
    // jsdom spielt kein WebM ab: MP4 wie die zweite <source>
    for (const url of [
      '/exercise-media/ex-squat-1.webp',
      '/exercise-media/ex-squat-1.mp4',
      '/exercise-media/pattern-hinge-2.webp',
      '/exercise-media/pattern-hinge-2.mp4',
    ]) {
      const request = await next(http, url);
      expect(request.request.responseType).toBe('blob');
      request.flush(new Blob(['x']));
    }
    await done;
    http.verify();

    // Ein zweites Training mit denselben Übungen lädt nichts noch einmal
    await service.preload([{ slug: 'ex-squat', movementPattern: 'squat', equipment: 'barbell' }]);
    http.verify();
  });

  it('übergeht Fehler und lädt die Datei beim nächsten Training erneut', async () => {
    const { service, http } = setup();
    const subject = { slug: 'ex-squat', movementPattern: 'squat', equipment: 'barbell' };
    const first = service.preload([subject]);
    http.expectOne(EXERCISE_MEDIA_MANIFEST).flush(MANIFEST);
    (await next(http, '/exercise-media/ex-squat-1.webp')).error(new ProgressEvent('offline'));
    (await next(http, '/exercise-media/ex-squat-1.mp4')).flush(new Blob(['x']));
    await first;
    const second = service.preload([subject]);
    (await next(http, '/exercise-media/ex-squat-1.webp')).flush(new Blob(['x']));
    await second;
    http.verify();
  });

  it('lädt im Datensparmodus nichts vorab', async () => {
    vi.stubGlobal('navigator', { ...navigator, connection: { saveData: true } });
    const { service, http } = setup();
    await service.preload([{ slug: 'ex-squat', movementPattern: 'squat', equipment: 'barbell' }]);
    http.verify();
  });
});
