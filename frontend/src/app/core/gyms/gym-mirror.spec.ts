import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import type { LocalDb } from '../offline/local-db';
import { INDEXED_DB, LocalStore } from '../offline/local-store.service';
import { GYM_MIRROR_KEY, gymMirrorFollowUp } from './gym-mirror';

async function setup() {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open('profile-a')) as LocalDb;
  const followUp = TestBed.runInInjectionContext(() => gymMirrorFollowUp());
  return { db, followUp, http: TestBed.inject(HttpTestingController) };
}

describe('gymMirrorFollowUp', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    TestBed.resetTestingModule();
  });

  it('reloads the mirror once per confirmed version of the preferences', async () => {
    const { db, followUp, http } = await setup();
    await db
      .records('gym-preference')
      .put({ id: 'me', version: 3, favorites: ['g2'], fieldClock: {} });
    await db.records('gym').bulkPut([
      { id: 'old', version: 1, name: 'Nicht mehr Favorit', fieldClock: {} },
      { id: 'local', name: 'Offline angelegt', fieldClock: {} },
    ]);
    await db.outbox.add({
      idempotencyKey: 'k1',
      entity: 'gym',
      id: 'local',
      op: 'COMMUNITY',
      patch: { name: 'Offline angelegt' },
      clientTs: '2026-11-27T08:00:00Z',
      status: 'pending',
      attempts: 0,
    });

    const running = followUp.afterSync(db);
    await vi
      .waitFor(() => http.expectOne('/api/gyms/mirror'))
      .then((req) => req.flush({ gyms: [{ id: 'g2', version: 5, name: 'Studio Mitte' }] }));
    await running;

    expect((await db.records('gym').toArray()).map((gym) => gym.id).sort()).toEqual([
      'g2',
      'local',
    ]);
    expect((await db.meta.get(GYM_MIRROR_KEY))?.value).toBe(3);

    // Dieselbe Version: kein weiterer Abruf
    await followUp.afterSync(db);
    http.expectNone('/api/gyms/mirror');
  });

  it('waits while a change to the preferences is not confirmed and keeps the mirror on errors', async () => {
    const { db, followUp, http } = await setup();
    await db.records('gym-preference').put({ id: 'me', version: 3, favorites: [], fieldClock: {} });
    await db.outbox.add({
      idempotencyKey: 'k1',
      entity: 'gym-preference',
      id: 'me',
      op: 'UPDATE',
      patch: { favorites: ['g2'] },
      clientTs: '2026-11-27T08:00:00Z',
      status: 'pending',
      attempts: 0,
    });
    await followUp.afterSync(db);
    http.expectNone('/api/gyms/mirror');

    await db.outbox.clear();
    await db.records('gym').put({ id: 'g1', version: 1, name: 'Bleibt', fieldClock: {} });
    const running = followUp.afterSync(db);
    await vi
      .waitFor(() => http.expectOne('/api/gyms/mirror'))
      .then((req) => req.flush(null, { status: 503, statusText: 'Unavailable' }));
    await running;
    expect(await db.records('gym').count()).toBe(1);
    expect(await db.meta.get(GYM_MIRROR_KEY)).toBeUndefined();
  });
});
