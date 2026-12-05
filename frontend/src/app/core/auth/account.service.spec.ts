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
    });
    await expect(result).resolves.toMatchObject({ login: 'anna' });
    expect(service.authenticated()).toBe(true);
  });

  it('treats 401 as signed out', async () => {
    const result = service.load();
    http.expectOne('/api/account').flush(null, { status: 401, statusText: 'Unauthorized' });
    await expect(result).resolves.toBeNull();
    expect(service.authenticated()).toBe(false);
  });
});
