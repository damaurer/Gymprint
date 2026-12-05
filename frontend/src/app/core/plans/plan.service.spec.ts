import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../auth/account.service';
import { EXERCISE_USAGE } from '../exercises/exercise-usage';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { PLAN_ENTITY, type PlanDraft } from './plan';
import { PlanService } from './plan.service';
import { planExportSection } from './plan-usage';

const BENCH = '00000000-0000-0000-0000-00000000b001';
const SQUAT = '00000000-0000-0000-0000-00000000b002';

function draft(overrides: Partial<PlanDraft> = {}): PlanDraft {
  return {
    name: ' Push A ',
    description: '  ',
    tags: ['push', 'strength'],
    exercises: [
      {
        id: 'e1',
        exerciseId: BENCH,
        sets: [
          { weightKg: 80.25, reps: 5, restSeconds: 120 },
          { weightKg: 80, reps: 5, restSeconds: 120 },
        ],
      },
    ],
    ...overrides,
  };
}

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
  return { store: TestBed.inject(LocalStore), plans: TestBed.inject(PlanService) };
}

describe('PlanService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('creates plans offline in the same form as the server', async () => {
    const { store, plans } = setup();
    const db = (await store.open('p1'))!;

    const id = await plans.create(draft());

    const [entry] = await db.outbox.toArray();
    expect(entry).toMatchObject({ entity: PLAN_ENTITY, id, op: 'CREATE' });
    expect(entry.patch).toEqual({
      name: 'Push A',
      description: null,
      tags: ['strength', 'push'],
      origin: 'own',
      exercises: [
        {
          id: 'e1',
          exerciseId: BENCH,
          sets: [
            { weightKg: 80.3, reps: 5, restSeconds: 120 },
            { weightKg: 80, reps: 5, restSeconds: 120 },
          ],
        },
      ],
    });
    expect(await plans.get(id)).toMatchObject({ name: 'Push A', origin: 'own', archived: false });
  });

  it('sends only changed fields and merges unsent changes into one operation', async () => {
    const { store, plans } = setup();
    const db = (await store.open('p1'))!;
    const id = await plans.create(draft());
    // Stand wie nach der Quittung des Servers
    await db.outbox.clear();
    await db.records(PLAN_ENTITY).update(id, { version: 3 });

    await plans.update(id, draft({ name: 'Push A' }));
    expect(await db.outbox.count()).toBe(0);

    await plans.update(id, draft({ name: 'Push B' }));
    const changed = draft({ name: 'Push B' });
    await plans.update(id, {
      ...changed,
      exercises: [...changed.exercises, { id: 'e2', exerciseId: SQUAT, sets: [{ reps: 8 }] }],
    });

    const entries = await db.outbox.toArray();
    expect(entries).toHaveLength(1);
    expect(entries[0]).toMatchObject({ op: 'UPDATE', baseVersion: 3 });
    expect(Object.keys(entries[0].patch!).sort()).toEqual(['exercises', 'name']);
    expect((entries[0].patch!['exercises'] as unknown[]).length).toBe(2);

    // Schon gesendet: die nächste Änderung bekommt eine eigene Operation
    await db.outbox.update(entries[0].seq!, { attempts: 1 });
    await plans.update(id, draft({ name: 'Push C' }));
    expect(await db.outbox.count()).toBe(2);
  });

  it('duplicates with new IDs and removes through the outbox', async () => {
    const { store, plans } = setup();
    const db = (await store.open('p1'))!;
    const id = await plans.create(
      draft({
        exercises: [
          { id: 'e1', exerciseId: BENCH, groupId: 'g1', groupType: 'superset', sets: [] },
          { id: 'e2', exerciseId: SQUAT, groupId: 'g1', groupType: 'superset', sets: [] },
        ],
      }),
    );

    const copyId = await plans.duplicate(id, 'Push A (Kopie)');
    const copy = (await plans.get(copyId))!;
    expect(copy.name).toBe('Push A (Kopie)');
    expect(copy.exercises.map((exercise) => exercise.id)).not.toContain('e1');
    expect(new Set(copy.exercises.map((exercise) => exercise.groupId)).size).toBe(1);
    expect(copy.exercises[0].groupId).not.toBe('g1');

    await plans.remove(id);
    expect(await db.records(PLAN_ENTITY).get(id)).toBeUndefined();
    expect((await db.outbox.toArray()).at(-1)).toMatchObject({ op: 'DELETE', id });
  });

  it('reports plans as exercise usage and exports them like the server', async () => {
    const { store, plans } = setup();
    const db = (await store.open('p1'))!;
    const id = await plans.create(draft());
    const usage = TestBed.inject(EXERCISE_USAGE);

    const uses = (await Promise.all(usage.map((item) => item.uses(db, BENCH)))).flat();
    expect(uses).toEqual([{ area: 'plans', names: ['Push A'] }]);
    expect((await Promise.all(usage.map((item) => item.uses(db, SQUAT)))).flat()).toEqual([]);

    const section = await planExportSection.build(db);
    expect(section['plan']).toEqual([
      {
        id,
        name: 'Push A',
        description: null,
        tags: ['strength', 'push'],
        origin: 'own',
        archived: false,
        estimatedDurationSeconds: 2 * (45 + 120),
        exercises: expect.any(Array),
      },
    ]);
  });
});
