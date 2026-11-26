import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ApplicationInitStatus } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { memoryStorage } from '../../../testing/storage';
import { AccountService } from '../auth/account.service';
import { localDbName } from './local-db';
import { INDEXED_DB, LAST_DB_KEY, LAST_DB_STORAGE, LocalStore } from './local-store.service';
import { provideLocalStore } from './provide-local-store';

const ACCOUNT = {
  login: 'anna',
  name: 'Anna',
  email: null,
  authorities: ['ROLE_USER'],
  appVersion: null,
  id: 'profile-a',
  language: 'de',
  timeZone: 'Europe/Berlin',
};

async function start(factory: IDBFactory, lastDb: Storage) {
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideLocalStore(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: LAST_DB_STORAGE, useValue: lastDb },
    ],
  });
  await TestBed.inject(ApplicationInitStatus).donePromise;
  return {
    store: TestBed.inject(LocalStore),
    account: TestBed.inject(AccountService),
    http: TestBed.inject(HttpTestingController),
  };
}

describe('provideLocalStore', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('opens the copy of the last person when the app starts offline', async () => {
    const factory = new IDBFactory();
    const lastDb = memoryStorage();
    const online = await start(factory, lastDb);
    const loaded = online.account.load();
    online.http.expectOne('/api/account').flush(ACCOUNT);
    await loaded;
    TestBed.tick();
    await vi.waitFor(() => expect(online.store.ready()).toBe(true));
    expect(lastDb.getItem(LAST_DB_KEY)).toBe(await localDbName('profile-a'));
    TestBed.resetTestingModule();

    const offline = await start(factory, lastDb);
    const failed = offline.account.load();
    offline.http.expectOne('/api/account').error(new ProgressEvent('error'));
    await expect(failed).rejects.toBeTruthy();
    TestBed.tick();

    await vi.waitFor(() => expect(offline.store.ready()).toBe(true));
    expect((await offline.store.database()).name).toBe(await localDbName('profile-a'));
  });

  it('keeps everything closed without a session', async () => {
    const factory = new IDBFactory();
    const lastDb = memoryStorage();
    lastDb.setItem(LAST_DB_KEY, await localDbName('profile-a'));
    const { store, account, http } = await start(factory, lastDb);

    const loaded = account.load();
    http.expectOne('/api/account').flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(await loaded).toBeNull();
    TestBed.tick();
    await new Promise((resolve) => setTimeout(resolve, 20));

    expect(store.ready()).toBe(false);
  });
});
