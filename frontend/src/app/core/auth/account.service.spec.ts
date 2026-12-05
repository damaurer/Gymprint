import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { FirstRenderService } from '../performance/first-render.service';
import { AccountService, DEVICE_TIME_ZONE_KEY } from './account.service';

describe('AccountService', () => {
  let service: AccountService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        // Erste Seite schon da: Die Zeitzone wird sofort übernommen (#278)
        { provide: FirstRenderService, useValue: { whenDone: Promise.resolve() } },
      ],
    });
    service = TestBed.inject(AccountService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('stores the signed-in account', async () => {
    const result = service.load();
    http.expectOne('/api/account').flush({
      login: 'anna',
      name: 'Anna',
      email: null,
      authorities: ['ROLE_USER'],
      appVersion: '0.0.1',
      id: 'p1',
      language: 'de',
      timeZone: 'Europe/Berlin',
    });
    await expect(result).resolves.toMatchObject({ login: 'anna' });
    expect(service.authenticated()).toBe(true);
  });

  it('sets the time zone of the device once when the profile has none', async () => {
    const result = service.load();
    http.expectOne('/api/account').flush({
      id: 'p1',
      login: 'anna',
      name: 'Anna',
      email: null,
      language: 'de',
      timeZone: null,
      authorities: ['ROLE_USER'],
      appVersion: null,
    });
    await result;
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const update = http.expectOne('/api/account/time-zone');
    expect(update.request.method).toBe('PUT');
    expect(update.request.body).toEqual({ timeZone: zone });
    update.flush({ ...service.account(), timeZone: zone });
    expect(service.account()?.timeZone).toBe(zone);
  });

  it('adopts a new device time zone after a journey with a notice, but keeps a manual choice', async () => {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const account = {
      id: 'p1',
      login: 'anna',
      name: 'Anna',
      email: null,
      language: 'de',
      timeZone: 'Asia/Tokyo',
      authorities: ['ROLE_USER'],
      appVersion: null,
    };
    // Gerät war zuletzt in derselben Zone: eine von Hand gewählte Zone bleibt
    localStorage.setItem(DEVICE_TIME_ZONE_KEY, zone);
    const first = service.load();
    http.expectOne('/api/account').flush(account);
    await first;
    http.expectNone('/api/account/time-zone');
    expect(service.timeZoneAdopted()).toBeNull();

    // Gerät meldet eine andere Zone als beim letzten Start: übernehmen
    localStorage.setItem(DEVICE_TIME_ZONE_KEY, 'Pacific/Fiji');
    const second = service.load();
    http.expectOne('/api/account').flush(account);
    await second;
    const update = http.expectOne('/api/account/time-zone');
    expect(update.request.body).toEqual({ timeZone: zone });
    update.flush({ ...account, timeZone: zone });
    expect(service.timeZoneAdopted()).toBe(zone);
    expect(localStorage.getItem(DEVICE_TIME_ZONE_KEY)).toBe(zone);
    localStorage.removeItem(DEVICE_TIME_ZONE_KEY);
  });

  it('changes the time zone by hand', async () => {
    const result = service.changeTimeZone('America/New_York');
    const update = http.expectOne('/api/account/time-zone');
    expect(update.request.method).toBe('PUT');
    update.flush({ id: 'p1', timeZone: 'America/New_York' });
    await result;
    expect(service.account()?.timeZone).toBe('America/New_York');
  });

  it('treats 401 as signed out', async () => {
    const result = service.load();
    http.expectOne('/api/account').flush(null, { status: 401, statusText: 'Unauthorized' });
    await expect(result).resolves.toBeNull();
    expect(service.authenticated()).toBe(false);
  });
});

describe('AccountService.logout', () => {
  afterEach(() => {
    document.cookie = 'XSRF-TOKEN=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/';
    vi.restoreAllMocks();
  });

  it('posts a form with the masked CSRF token', () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    document.cookie = 'XSRF-TOKEN=abc-123; path=/';
    const submit = vi
      .spyOn(HTMLFormElement.prototype, 'submit')
      .mockImplementation(() => undefined);

    TestBed.inject(AccountService).logout();

    const form = submit.mock.contexts[0] as HTMLFormElement;
    expect(form.method).toBe('post');
    expect(new URL(form.action).pathname).toBe('/logout');
    const field = form.querySelector<HTMLInputElement>('input[name="_csrf"]');
    expect(field?.type).toBe('hidden');
    expect(field?.value).not.toBe('abc-123');
    expect(field?.value.length).toBeGreaterThan(0);
  });
});
