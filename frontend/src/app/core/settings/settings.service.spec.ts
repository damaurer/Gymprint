import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { provideTestTranslations } from '../../../testing/translations';
import { AccountService } from '../auth/account.service';
import {
  INDEXED_DB,
  LOCAL_NOW,
  LocalChangeError,
  LocalStore,
  STORAGE_MANAGER,
} from '../offline/local-store.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { PreferencesService } from '../preferences/preferences.service';
import { SETTINGS_ENTITY, SettingsService, daysFromMask, maskFromDays } from './settings.service';

function setup(account: { id: string } | null = { id: 'p1' }) {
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
      { provide: AccountService, useValue: { account: signal(account) } },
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
  it('keeps changes made offline before the account could be loaded', async () => {
    // Offline gestartet: Die Datenbank der zuletzt angemeldeten Person ist offen, das Konto fehlt (#49)
    const { store, settings } = setup(null);
    const db = (await store.open('p1'))!;
    settings.start();

    await settings.update({ logEffort: true });

    await until(() => settings.logEffort());
    const outbox = await db.outbox.toArray();
    expect(outbox.map(({ id, op, patch }) => ({ id, op, patch }))).toEqual([
      { id: 'p1', op: 'CREATE', patch: { logEffort: true } },
    ]);
  });

  it('changes instead of creating when the settings appeared in the meantime', async () => {
    const { store, settings } = setup();
    const db = (await store.open('p1'))!;
    const write = store.write.bind(store);
    // Der Abgleich legt den Stand zwischen Lesen und Schreiben an
    vi.spyOn(store, 'write').mockImplementationOnce(async (change) => {
      await db.records(SETTINGS_ENTITY).put({ id: 'p1', version: 1, fieldClock: {} });
      throw new LocalChangeError('exists', change);
    });
    vi.mocked(store.write).mockImplementation(write);

    await settings.update({ logNote: true });

    const outbox = await db.outbox.toArray();
    expect(outbox.map(({ op, patch }) => ({ op, patch }))).toEqual([
      { op: 'UPDATE', patch: { logNote: true } },
    ]);
  });
});

describe('reminder weekdays', () => {
  it('maps ISO weekdays to the bit mask of the server and back', () => {
    expect(maskFromDays([1, 3, 5])).toBe(0b0010101);
    expect(maskFromDays([7])).toBe(64);
    expect(maskFromDays([])).toBe(0);
    expect(daysFromMask(0b1000001)).toEqual([1, 7]);
    expect(daysFromMask(127)).toHaveLength(7);
  });
});
