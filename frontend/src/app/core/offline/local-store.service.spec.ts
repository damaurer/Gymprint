import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { PAGE_RELOAD, PwaUpdateService } from '../pwa/pwa-update.service';
import { memoryStorage } from '../../../testing/storage';
import { LocalDb, localDbName } from './local-db';
import { LOCAL_MIGRATIONS, type LocalMigration } from './local-schema';
import {
  INDEXED_DB,
  LAST_DB_KEY,
  LAST_DB_STORAGE,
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
  factory?: IDBFactory | { open: () => never };
  storage?: Partial<StorageManager> | null;
  now?: Date;
  lastDb?: Storage;
  onNow?: () => void;
}

function setup({
  factory = new IDBFactory(),
  storage = null,
  now,
  lastDb = memoryStorage(),
  onNow,
}: Setup = {}) {
  let clock = now ?? new Date('2026-11-26T08:00:00Z');
  const reload = vi.fn();
  // liveQuery fragt nur, wenn Dexie global eine IndexedDB kennt; jsdom hat keine.
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: LOCAL_SCHEMA, useValue: TEST_SCHEMA },
      { provide: STORAGE_MANAGER, useValue: storage },
      { provide: LAST_DB_STORAGE, useValue: lastDb },
      {
        provide: LOCAL_NOW,
        useValue: () => {
          onNow?.();
          return clock;
        },
      },
      { provide: PAGE_RELOAD, useValue: reload },
    ],
  });
  return {
    store: TestBed.inject(LocalStore),
    factory: factory as IDBFactory,
    lastDb,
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

  it('writes several changes all together or not at all', async () => {
    const { store } = setup();
    const db = (await store.open('profile-a'))!;
    await store.write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: { text: 'A' } });

    // Die dritte Änderung ist ungültig (gibt es schon): Auch die ersten beiden bleiben ungeschrieben
    await expect(
      store.writeAll([
        { entity: 'example-note', id: 'n2', op: 'CREATE', patch: { text: 'B' } },
        { entity: 'example-note', id: 'n3', op: 'CREATE', patch: { text: 'C' } },
        { entity: 'example-note', id: 'n1', op: 'CREATE', patch: { text: 'D' } },
      ]),
    ).rejects.toThrow(LocalChangeError);
    expect((await db.records('example-note').toArray()).map((record) => record.id)).toEqual(['n1']);
    expect(await db.outbox.count()).toBe(1);

    const records = await store.writeAll([
      { entity: 'example-note', id: 'n2', op: 'CREATE', patch: { text: 'B' } },
      { entity: 'example-note', id: 'n3', op: 'CREATE', patch: { text: 'C' } },
    ]);
    expect(records.map((record) => record?.id)).toEqual(['n2', 'n3']);
    expect((await db.outbox.toArray()).map((entry) => entry.id)).toEqual(['n1', 'n2', 'n3']);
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
  it('opens the copy of the last account when the app starts without knowing the person', async () => {
    const factory = new IDBFactory();
    const lastDb = memoryStorage();
    const first = setup({ factory, lastDb });
    await first.store.open('profile-a');
    await first.store.write({
      entity: 'example-note',
      id: 'n1',
      op: 'CREATE',
      patch: { text: 'A' },
    });
    expect(lastDb.getItem(LAST_DB_KEY)).toBe(await localDbName('profile-a'));
    TestBed.resetTestingModule();

    // Neuer Start, offline: Die Person ist unbekannt, die Kopie und ihre Warteschlange sind trotzdem da.
    const { store } = setup({ factory, lastDb });
    const db = (await store.openLastUsed())!;
    expect(db.name).toBe(await localDbName('profile-a'));
    expect(await store.pendingCount()).toBe(1);
    // Die Profil-ID kennt die Kopie selbst, z. B. für die Einstellungen (#51)
    expect(await store.profileId()).toBe('profile-a');
    expect(await store.open('profile-a')).toBe(db);

    store.forgetLastUsed();
    expect(lastDb.getItem(LAST_DB_KEY)).toBeNull();
    await store.open(null);
    expect(await store.openLastUsed()).toBeNull();
    expect(store.ready()).toBe(false);
    expect(await store.profileId()).toBeNull();
  });

  it('discards the local copy with its outbox after an account deletion', async () => {
    const { store, factory, lastDb } = setup();
    await store.open('profile-a');
    await store.write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: { text: 'A' } });

    await store.discardLocalData();

    expect(store.ready()).toBe(false);
    expect(await factory.databases()).toEqual([]);
    expect(lastDb.getItem(LAST_DB_KEY)).toBeNull();
  });

  it('forgets the last account when its local data is deleted', async () => {
    const { store, lastDb } = setup();
    await store.open('profile-a');

    expect(await store.deleteLocalData()).toBe(true);

    expect(lastDb.getItem(LAST_DB_KEY)).toBeNull();
  });

  it('does not keep a database open that was closed while it was still opening', async () => {
    let closing: Promise<unknown> | undefined;
    // Die Uhr läuft nach dem Öffnen, aber bevor der Speicher die Datenbank übernimmt (Abmelden in dem Moment).
    const { store } = setup({ onNow: () => (closing ??= store.open(null)) });

    await store.open('profile-a');
    await closing;

    expect(store.ready()).toBe(false);
  });

  it('fails waiting writes instead of hanging when IndexedDB cannot be opened', async () => {
    const broken = {
      open: () => {
        throw new DOMException('blocked', 'InvalidStateError');
      },
    };
    const { store } = setup({ factory: broken });
    const written = store.write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: {} });

    await expect(store.open('profile-a')).rejects.toThrow();

    await expect(written).rejects.toThrow();
    expect(store.unavailable()).toBe(true);
    await store.settled();
  });

  it('does not wait for a person who never signs in before an update activates', async () => {
    const { store } = setup();
    void store.write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: {} });

    await expect(store.settled()).resolves.toBeUndefined();
  });

  describe('nested entities (#75)', () => {
    const session = () => ({
      id: 's1',
      version: 3,
      fieldClock: {},
      startedAt: '2026-11-26T07:00:00Z',
      volumeKg: 500,
      personalRecords: [],
      exercises: [
        { id: 'e1', sets: [{ id: 'x1', weightKg: 50, reps: 10 }] },
        { id: 'e2', sets: [] },
      ],
    });

    it('changes a set inside its session and queues it as its own entity', async () => {
      const { store } = setup();
      const db = (await store.open('profile-a'))!;
      await db.records('workout-session').put(session());

      const record = await store.write({
        entity: 'logged-set',
        id: 'x1',
        op: 'UPDATE',
        patch: { reps: 8 },
        parentId: 's1',
      });

      expect(record?.['exercises']).toEqual([
        { id: 'e1', sets: [{ id: 'x1', weightKg: 50, reps: 8 }] },
        { id: 'e2', sets: [] },
      ]);
      // Kennzahlen des Servers sind veraltet, Feld-Uhren der Einheit bleiben
      expect(record).not.toHaveProperty('volumeKg');
      expect(record).not.toHaveProperty('personalRecords');
      expect(record?.fieldClock).toEqual({});
      const [entry] = await db.outbox.toArray();
      expect(entry).toMatchObject({
        entity: 'logged-set',
        id: 'x1',
        op: 'UPDATE',
        patch: { reps: 8 },
        fieldClock: { reps: '2026-11-26T08:00:00.000Z' },
        parentId: 's1',
      });
      expect(entry).not.toHaveProperty('baseVersion');
    });

    it('adds a set to the named exercise and deletes one', async () => {
      const { store } = setup();
      const db = (await store.open('profile-a'))!;
      await db.records('workout-session').put(session());

      await store.write({
        entity: 'logged-set',
        id: 'x2',
        op: 'CREATE',
        patch: { sessionExerciseId: 'e2', durationSeconds: 60 },
        parentId: 's1',
      });
      await store.write({ entity: 'logged-set', id: 'x1', op: 'DELETE', parentId: 's1' });

      expect((await db.records('workout-session').get('s1'))?.['exercises']).toEqual([
        { id: 'e1', sets: [] },
        { id: 'e2', sets: [{ id: 'x2', durationSeconds: 60 }] },
      ]);
      expect((await db.outbox.toArray()).map((entry) => [entry.op, entry.patch])).toEqual([
        ['CREATE', { sessionExerciseId: 'e2', durationSeconds: 60 }],
        ['DELETE', undefined],
      ]);
    });

    it('puts a new set after the last one when the server numbered the sets', async () => {
      const { store } = setup();
      const db = (await store.open('profile-a'))!;
      await db.records('workout-session').put({
        ...session(),
        exercises: [
          {
            id: 'e1',
            sets: [
              { id: 'x1', position: 0, reps: 10 },
              { id: 'x3', position: 2, reps: 8 },
            ],
          },
        ],
      });

      await store.write({
        entity: 'logged-set',
        id: 'x4',
        op: 'CREATE',
        patch: { sessionExerciseId: 'e1', reps: 6 },
        parentId: 's1',
      });

      const sets = (await db.records('workout-session').get('s1'))?.['exercises'] as {
        sets: { id: string; position?: number }[];
      }[];
      expect(sets[0]!.sets.at(-1)).toEqual({ id: 'x4', position: 3, reps: 6 });
      // Die Stelle vergibt der Server; sie geht nicht mit hinaus
      expect((await db.outbox.toArray())[0]?.patch).toEqual({ sessionExerciseId: 'e1', reps: 6 });
    });

    it('rejects unknown sets, exercises and sessions without queueing anything', async () => {
      const { store } = setup();
      const db = (await store.open('profile-a'))!;
      await db.records('workout-session').put(session());

      await expect(
        store.write({ entity: 'logged-set', id: 'nope', op: 'UPDATE', patch: {}, parentId: 's1' }),
      ).rejects.toBeInstanceOf(LocalChangeError);
      await expect(
        store.write({
          entity: 'logged-set',
          id: 'x9',
          op: 'CREATE',
          patch: { sessionExerciseId: 'e9' },
          parentId: 's1',
        }),
      ).rejects.toBeInstanceOf(LocalChangeError);
      await expect(
        store.write({ entity: 'logged-set', id: 'x1', op: 'DELETE', parentId: 's9' }),
      ).rejects.toBeInstanceOf(LocalChangeError);
      expect(await db.outbox.count()).toBe(0);
    });
  });
});
