import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { computed, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { provideTestTranslations } from '../../../testing/translations';
import { AccountService } from '../auth/account.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { SETTINGS_ENTITY } from '../settings/settings.service';
import { EXPORT_FORMAT, EXPORT_SCHEMA_VERSION, type UserDataExport } from './user-data-export';
import {
  ACCOUNT_URL,
  EXPORT_URL,
  FILE_DOWNLOAD,
  LEAVE_APP,
  UserDataService,
} from './user-data.service';

const PROFILE_ID = 'f3b6b0d2-7f3e-4a7c-9f4e-2c1d7a5e9b10';

/** Was `GET /api/account/export` für diese Person liefert (Felder und Reihenfolge wie die Contributors). */
function serverExport(exportedAt: string): UserDataExport {
  return {
    format: EXPORT_FORMAT,
    schemaVersion: EXPORT_SCHEMA_VERSION,
    exportedAt,
    sections: {
      profile: {
        profile: [
          {
            id: PROFILE_ID,
            displayName: 'Sportler Eins',
            email: 'sportler1@example.org',
            language: 'de',
            timeZone: 'Europe/Berlin',
            createdAt: '2026-11-20T10:00:00Z',
          },
        ],
      },
      consent: {
        privacyNotice: [
          { id: 'c1', noticeVersion: 1, accepted: true, decidedAt: '2026-11-20T10:01:00Z' },
        ],
      },
      settings: {
        settings: [
          {
            weightUnit: 'lb',
            theme: null,
            language: null,
            reduceMotion: null,
            weekStart: null,
            aiEnabled: false,
            logEffort: null,
            logNote: null,
            undoSeconds: null,
            reminderEnabled: null,
            reminderTime: null,
            reminderDays: null,
            notifyPlanProposal: null,
            notifyProposalExpiring: null,
            notifyCoachAnswer: null,
            singleKeyShortcuts: null,
          },
        ],
      },
    },
  };
}

function setup({ answers = [true, true] }: { answers?: boolean[] } = {}) {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const online = signal(true);
  const downloads: { name: string; content: string }[] = [];
  const leave = vi.fn();
  const sync = { sync: vi.fn().mockResolvedValue(undefined) };
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTestTranslations(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => new Date('2026-11-26T09:30:00Z') },
      { provide: PAGE_RELOAD, useValue: vi.fn() },
      { provide: AccountService, useValue: { account: signal({ id: PROFILE_ID }) } },
      { provide: SyncService, useValue: sync },
      {
        provide: ConnectivityService,
        useValue: { online, offline: computed(() => !online()) },
      },
      {
        provide: FILE_DOWNLOAD,
        useValue: (name: string, content: string) => downloads.push({ name, content }),
      },
      { provide: LEAVE_APP, useValue: leave },
    ],
  });
  const confirm = vi.spyOn(TestBed.inject(ConfirmService), 'confirm');
  for (const answer of answers) confirm.mockResolvedValueOnce(answer);
  return {
    online,
    downloads,
    leave,
    sync,
    confirm,
    store: TestBed.inject(LocalStore),
    http: TestBed.inject(HttpTestingController),
    service: TestBed.inject(UserDataService),
  };
}

/** Lokaler Stand nach dem Abgleich: dieselben Einstellungen wie auf dem Server. */
async function syncedSettings(store: LocalStore) {
  const db = (await store.open(PROFILE_ID))!;
  await db.records(SETTINGS_ENTITY).put({
    id: PROFILE_ID,
    version: 2,
    weightUnit: 'lb',
    aiEnabled: false,
    fieldClock: { weightUnit: '2026-11-26T08:00:00Z', aiEnabled: '2026-11-26T08:01:00Z' },
  });
  return db;
}

async function flushUntil(http: HttpTestingController, url: string) {
  for (let i = 0; i < 50; i++) {
    const found = http.match((request) => request.url === url);
    if (found.length > 0) return found[0];
    await new Promise((resolve) => setTimeout(resolve, 5));
  }
  throw new Error(`Keine Anfrage an ${url}`);
}

describe('UserDataService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('downloads the server export after syncing and exports the same data offline', async () => {
    const { service, store, http, downloads, sync, online } = setup();
    await syncedSettings(store);
    const fromServer = serverExport('2026-11-26T09:29:00Z');

    const result = service.exportData();
    const request = await flushUntil(http, EXPORT_URL);
    expect(sync.sync).toHaveBeenCalled();
    request.flush(JSON.stringify(fromServer));
    expect(await result).toBe('server');
    expect(downloads[0].name).toBe('gymprint-export-2026-11-26.json');
    expect(JSON.parse(downloads[0].content)).toEqual(fromServer);

    // Ohne Verbindung: gleiche Daten aus IndexedDB, nur der Zeitpunkt ist neu
    online.set(false);
    expect(await service.exportData()).toBe('device');
    const offline = JSON.parse(downloads[1].content) as UserDataExport;
    expect(offline.exportedAt).toBe('2026-11-26T09:30:00.000Z');
    expect({ ...offline, exportedAt: fromServer.exportedAt }).toEqual(fromServer);
    http.verify();
  });

  it('mirrors only sections the device does not keep itself', async () => {
    const { service, store, http, online, downloads } = setup();
    await syncedSettings(store);

    const refresh = service.refreshMirror();
    const request = await flushUntil(http, EXPORT_URL);
    expect(request.request.params.getAll('exclude')).toEqual([
      'settings',
      'exercises',
      'exerciseSettings',
      'plans',
      'workouts',
      'nutrition',
      'fitnessProfile',
      'program',
      'coach',
      'rival',
    ]);
    const mirrored = serverExport('2026-11-26T09:00:00Z');
    const { profile, consent } = mirrored.sections;
    request.flush({ ...mirrored, sections: { profile, consent } });
    await refresh;

    // Frisch: kein zweiter Abruf
    await service.refreshMirror();
    http.expectNone(EXPORT_URL);

    online.set(false);
    await service.exportData();
    const offline = JSON.parse(downloads[0].content) as UserDataExport;
    expect(Object.keys(offline.sections).sort()).toEqual(['consent', 'profile', 'settings']);
  });

  it('keeps personal records, which only the server keeps, for the export offline', async () => {
    const { service, store, http, online, downloads } = setup();
    await syncedSettings(store);
    const record = {
      id: 'a185e92c-9e89-420d-be3a-6df934165d45',
      exerciseId: '2601bf75-bb9f-3ea3-a1fa-1fb76f2d6249',
      kind: 'estimated_max',
      value: 77.5,
    };
    const base = serverExport('2026-11-26T09:29:00Z');
    const fromServer = {
      ...base,
      sections: { ...base.sections, workouts: { personalRecord: [record] } },
    };
    const result = service.exportData();
    (await flushUntil(http, EXPORT_URL)).flush(JSON.stringify(fromServer));
    await result;

    // Ein späterer Abgleich ohne lokale Abschnitte behält die Bestleistungen
    const refresh = service.refreshMirror({ force: true });
    const { profile, consent } = base.sections;
    (await flushUntil(http, EXPORT_URL)).flush({ ...base, sections: { profile, consent } });
    await refresh;

    online.set(false);
    await service.exportData();
    const offline = JSON.parse(downloads[1].content) as UserDataExport;
    expect(offline.sections['workouts']).toEqual({ personalRecord: [record] });
  });

  it('exports offline without mirror and leaves out sections without records', async () => {
    const { service, store, online, downloads } = setup();
    await store.open(PROFILE_ID);
    online.set(false);

    expect(await service.exportData()).toBe('deviceWithoutMirror');
    const offline = JSON.parse(downloads[0].content) as UserDataExport;
    expect(offline).toMatchObject({ format: 'gymprint-export', schemaVersion: 1, sections: {} });
  });

  it('falls back to the device when the server answers with a gateway error', async () => {
    const { service, store, http, downloads } = setup();
    await syncedSettings(store);

    const result = service.exportData();
    (await flushUntil(http, EXPORT_URL)).flush('', { status: 502, statusText: 'Bad Gateway' });

    expect(await result).toBe('deviceWithoutMirror');
    expect(Object.keys((JSON.parse(downloads[0].content) as UserDataExport).sections)).toEqual([
      'settings',
    ]);
  });

  it('reports other export errors to the page', async () => {
    const { service, store, http, downloads } = setup();
    await syncedSettings(store);

    const result = service.exportData();
    (await flushUntil(http, EXPORT_URL)).flush('', { status: 429, statusText: 'Too Many' });

    await expect(result).rejects.toBeTruthy();
    expect(downloads).toEqual([]);
  });

  it('leaves the app after the deletion even if clearing the device fails', async () => {
    const { service, store, http, leave } = setup();
    await syncedSettings(store);
    vi.spyOn(store, 'discardLocalData').mockRejectedValue(new Error('blocked'));

    const result = service.deleteAccount();
    (await flushUntil(http, ACCOUNT_URL)).flush(null, { status: 204, statusText: 'No Content' });

    expect(await result).toBe(true);
    expect(leave).toHaveBeenCalled();
  });

  it('deletes the account after two confirmations and clears the device', async () => {
    const { service, store, http, confirm, leave } = setup();
    const db = await syncedSettings(store);
    await store.write({
      entity: SETTINGS_ENTITY,
      id: PROFILE_ID,
      op: 'UPDATE',
      patch: { theme: 'dark' },
    });

    const result = service.deleteAccount();
    const request = await flushUntil(http, ACCOUNT_URL);
    expect(request.request.method).toBe('DELETE');
    // Erste Stufe nennt nicht übertragene Änderungen, zweite verlangt das Bestätigungswort
    expect(confirm.mock.calls[0][0].message).toContain('1 Änderungen');
    expect(confirm.mock.calls[1][0]).toMatchObject({ requireText: 'LÖSCHEN', danger: true });
    request.flush(null, { status: 204, statusText: 'No Content' });

    expect(await result).toBe(true);
    expect(store.ready()).toBe(false);
    expect(await Dexie.exists(db.name)).toBe(false);
    expect(leave).toHaveBeenCalled();
  });

  it('keeps everything when the person cancels at the second step', async () => {
    const { service, store, http, leave } = setup({ answers: [true, false] });
    await syncedSettings(store);

    expect(await service.deleteAccount()).toBe(false);
    http.expectNone(ACCOUNT_URL);
    expect(store.ready()).toBe(true);
    expect(leave).not.toHaveBeenCalled();
  });

  it('keeps local data when the server rejects the deletion', async () => {
    const { service, store, http, leave } = setup();
    await syncedSettings(store);

    const result = service.deleteAccount();
    (await flushUntil(http, ACCOUNT_URL)).flush(null, { status: 503, statusText: 'Unavailable' });

    await expect(result).rejects.toBeTruthy();
    expect(store.ready()).toBe(true);
    expect(leave).not.toHaveBeenCalled();
  });
});
