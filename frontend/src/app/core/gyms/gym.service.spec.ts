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
import { GymStore } from './gym.service';

async function setup({ online = true } = {}) {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const sync = { sync: vi.fn().mockResolvedValue(undefined), resolve: vi.fn() };
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: SyncService, useValue: sync },
      {
        provide: ConnectivityService,
        useValue: { online: signal(online), offline: signal(!online) },
      },
      { provide: AccountService, useValue: { account: signal({ id: 'me' }) } },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open('me')) as LocalDb;
  return {
    db,
    sync,
    gyms: TestBed.inject(GymStore),
    http: TestBed.inject(HttpTestingController),
  };
}

const MIRRORED = {
  id: 'g1',
  version: 2,
  name: 'Studio Mitte',
  providerId: 'p1',
  providerName: 'FitKette',
  address: null,
  postalCode: '50672',
  city: 'Köln',
  country: 'DE',
  latitude: 50.94,
  longitude: 6.94,
  status: 'active',
  fieldClock: {},
};

describe('GymStore', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    TestBed.resetTestingModule();
  });

  it('creates a gym locally as a community operation and starts the sync', async () => {
    const { db, sync, gyms } = await setup({ online: false });

    const id = await gyms.create({
      name: ' Kraftraum Süd ',
      address: '',
      postalCode: '50677',
      city: 'Köln',
      country: 'DE',
      latitude: 50.92,
      longitude: 6.95,
    });

    expect(await db.records('gym').get(id)).toMatchObject({ name: 'Kraftraum Süd', city: 'Köln' });
    const [entry] = await db.outbox.toArray();
    expect(entry).toMatchObject({
      entity: 'gym',
      id,
      op: 'COMMUNITY',
      patch: {
        name: 'Kraftraum Süd',
        address: null,
        postalCode: '50677',
        city: 'Köln',
        country: 'DE',
        latitude: 50.92,
        longitude: 6.95,
      },
    });
    expect(entry.patch).not.toHaveProperty('createDespiteDuplicates');
    expect(sync.sync).toHaveBeenCalled();
    await vi.waitFor(() => expect(gyms.localStates().get(id)).toEqual({ kind: 'sending' }));
  });

  it('keeps fixed gym and provider exclusive and toggles favourites', async () => {
    const { db, gyms } = await setup();

    await gyms.setProvider('p1');
    await gyms.setHomeGym('g1');
    expect(await db.records('gym-preference').get('me')).toMatchObject({
      homeGymId: 'g1',
      providerId: null,
    });
    await vi.waitFor(() => expect(gyms.homeGymId()).toBe('g1'));

    await gyms.toggleFavorite('g1');
    await vi.waitFor(() => expect(gyms.favorites()).toEqual(['g1']));
    await gyms.toggleFavorite('g1');
    await vi.waitFor(() => expect(gyms.favorites()).toEqual([]));
    const ops = (await db.outbox.toArray()).map((entry) => [entry.op, entry.patch]);
    expect(ops[0]).toEqual(['CREATE', { providerId: 'p1', homeGymId: null }]);
    expect(ops.at(-1)).toEqual(['UPDATE', { favorites: [] }]);
  });

  it('keeps both of two quick favourite changes', async () => {
    const { db, gyms } = await setup();
    await gyms.toggleFavorite('g1');
    await gyms.toggleFavorite('g2');
    await vi.waitFor(() => expect(gyms.favorites()).toEqual(['g1', 'g2']));

    // Zwei Taps, bevor das Signal den ersten Stand kennt
    const first = gyms.toggleFavorite('g1');
    const second = gyms.toggleFavorite('g2');
    await Promise.all([first, second]);

    expect(await db.records('gym-preference').get('me')).toMatchObject({ favorites: [] });
    await vi.waitFor(() => expect(gyms.favorites()).toEqual([]));
  });

  it('searches on the server and falls back to the mirror when it cannot be reached', async () => {
    const { db, gyms, http } = await setup();
    await db.records('gym').put(MIRRORED);
    await vi.waitFor(() => expect(gyms.gyms()).toHaveLength(1));

    const online = gyms.search('studio', { latitude: 50.94, longitude: 6.94, accuracy: 20 });
    const req = await vi.waitFor(() => http.expectOne((r) => r.url === '/api/gyms'));
    expect(req.request.params.get('q')).toBe('studio');
    req.flush({ items: [MIRRORED], total: 1 });
    expect(await online).toMatchObject({ offline: false, hits: [{ distanceMeters: 0 }] });

    const offline = gyms.search('fitkette');
    (await vi.waitFor(() => http.expectOne((r) => r.url === '/api/gyms'))).flush(null, {
      status: 0,
      statusText: 'Unknown Error',
    });
    expect(await offline).toMatchObject({ offline: true, hits: [{ gym: { id: 'g1' } }] });
  });

  it('sends the rounded location for nearby gyms in the body', async () => {
    const { gyms, http } = await setup();
    const result = gyms.nearby({ latitude: 50.938123, longitude: 6.939567, accuracy: 35.4 });
    const req = await vi.waitFor(() => http.expectOne('/api/gyms/nearby'));
    expect(req.request.body).toEqual({
      latitude: 50.938,
      longitude: 6.94,
      accuracyMeters: 35,
      radiusMeters: 5000,
      limit: 50,
    });
    req.flush({ gyms: [{ gym: MIRRORED, distanceMeters: 120 }] });
    expect((await result).hits).toHaveLength(1);
  });

  it('loads a gym fresh online, from the mirror offline and reports unknown gyms', async () => {
    const { db, gyms, http } = await setup();
    await db.records('gym').put(MIRRORED);

    const fresh = gyms.load('g1');
    (await vi.waitFor(() => http.expectOne('/api/gyms/g1'))).flush({ ...MIRRORED, version: 3 });
    expect(await fresh).toMatchObject({ fromMirror: false, gym: { version: 3 } });
    expect(await db.records('gym').get('g1')).toMatchObject({ version: 3 });

    const missing = gyms.load('nope');
    (await vi.waitFor(() => http.expectOne('/api/gyms/nope'))).flush(null, {
      status: 404,
      statusText: 'Not Found',
    });
    expect(await missing).toBeNull();

    const unreachable = gyms.load('g1');
    (await vi.waitFor(() => http.expectOne('/api/gyms/g1'))).flush(null, {
      status: 502,
      statusText: 'Bad Gateway',
    });
    expect(await unreachable).toMatchObject({ fromMirror: true, gym: { id: 'g1' } });
  });
});
