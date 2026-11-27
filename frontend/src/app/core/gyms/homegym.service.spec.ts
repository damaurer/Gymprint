import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../auth/account.service';
import type { LocalDb } from '../offline/local-db';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { hashShareToken } from '../plans/shared-plan';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { GymStore } from './gym.service';
import { ENDED_HOMEGYMS_KEY, type EndedHomegym } from './homegym';
import { HomegymShareService } from './homegym.service';

const NOW = new Date('2026-11-27T08:00:00Z');

async function setup() {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const sync = { sync: vi.fn().mockResolvedValue(undefined) };
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => NOW },
      { provide: PAGE_RELOAD, useValue: vi.fn() },
      { provide: SyncService, useValue: sync },
      {
        provide: AccountService,
        useValue: { account: signal({ id: 'p1' }), sessionExpired: signal(false) },
      },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open('p1')) as LocalDb;
  return {
    db,
    homegyms: TestBed.inject(HomegymShareService),
    gyms: TestBed.inject(GymStore),
    backend: TestBed.inject(HttpTestingController),
    sync,
  };
}

describe('HomegymShareService (#89)', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('creates a link offline with only the hash of the token and the chosen permission', async () => {
    const { db, homegyms } = await setup();
    const { id, token } = await homegyms.create('h1', { permission: 'edit', expiry: 7 });
    const [entry] = await db.outbox.toArray();
    expect(entry).toMatchObject({ entity: 'gym-share', id, op: 'CREATE' });
    expect(entry.patch).toEqual({
      gymId: 'h1',
      tokenHash: await hashShareToken(token),
      permission: 'edit',
      expiresAt: '2026-12-04T08:00:00.000Z',
      revoked: false,
    });
    expect(JSON.stringify(entry)).not.toContain(token);
  });

  it('creates and deletes an own home gym through the queue', async () => {
    const { db, gyms } = await setup();
    const id = await gyms.createHome('Garage');
    const [created] = await db.outbox.toArray();
    expect(created.patch).toMatchObject({ kind: 'home', name: 'Garage' });
    expect(created.patch).not.toHaveProperty('city');

    await gyms.deleteHome(id);
    const entries = await db.outbox.toArray();
    expect(entries.at(-1)).toMatchObject({ entity: 'gym', id, patch: { action: 'delete' } });
    expect((await db.records('gym').get(id))?.['deletedLocally']).toBe(true);
  });

  it('leaves a shared home gym: deletes the membership and the local copy, no ended notice', async () => {
    const { db, homegyms } = await setup();
    await db.records('gym-member').put({ id: 'm1', version: 1, gymId: 'h2', fieldClock: {} });
    await db.records('gym').put({
      id: 'h2',
      version: 1,
      name: 'Kellergym',
      kind: 'home',
      access: 'view',
      fieldClock: {},
    });
    await db.records('gym-equipment').put({ id: 'e1', gymId: 'h2', fieldClock: {} });

    await homegyms.leave('h2');
    expect(await db.outbox.toArray()).toEqual([
      expect.objectContaining({ entity: 'gym-member', id: 'm1', op: 'DELETE' }),
    ]);
    expect(await db.records('gym').get('h2')).toBeUndefined();
    expect(await db.records('gym-equipment').count()).toBe(0);
    expect(await db.meta.get(ENDED_HOMEGYMS_KEY)).toBeUndefined();
  });

  it('copies an ended home gym with its devices and dismisses the notice', async () => {
    const { db, homegyms } = await setup();
    const ended: EndedHomegym = {
      gymId: 'h3',
      name: 'Kellergym',
      endedAt: '2026-11-26T10:00:00Z',
      devices: [
        {
          modelId: 'm1',
          name: 'Kurzhanteln',
          typeId: 'dumbbells',
          manufacturerText: null,
          modelText: null,
          weightKind: null,
          exerciseIds: [],
          exercisesMissing: false,
          quantity: 1,
          area: 'Keller',
          weightMin: 2,
          weightMax: 24,
          weightStep: 2,
          weightMinCustom: false,
          weightMaxCustom: true,
          weightStepCustom: false,
        },
      ],
    };
    await db.meta.put({ key: ENDED_HOMEGYMS_KEY, value: [ended] });

    const id = await homegyms.copy(ended);
    const entries = await db.outbox.toArray();
    expect(entries.map((entry) => entry.entity)).toEqual(['gym', 'gym-equipment']);
    expect(entries[0]).toMatchObject({ id, patch: { kind: 'home', name: 'Kellergym' } });
    expect(entries[1].patch).toMatchObject({ gymId: id, modelId: 'm1', weightMax: 24 });
    expect(entries[1].patch).not.toHaveProperty('weightMin');
    expect((await db.meta.get(ENDED_HOMEGYMS_KEY))?.value).toEqual([]);
  });
});
