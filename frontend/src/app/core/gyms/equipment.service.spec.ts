import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../auth/account.service';
import { ConnectivityService } from '../offline/connectivity.service';
import type { LocalDb } from '../offline/local-db';
import { INDEXED_DB, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { gymCommunityRule } from './gym-community';
import { equipmentExerciseUsage } from './equipment-usage';
import { type EquipmentModel, toGymEquipment } from './equipment';
import { type ChecklistEntry, EquipmentStore } from './equipment.service';

async function setup({ online = true } = {}) {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const sync = { sync: vi.fn().mockResolvedValue(undefined), resolve: vi.fn() };
  const connected = signal(online);
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: SyncService, useValue: sync },
      {
        provide: ConnectivityService,
        useValue: { online: connected, offline: signal(!online) },
      },
      { provide: AccountService, useValue: { account: signal({ id: 'me' }) } },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open('me')) as LocalDb;
  return {
    db,
    sync,
    store: TestBed.inject(EquipmentStore),
    connected,
    http: TestBed.inject(HttpTestingController),
  };
}

const CABLE: EquipmentModel = {
  id: 'm1',
  version: 3,
  name: 'Kabelzug doppelt',
  typeId: 'eq-cable',
  manufacturerText: 'Gym80',
  modelText: null,
  weightKind: 'stack',
  weightMin: 2.5,
  weightMax: 50,
  weightStep: 2.5,
  origin: 'member',
  adjustments: [],
  exerciseIds: ['x1', 'x2'],
  exercisesMissing: false,
  updatedAt: '2026-11-02T08:00:00Z',
};

/** Gym-Gerät, wie der Server es liefert. */
function served(id: string, gymId: string, fields: Record<string, unknown> = {}) {
  return {
    id,
    version: 1,
    gymId,
    modelId: 'm1',
    name: 'Kabelzug doppelt',
    typeId: 'eq-cable',
    manufacturerText: 'Gym80',
    modelText: null,
    weightKind: 'stack',
    origin: 'member',
    exerciseIds: ['x1', 'x2'],
    exercisesMissing: false,
    adjustments: [],
    quantity: 2,
    area: 'Kabel',
    weightMin: 2.5,
    weightMax: 45,
    weightStep: 2.5,
    weightMinCustom: false,
    weightMaxCustom: true,
    weightStepCustom: false,
    status: 'available',
    unverified: false,
    ...fields,
  };
}

describe('EquipmentStore', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    TestBed.resetTestingModule();
  });

  it('adopts a record as a community operation; locally the device carries the record and counts as confirmed', async () => {
    const { db, sync, store } = await setup({ online: false });

    const id = await store.adopt('g1', CABLE, {
      quantity: 2,
      area: ' Kabel ',
      weightMin: 2.5,
      weightMax: 45,
      weightStep: 2.5,
    });

    const [entry] = await db.outbox.toArray();
    // Nur abweichende Gewichte gehen mit, keine Anzeigefelder (der Server lehnt unbekannte Felder ab)
    expect(entry).toMatchObject({
      entity: 'gym-equipment',
      id,
      op: 'COMMUNITY',
      patch: {
        action: 'adopt',
        gymId: 'g1',
        modelId: 'm1',
        quantity: 2,
        area: 'Kabel',
        weightMax: 45,
      },
    });
    expect(Object.keys(entry.patch!).sort()).toEqual(
      ['action', 'area', 'gymId', 'modelId', 'quantity', 'weightMax'].sort(),
    );
    const local = toGymEquipment((await db.records('gym-equipment').get(id))!);
    expect(local).toMatchObject({
      name: 'Kabelzug doppelt',
      exerciseIds: ['x1', 'x2'],
      quantity: 2,
      weightMax: 45,
      weightMaxCustom: true,
      weightMinCustom: false,
      unverified: false,
      status: 'available',
    });
    expect(local).not.toHaveProperty('action');
    expect(sync.sync).toHaveBeenCalled();
  });

  it('records a new device with its record in one transaction; without exercises it is missing them', async () => {
    const { db, store } = await setup({ online: false });

    const { modelId, equipmentId } = await store.create(
      'g1',
      {
        name: ' Beinpresse ',
        typeId: 'eq-machine',
        manufacturerText: '',
        weightMin: 10,
        weightMax: 200,
        adjustments: [
          { name: 'Sitz', steps: '1–8' },
          { name: ' ', steps: null },
        ],
      },
      { quantity: 1 },
    );

    const entries = await db.outbox.toArray();
    expect(entries.map((entry) => entry.entity)).toEqual(['equipment-model', 'gym-equipment']);
    expect(entries[0]).toMatchObject({
      id: modelId,
      op: 'COMMUNITY',
      patch: {
        name: 'Beinpresse',
        typeId: 'eq-machine',
        weightMin: 10,
        weightMax: 200,
        adjustments: [{ name: 'Sitz', steps: '1–8' }],
      },
    });
    expect(entries[0].patch).not.toHaveProperty('manufacturerText');
    expect(entries[0].patch).not.toHaveProperty('exerciseIds');
    expect(entries[1].patch).toMatchObject({ action: 'adopt', gymId: 'g1', modelId, quantity: 1 });
    const local = toGymEquipment((await db.records('gym-equipment').get(equipmentId))!);
    expect(local).toMatchObject({ name: 'Beinpresse', exercisesMissing: true, weightMin: 10 });
  });

  it('confirms, reports and resets a deviating value to the record', async () => {
    const { db, store } = await setup({ online: false });
    await db
      .records('gym-equipment')
      .put({ ...served('e1', 'g1', { unverified: true }), fieldClock: {} });
    const item = toGymEquipment((await db.records('gym-equipment').get('e1'))!);

    await store.confirm(item);
    await store.report(item, 'defective');
    await store.update(item, { weightMax: null, quantity: 3 }, { weightMax: 50 });

    const patches = (await db.outbox.toArray()).map((entry) => entry.patch);
    expect(patches).toEqual([
      { action: 'confirm' },
      { action: 'report', status: 'defective' },
      { action: 'update', quantity: 3, weightMax: null },
    ]);
    const local = toGymEquipment((await db.records('gym-equipment').get('e1'))!);
    expect(local).toMatchObject({
      unverified: false,
      status: 'defective',
      ownReport: 'defective',
      quantity: 3,
      weightMax: 50,
      weightMaxCustom: false,
    });
  });

  it('adds exercises to a record for all of its devices', async () => {
    const { db, store } = await setup({ online: false });
    await db.records('gym-equipment').bulkPut([
      { ...served('e1', 'g1'), fieldClock: {} },
      { ...served('e2', 'g2', { exerciseIds: [] }), fieldClock: {} },
    ]);

    await store.addExercises('m1', ['x3', 'x1']);

    const [entry] = await db.outbox.toArray();
    expect(entry).toMatchObject({
      entity: 'equipment-model',
      id: 'm1',
      op: 'COMMUNITY',
      patch: { exerciseIds: ['x3', 'x1'] },
    });
    expect((await db.records('gym-equipment').get('e1'))!['exerciseIds']).toEqual([
      'x1',
      'x2',
      'x3',
    ]);
    expect(await db.records('gym-equipment').get('e2')).toMatchObject({
      exerciseIds: ['x3', 'x1'],
      exercisesMissing: false,
    });
  });

  it('refreshes a gym from the server and keeps devices with pending operations', async () => {
    const { db, store, http } = await setup();
    await db.records('gym-equipment').bulkPut([
      { ...served('gone', 'g1'), fieldClock: {} },
      { ...served('other', 'g2'), fieldClock: {} },
    ]);
    const pending = await store.adopt('g1', CABLE);

    const done = store.refresh('g1');
    const request = await vi.waitFor(() => http.expectOne('/api/gyms/g1/equipment'));
    request.flush({ gymId: 'g1', areas: [{ area: 'Kabel', items: [served('e1', 'g1')] }] });
    expect(await done).toBe(true);

    const ids = (await db.records('gym-equipment').toArray()).map((item) => item.id).sort();
    expect(ids).toEqual(['e1', 'other', pending].sort());
  });

  it('searches online with the gym and offline over known records', async () => {
    const { db, store, http, connected } = await setup();
    const online = store.search(' kabel ', 'g1');
    const request = await vi.waitFor(() =>
      http.expectOne((req) => req.url === '/api/equipment-models'),
    );
    expect(request.request.params.get('q')).toBe('kabel');
    expect(request.request.params.get('gymId')).toBe('g1');
    request.flush({
      items: [
        { ...CABLE, exerciseIds: undefined, exercises: [{ exerciseId: 'x1', origin: 'member' }] },
      ],
      page: 0,
      size: 20,
    });
    expect((await online).models[0]).toMatchObject({ id: 'm1', exerciseIds: ['x1'] });

    // Ein noch nicht übertragenes Gym kennt der Server nicht: Suche ohne Gym, weiter online
    const fresh = store.search('kabel', 'local-gym');
    const unknown = await vi.waitFor(() =>
      http.expectOne((req) => req.params.get('gymId') === 'local-gym'),
    );
    unknown.flush({ status: 404 }, { status: 404, statusText: 'Not Found' });
    const plain = await vi.waitFor(() =>
      http.expectOne((req) => req.url === '/api/equipment-models' && !req.params.has('gymId')),
    );
    plain.flush({ items: [], page: 0, size: 20 });
    expect((await fresh).offline).toBe(false);

    connected.set(false);
    await db.records('gym-equipment').put({ ...served('e1', 'g1'), fieldClock: {} });
    await db.records('equipment-model').put({
      id: 'm2',
      name: 'Latzug',
      typeId: 'eq-cable',
      exerciseIds: [],
      fieldClock: {},
    });
    const offline = await store.search('gym80', 'g1');
    expect(offline.offline).toBe(true);
    expect(offline.models.map((model) => model.id)).toEqual(['m1']);
    // Abweichende Werte des Geräts sind nicht die des Datensatzes
    expect(offline.models[0].weightMax).toBeNull();
  });

  it('copies online as one batch: confirms checked, updates the quantity, removes or keeps unchecked', async () => {
    const { db, store, http } = await setup();
    const entries: ChecklistEntry[] = [
      {
        key: 's1',
        model: CABLE,
        values: { quantity: 2, area: 'Kabel' },
        checked: true,
        fromSource: true,
      },
      {
        key: 's2',
        model: { ...CABLE, id: 'm2', name: 'Latzug' },
        values: { quantity: 1, area: 'Kabel' },
        checked: true,
        fromSource: true,
      },
      {
        key: 's3',
        model: { ...CABLE, id: 'm3', name: 'Rudern' },
        values: { quantity: 1, area: 'Kabel' },
        checked: false,
        fromSource: true,
      },
      {
        key: 'n1',
        model: { ...CABLE, id: 'm4', name: 'Dip' },
        values: { quantity: 1 },
        checked: true,
        fromSource: false,
      },
    ];
    entries[1] = { ...entries[1], values: { ...entries[1].values, quantity: 3 } };

    const done = store.applyChecklist('g9', 'g1', entries, false);
    const copy = await vi.waitFor(() => http.expectOne('/api/gyms/g9/copy-from/g1'));
    copy.flush({
      copied: 3,
      equipment: {
        gymId: 'g9',
        areas: [
          {
            area: 'Kabel',
            items: [
              served('c1', 'g9', { unverified: true }),
              served('c2', 'g9', { modelId: 'm2', quantity: 1, unverified: true }),
              served('c3', 'g9', { modelId: 'm3', quantity: 1, unverified: true }),
            ],
          },
        ],
      },
    });
    const batch = await vi.waitFor(() => http.expectOne('/api/gyms/g9/equipment/batch'));
    const items = batch.request.body.items as Record<string, unknown>[];
    expect(items.slice(0, 3)).toEqual([
      { action: 'confirm', id: 'c1' },
      { action: 'update', id: 'c2', quantity: 3 },
      { action: 'remove', id: 'c3' },
    ]);
    expect(items[3]).toMatchObject({ action: 'adopt', gymId: 'g9', modelId: 'm4', quantity: 1 });
    batch.flush({
      results: [
        { index: 0, status: 'applied', equipment: served('c1', 'g9') },
        {
          index: 1,
          status: 'applied',
          equipment: served('c2', 'g9', { modelId: 'm2', quantity: 3 }),
        },
        {
          index: 2,
          status: 'applied',
          equipment: served('c3', 'g9', { modelId: 'm3', status: 'removed' }),
        },
        { index: 3, status: 'failed', errorKey: 'error.gym.dailyLimit', equipment: null },
      ],
    });
    expect(await done).toEqual({ kind: 'copied', confirmed: 2, kept: 0, failed: 1 });
    const left = (await db.records('gym-equipment').toArray()).map(toGymEquipment);
    expect(
      left
        .filter((item) => item.status !== 'removed')
        .map((item) => item.id)
        .sort(),
    ).toEqual(['c1', 'c2']);
    expect(await db.outbox.count()).toBe(0);
  });

  it('queues the remaining changes after the copy instead of adopting everything again when the batch fails', async () => {
    const { db, store, http, sync } = await setup();
    const entries: ChecklistEntry[] = [
      {
        key: 's1',
        model: CABLE,
        values: { quantity: 2, area: 'Kabel' },
        checked: true,
        fromSource: true,
      },
      {
        key: 's2',
        model: { ...CABLE, id: 'm2' },
        values: { quantity: 3, area: 'Kabel' },
        checked: true,
        fromSource: true,
      },
      {
        key: 's3',
        model: { ...CABLE, id: 'm3' },
        values: { quantity: 1, area: 'Kabel' },
        checked: false,
        fromSource: true,
      },
      { key: 'n1', model: { ...CABLE, id: 'm4' }, values: {}, checked: true, fromSource: false },
    ];
    const done = store.applyChecklist('g9', 'g1', entries, false);
    (await vi.waitFor(() => http.expectOne('/api/gyms/g9/copy-from/g1'))).flush({
      copied: 3,
      equipment: {
        gymId: 'g9',
        areas: [
          {
            area: 'Kabel',
            items: [
              served('c1', 'g9', { unverified: true }),
              served('c2', 'g9', { modelId: 'm2', quantity: 1, unverified: true }),
              served('c3', 'g9', { modelId: 'm3', quantity: 1, unverified: true }),
            ],
          },
        ],
      },
    });
    (await vi.waitFor(() => http.expectOne('/api/gyms/g9/equipment/batch'))).error(
      new ProgressEvent('error'),
      { status: 0 },
    );

    expect(await done).toEqual({ kind: 'copied', confirmed: 3, kept: 0, failed: 0 });
    const queued = await db.outbox.orderBy('seq').toArray();
    expect(queued.map((entry) => [entry.id, entry.patch?.['action']])).toEqual([
      ['c1', 'confirm'],
      ['c2', 'update'],
      ['c3', 'remove'],
      [queued[3].id, 'adopt'],
    ]);
    expect(queued[3].patch).toMatchObject({ gymId: 'g9', modelId: 'm4' });
    expect(queued.some((entry) => 'id' in (entry.patch ?? {}))).toBe(false);
    const local = new Map(
      (await db.records('gym-equipment').toArray()).map((raw) => [raw.id, toGymEquipment(raw)]),
    );
    expect(local.size).toBe(4);
    expect(local.get('c1')?.unverified).toBe(false);
    expect(local.get('c2')?.quantity).toBe(3);
    expect(local.get('c3')?.status).toBe('removed');
    expect(sync.sync).toHaveBeenCalled();
  });

  it('copies through the queue when offline: only checked devices, as adoptions', async () => {
    const { db, store } = await setup({ online: false });
    const result = await store.applyChecklist(
      'g9',
      'g1',
      [
        { key: 's1', model: CABLE, values: { quantity: 2 }, checked: true, fromSource: true },
        { key: 's2', model: { ...CABLE, id: 'm2' }, values: {}, checked: false, fromSource: true },
      ],
      true,
    );
    expect(result).toEqual({ kind: 'queued', adopted: 1 });
    const entries = await db.outbox.toArray();
    expect(entries.map((entry) => entry.patch?.['modelId'])).toEqual(['m1']);
  });

  it('adopts a whole checklist online in one batch and stores what the server applied (#135)', async () => {
    const { db, store, http } = await setup();
    const done = store.adoptAll('g9', [
      { model: CABLE, values: { quantity: 2, area: 'Kabel' } },
      { model: { ...CABLE, id: 'm2' }, values: { quantity: 1 } },
    ]);
    const batch = await vi.waitFor(() => http.expectOne('/api/gyms/g9/equipment/batch'));
    const items = batch.request.body.items as Record<string, unknown>[];
    expect(items.map((item) => [item['action'], item['modelId'], item['quantity']])).toEqual([
      ['adopt', 'm1', 2],
      ['adopt', 'm2', 1],
    ]);
    batch.flush({
      results: [
        { status: 'applied', equipment: served(items[0]['id'] as string, 'g9') },
        { status: 'rejected', equipment: null },
      ],
    });
    expect(await done).toEqual({ kind: 'saved', adopted: 1, failed: 1 });
    expect(await db.records('gym-equipment').count()).toBe(1);
    expect(await db.outbox.count()).toBe(0);
  });

  it('adopts a whole checklist through the queue when offline (#135)', async () => {
    const { db, store, sync } = await setup({ online: false });
    const result = await store.adoptAll('g9', [
      { model: CABLE, values: { quantity: 2 } },
      { model: { ...CABLE, id: 'm2' }, values: {} },
    ]);
    expect(result).toEqual({ kind: 'queued', adopted: 2 });
    expect((await db.outbox.toArray()).map((entry) => entry.patch?.['modelId'])).toEqual([
      'm1',
      'm2',
    ]);
    expect(sync.sync).toHaveBeenCalled();
  });

  it('moves devices of a local gym to the existing one and drops them when the gym is rejected', async () => {
    const { db, store } = await setup({ online: false });
    const kept = await store.adopt('local-gym', CABLE);
    await gymCommunityRule.adopt(db, 'local-gym', 'server-gym');
    expect((await db.records('gym-equipment').get(kept))!['gymId']).toBe('server-gym');
    expect((await db.outbox.toArray())[0].patch?.['gymId']).toBe('server-gym');

    const dropped = await store.adopt('other-local', CABLE);
    await gymCommunityRule.adopt(db, 'other-local', null);
    expect(await db.records('gym-equipment').get(dropped)).toBeUndefined();
    expect((await db.outbox.toArray()).map((entry) => entry.id)).toEqual([kept]);
  });

  it('reports own exercises used on devices', async () => {
    const { db } = await setup({ online: false });
    await db.records('gym-equipment').bulkPut([
      { ...served('e1', 'g1'), fieldClock: {} },
      { ...served('e2', 'g2'), fieldClock: {} },
    ]);
    expect(await equipmentExerciseUsage.uses(db, 'x1')).toEqual([
      { area: 'gyms', names: ['Kabelzug doppelt'] },
    ]);
    expect(await equipmentExerciseUsage.uses(db, 'nope')).toEqual([]);
  });
});
