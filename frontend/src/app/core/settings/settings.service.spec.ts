import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { provideTestTranslations } from '../../../testing/translations';
import { AccountService } from '../auth/account.service';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { PreferencesService } from '../preferences/preferences.service';
import { SETTINGS_ENTITY, SettingsService } from './settings.service';

function setup() {
  const factory = new IDBFactory();
  let clock = new Date('2026-11-26T08:00:00Z');
  // liveQuery fragt nur, wenn Dexie global eine IndexedDB kennt; jsdom hat keine.
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  localStorage.clear();
  TestBed.configureTestingModule({
    providers: [
      provideTestTranslations(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => clock },
      { provide: PAGE_RELOAD, useValue: vi.fn() },
      { provide: AccountService, useValue: { account: signal({ id: 'p1' }) } },
    ],
  });
  return {
    store: TestBed.inject(LocalStore),
    settings: TestBed.inject(SettingsService),
    preferences: TestBed.inject(PreferencesService),
    advance: (ms: number) => (clock = new Date(clock.getTime() + ms)),
  };
}

async function until(check: () => boolean): Promise<void> {
  for (let i = 0; i < 100 && !check(); i++) {
    TestBed.tick();
    await new Promise((resolve) => setTimeout(resolve, 5));
  }
  expect(check()).toBe(true);
}

describe('SettingsService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('uses defaults until settings exist and writes changes through the outbox', async () => {
    const { store, settings, preferences, advance } = setup();
    const db = (await store.open('p1'))!;
    settings.start();

    expect(settings.aiEnabled()).toBe(true);
    expect(settings.logEffort()).toBe(false);
    expect(settings.undoSeconds()).toBe(10);

    // Zwei schnelle Änderungen: erst anlegen, dann ändern, nie zweimal anlegen
    const first = settings.update({ theme: 'dark' });
    advance(1_000);
    const second = settings.update({ aiEnabled: false });
    await Promise.all([first, second]);

    expect(preferences.theme()).toBe('dark');
    await until(() => settings.aiEnabled() === false);
    const outbox = await db.outbox.orderBy('seq').toArray();
    expect(outbox.map(({ entity, id, op, patch }) => ({ entity, id, op, patch }))).toEqual([
      { entity: SETTINGS_ENTITY, id: 'p1', op: 'CREATE', patch: { theme: 'dark' } },
      { entity: SETTINGS_ENTITY, id: 'p1', op: 'UPDATE', patch: { aiEnabled: false } },
    ]);
  });

  it('applies settings that arrive from another device to the appearance', async () => {
    const { store, settings, preferences } = setup();
    const db = (await store.open('p1'))!;
    settings.start();
    preferences.language.set('de');

    // So legt der Abgleich den Stand des Servers ab
    await db.records(SETTINGS_ENTITY).put({
      id: 'p1',
      version: 3,
      fieldClock: {},
      weightUnit: 'lb',
      theme: null,
      language: 'en',
      reduceMotion: true,
      weekStart: 7,
      logNote: true,
    });

    await until(() => preferences.weightUnit() === 'lb');
    expect(preferences.language()).toBe('en');
    expect(preferences.reduceMotion()).toBe(true);
    expect(preferences.weekStart()).toBe(7);
    expect(preferences.theme()).toBe('system');
    expect(settings.logNote()).toBe(true);
  });
});
