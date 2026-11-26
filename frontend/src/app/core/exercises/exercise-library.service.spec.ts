import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../auth/account.service';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { libraryExercise } from '../../../testing/exercises';
import {
  EXERCISE_LIBRARY_META,
  EXERCISE_LIBRARY_TABLE,
  type LibraryExercise,
  type LibrarySnapshot,
} from './exercise-library';
import { ExerciseLibraryService, LIBRARY_CHECK_INTERVAL_MS } from './exercise-library.service';

function snapshot(version: string, exercises: LibraryExercise[]): LibrarySnapshot {
  return { version, dataVersion: version.split('.')[0], revision: 1, exercises };
}

function setup() {
  const factory = new IDBFactory();
  let clock = new Date('2026-11-26T08:00:00Z');
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => clock },
      { provide: PAGE_RELOAD, useValue: vi.fn() },
      {
        provide: AccountService,
        useValue: { account: signal({ id: 'p1' }), sessionExpired: signal(false) },
      },
    ],
  });
  return {
    store: TestBed.inject(LocalStore),
    library: TestBed.inject(ExerciseLibraryService),
    http: TestBed.inject(HttpTestingController),
    advance: (ms: number) => (clock = new Date(clock.getTime() + ms)),
  };
}

/** Wartet, bis der Dienst die nächste Anfrage gestellt hat. */
async function nextRequest(http: HttpTestingController, url: string) {
  for (let i = 0; i < 100; i++) {
    const found = http.match(url);
    if (found.length > 0) return found[0];
    await new Promise((resolve) => setTimeout(resolve, 2));
  }
  return http.expectOne(url);
}

describe('ExerciseLibraryService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('mirrors the library on first start and only downloads again when the version changes', async () => {
    const { store, library, http, advance } = setup();
    const db = (await store.open('p1'))!;

    // Erster Start: Version abfragen, Gesamtabzug laden, ohne If-None-Match
    let result = library.refresh();
    (await nextRequest(http, '/api/exercises/library-version')).flush({ version: '2026-11-13.1' });
    const download = await nextRequest(http, '/api/exercises/library');
    expect(download.request.headers.has('If-None-Match')).toBe(false);
    download.flush(snapshot('2026-11-13.1', [libraryExercise()]));
    expect(await result).toBe('updated');
    expect(await db.table(EXERCISE_LIBRARY_TABLE).count()).toBe(1);
    expect((await db.meta.get(EXERCISE_LIBRARY_META))?.value).toMatchObject({
      version: '2026-11-13.1',
      count: 1,
    });

    // Innerhalb von fünf Minuten fragt die Bibliothek gar nicht
    expect(await library.refresh()).toBe('skipped');
    http.expectNone('/api/exercises/library-version');

    // Gleiche Version: kein Gesamtabzug
    advance(LIBRARY_CHECK_INTERVAL_MS);
    result = library.refresh();
    (await nextRequest(http, '/api/exercises/library-version')).flush({ version: '2026-11-13.1' });
    expect(await result).toBe('unchanged');
    http.expectNone('/api/exercises/library');

    // Neue Version: Abzug mit der alten Version als ETag, Tabelle vollständig ersetzt
    result = library.refresh({ force: true });
    (await nextRequest(http, '/api/exercises/library-version')).flush({ version: '2026-11-13.2' });
    const update = await nextRequest(http, '/api/exercises/library');
    expect(update.request.headers.get('If-None-Match')).toBe('"2026-11-13.1"');
    update.flush(
      snapshot('2026-11-13.2', [
        libraryExercise({ id: 'e2', slug: 'ex-kreuzheben', nameDe: 'Kreuzheben' }),
      ]),
    );
    expect(await result).toBe('updated');
    const rows = await db.table<LibraryExercise>(EXERCISE_LIBRARY_TABLE).toArray();
    expect(rows.map((row) => row.id)).toEqual(['e2']);
    http.verify();
  });

  it('keeps the mirror when the server cannot be reached', async () => {
    const { store, library, http } = setup();
    const db = (await store.open('p1'))!;
    await db.table(EXERCISE_LIBRARY_TABLE).put(libraryExercise());
    await db.meta.put({
      key: EXERCISE_LIBRARY_META,
      value: { version: 'v1', dataVersion: 'v1', checkedAt: '2026-11-25T08:00:00Z', count: 1 },
    });

    const result = library.refresh({ force: true });
    (await nextRequest(http, '/api/exercises/library-version')).flush('kaputt', {
      status: 500,
      statusText: 'Server Error',
    });
    expect(await result).toBe('failed');
    expect(library.failed()).toBe(true);
    expect(await db.table(EXERCISE_LIBRARY_TABLE).count()).toBe(1);
  });

  it('keeps the old mirror if the download breaks off', async () => {
    const { store, library, http } = setup();
    const db = (await store.open('p1'))!;
    await db.table(EXERCISE_LIBRARY_TABLE).put(libraryExercise());
    await db.meta.put({
      key: EXERCISE_LIBRARY_META,
      value: { version: 'v1', dataVersion: 'v1', checkedAt: '2026-11-25T08:00:00Z', count: 1 },
    });

    const result = library.refresh({ force: true });
    (await nextRequest(http, '/api/exercises/library-version')).flush({ version: 'v2' });
    (await nextRequest(http, '/api/exercises/library')).error(new ProgressEvent('error'));
    expect(await result).toBe('failed');
    expect(library.loading()).toBe(false);
    expect((await db.meta.get(EXERCISE_LIBRARY_META))?.value).toMatchObject({ version: 'v1' });
    expect(await db.table(EXERCISE_LIBRARY_TABLE).count()).toBe(1);
  });

  it('counts as loading while the version is checked for an empty mirror', async () => {
    const { store, library, http } = setup();
    await store.open('p1');
    const result = library.refresh({ force: true });
    const version = await nextRequest(http, '/api/exercises/library-version');
    expect(library.loading()).toBe(true);
    version.flush(null, { status: 503, statusText: 'Service Unavailable' });
    expect(await result).toBe('failed');
    expect(library.loading()).toBe(false);
  });

  it('does nothing without a database', async () => {
    const { library, http } = setup();
    expect(await library.refresh({ force: true })).toBe('skipped');
    http.verify();
  });
});
