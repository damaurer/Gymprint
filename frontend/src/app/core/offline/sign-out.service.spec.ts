import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { provideTestTranslations } from '../../../testing/translations';
import { memoryStorage } from '../../../testing/storage';
import { AccountService } from '../auth/account.service';
import {
  LAST_DB_KEY,
  LAST_DB_STORAGE,
  LOCAL_SCHEMA,
  INDEXED_DB,
  LocalStore,
} from './local-store.service';
import { LOCAL_MIGRATIONS } from './local-schema';
import { SignOutService } from './sign-out.service';

async function setup(answer: boolean) {
  const factory = new IDBFactory();
  const lastDb = memoryStorage();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTestTranslations(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: LAST_DB_STORAGE, useValue: lastDb },
      {
        provide: LOCAL_SCHEMA,
        useValue: [
          ...LOCAL_MIGRATIONS,
          { version: 100, description: 'Test', stores: { 'example-note': 'id' } },
        ],
      },
    ],
  });
  const confirm = vi.spyOn(TestBed.inject(ConfirmService), 'confirm').mockResolvedValue(answer);
  const logout = vi
    .spyOn(TestBed.inject(AccountService), 'logout')
    .mockImplementation(() => undefined);
  const store = TestBed.inject(LocalStore);
  await store.open('profile-a');
  return { confirm, logout, store, factory, lastDb, service: TestBed.inject(SignOutService) };
}

describe('SignOutService', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    TestBed.resetTestingModule();
  });

  it('signs out without asking when everything has been sent', async () => {
    const { confirm, logout, service, factory, lastDb } = await setup(true);
    expect(lastDb.getItem(LAST_DB_KEY)).not.toBeNull();

    expect(await service.signOut()).toBe(true);

    expect(confirm).not.toHaveBeenCalled();
    expect(logout).toHaveBeenCalledTimes(1);
    expect(await factory.databases()).toHaveLength(1);
    // Ein späterer Start ohne Verbindung öffnet die Kopie nicht mehr von selbst
    expect(lastDb.getItem(LAST_DB_KEY)).toBeNull();
  });

  it('warns with the number of pending changes and keeps them', async () => {
    const { confirm, logout, service, store, factory } = await setup(false);
    await store.write({ entity: 'example-note', id: 'n1', op: 'CREATE', patch: { text: 'A' } });
    await store.write({ entity: 'example-note', id: 'n1', op: 'UPDATE', patch: { text: 'B' } });

    expect(await service.signOut({ deleteLocalData: true })).toBe(false);

    expect(confirm).toHaveBeenCalledWith(
      expect.objectContaining({
        title: 'Noch nicht alles übertragen',
        message: expect.stringContaining('Noch nicht übertragene Änderungen: 2. Deshalb bleiben'),
        danger: true,
      }),
    );
    expect(logout).not.toHaveBeenCalled();

    confirm.mockResolvedValue(true);
    expect(await service.signOut({ deleteLocalData: true })).toBe(true);
    expect(logout).toHaveBeenCalledTimes(1);
    expect(await store.pendingCount()).toBe(2);
    expect(await factory.databases()).toHaveLength(1);
  });

  it('deletes the local copy on request when the outbox is empty', async () => {
    const { confirm, logout, service, factory } = await setup(true);

    expect(await service.signOut({ deleteLocalData: true })).toBe(true);

    expect(confirm).toHaveBeenCalledWith(
      expect.objectContaining({ title: 'Lokale Daten löschen?' }),
    );
    expect(logout).toHaveBeenCalledTimes(1);
    expect(await factory.databases()).toEqual([]);
  });
});
