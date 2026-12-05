import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Route, Router, UrlTree } from '@angular/router';

import { LOGIN_RETURN_KEY } from './account.service';
import { adminGuard, guestGuard, signedInGuard } from './auth.guard';

describe('auth guards', () => {
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  const run = (guard: typeof signedInGuard) =>
    TestBed.runInInjectionContext(
      () => guard({} as Route, [], {} as never) as Promise<boolean | UrlTree>,
    );
  const person = {
    login: 'sportler1',
    name: null,
    email: null,
    authorities: ['ROLE_USER'],
    appVersion: null,
    id: 'p1',
    language: 'de',
    timeZone: 'Europe/Berlin',
  };
  const url = (result: boolean | UrlTree) =>
    result instanceof UrlTree ? TestBed.inject(Router).serializeUrl(result) : result;

  it('lets signed-in people into the app', async () => {
    const result = run(signedInGuard);
    backend.expectOne('/api/account').flush(person);
    expect(await result).toBe(true);
  });

  it('returns to the page from before the sign-in once, e.g. a shared plan (#62)', async () => {
    sessionStorage.setItem(LOGIN_RETURN_KEY, '/share/abcdefghijklmnopqrstuv');
    const first = run(signedInGuard);
    backend.expectOne('/api/account').flush(person);
    expect(url(await first)).toBe('/share/abcdefghijklmnopqrstuv');
    expect(sessionStorage.getItem(LOGIN_RETURN_KEY)).toBeNull();
    expect(await run(signedInGuard)).toBe(true);
  });

  it('never returns to a foreign address after the sign-in', async () => {
    sessionStorage.setItem(LOGIN_RETURN_KEY, '//evil.example/share/x');
    const result = run(signedInGuard);
    backend.expectOne('/api/account').flush(person);
    expect(await result).toBe(true);
    expect(sessionStorage.getItem(LOGIN_RETURN_KEY)).toBeNull();
  });

  it('sends everyone else to the welcome page', async () => {
    const result = run(signedInGuard);
    backend.expectOne('/api/account').flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(url(await result)).toBe('/welcome');
  });

  it('keeps the app usable offline', async () => {
    const result = run(signedInGuard);
    backend.expectOne('/api/account').error(new ProgressEvent('error'), { status: 0 });
    expect(await result).toBe(true);
  });

  it('keeps the app usable while the server is down (5xx)', async () => {
    const result = run(signedInGuard);
    backend.expectOne('/api/account').flush(null, { status: 502, statusText: 'Bad Gateway' });
    expect(await result).toBe(true);
  });

  it('skips the welcome page when signed in', async () => {
    const result = run(guestGuard);
    backend.expectOne('/api/account').flush(person);
    expect(url(await result)).toBe('/');
  });

  it('shows the welcome page without a session', async () => {
    const result = run(guestGuard);
    backend.expectOne('/api/account').flush(null, { status: 401, statusText: 'Unauthorized' });
    expect(await result).toBe(true);
  });

  it('lets only admins into the administration', async () => {
    const admin = run(adminGuard);
    backend
      .expectOne('/api/account')
      .flush({ ...person, authorities: ['ROLE_ADMIN', 'ROLE_USER'] });
    expect(await admin).toBe(true);
  });

  it('sends members from the administration to the dashboard', async () => {
    const member = run(adminGuard);
    backend.expectOne('/api/account').flush(person);
    expect(url(await member)).toBe('/');
  });
});
