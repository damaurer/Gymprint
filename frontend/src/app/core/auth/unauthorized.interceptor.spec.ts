import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';

import { AccountService } from './account.service';
import { unauthorizedInterceptor } from './unauthorized.interceptor';

describe('unauthorizedInterceptor', () => {
  let http: HttpClient;
  let backend: HttpTestingController;
  let account: AccountService;

  beforeEach(async () => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([unauthorizedInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
    account = TestBed.inject(AccountService);
    const loaded = account.load();
    backend
      .expectOne('/api/account')
      .flush({ login: 'sportler1', name: null, email: null, authorities: [], appVersion: null });
    await loaded;
  });

  afterEach(() => backend.verify());

  it('marks the session as expired on 401 and keeps the person and local data', async () => {
    // Offline gepufferte Daten (Warteschlange, Einstellungen) liegen im Gerät
    localStorage.setItem('gp-queue', '[{"set":1}]');
    const request = firstValueFrom(http.post('/api/workouts', {}));
    backend.expectOne('/api/workouts').flush(null, { status: 401, statusText: 'Unauthorized' });
    await expect(request).rejects.toMatchObject({ status: 401 });

    expect(account.sessionExpired()).toBe(true);
    expect(account.account()?.login).toBe('sportler1');
    expect(localStorage.getItem('gp-queue')).toBe('[{"set":1}]');
  });

  it('clears the hint after signing in again', async () => {
    const request = firstValueFrom(http.get('/api/plans'));
    backend.expectOne('/api/plans').flush(null, { status: 401, statusText: 'Unauthorized' });
    await expect(request).rejects.toBeTruthy();
    expect(account.sessionExpired()).toBe(true);

    const reloaded = account.load();
    backend
      .expectOne('/api/account')
      .flush({ login: 'sportler1', name: null, email: null, authorities: [], appVersion: null });
    await reloaded;
    expect(account.sessionExpired()).toBe(false);
  });

  it('also marks the session as expired for the operations views of the administration', async () => {
    const request = firstValueFrom(http.get('/management/loggers'));
    backend
      .expectOne('/management/loggers')
      .flush(null, { status: 401, statusText: 'Unauthorized' });
    await expect(request).rejects.toBeTruthy();
    expect(account.sessionExpired()).toBe(true);
  });

  it('ignores other errors and foreign URLs', async () => {
    const offline = firstValueFrom(http.get('/api/plans'));
    backend.expectOne('/api/plans').error(new ProgressEvent('error'));
    await expect(offline).rejects.toBeTruthy();
    const foreign = firstValueFrom(http.get('/i18n/de.json'));
    backend.expectOne('/i18n/de.json').flush(null, { status: 401, statusText: 'Unauthorized' });
    await expect(foreign).rejects.toBeTruthy();
    expect(account.sessionExpired()).toBe(false);
  });

  it('shows the hint after an offline start when the session turns out to be gone', async () => {
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([unauthorizedInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
    account = TestBed.inject(AccountService);
    const offline = account.load();
    backend.expectOne('/api/account').error(new ProgressEvent('error'), { status: 0 });
    await expect(offline).rejects.toBeTruthy();

    const request = firstValueFrom(http.post('/api/sync', {}));
    backend.expectOne('/api/sync').flush(null, { status: 401, statusText: 'Unauthorized' });
    await expect(request).rejects.toBeTruthy();
    expect(account.sessionExpired()).toBe(true);
  });
});
