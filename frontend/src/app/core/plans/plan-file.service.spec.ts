import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { libraryExercise } from '../../../testing/exercises';
import { AccountService } from '../auth/account.service';
import { EXERCISE_LIBRARY_TABLE } from '../exercises/exercise-library';
import { OWN_EXERCISE_ENTITY, toLibraryExercise } from '../exercises/own-exercise';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { PLAN_ENTITY, type PlanDraft, toPlan } from './plan';
import { PlanFileError } from './plan-file';
import { PlanFileService, SHARE_TARGET_CACHE, SHARE_TARGET_ENTRY } from './plan-file.service';
import { PlanService } from './plan.service';

const LIBRARY = [
  libraryExercise({ id: 'g-squat', slug: 'ex-kniebeuge' }),
  libraryExercise({
    id: 'g-lunge',
    slug: 'ex-ausfallschritt',
    nameDe: 'Ausfallschritt',
    nameEn: 'Lunge',
    unilateral: true,
  }),
];

function setup() {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => new Date('2026-11-26T08:00:00Z') },
      { provide: PAGE_RELOAD, useValue: vi.fn() },
      {
        provide: AccountService,
        useValue: { account: signal({ id: 'p1' }), sessionExpired: signal(false) },
      },
    ],
  });
  const store = TestBed.inject(LocalStore);
  /** Öffnet das lokale Konto einer Person mit gespiegelter Bibliothek. */
  const account = async (profile: string) => {
    const db = (await store.open(profile))!;
    await db.table(EXERCISE_LIBRARY_TABLE).bulkPut(LIBRARY);
    return db;
  };
  return {
    store,
    account,
    plans: TestBed.inject(PlanService),
    files: TestBed.inject(PlanFileService),
  };
}

describe('PlanFileService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('imports an exported plan on another account as an identical copy, offline', async () => {
    const { store, account, plans, files } = setup();
    // Konto A: Plan mit Übung für alle, eigener Übung, Gruppe und einseitigen Sätzen
    const a = await account('profile-a');
    await store.write({
      entity: OWN_EXERCISE_ENTITY,
      id: 'own-a',
      op: 'CREATE',
      patch: {
        nameDe: 'Schlitten ziehen',
        nameEn: 'Sled pull',
        descriptionDe: null,
        descriptionEn: null,
        aliases: ['Prowler'],
        category: 'conditioning',
        movementPattern: 'carry',
        equipment: 'sled',
        muscleGroups: ['quads', 'glutes'],
        difficulty: null,
        defaultTrackingType: 'weight_distance',
        trackingTypes: ['weight_distance'],
        unilateral: false,
      },
    });
    const draft: PlanDraft = {
      name: 'Beine',
      description: 'Mit Schlitten',
      tags: ['legs', 'strength'],
      exercises: [
        {
          id: 'x1',
          exerciseId: 'g-squat',
          trackingType: 'reps_weight',
          sets: [{ weightKg: 102.5, reps: 5, restSeconds: 180 }],
        },
        {
          id: 'x2',
          exerciseId: 'g-lunge',
          trackingType: 'reps_weight',
          groupId: 'grp',
          groupType: 'superset',
          groupParams: { rounds: 3, restAfterSeconds: 90 },
          sets: [
            { weightKg: 20, reps: 10, restSeconds: 0, side: 'left' },
            { weightKg: 20, reps: 10, restSeconds: 60, side: 'right' },
          ],
        },
        {
          id: 'x3',
          exerciseId: 'own-a',
          trackingType: 'weight_distance',
          groupId: 'grp',
          groupType: 'superset',
          groupParams: { rounds: 3, restAfterSeconds: 90 },
          sets: [{ weightKg: 60, distanceMeters: 25, restSeconds: 90 }],
        },
      ],
    };
    const planId = await plans.create(draft);
    const original = toPlan((await a.records(PLAN_ENTITY).get(planId))!);
    const ownA = toLibraryExercise((await a.records(OWN_EXERCISE_ENTITY).get('own-a'))!);
    const file = await files.export(planId);
    expect(file.name).toBe('beine.gymprint.json');
    expect(file.type).toBe('application/json');

    // Konto B auf demselben Gerät, ohne die eigene Übung
    const b = await account('profile-b');
    const preview = await files.preview(file);
    expect(preview).toMatchObject({
      name: 'Beine',
      exerciseCount: 3,
      newExercises: ['Schlitten ziehen'],
      matchedExercises: [],
      nameTaken: false,
    });
    const importedId = await files.import(preview.resolved);

    const imported = toPlan((await b.records(PLAN_ENTITY).get(importedId))!);
    const [ownB] = (await b.records(OWN_EXERCISE_ENTITY).toArray()).map(toLibraryExercise);
    const strip = (exercise: (typeof imported.exercises)[number]) => ({
      ...exercise,
      id: '',
      exerciseId:
        exercise.exerciseId === ownA.id || exercise.exerciseId === ownB!.id
          ? 'own'
          : exercise.exerciseId,
      groupId: exercise.groupId === undefined ? undefined : 'grouped',
    });
    expect(imported.origin).toBe('imported');
    expect({ ...imported, id: '', origin: '', exercises: imported.exercises.map(strip) }).toEqual({
      ...original,
      id: '',
      origin: '',
      exercises: original.exercises.map(strip),
    });
    expect(imported.exercises[1]!.groupId).toBe(imported.exercises[2]!.groupId);
    expect(imported.exercises[1]!.groupId).not.toBe('grp');
    const definition = (exercise: typeof ownA) => ({
      ...exercise,
      id: '',
      slug: '',
      updatedAt: '',
    });
    expect(definition(ownB!)).toEqual(definition(ownA));

    // Eigene Übung vor dem Plan in der Warteschlange, beides auf einmal geschrieben
    expect((await b.outbox.toArray()).map((entry) => [entry.entity, entry.op])).toEqual([
      [OWN_EXERCISE_ENTITY, 'CREATE'],
      [PLAN_ENTITY, 'CREATE'],
    ]);

    // Zweiter Import derselben Datei: keine zweite eigene Übung, Hinweis auf den gleichen Plannamen
    const again = await files.preview(file);
    expect(again).toMatchObject({ newExercises: [], nameTaken: true });
    expect(again.matchedExercises.map((exercise) => exercise.id)).toEqual([ownB!.id]);
  });

  it('names a missing library instead of an unknown exercise', async () => {
    const { store, files } = setup();
    await store.open('profile-a');
    const file = new Blob([
      JSON.stringify({
        type: 'gymprint-plan',
        version: 1,
        plan: { name: 'A', exercises: [{ exercise: 'ex-kniebeuge', sets: [] }] },
      }),
    ]);

    await expect(files.preview(file)).rejects.toEqual(new PlanFileError('libraryMissing'));
  });

  it('rejects oversized files before reading them', async () => {
    const { account, files } = setup();
    await account('profile-a');

    await expect(files.preview(new Blob(['x'.repeat(1024 * 1024 + 1)]))).rejects.toEqual(
      new PlanFileError('tooLarge'),
    );
  });

  it('takes the file handed over by the share target exactly once', async () => {
    const { files } = setup();
    const store = new Map<string, Response>();
    const cache = {
      match: async (key: string) => store.get(key)?.clone(),
      delete: async (key: string) => store.delete(key),
    };
    vi.stubGlobal('caches', {
      open: async (name: string) => (name === SHARE_TARGET_CACHE ? cache : null),
    });
    store.set(
      SHARE_TARGET_ENTRY,
      new Response('{"type":"gymprint-plan"}', {
        headers: { 'X-Gp-File-Name': encodeURIComponent('Push A.gymprint.json') },
      }),
    );

    const file = await files.takeSharedFile();
    expect(file?.name).toBe('Push A.gymprint.json');
    expect(await file?.text()).toBe('{"type":"gymprint-plan"}');
    expect(await files.takeSharedFile()).toBeNull();
    vi.unstubAllGlobals();
  });
});
