import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { AccountService } from './account.service';

describe('AccountService', () => {
  let service: AccountService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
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
