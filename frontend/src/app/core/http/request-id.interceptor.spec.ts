import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';

import { REQUEST_ID_HEADER, requestIdInterceptor } from './request-id.interceptor';

describe('requestIdInterceptor', () => {
  let http: HttpClient;
  let backend: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([requestIdInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    http = TestBed.inject(HttpClient);
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  it('sends a fresh id with every request to the own server', async () => {
    const first = firstValueFrom(http.get('/api/plans'));
    const one = backend.expectOne('/api/plans');
    one.flush([]);
    await first;
    const second = firstValueFrom(http.post('/api/sync/push', {}));
    const two = backend.expectOne('/api/sync/push');
    two.flush({});
    await second;

    const a = one.request.headers.get(REQUEST_ID_HEADER);
    const b = two.request.headers.get(REQUEST_ID_HEADER);
    expect(a).toMatch(/^[A-Za-z0-9-]{8,64}$/);
    expect(b).toMatch(/^[A-Za-z0-9-]{8,64}$/);
    expect(a).not.toBe(b);
  });

  it('leaves other addresses and existing ids alone', async () => {
    const other = firstValueFrom(http.get('/i18n/de.json'));
    const i18n = backend.expectOne('/i18n/de.json');
    i18n.flush({});
    await other;
    expect(i18n.request.headers.has(REQUEST_ID_HEADER)).toBe(false);

    const own = firstValueFrom(
      http.get('/api/account', { headers: { [REQUEST_ID_HEADER]: 'given-id-123' } }),
    );
    const account = backend.expectOne('/api/account');
    account.flush({});
    await own;
    expect(account.request.headers.get(REQUEST_ID_HEADER)).toBe('given-id-123');
  });
});
