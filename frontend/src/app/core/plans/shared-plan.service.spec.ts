import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../auth/account.service';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import {
  SHARED_PLAN_ENTITY,
  createShareToken,
  hashShareToken,
  linkState,
  shareUrl,
  toSharedPlanLink,
} from './shared-plan';
import { SharedPlanService } from './shared-plan.service';

const NOW = new Date('2026-11-26T08:00:00Z');

function setup() {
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
  return {
    store: TestBed.inject(LocalStore),
    shares: TestBed.inject(SharedPlanService),
    backend: TestBed.inject(HttpTestingController),
    sync,
  };
}

describe('shared plan links', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('creates random 128-bit tokens in Base64url', () => {
    const tokens = new Set(Array.from({ length: 50 }, () => createShareToken()));
    expect(tokens.size).toBe(50);
    for (const token of tokens) expect(token).toMatch(/^[A-Za-z0-9_-]{22}$/);
  });

  it('hashes the token like the server (SHA-256, lower-case hex)', async () => {
    expect(await hashShareToken('abc')).toBe(
      'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
    );
    expect(shareUrl('https://gymprint.app', 'tok')).toBe('https://gymprint.app/share/tok');
  });

  it('creates a link offline and sends only the hash of the token', async () => {
    const { store, shares } = setup();
    const db = (await store.open('p1'))!;

    const { id, token } = await shares.create('plan-1', { expiry: 7, note: '  Von Anna  ' });

    const [entry] = await db.outbox.toArray();
    expect(entry).toMatchObject({ entity: SHARED_PLAN_ENTITY, id, op: 'CREATE' });
    expect(entry.patch).toEqual({
      planId: 'plan-1',
      tokenHash: await hashShareToken(token),
      note: 'Von Anna',
      expiresAt: '2026-12-03T08:00:00.000Z',
      revoked: false,
    });
    expect(JSON.stringify(await db.outbox.toArray())).not.toContain(token);
    const link = toSharedPlanLink((await db.records(SHARED_PLAN_ENTITY).get(id))!);
    expect(linkState(link, NOW)).toBe('pending');
    expect(linkState(link, new Date('2026-12-04T00:00:00Z'))).toBe('expired');

    await shares.revoke(id);
    const revoked = toSharedPlanLink((await db.records(SHARED_PLAN_ENTITY).get(id))!);
    expect(linkState(revoked, NOW)).toBe('revoked');
  });

  it('stores links without expiry and without note as null', async () => {
    const { store, shares } = setup();
    const db = (await store.open('p1'))!;
    await shares.create('plan-1', { expiry: null, note: '   ' });
    const [entry] = await db.outbox.toArray();
    expect(entry.patch).toMatchObject({ note: null, expiresAt: null });
  });

  it('takes over a copy online and waits for it to arrive', async () => {
    const { shares, backend, sync } = setup();
    const accepted = shares.accept('tok', 'copy-1');
    const request = backend.expectOne('/api/shared-plans/accept');
    expect(request.request.body).toEqual({ token: 'tok', planId: 'copy-1' });
    request.flush({ planId: 'copy-1' });
    expect(await accepted).toBe('copy-1');
    expect(sync.sync).toHaveBeenCalled();
  });
});
