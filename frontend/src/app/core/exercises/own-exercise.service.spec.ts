import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { libraryExercise } from '../../../testing/exercises';
import { AccountService } from '../auth/account.service';
import { buildLocalExport } from '../data/user-data-export';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { EXERCISE_LIBRARY_TABLE } from './exercise-library';
import { ExerciseLibraryService } from './exercise-library.service';
import { EXERCISE_USAGE } from './exercise-usage';
import { type ExerciseDraft, OWN_EXERCISE_ENTITY, draftOf } from './own-exercise';
import { ownExerciseExportSection } from './own-exercise-export';
import { NotSyncedError, OwnExerciseService } from './own-exercise.service';

const DRAFT: ExerciseDraft = {
  nameDe: 'Meadows-Rudern',
  nameEn: 'Meadows row',
  descriptionDe: 'Landmine seitlich greifen.',
  descriptionEn: null,
  aliases: [],
  category: 'pull',
  movementPattern: 'horizontal_pull',
  equipment: 'barbell',
  muscleGroups: ['upper_back', 'rear_delts'],
  difficulty: null,
  defaultTrackingType: 'reps_weight',
  trackingTypes: ['reps_weight'],
  unilateral: true,
};

function setup(uses: { area: string; names: string[] }[] = []) {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const sync = { sync: vi.fn().mockResolvedValue(undefined) };
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => new Date('2026-11-26T08:00:00Z') },
      { provide: PAGE_RELOAD, useValue: vi.fn() },
      { provide: SyncService, useValue: sync },
      { provide: EXERCISE_USAGE, useValue: [{ uses: () => Promise.resolve(uses) }] },
      {
        provide: AccountService,
        useValue: { account: signal({ id: 'p1' }), sessionExpired: signal(false) },
      },
    ],
  });
  return {
    store: TestBed.inject(LocalStore),
    library: TestBed.inject(ExerciseLibraryService),
    own: TestBed.inject(OwnExerciseService),
    http: TestBed.inject(HttpTestingController),
    sync,
  };
}

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i++) await new Promise((resolve) => setTimeout(resolve, 2));
}

describe('OwnExerciseService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('creates, changes and deletes own exercises offline through the outbox', async () => {
    const { store, library, own } = setup();
    const db = (await store.open('p1'))!;
    await db.table(EXERCISE_LIBRARY_TABLE).put(libraryExercise());

    expect(library.exercises()).toBeNull();
    const id = await own.create(DRAFT);
    await settle();
    // Liste und Suche sehen sie sofort, gekennzeichnet als eigene Übung
    const mine = library.exercises()!.find((e) => e.id === id)!;
    expect(mine).toMatchObject({
      nameDe: 'Meadows-Rudern',
      visibility: 'private',
      origin: 'member',
    });
    expect(library.exercises()).toHaveLength(2);
    expect(library.ownIds().has(id)).toBe(true);

    await own.update(id, { ...DRAFT, difficulty: 'advanced' });
    await own.update(id, { ...DRAFT, difficulty: 'advanced' });
    const outbox = await db.outbox.toArray();
    expect(outbox.map((entry) => entry.op)).toEqual(['CREATE', 'UPDATE']);
    expect(outbox[1].patch).toEqual({ difficulty: 'advanced' });

    expect(await own.remove(id)).toEqual({ removed: true });
    expect(await db.records(OWN_EXERCISE_ENTITY).get(id)).toBeUndefined();
    expect((await db.outbox.toArray()).at(-1)).toMatchObject({ op: 'DELETE', entity: 'exercise' });
  });

  it('keeps an exercise that is in use and names where', async () => {
    const { store, own } = setup([{ area: 'plans', names: ['Push A'] }]);
    const db = (await store.open('p1'))!;
    const id = await own.create(DRAFT);
    expect(await own.remove(id)).toEqual({
      removed: false,
      uses: [{ area: 'plans', names: ['Push A'] }],
    });
    expect(await db.records(OWN_EXERCISE_ENTITY).get(id)).toBeDefined();
  });

  it('proposes only after the exercise reached the server', async () => {
    const { store, own, http, sync } = setup();
    const db = (await store.open('p1'))!;
    const id = await own.create(DRAFT);

    // Liegt noch in der Warteschlange: zweimal abgleichen, dann aufgeben
    await expect(own.propose(id, false)).rejects.toBeInstanceOf(NotSyncedError);
    expect(sync.sync).toHaveBeenCalledTimes(2);

    await db.outbox.clear();
    const proposing = own.propose(id, true);
    await settle();
    const request = http.expectOne(`/api/exercises/${id}/proposal`);
    expect(request.request.body).toEqual({ ignoreSimilar: true });
    request.flush({});
    await proposing;
    expect(sync.sync).toHaveBeenCalledTimes(3);
  });

  it('exports own exercises like the server and prefills copies', async () => {
    const { store, own } = setup();
    const db = (await store.open('p1'))!;
    const id = await own.create(DRAFT);
    const exported = await buildLocalExport(
      db,
      [ownExerciseExportSection],
      null,
      new Date('2026-11-26T09:00:00Z'),
    );
    expect(exported.sections['exercises']['exercise']).toEqual([
      expect.objectContaining({ id, nameDe: 'Meadows-Rudern', visibility: 'private' }),
    ]);
    expect(draftOf(libraryExercise({ trackingTypes: ['hold_time'] })).trackingTypes).toEqual([
      'reps_weight',
    ]);
  });
});
