import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../auth/account.service';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import {
  DEFAULT_GOALS,
  FOOD_ENTRY_ENTITY,
  NUTRITION_DAY_ENTITY,
  NUTRITION_GOALS_ENTITY,
  nutritionDayId,
} from './nutrition';
import { NutritionService } from './nutrition.service';

const OWNER = '11111111-1111-4111-8111-111111111111';

function setup() {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => new Date('2026-11-27T09:00:00Z') },
      { provide: AccountService, useValue: { account: signal({ id: OWNER }) } },
    ],
  });
  return { store: TestBed.inject(LocalStore), nutrition: TestBed.inject(NutritionService) };
}

async function until(check: () => boolean): Promise<void> {
  for (let i = 0; i < 100 && !check(); i++) {
    TestBed.tick();
    await new Promise((resolve) => setTimeout(resolve, 5));
  }
  expect(check()).toBe(true);
}

describe('NutritionService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('adds water to the derived day as deltas, even beyond the goal and back again', async () => {
    const { store, nutrition } = setup();
    const db = (await store.open(OWNER))!;
    const id = await nutritionDayId(OWNER, '2026-11-27');

    await Promise.all([
      nutrition.addWater('2026-11-27', 1000),
      nutrition.addWater('2026-11-27', 1000),
      nutrition.addWater('2026-11-27', 1000),
      nutrition.addWater('2026-11-27', 750),
    ]);
    await nutrition.addWater('2026-11-27', -750);

    expect(await db.records(NUTRITION_DAY_ENTITY).get(id)).toMatchObject({
      date: '2026-11-27',
      waterMl: 3000,
    });
    const outbox = await db.outbox.orderBy('seq').toArray();
    expect(outbox.map(({ op, patch }) => [op, patch?.['waterDeltaMl']])).toEqual([
      ['CREATE', 1000],
      ['UPDATE', 1000],
      ['UPDATE', 1000],
      ['UPDATE', 750],
      ['UPDATE', -750],
    ]);
    await until(() => nutrition.dayOn('2026-11-27')?.waterMl === 3000);
  });

  it('creates, changes, deletes and restores entries through the outbox', async () => {
    const { store, nutrition } = setup();
    const db = (await store.open(OWNER))!;
    const input = {
      name: ' Skyr ',
      kcal: 120,
      proteinG: 20.04,
      carbsG: 7,
      fatG: 0,
      meal: 'breakfast' as const,
    };

    const id = await nutrition.add('2026-11-27', input);
    await until(() => nutrition.entriesOn('2026-11-27').length === 1);
    const entry = nutrition.entriesOn('2026-11-27')[0]!;
    expect(entry).toMatchObject({ name: 'Skyr', proteinG: 20, favorite: false });

    await nutrition.update(entry, { ...input, kcal: 150 });
    await nutrition.update(entry, input);
    await nutrition.remove(entry);
    const restored = await nutrition.restore(entry);

    expect(restored).not.toBe(id);
    const outbox = await db.outbox.orderBy('seq').toArray();
    expect(outbox.map(({ op, patch }) => [op, patch])).toEqual([
      [
        'CREATE',
        {
          name: 'Skyr',
          kcal: 120,
          proteinG: 20,
          carbsG: 7,
          fatG: 0,
          meal: 'breakfast',
          date: '2026-11-27',
          eatenAt: '2026-11-27T09:00:00.000Z',
          favorite: false,
        },
      ],
      ['UPDATE', { kcal: 150 }],
      ['DELETE', undefined],
      ['CREATE', expect.objectContaining({ name: 'Skyr', kcal: 120, date: '2026-11-27' })],
    ]);
    expect((await db.records(FOOD_ENTRY_ENTITY).toArray()).map((record) => record.id)).toEqual([
      restored,
    ]);
  });

  it('uses the default goals until the person saves their own', async () => {
    const { store, nutrition } = setup();
    const db = (await store.open(OWNER))!;
    expect(nutrition.goals()).toEqual(DEFAULT_GOALS);

    await nutrition.saveGoals({ kcal: 2200 });
    await nutrition.saveGoals({ waterMl: 2500 });

    await until(() => nutrition.goals().waterMl === 2500);
    expect(nutrition.goals()).toEqual({ ...DEFAULT_GOALS, kcal: 2200, waterMl: 2500 });
    const outbox = await db.outbox.orderBy('seq').toArray();
    expect(outbox.map(({ entity, id, op, patch }) => ({ entity, id, op, patch }))).toEqual([
      {
        entity: NUTRITION_GOALS_ENTITY,
        id: OWNER,
        op: 'CREATE',
        patch: { ...DEFAULT_GOALS, kcal: 2200 },
      },
      { entity: NUTRITION_GOALS_ENTITY, id: OWNER, op: 'UPDATE', patch: { waterMl: 2500 } },
    ]);
  });

  it('sends only changed goals, so another device keeps its newer field', async () => {
    const { store, nutrition } = setup();
    const db = (await store.open(OWNER))!;
    await nutrition.saveGoals({ kcal: 2200 });
    await until(() => nutrition.goals().kcal === 2200);

    // Das Sheet liefert alle Ziele; nur Wasser ist anders
    await nutrition.saveGoals({ ...nutrition.goals(), waterMl: 2500 });
    await nutrition.saveGoals({ ...DEFAULT_GOALS, kcal: 2200, waterMl: 2500 });

    const outbox = await db.outbox.orderBy('seq').toArray();
    expect(outbox.map(({ op, patch }) => ({ op, patch }))).toEqual([
      { op: 'CREATE', patch: { ...DEFAULT_GOALS, kcal: 2200 } },
      { op: 'UPDATE', patch: { waterMl: 2500 } },
    ]);
  });
});
