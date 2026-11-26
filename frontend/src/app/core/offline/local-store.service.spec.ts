import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { PAGE_RELOAD, PwaUpdateService } from '../pwa/pwa-update.service';
import { LocalDb, localDbName } from './local-db';
import { LOCAL_MIGRATIONS, type LocalMigration } from './local-schema';
import {
  INDEXED_DB,
  LOCAL_NOW,
  LOCAL_SCHEMA,
  LocalChangeError,
  LocalStore,
  STORAGE_MANAGER,
} from './local-store.service';

/** Testschema: Grundbestand plus eine Fachtabelle, wie sie ein Modul ergänzt. */
const TEST_SCHEMA: LocalMigration[] = [
  ...LOCAL_MIGRATIONS,
  { version: 100, description: 'Testtabelle', stores: { 'example-note': 'id' } },
];

interface Setup {
  factory?: IDBFactory;
  storage?: Partial<StorageManager> | null;
  now?: Date;
}

function setup({ factory = new IDBFactory(), storage = null, now }: Setup = {}) {
  let clock = now ?? new Date('2026-11-26T08:00:00Z');
  const reload = vi.fn();
  // liveQuery fragt nur, wenn Dexie global eine IndexedDB kennt; jsdom hat keine.
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: LOCAL_SCHEMA, useValue: TEST_SCHEMA },
      { provide: STORAGE_MANAGER, useValue: storage },
      { provide: LOCAL_NOW, useValue: () => clock },
      { provide: PAGE_RELOAD, useValue: reload },
    ],
  });
  return {
    store: TestBed.inject(LocalStore),
    factory,
    reload,
    advance: (ms: number) => (clock = new Date(clock.getTime() + ms)),
  };
}

describe('LocalStore', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('writes the change and its outbox operation together', async () => {
    const { store, advance } = setup();
    const db = (await store.open('profile-a'))!;

    await store.write({
      entity: 'example-note',
      id: 'n1',
      op: 'CREATE',
      patch: { text: 'A', color: 'blue' },
    });
    advance(60_000);
    const updated = await store.write({
      entity: 'example-note',
      id: 'n1',
      op: 'UPDATE',
      patch: { text: 'B' },
    });

    expect(updated).toEqual({
      id: 'n1',
      text: 'B',
      color: 'blue',
      fieldClock: { text: '2026-11-26T08:01:00.000Z', color: '2026-11-26T08:00:00.000Z' },
    });
    const outbox = await db.outbox.toArray();
    expect(
      outbox.map(({ op, patch, fieldClock, status, attempts }) => ({
        op,
        patch,
        fieldClock,
        status,
        attempts,
      })),
    ).toEqual([
      {
        op: 'CREATE',
        patch: { text: 'A', color: 'blue' },
        fieldClock: { text: '2026-11-26T08:00:00.000Z', color: '2026-11-26T08:00:00.000Z' },
        status: 'pending',
        attempts: 0,
      },
      {
        op: 'UPDATE',
        patch: { text: 'B' },
        fieldClock: { text: '2026-11-26T08:01:00.000Z' },
        status: 'pending',
        attempts: 0,
      },
    ]);
    expect(new Set(outbox.map((entry) => entry.idempotencyKey)).size).toBe(2);
    expect(await store.pendingCount()).toBe(2);
  });

  it('carries the server version as base version and drops the record on delete', async () => {
    const { store } = setup();
    const db = (await store.open('profile-a'))!;
    await db.records('example-note').put({ id: 'n1', version: 3, text: 'A', fieldClock: {} });

    expect(await store.write({ entity: 'example-note', id: 'n1', op: 'DELETE' })).toBeNull();

    expect(await db.records('example-note').get('n1')).toBeUndefined();
    const [entry] = await db.outbox.toArray();
    expect(entry).toMatchObject({ op: 'DELETE', baseVersion: 3 });
    expect(entry.patch).toBeUndefined();
  });

  it('leaves neither record nor operation when the transaction aborts', async () => {
    const { store } = setup();
    const db = (await store.open('profile-a'))!;
    // Zweimal derselbe Idempotenzschlüssel: Die Operation verletzt den eindeutigen Index, nachdem das Objekt
    // in derselben Transaktion schon geschrieben wurde, wie bei einem Absturz mitten im Schreiben.
    const key = '00000000-0000-4000-8000-000000000001';
    vi.spyOn(crypto, 'randomUUID').mockReturnValue(key);
    await store.write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: { text: 'A' } });

    await expect(
      store.write({ entity: 'example-note', id: 'n2', op: 'CREATE', patch: { text: 'B' } }),
    ).rejects.toThrow();
    await expect(
      store.write({ entity: 'example-note', id: 'n1', op: 'UPDATE', patch: { text: 'C' } }),
    ).rejects.toThrow();

    expect(await db.records('example-note').toArray()).toEqual([
      { id: 'n1', text: 'A', fieldClock: { text: '2026-11-26T08:00:00.000Z' } },
    ]);
    expect(await db.outbox.count()).toBe(1);
    vi.restoreAllMocks();
  });

  it('rejects inconsistent changes without writing anything', async () => {
    const { store } = setup();
    const db = (await store.open('profile-a'))!;
    await store.write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: { text: 'A' } });

    await expect(store.write({ entity: 'example-note', id: 'n1', op: 'CREATE' })).rejects.toThrow(
      LocalChangeError,
    );
    await expect(
      store.write({ entity: 'example-note', id: 'n9', op: 'UPDATE', patch: { text: 'X' } }),
    ).rejects.toThrow(LocalChangeError);
    await expect(
      store.write({ entity: 'example-note', id: 'n1', op: 'UPDATE', patch: { version: 7 } }),
    ).rejects.toThrow(LocalChangeError);
    expect(await db.outbox.count()).toBe(1);
  });

  it('keeps the data of two accounts on one device apart', async () => {
    const { store, factory } = setup();
    await store.open('profile-a');
    await store.write({ entity: 'example-note', id: 'a1', op: 'CREATE', patch: { text: 'A' } });

    const b = (await store.open('profile-b'))!;
    expect(await b.records('example-note').count()).toBe(0);
    expect(await store.pendingCount()).toBe(0);
    await store.write({ entity: 'example-note', id: 'b1', op: 'CREATE', patch: { text: 'B' } });

    const a = (await store.open('profile-a'))!;
    expect((await a.records('example-note').toArray()).map((r) => r.id)).toEqual(['a1']);
    expect(a.name).not.toBe(b.name);
    const names = (await factory.databases()).map((db) => db.name).sort();
    expect(names).toEqual([await localDbName('profile-a'), await localDbName('profile-b')].sort());
    expect(names.join()).not.toContain('profile');
  });

  it('waits for the account before writing', async () => {
    const { store } = setup();
    const written = store.write({
      entity: 'example-note',
      id: 'n1',
      op: 'CREATE',
      patch: { text: 'A' },
    });
    expect(store.ready()).toBe(false);

    await store.open('profile-a');

    expect(await written).toMatchObject({ id: 'n1', text: 'A' });
    expect(store.ready()).toBe(true);
  });

  it('updates live queries on every change', async () => {
    const { store } = setup();
    const count = TestBed.runInInjectionContext(() =>
      store.live((db) => db.records('example-note').count(), -1),
    );
    TestBed.tick();
    expect(count()).toBe(-1);

    await store.open('profile-a');
    await vi.waitFor(() => {
      TestBed.tick();
      expect(count()).toBe(0);
    });
    await store.write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: { text: 'A' } });
    await vi.waitFor(() => {
      TestBed.tick();
      expect(count()).toBe(1);
      expect(store.pendingChanges()).toBe(1);
    });
  });

  it('deletes local data only with an empty outbox', async () => {
    const { store, factory } = setup();
    const db = (await store.open('profile-a'))!;
    await store.write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: { text: 'A' } });

    expect(await store.deleteLocalData()).toBe(false);
    expect(await db.records('example-note').count()).toBe(1);

    await db.outbox.clear();
    expect(await store.deleteLocalData()).toBe(true);
    expect(store.ready()).toBe(false);
    expect(await factory.databases()).toEqual([]);
  });

  it('requests persistent storage once per account', async () => {
    const persist = vi.fn().mockResolvedValue(false);
    const storage = {
      persist,
      persisted: vi.fn().mockResolvedValue(false),
      estimate: vi.fn().mockResolvedValue({ usage: 2_500_000, quota: 100_000_000 }),
    };
    const factory = new IDBFactory();
    const { store } = setup({ factory, storage });

    await store.open('profile-a');
    await store.open(null);
    await store.open('profile-a');

    expect(persist).toHaveBeenCalledTimes(1);
    expect(store.persisted()).toBe(false);
    expect(await store.estimate()).toEqual({
      usage: 2_500_000,
      quota: 100_000_000,
      persisted: false,
    });
  });

  it('expires cached reads', async () => {
    const { store, advance } = setup();
    await store.open('profile-a');
    await store.cache('exercise-catalog', { size: 1520 }, 60_000);

    expect(await store.cached('exercise-catalog')).toEqual({ size: 1520 });
    advance(60_000);
    expect(await store.cached('exercise-catalog')).toBeUndefined();
  });

  it('finishes running writes before an update activates', async () => {
    const { store } = setup();
    await store.open('profile-a');
    let done = false;
    void store
      .write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: { text: 'A' } })
      .then(() => (done = true));

    await store.settled();

    expect(done).toBe(true);
  });

  it('registers a hook that runs before an update activates', () => {
    const beforeActivate = vi.spyOn(PwaUpdateService.prototype, 'beforeActivate');
    setup();
    expect(beforeActivate).toHaveBeenCalledTimes(1);
    beforeActivate.mockRestore();
  });

  it('releases the database and reloads when a newer version wants to migrate', async () => {
    const { store, factory, reload } = setup();
    const db = (await store.open('profile-a'))!;

    const newer = new LocalDb(db.name, { indexedDB: factory, IDBKeyRange }, [
      ...TEST_SCHEMA,
      { version: 101, description: 'neuer', stores: { 'example-tag': 'id' } },
    ]);
    await newer.open();

    expect(reload).toHaveBeenCalledTimes(1);
    expect(await newer.records('example-note').count()).toBe(0);
    newer.close();
  });
});
