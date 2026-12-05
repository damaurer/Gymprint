import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { ConnectivityService } from './connectivity.service';
import type { LocalDb } from './local-db';
import { LOCAL_MIGRATIONS } from './local-schema';
import { INDEXED_DB, LOCAL_NOW, LOCAL_SCHEMA, LocalStore } from './local-store.service';
import {
  type PushResult,
  RETRY_BASE_MS,
  RETRY_MAX_MS,
  SYNC_RANDOM,
  SyncService,
} from './sync.service';
import { SYNC_FOLLOW_UPS } from './sync-hooks';

const NOTE = 'example-note';
/** Uhr der Tests; einzelne Tests stellen sie vor. */
let now = new Date('2026-11-26T08:00:00Z');

async function setup() {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      {
        provide: LOCAL_SCHEMA,
        useValue: [
          ...LOCAL_MIGRATIONS,
          { version: 100, description: 'Test', stores: { [NOTE]: 'id' } },
        ],
      },
      { provide: LOCAL_NOW, useValue: () => now },
      // Folgearbeit (Gym-Spiegel) prüft gym-mirror.spec.ts
      { provide: SYNC_FOLLOW_UPS, useValue: [] },
      // Kein Zufall: Wartezeit genau in der Mitte
      { provide: SYNC_RANDOM, useValue: () => 1 },
    ],
  });
  const store = TestBed.inject(LocalStore);
  const db = (await store.open('profile-a')) as LocalDb;
  return {
    store,
    db,
    sync: TestBed.inject(SyncService),
    http: TestBed.inject(HttpTestingController),
  };
}

type Http = HttpTestingController;

function request(http: Http, method: string, url: string) {
  return vi.waitFor(() => http.expectOne((r) => r.method === method && r.url === url));
}

async function snapshot(http: Http, entities: Record<string, unknown[]> = {}, seq = 0) {
  (await request(http, 'GET', '/api/sync/snapshot')).flush({ seq, entities });
}

async function changes(
  http: Http,
  list: unknown[] = [],
  next = 0,
  more = false,
  scope: { changes?: unknown[]; next?: number } = {},
) {
  const req = await request(http, 'GET', '/api/sync/changes');
  req.flush({
    changes: list,
    next,
    more,
    scopeChanges: scope.changes ?? [],
    scopeNext: scope.next ?? Number(req.request.params.get('scopeSince') ?? 0),
  });
  return req;
}

function applied(
  op: { idempotencyKey: string; entity: string; id: string },
  server: Record<string, unknown>,
  version = 1,
): PushResult {
  return {
    idempotencyKey: op.idempotencyKey,
    status: 'APPLIED',
    entity: op.entity,
    id: op.id,
    version,
    server,
  };
}

interface SentOperation {
  idempotencyKey: string;
  entity: string;
  id: string;
  op: string;
  patch?: Record<string, unknown>;
  baseVersion?: number;
}

async function push(http: Http, answer: (ops: SentOperation[]) => PushResult[]) {
  const req = await request(http, 'POST', '/api/sync/push');
  const operations = (req.request.body as { operations: SentOperation[] }).operations;
  // Wie der Server (`PushResponse`): Ergebnisse unter `results`
  req.flush({ results: answer(operations) });
  return operations;
}

describe('SyncService', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    TestBed.resetTestingModule();
    now = new Date('2026-11-26T08:00:00Z');
  });

  it('keeps on the first snapshot what pages already read online (#278)', async () => {
    const { db, sync, http } = await setup();
    await db.records(NOTE).put({ id: 'read-online', text: 'online', fieldClock: {} });

    const first = sync.sync();
    await snapshot(http, { [NOTE]: [] }, 3);
    await changes(http, [], 3);
    await first;

    expect((await db.records(NOTE).toArray()).map((record) => record.id)).toEqual(['read-online']);
  });

  it('removes on a later snapshot what the server no longer has', async () => {
    const { db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 4, at: '' });
    await db.records(NOTE).put({ id: 'gone', text: 'alt', fieldClock: {} });

    const running = sync.sync();
    await snapshot(http, { [NOTE]: [{ id: 'n1', version: 1, text: 'Server' }] }, 5);
    await changes(http, [], 5);
    await running;

    expect((await db.records(NOTE).toArray()).map((record) => record.id)).toEqual(['n1']);
  });

  it('loads a snapshot first, then only changes since its sequence number', async () => {
    const { db, sync, http } = await setup();

    const first = sync.sync();
    await snapshot(
      http,
      {
        [NOTE]: [{ id: 'n1', version: 2, text: 'Server', fieldClock: 'text=…' }],
        unknown: [{ id: 'x' }],
      },
      7,
    );
    const pulled = await changes(http, [], 7);
    await first;

    expect(pulled.request.params.get('since')).toBe('7');
    expect(await db.records(NOTE).toArray()).toEqual([
      { id: 'n1', version: 2, text: 'Server', fieldClock: {} },
    ]);
    expect(await db.syncState.get('changes')).toMatchObject({ seq: 7 });
    expect(sync.lastSync()).toEqual(new Date('2026-11-26T08:00:00Z'));

    const second = sync.sync();
    await changes(
      http,
      [
        {
          seq: 8,
          entity: NOTE,
          id: 'n2',
          kind: 'CREATED',
          version: 0,
          data: { id: 'n2', version: 0, text: 'Neu' },
        },
        { seq: 9, entity: NOTE, id: 'n1', kind: 'DELETED', version: 3, data: null },
      ],
      9,
    );
    await second;
    expect((await db.records(NOTE).toArray()).map((r) => r.id)).toEqual(['n2']);
    expect(await db.syncState.get('changes')).toMatchObject({ seq: 9 });
  });

  it('sends the outbox in order and takes over the server version', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await store.write({ entity: NOTE, id: 'n1', op: 'CREATE', patch: { text: 'A' } });
    await store.write({ entity: NOTE, id: 'n1', op: 'UPDATE', patch: { text: 'B' } });

    const running = sync.sync();
    const sent = await push(http, (ops) =>
      ops.map((op, index) =>
        applied(op, { id: 'n1', version: index, text: index === 0 ? 'A' : 'B' }, index),
      ),
    );
    await changes(http);
    await running;

    expect(sent.map((op) => [op.op, op.patch])).toEqual([
      ['CREATE', { text: 'A' }],
      ['UPDATE', { text: 'B' }],
    ]);
    expect(await db.outbox.count()).toBe(0);
    expect(await db.records(NOTE).get('n1')).toEqual({
      id: 'n1',
      version: 1,
      text: 'B',
      fieldClock: {},
    });
  });

  it('sends a change that was merged into the operation while the batch was read', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await db.records('plan').put({ id: 'p1', version: 1, name: 'Push', fieldClock: {} });
    await store.write({ entity: 'plan', id: 'p1', op: 'UPDATE', patch: { name: 'A' } });
    // Zwischen Lesen der Warteschlange und Markieren als „sending“ kommt die nächste Änderung (z. B. Rückgängig)
    const orderBy = db.outbox.orderBy.bind(db.outbox);
    vi.spyOn(db.outbox, 'orderBy').mockImplementationOnce((index) => {
      const collection = orderBy(index);
      const read = collection.toArray.bind(collection);
      collection.toArray = (async () => {
        const entries = await read();
        await store.write({ entity: 'plan', id: 'p1', op: 'UPDATE', patch: { name: 'B' } });
        return entries;
      }) as typeof collection.toArray;
      return collection;
    });

    const running = sync.sync();
    const sent = await push(http, (ops) =>
      ops.map((op) => applied(op, { id: 'p1', version: 2, name: String(op.patch?.['name']) }, 2)),
    );
    await changes(http);
    await running;

    expect(sent.map((op) => op.patch)).toEqual([{ name: 'B' }]);
    expect(await db.records('plan').get('p1')).toMatchObject({ version: 2, name: 'B' });
  });

  it('never overwrites fields that are still waiting to be sent', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await db.records(NOTE).put({ id: 'n1', version: 1, text: 'A', color: 'blue', fieldClock: {} });
    await store.write({ entity: NOTE, id: 'n1', op: 'UPDATE', patch: { text: 'lokal' } });

    // Die Operation wartet (hier: blockiert, damit nur abgeholt wird)
    await db.outbox.toCollection().modify({ status: 'failed' });

    // Änderungen von einem anderen Gerät: color übernehmen, text bleibt lokal
    const pullOnly = sync.sync();
    await changes(
      http,
      [
        {
          seq: 1,
          entity: NOTE,
          id: 'n1',
          kind: 'UPDATED',
          version: 2,
          data: { id: 'n1', version: 2, text: 'fremd', color: 'red' },
        },
      ],
      1,
    );
    await pullOnly;
    expect(await db.records(NOTE).get('n1')).toEqual({
      id: 'n1',
      version: 2,
      text: 'lokal',
      color: 'red',
      fieldClock: { text: '2026-11-26T08:00:00.000Z' },
    });
  });

  it('retries with growing waits after server errors and loses nothing', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await store.write({ entity: NOTE, id: 'n1', op: 'CREATE', patch: { text: 'A' } });
    const [entry] = await db.outbox.toArray();

    const waits: (number | null)[] = [];
    for (let attempt = 0; attempt < 3; attempt++) {
      const running = sync.sync();
      const req = await request(http, 'POST', '/api/sync/push');
      expect(
        (req.request.body as { operations: SentOperation[] }).operations[0].idempotencyKey,
      ).toBe(entry.idempotencyKey);
      req.flush({ errorKey: 'error.internal' }, { status: 503, statusText: 'Unavailable' });
      await running;
      waits.push(sync.retryIn());
    }

    expect(waits).toEqual([RETRY_BASE_MS, RETRY_BASE_MS * 2, RETRY_BASE_MS * 4]);
    expect(sync.failed()).toBe(true);
    expect(await db.outbox.toArray()).toEqual([
      expect.objectContaining({ idempotencyKey: entry.idempotencyKey, attempts: 3 }),
    ]);

    const ok = sync.sync();
    await push(http, (ops) => ops.map((op) => applied(op, { id: 'n1', version: 0, text: 'A' }, 0)));
    await changes(http);
    await ok;
    expect(sync.failed()).toBe(false);
    expect(sync.retryIn()).toBeNull();
    expect(await db.outbox.count()).toBe(0);
  });

  it('caps the wait', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await store.write({ entity: NOTE, id: 'n1', op: 'CREATE', patch: { text: 'A' } });
    for (let attempt = 0; attempt < 10; attempt++) {
      const running = sync.sync();
      (await request(http, 'POST', '/api/sync/push')).flush(null, {
        status: 500,
        statusText: 'Error',
      });
      await running;
    }
    expect(sync.retryIn()).toBe(RETRY_MAX_MS);
  });

  it('marks the device offline when the server cannot be reached', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await store.write({ entity: NOTE, id: 'n1', op: 'CREATE', patch: { text: 'A' } });

    const running = sync.sync();
    (await request(http, 'POST', '/api/sync/push')).error(new ProgressEvent('error'), {
      status: 0,
    });
    await running;

    const connectivity = TestBed.inject(ConnectivityService);
    expect(connectivity.offline()).toBe(true);
    expect(await db.outbox.count()).toBe(1);

    // Der Browser meldet weiter eine Verbindung: Der nächste Versuch geht raus und hebt „offline“ wieder auf.
    const again = sync.sync();
    await push(http, (ops) => ops.map((op) => applied(op, { id: 'n1', version: 0, text: 'A' }, 0)));
    await changes(http);
    await again;
    expect(connectivity.offline()).toBe(false);
    expect(await db.outbox.count()).toBe(0);
  });

  it('does not try the network while the browser reports no connection', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await store.write({ entity: NOTE, id: 'n1', op: 'CREATE', patch: { text: 'A' } });
    const onLine = vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    window.dispatchEvent(new Event('offline'));
    try {
      await sync.sync();
      http.expectNone('/api/sync/push');
      expect(await db.outbox.count()).toBe(1);
    } finally {
      onLine.mockRestore();
      window.dispatchEvent(new Event('online'));
    }
  });

  it('stores conflicts and lets the person keep their version', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await db.records(NOTE).put({ id: 'n1', version: 1, text: 'A', fieldClock: {} });
    await store.write({ entity: NOTE, id: 'n1', op: 'UPDATE', patch: { text: 'lokal' } });

    const running = sync.sync();
    await push(http, (ops) =>
      ops.map((op) => ({
        ...applied(op, { id: 'n1', version: 2, text: 'fremd' }, 2),
        status: 'CONFLICT',
      })),
    );
    await changes(http);
    await running;

    const [conflict] = await db.conflicts.toArray();
    expect(conflict).toMatchObject({
      kind: 'conflict',
      local: { text: 'lokal' },
      server: { text: 'fremd' },
    });
    expect(await db.records(NOTE).get('n1')).toMatchObject({ version: 2, text: 'fremd' });
    expect(await db.outbox.count()).toBe(0);

    await sync.resolve(conflict.id, 'local');
    expect(await db.conflicts.count()).toBe(0);
    const [retry] = await db.outbox.toArray();
    expect(retry).toMatchObject({ op: 'UPDATE', baseVersion: 2, patch: { text: 'lokal' } });
    expect(await db.records(NOTE).get('n1')).toMatchObject({ text: 'lokal' });
  });

  it('shows changes to deleted entries as discarded and removes the entry', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await db.records(NOTE).put({ id: 'n1', version: 1, text: 'A', fieldClock: {} });
    await store.write({ entity: NOTE, id: 'n1', op: 'UPDATE', patch: { text: 'B' } });

    const running = sync.sync();
    await push(http, (ops) =>
      ops.map((op) => ({
        idempotencyKey: op.idempotencyKey,
        entity: op.entity,
        id: op.id,
        status: 'DISCARDED',
        errorKey: 'error.sync.deleted',
      })),
    );
    await changes(http);
    await running;

    expect(await db.records(NOTE).get('n1')).toBeUndefined();
    expect(await db.conflicts.toArray()).toEqual([
      expect.objectContaining({ kind: 'discarded', errorKey: 'error.sync.deleted' }),
    ]);
  });

  it('holds back later changes to an entry whose change was rejected until the person dismisses it', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await store.write({ entity: NOTE, id: 'n1', op: 'CREATE', patch: { text: 'A' } });
    await store.write({ entity: NOTE, id: 'n1', op: 'UPDATE', patch: { text: 'B' } });
    await store.write({ entity: NOTE, id: 'n2', op: 'CREATE', patch: { text: 'C' } });

    const first = sync.sync();
    await push(http, ([create, update, other]) => [
      {
        idempotencyKey: create.idempotencyKey,
        entity: NOTE,
        id: 'n1',
        status: 'REJECTED',
        errorKey: 'error.field.invalid',
      },
      {
        idempotencyKey: update.idempotencyKey,
        entity: NOTE,
        id: 'n1',
        status: 'REJECTED',
        errorKey: 'error.sync.dependencyFailed',
      },
      applied(other, { id: 'n2', version: 0, text: 'C' }, 0),
    ]);
    await changes(http);
    await first;

    expect((await db.outbox.toArray()).map((e) => e.status)).toEqual(['failed', 'pending']);
    const [rejected] = await db.conflicts.toArray();
    expect(rejected).toMatchObject({ kind: 'rejected', errorKey: 'error.field.invalid' });

    // Solange die Ablehnung steht, geht nichts zu n1 raus
    const second = sync.sync();
    await changes(http);
    await second;
    http.expectNone('/api/sync/push');

    await sync.resolve(rejected.id);
    const third = sync.sync();
    const sent = await push(http, (ops) =>
      ops.map((op) => applied(op, { id: 'n1', version: 1, text: 'B' }, 1)),
    );
    await changes(http);
    await third;
    expect(sent.map((op) => op.op)).toEqual(['UPDATE']);
  });

  it('syncs when the database opens and two seconds after the last change', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    TestBed.runInInjectionContext(() => sync.start());
    TestBed.tick();
    await changes(http);

    await store.write({ entity: NOTE, id: 'n1', op: 'CREATE', patch: { text: 'A' } });
    await store.write({ entity: NOTE, id: 'n1', op: 'UPDATE', patch: { text: 'B' } });
    const req = await vi.waitFor(() => http.expectOne('/api/sync/push'), { timeout: 4_000 });
    const operations = (req.request.body as { operations: SentOperation[] }).operations;
    expect(operations).toHaveLength(2);
    req.flush({
      results: operations.map((op, index) =>
        applied(op, { id: 'n1', version: index, text: 'B' }, index),
      ),
    });
    await changes(http);
  });

  describe('version-checked plans', () => {
    async function twoPendingUpdates(db: LocalDb) {
      await db.records('plan').put({ id: 'p1', version: 4, name: 'Push', fieldClock: {} });
      const base = { entity: 'plan', id: 'p1', op: 'UPDATE' as const, baseVersion: 4 };
      // Die erste ging schon einmal hinaus (attempts 1), deshalb nicht zusammengefasst
      await db.outbox.add({
        ...base,
        idempotencyKey: 'k1',
        patch: { name: 'Push A' },
        clientTs: '2026-11-26T07:00:00Z',
        status: 'pending',
        attempts: 1,
      });
      await db.outbox.add({
        ...base,
        idempotencyKey: 'k2',
        patch: { exercises: [] },
        clientTs: '2026-11-26T07:01:00Z',
        status: 'pending',
        attempts: 0,
      });
    }

    it('sends one operation per plan and batch and rebases the next one after the receipt', async () => {
      const { db, sync, http } = await setup();
      await db.syncState.put({ key: 'changes', seq: 0, at: '2026-11-26T07:00:00Z' });
      await db.syncState.put({ key: 'scope', seq: 0, at: '2026-11-26T07:00:00Z' });
      await twoPendingUpdates(db);

      const running = sync.sync();
      const first = await push(http, (ops) =>
        ops.map((op) => applied(op, { id: 'p1', version: 5, name: 'Push A' }, 5)),
      );
      expect(first.map((op) => op.idempotencyKey)).toEqual(['k1']);
      const second = await push(http, (ops) =>
        ops.map((op) => applied(op, { id: 'p1', version: 6, exercises: [] }, 6)),
      );
      expect(second).toEqual([expect.objectContaining({ idempotencyKey: 'k2', baseVersion: 5 })]);
      await changes(http);
      await running;
      expect(await db.records('plan').get('p1')).toMatchObject({ version: 6 });
    });

    it('keeps the old base when the server merged changes of another device', async () => {
      const { db, sync, http } = await setup();
      await db.syncState.put({ key: 'changes', seq: 0, at: '2026-11-26T07:00:00Z' });
      await db.syncState.put({ key: 'scope', seq: 0, at: '2026-11-26T07:00:00Z' });
      await twoPendingUpdates(db);

      const running = sync.sync();
      await push(http, (ops) => ops.map((op) => applied(op, { id: 'p1', name: 'Push A' }, 7)));
      const second = await push(http, (ops) => ops.map((op) => applied(op, { id: 'p1' }, 8)));
      expect(second[0].baseVersion).toBe(4);
      await changes(http);
      await running;
    });

    it('shows later unsent changes together with the conflicting one', async () => {
      const { db, sync, http } = await setup();
      await db.syncState.put({ key: 'changes', seq: 0, at: '2026-11-26T07:00:00Z' });
      await db.syncState.put({ key: 'scope', seq: 0, at: '2026-11-26T07:00:00Z' });
      await twoPendingUpdates(db);

      const running = sync.sync();
      await push(http, (ops) =>
        ops.map((op) => ({
          idempotencyKey: op.idempotencyKey,
          status: 'CONFLICT' as const,
          entity: op.entity,
          id: op.id,
          version: 7,
          server: { id: 'p1', version: 7, name: 'Push B', exercises: [{ id: 'e1' }] },
        })),
      );
      await changes(http);
      await running;

      expect(await db.outbox.count()).toBe(0);
      const [conflict] = await db.conflicts.toArray();
      expect(conflict).toMatchObject({
        kind: 'conflict',
        local: { name: 'Push A', exercises: [] },
      });
      expect(await db.records('plan').get('p1')).toMatchObject({ version: 7, name: 'Push B' });
    });
  });

  describe('restore of the server (#125)', () => {
    async function synced(db: LocalDb, epoch = 'initial') {
      await db.syncState.put({ key: 'changes', seq: 40, at: '' });
      await db.syncState.put({ key: 'scope', seq: 0, at: '' });
      await db.meta.put({ key: 'syncEpoch', value: epoch });
      await db.records('workout-session').bulkPut([
        {
          id: 'recent',
          version: 2,
          fieldClock: {},
          startedAt: '2026-11-25T18:00:00Z',
          endedAt: '2026-11-25T19:00:00Z',
          planName: 'Push',
          rating: null,
          durationSeconds: 3600,
          exercises: [{ id: 'e1', sets: [{ id: 'x1', reps: 10 }] }],
        },
        {
          id: 'old',
          version: 1,
          fieldClock: {},
          startedAt: '2026-11-24T06:00:00Z',
          endedAt: '2026-11-24T07:00:00Z',
          exercises: [],
        },
      ]);
    }

    it('remembers the epoch of the first answer without reloading', async () => {
      const { db, sync, http } = await setup();
      await db.syncState.put({ key: 'changes', seq: 3, at: '' });
      await db.syncState.put({ key: 'scope', seq: 0, at: '' });

      const running = sync.sync();
      (await request(http, 'GET', '/api/sync/changes')).flush({
        changes: [],
        next: 3,
        more: false,
        epoch: 'initial',
      });
      await running;

      expect((await db.meta.get('syncEpoch'))?.value).toBe('initial');
    });

    it('resends sessions of the last 24 hours and reloads when the epoch changes', async () => {
      const { db, sync, http } = await setup();
      await synced(db);

      const running = sync.sync();
      (await request(http, 'GET', '/api/sync/changes')).flush({
        changes: [],
        next: 12,
        more: false,
        epoch: 'r1',
      });
      const resent = await push(http, (ops) => ops.map((op) => applied(op, {})));
      await snapshot(http, { 'workout-session': [{ id: 'recent', version: 1 }] }, 12);
      await changes(http, [], 12);
      await running;

      expect(resent).toEqual([
        {
          idempotencyKey: expect.any(String),
          entity: 'workout-session',
          id: 'recent',
          op: 'CREATE',
          clientTs: '2026-11-26T08:00:00.000Z',
          patch: {
            startedAt: '2026-11-25T18:00:00Z',
            endedAt: '2026-11-25T19:00:00Z',
            planName: 'Push',
            exercises: [{ id: 'e1', sets: [{ id: 'x1', reps: 10 }] }],
          },
        },
      ]);
      expect((await db.records('workout-session').toArray()).map((r) => r.id)).toEqual(['recent']);
      expect(await db.syncState.get('changes')).toMatchObject({ seq: 12 });
      expect(sync.failed()).toBe(false);
    });

    it('takes the same path when the server no longer keeps changes this old (410)', async () => {
      const { db, sync, http } = await setup();
      await synced(db, 'r1');
      await db.meta.delete('syncEpoch');

      const running = sync.sync();
      (await request(http, 'GET', '/api/sync/changes')).flush(
        { errorKey: 'error.sync.changesExpired' },
        { status: 410, statusText: 'Gone' },
      );
      const resent = await push(http, (ops) => ops.map((op) => applied(op, {})));
      (await request(http, 'GET', '/api/sync/snapshot')).flush({
        seq: 50,
        epoch: 'r1',
        entities: {},
      });
      await changes(http, [], 50);
      await running;

      expect(resent.map((op) => op.id)).toEqual(['recent']);
      expect((await db.meta.get('syncEpoch'))?.value).toBe('r1');
      expect(await db.syncState.get('changes')).toMatchObject({ seq: 50 });
    });
  });

  it('keeps pending set corrections when their session arrives from the server (#75)', async () => {
    const { store, db, sync, http } = await setup();
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    const exercises = [{ id: 'e1', sets: [{ id: 'x1', reps: 10 }] }];
    await db.records('workout-session').put({ id: 's1', version: 1, fieldClock: {}, exercises });
    await store.write({
      entity: 'logged-set',
      id: 'x1',
      op: 'UPDATE',
      patch: { reps: 8 },
      parentId: 's1',
    });
    await store.write({
      entity: 'logged-set',
      id: 'x2',
      op: 'CREATE',
      patch: { sessionExerciseId: 'e1', reps: 5 },
      parentId: 's1',
    });

    // Der Server nimmt die Sätze diesmal nicht an (sie bleiben in der Warteschlange); danach kommt die Einheit neu
    const running = sync.sync();
    const sent = await push(http, (ops) =>
      ops.map((op) => ({
        idempotencyKey: op.idempotencyKey,
        status: 'REJECTED',
        entity: op.entity,
        id: op.id,
        errorKey: 'error.sync.dependencyFailed',
      })),
    );
    expect(sent.map((op) => Object.keys(op))).not.toContainEqual(
      expect.arrayContaining(['parentId']),
    );
    await changes(
      http,
      [
        {
          seq: 1,
          entity: 'workout-session',
          id: 's1',
          kind: 'UPDATED',
          version: 2,
          data: { id: 's1', version: 2, note: 'fremd', volumeKg: 100, exercises },
        },
      ],
      1,
    );
    await running;

    const record = await db.records('workout-session').get('s1');
    expect(record).toMatchObject({ version: 2, note: 'fremd' });
    expect(record?.['exercises']).toEqual([
      {
        id: 'e1',
        sets: [
          { id: 'x1', reps: 8 },
          { id: 'x2', reps: 5 },
        ],
      },
    ]);
    // Kennzahlen des Servers gelten erst, wenn er die Sätze kennt
    expect(record).not.toHaveProperty('volumeKg');
  });

  describe('shared data and community operations (#82)', () => {
    const GYM = { name: 'Kraftraum Süd', city: 'Köln', country: 'DE' };

    async function ready() {
      const context = await setup();
      await context.db.syncState.put({ key: 'changes', seq: 4, at: '' });
      await context.db.syncState.put({ key: 'scope', seq: 10, at: '' });
      return context;
    }

    it('pulls changes of mirrored gyms with their own sequence number', async () => {
      const { db, sync, http } = await ready();

      const running = sync.sync();
      const pulled = await changes(http, [], 4, false, {
        changes: [
          {
            seq: 11,
            entity: 'gym',
            id: 'g1',
            kind: 'UPDATED',
            version: 3,
            data: { id: 'g1', version: 3, name: 'Studio Mitte', status: 'active' },
          },
        ],
        next: 11,
      });
      await running;

      expect(pulled.request.params.get('since')).toBe('4');
      expect(pulled.request.params.get('scopeSince')).toBe('10');
      expect(await db.records('gym').get('g1')).toMatchObject({ version: 3, name: 'Studio Mitte' });
      expect(await db.syncState.get('scope')).toMatchObject({ seq: 11 });
      expect(await db.syncState.get('changes')).toMatchObject({ seq: 4 });
    });

    it('loads the snapshot again on a device from before shared data, with the scope sequence', async () => {
      const { db, sync, http } = await setup();
      await db.syncState.put({ key: 'changes', seq: 4, at: '' });

      const running = sync.sync();
      (await request(http, 'GET', '/api/sync/snapshot')).flush({
        seq: 5,
        scopeSeq: 20,
        entities: {
          gym: [{ id: 'g1', version: 1, name: 'Studio Mitte' }],
          'gym-preference': [{ id: 'me', version: 2, homeGymId: 'g1', favorites: [] }],
        },
      });
      const pulled = await changes(http, [], 5);
      await running;

      expect(pulled.request.params.get('scopeSince')).toBe('20');
      expect(await db.records('gym-preference').get('me')).toMatchObject({ homeGymId: 'g1' });
      expect(await db.syncState.get('scope')).toMatchObject({ seq: 20 });
    });

    it('sends references to a new gym only after the gym itself went through', async () => {
      const { store, db, sync, http } = await ready();
      await store.write({ entity: 'gym', id: 'local', op: 'COMMUNITY', patch: GYM });
      await store.write({
        entity: 'gym-preference',
        id: 'me',
        op: 'CREATE',
        patch: { homeGymId: 'local', providerId: null },
      });

      const running = sync.sync();
      const first = await push(http, (ops) =>
        ops.map((op) => applied(op, { id: 'local', version: 0, ...GYM }, 0)),
      );
      const second = await push(http, (ops) =>
        ops.map((op) => applied(op, { id: 'me', version: 0, homeGymId: 'local' }, 0)),
      );
      await changes(http, [], 4);
      await running;

      expect(first.map((op) => [op.entity, op.op])).toEqual([['gym', 'COMMUNITY']]);
      expect(second.map((op) => op.entity)).toEqual(['gym-preference']);
      expect(await db.outbox.count()).toBe(0);
    });

    it('keeps a gym refused for the daily limit and sends it again the next day with a new key', async () => {
      const { store, db, sync, http } = await ready();
      await store.write({ entity: 'gym', id: 'local', op: 'COMMUNITY', patch: GYM });
      await store.write({
        entity: 'gym-preference',
        id: 'me',
        op: 'CREATE',
        patch: { favorites: ['local'] },
      });

      const first = sync.sync();
      const [refused] = await push(http, (ops) =>
        ops.map((op) => ({
          idempotencyKey: op.idempotencyKey,
          status: 'REJECTED' as const,
          entity: op.entity,
          id: op.id,
          errorKey: 'error.gym.dailyLimit',
        })),
      );
      await changes(http, [], 4);
      await first;

      const [waiting] = await db.outbox.where('[entity+id]').equals(['gym', 'local']).toArray();
      expect(waiting).toMatchObject({
        status: 'pending',
        lastError: 'error.gym.dailyLimit',
        notBefore: '2026-11-27T00:00:00.000Z',
      });
      expect(waiting.idempotencyKey).not.toBe(refused.idempotencyKey);
      expect(await db.conflicts.count()).toBe(0);
      expect(await db.records('gym').get('local')).toMatchObject({ name: 'Kraftraum Süd' });

      // Am selben Tag geht nichts raus, auch nicht der Favorit, der auf das Gym zeigt
      const second = sync.sync();
      await changes(http, [], 4);
      await second;
      http.expectNone('/api/sync/push');

      now = new Date('2026-11-27T06:00:00Z');
      const third = sync.sync();
      const resent = await push(http, (ops) =>
        ops.map((op) => applied(op, { id: 'local', version: 0, ...GYM }, 0)),
      );
      const favorites = await push(http, (ops) =>
        ops.map((op) => applied(op, { id: 'me', version: 0, favorites: ['local'] }, 0)),
      );
      await changes(http, [], 4);
      await third;
      expect(resent[0].idempotencyKey).toBe(waiting.idempotencyKey);
      expect(favorites[0].entity).toBe('gym-preference');
    });

    describe('duplicate of a gym created offline', () => {
      async function conflicted() {
        const context = await ready();
        const { store, sync, http } = context;
        await store.write({ entity: 'gym', id: 'local', op: 'COMMUNITY', patch: GYM });
        await store.write({
          entity: 'gym-preference',
          id: 'me',
          op: 'CREATE',
          patch: { homeGymId: 'local', providerId: null, favorites: ['g9', 'local'] },
        });
        const running = sync.sync();
        await push(http, ([op]) => [
          {
            idempotencyKey: op.idempotencyKey,
            status: 'CONFLICT',
            entity: 'gym',
            id: 'local',
            version: 4,
            server: { id: 'g1', version: 4, name: 'Kraftraum Sued', city: 'Köln', country: 'DE' },
          },
        ]);
        await changes(http, [], 4);
        await running;
        return context;
      }

      it('stores the conflict, keeps the operation and holds back references', async () => {
        const { db } = await conflicted();

        const [conflict] = await db.conflicts.toArray();
        expect(conflict).toMatchObject({
          kind: 'conflict',
          entity: 'gym',
          objectId: 'local',
          op: 'COMMUNITY',
          server: { id: 'g1' },
        });
        expect((await db.outbox.toArray()).map((entry) => [entry.entity, entry.status])).toEqual([
          ['gym', 'failed'],
          ['gym-preference', 'pending'],
        ]);
        // Das vorhandene Gym ist lokal lesbar
        expect(await db.records('gym').get('g1')).toMatchObject({ name: 'Kraftraum Sued' });
      });

      it('takes over the existing gym and points the references at it', async () => {
        const { db, sync, http } = await conflicted();
        const [conflict] = await db.conflicts.toArray();

        await sync.resolve(conflict.id, 'server');
        expect(await db.records('gym').get('local')).toBeUndefined();
        expect(await db.records('gym-preference').get('me')).toMatchObject({
          homeGymId: 'g1',
          favorites: ['g9', 'g1'],
        });

        const running = sync.sync();
        const [sent] = await push(http, (ops) =>
          ops.map((op) => applied(op, { id: 'me', version: 0, homeGymId: 'g1' }, 0)),
        );
        await changes(http, [], 4);
        await running;
        expect(sent.patch).toMatchObject({ homeGymId: 'g1', favorites: ['g9', 'g1'] });
      });

      it('creates it anyway with the operation at its old place', async () => {
        const { db, sync, http } = await conflicted();
        const [conflict] = await db.conflicts.toArray();

        await sync.resolve(conflict.id, 'local');
        const first = await push(http, (ops) =>
          ops.map((op) => applied(op, { id: 'local', version: 0, ...GYM }, 0)),
        );
        const second = await push(http, (ops) =>
          ops.map((op) => applied(op, { id: 'me', version: 0, homeGymId: 'local' }, 0)),
        );
        await changes(http, [], 4);
        await sync.sync();

        expect(first[0]).toMatchObject({
          entity: 'gym',
          op: 'COMMUNITY',
          patch: { ...GYM, createDespiteDuplicates: true },
        });
        expect(first[0].idempotencyKey).not.toBe(conflict.id);
        expect(second[0].entity).toBe('gym-preference');
        expect(await db.conflicts.count()).toBe(0);
      });
    });
  });
  it('adds water as a delta and keeps pending deltas on top of the server value (#93)', async () => {
    const { store, db, sync, http } = await setup();
    const DAY = 'nutrition-day';
    // Gerät B hat schon 250 ml gemeldet, Gerät A trägt offline ebenfalls 250 ml ein
    await store.write({
      entity: DAY,
      id: 'd1',
      op: 'CREATE',
      patch: { date: '2026-11-26', waterDeltaMl: 250 },
    });
    expect(await db.records(DAY).get('d1')).toMatchObject({ waterMl: 250, fieldClock: {} });
    expect((await db.records(DAY).get('d1'))!['waterDeltaMl']).toBeUndefined();

    const running = sync.sync();
    // Erstbefüllung vor dem Senden: Serverstand von Gerät B plus die eigene, noch offene Differenz
    await snapshot(
      http,
      { [DAY]: [{ id: 'd1', version: 0, date: '2026-11-26', waterMl: 250 }] },
      3,
    );
    const sent = await push(http, (ops) => {
      return ops.map((op) =>
        applied(op, { id: 'd1', version: 1, date: '2026-11-26', waterMl: 500 }),
      );
    });
    await changes(http, [], 3);
    await running;

    expect(sent.map((op) => [op.op, op.patch])).toEqual([
      ['CREATE', { date: '2026-11-26', waterDeltaMl: 250 }],
    ]);
    expect(await db.records(DAY).get('d1')).toMatchObject({ version: 1, waterMl: 500 });
  });

  it('counts each pending water delta once when a server state arrives (#93)', async () => {
    const { store, db, sync, http } = await setup();
    const DAY = 'nutrition-day';
    await db.syncState.put({ key: 'changes', seq: 0, at: '' });
    await db.syncState.put({ key: 'scope', seq: 0, at: '' });
    await db
      .records(DAY)
      .put({ id: 'd1', version: 1, date: '2026-11-26', waterMl: 500, fieldClock: {} });
    await store.write({ entity: DAY, id: 'd1', op: 'UPDATE', patch: { waterDeltaMl: 750 } });
    await store.write({ entity: DAY, id: 'd1', op: 'UPDATE', patch: { waterDeltaMl: -750 } });
    expect(await db.records(DAY).get('d1')).toMatchObject({ waterMl: 500 });
    expect(await db.outbox.count()).toBe(2);

    const running = sync.sync();
    const sent = await push(http, (ops) =>
      ops.map((op, index) =>
        applied(
          op,
          { id: 'd1', version: 2 + index, date: '2026-11-26', waterMl: index === 0 ? 1500 : 750 },
          2 + index,
        ),
      ),
    );
    // Gerät B hat inzwischen 250 ml dazugetan
    await changes(
      http,
      [
        {
          seq: 4,
          entity: DAY,
          id: 'd1',
          kind: 'UPDATED',
          version: 4,
          data: { id: 'd1', version: 4, date: '2026-11-26', waterMl: 750 },
        },
      ],
      4,
    );
    await running;

    expect(sent.map((op) => op.patch)).toEqual([{ waterDeltaMl: 750 }, { waterDeltaMl: -750 }]);
    expect(await db.outbox.count()).toBe(0);
    expect(await db.records(DAY).get('d1')).toMatchObject({ version: 4, waterMl: 750 });
  });
});
