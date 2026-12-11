import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { DOCUMENT, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { provideTestTranslations } from '../../../testing/translations';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AccountService } from '../auth/account.service';
import { ConnectivityService } from '../offline/connectivity.service';
import type { LocalDb } from '../offline/local-db';
import { INDEXED_DB, LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import {
  CURRENT_GYM_KEY,
  CurrentGymService,
  GYM_DETECTION_KEY,
  GYM_DETECTION_TIMEOUT,
} from './current-gym.service';
import { CURRENT_LOCATION, LocationError, type OneTimeLocation } from './location';

const HOME = {
  id: 'home',
  version: 1,
  name: 'Studio Mitte',
  providerId: null,
  latitude: 50.94,
  longitude: 6.94,
  status: 'active',
  fieldClock: {},
};

/** Etwa 50 m vom festen Gym. */
const AT_HOME: OneTimeLocation = { latitude: 50.9404, longitude: 6.94, accuracy: 20 };
/** Weit weg von allen gespiegelten Gyms. */
const ELSEWHERE: OneTimeLocation = { latitude: 52.52, longitude: 13.40537, accuracy: 20 };

async function setup({
  online = true,
  consent = true,
  location = AT_HOME as OneTimeLocation | Error,
  homeGymId = 'home' as string | null,
}: {
  online?: boolean;
  consent?: boolean;
  location?: OneTimeLocation | Error;
  homeGymId?: string | null;
} = {}) {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const clock = { now: Date.parse('2026-11-27T08:00:00.000Z') };
  const locate = vi.fn(() =>
    location instanceof Error ? Promise.reject(location) : Promise.resolve(location),
  );
  const toasts = { show: vi.fn() };
  const router = { url: '/', navigate: vi.fn().mockResolvedValue(true) };
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTestTranslations(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: SyncService, useValue: { sync: vi.fn().mockResolvedValue(undefined) } },
      {
        provide: ConnectivityService,
        useValue: { online: signal(online), offline: signal(!online) },
      },
      { provide: AccountService, useValue: { account: signal({ id: 'me' }) } },
      { provide: CURRENT_LOCATION, useValue: locate },
      { provide: GYM_DETECTION_TIMEOUT, useValue: 50 },
      { provide: LOCAL_NOW, useValue: () => new Date(clock.now) },
      { provide: ToastService, useValue: toasts },
      { provide: Router, useValue: router },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open('me')) as LocalDb;
  await db.records('gym').put(HOME as never);
  await db.records('gym-preference').put({
    id: 'pref',
    version: 1,
    homeGymId,
    providerId: null,
    favorites: [],
    lastUsed: {},
  } as never);
  if (consent) await db.meta.put({ key: GYM_DETECTION_KEY, value: true });
  const http = TestBed.inject(HttpTestingController);
  return {
    db,
    http,
    locate,
    toasts,
    router,
    clock,
    service: TestBed.inject(CurrentGymService),
    stored: async () => (await db.meta.get(CURRENT_GYM_KEY))?.value as Record<string, unknown>,
    detections: () =>
      http.match('/api/gyms/detections').map((request) => {
        request.flush(null, { status: 204, statusText: 'No Content' });
        return request.request.body as unknown;
      }),
  };
}

describe('CurrentGymService (#86)', () => {
  afterEach(() => {
    TestBed.inject(HttpTestingController).verify();
    TestBed.resetTestingModule();
  });

  it('fragt ohne Zustimmung nie den Standort ab', async () => {
    const { service, locate } = await setup({ consent: false });
    await service.detectIfAllowed();
    expect(locate).not.toHaveBeenCalled();
    expect(service.consent()).toBe(false);
  });

  it('erkennt das feste Gym lokal ohne Serveranfrage und speichert keine Koordinaten', async () => {
    const { service, http, stored, detections } = await setup();
    await service.detect();
    http.expectNone('/api/gyms/nearby');
    expect(detections()).toEqual([{ outcome: 'known', via: 'local' }]);
    const value = await stored();
    expect(value).toMatchObject({ gymId: 'home', source: 'location', name: 'Studio Mitte' });
    expect(JSON.stringify(value)).not.toMatch(/latitude|longitude|50\.94/);
  });

  it('fragt nur ohne lokalen Treffer den Server und setzt ein anderes Gym mit Hinweis', async () => {
    const { service, http, toasts, stored, detections } = await setup({ location: ELSEWHERE });
    const done = service.detect();
    const request = await vi.waitFor(() => http.expectOne('/api/gyms/nearby'));
    expect(request.request.body).toMatchObject({ latitude: 52.52, longitude: 13.405 });
    request.flush({
      gyms: [{ gym: { ...HOME, id: 'berlin', name: 'Kraftwerk' }, distanceMeters: 40 }],
    });
    await done;
    expect(detections()).toEqual([{ outcome: 'other', via: 'server' }]);
    expect(await stored()).toMatchObject({ gymId: 'berlin', source: 'location' });
    expect(toasts.show).toHaveBeenCalledWith(
      'Erkannt: Kraftwerk',
      expect.objectContaining({ actionLabel: 'Ändern' }),
    );
    await vi.waitFor(() => expect(service.name()).toBe('Kraftwerk'));
  });

  it('lässt ohne Treffer das feste Gym stehen, ohne Hinweis', async () => {
    const { service, http, toasts, detections } = await setup({ location: ELSEWHERE });
    const done = service.detect();
    (await vi.waitFor(() => http.expectOne('/api/gyms/nearby'))).flush({ gyms: [] });
    await done;
    expect(detections()).toEqual([{ outcome: 'none', via: 'server' }]);
    await vi.waitFor(() => expect(service.current()).toEqual({ gymId: 'home', source: 'fixed' }));
    expect(toasts.show).not.toHaveBeenCalled();
  });

  it('bietet ohne festes Gym und ohne Treffer einmal je Start „Gym hier anlegen“ an', async () => {
    const { service, http, toasts, router, detections } = await setup({
      location: ELSEWHERE,
      homeGymId: null,
    });
    const done = service.detect();
    (await vi.waitFor(() => http.expectOne('/api/gyms/nearby'))).flush({ gyms: [] });
    await done;
    expect(detections()).toEqual([{ outcome: 'none', via: 'server' }]);
    expect(toasts.show).toHaveBeenCalledTimes(1);
    const [, options] = toasts.show.mock.calls[0]!;
    options.action();
    expect(router.navigate).toHaveBeenCalledWith(['/gyms/new'], { queryParams: { here: 1 } });
    expect(service.takeHere()).toEqual(ELSEWHERE);
    expect(service.takeHere()).toBeNull();

    // Zweite Bestimmung (z. B. nach der Rückkehr in die App): kein zweiter Hinweis
    const again = service.detect();
    (await vi.waitFor(() => http.expectOne('/api/gyms/nearby'))).flush({ gyms: [] });
    await again;
    detections();
    expect(toasts.show).toHaveBeenCalledTimes(1);
  });

  it('erkennt eine abgelehnte Freigabe und zählt sie anonym', async () => {
    const { service, detections } = await setup({ location: new LocationError('denied') });
    await service.detect();
    expect(service.blocked()).toBe(true);
    expect(detections()).toEqual([{ outcome: 'denied', via: 'none' }]);
  });

  it('wartet höchstens die Wartezeit und behält das bisherige Gym', async () => {
    const { service, locate, detections } = await setup();
    locate.mockReturnValue(new Promise(() => undefined));
    await service.detect();
    expect(detections()).toEqual([{ outcome: 'timeout', via: 'none' }]);
    expect(service.current()).toEqual({ gymId: 'home', source: 'fixed' });
  });

  it('fragt beim Start nicht erneut, wenn die Zustimmung schon eine Bestimmung ausgelöst hat', async () => {
    const { service, locate, detections } = await setup();
    await service.detect();
    expect(locate).toHaveBeenCalledTimes(1);
    service.start();
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(locate).toHaveBeenCalledTimes(1);
    expect(detections()).toHaveLength(1);
  });

  it('fragt nach dem Widerruf nicht mehr ab, auch nicht beim Zurückkehren', async () => {
    const { service, locate, clock, detections } = await setup();
    service.start();
    await vi.waitFor(() => expect(locate).toHaveBeenCalledTimes(1));
    await vi.waitFor(() => expect(service.detecting()).toBe(false));
    detections();
    await service.setConsent(false);
    const document = TestBed.inject(DOCUMENT);
    const visibility = vi.spyOn(document, 'visibilityState', 'get');
    visibility.mockReturnValue('hidden');
    document.dispatchEvent(new Event('visibilitychange'));
    clock.now += 31 * 60_000;
    visibility.mockReturnValue('visible');
    document.dispatchEvent(new Event('visibilitychange'));
    await service.detectIfAllowed();
    expect(locate).toHaveBeenCalledTimes(1);
    visibility.mockRestore();
  });

  it('bestimmt nach mehr als 30 Minuten im Hintergrund erneut, nach kürzerer Zeit nicht', async () => {
    const { service, locate, clock, detections } = await setup();
    service.start();
    await vi.waitFor(() => expect(locate).toHaveBeenCalledTimes(1));
    await vi.waitFor(() => expect(service.detecting()).toBe(false));
    const document = TestBed.inject(DOCUMENT);
    const visibility = vi.spyOn(document, 'visibilityState', 'get');
    const away = (minutes: number) => {
      visibility.mockReturnValue('hidden');
      document.dispatchEvent(new Event('visibilitychange'));
      clock.now += minutes * 60_000;
      visibility.mockReturnValue('visible');
      document.dispatchEvent(new Event('visibilitychange'));
    };
    away(10);
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(locate).toHaveBeenCalledTimes(1);
    away(31);
    await vi.waitFor(() => expect(locate).toHaveBeenCalledTimes(2));
    await vi.waitFor(() => expect(service.detecting()).toBe(false));
    detections();
    visibility.mockRestore();
  });

  it('lässt eine Wahl auf diesem Gerät gelten, auch „ohne Gym“', async () => {
    const { service, stored } = await setup({ consent: false });
    await service.choose(null);
    expect(await stored()).toMatchObject({ gymId: null, source: 'none' });
    await vi.waitFor(() => expect(service.current()).toEqual({ gymId: null, source: 'none' }));
  });

  it('kennt eine Wahl sofort nach dem Speichern (Gymwechsel im Training liest sie direkt danach)', async () => {
    const { service } = await setup({ consent: false });
    await vi.waitFor(() => expect(service.current()).toEqual({ gymId: 'home', source: 'fixed' }));
    await service.choose({ id: 'berlin', name: 'Kraftwerk' });
    expect(service.current()).toEqual({ gymId: 'berlin', source: 'chosen' });
    expect(service.name()).toBe('Kraftwerk');
    await service.choose(null);
    expect(service.current()).toEqual({ gymId: null, source: 'none' });
  });

  it('vergisst den Standort für „Gym hier anlegen“ beim Widerruf', async () => {
    const { service, http, detections } = await setup({ location: ELSEWHERE });
    const done = service.detect();
    (await vi.waitFor(() => http.expectOne('/api/gyms/nearby'))).flush({ gyms: [] });
    await done;
    detections();
    await service.setConsent(false);
    expect(service.takeHere()).toBeNull();
  });
});
