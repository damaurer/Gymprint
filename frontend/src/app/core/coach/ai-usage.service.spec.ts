import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { ConnectivityService } from '../offline/connectivity.service';
import { LocalStore } from '../offline/local-store.service';
import type { AiUsageOverview } from './ai-usage';
import { AiUsageService } from './ai-usage.service';

const OVERVIEW = { currency: 'USD', month: '2026-12' } as AiUsageOverview;

describe('AiUsageService', () => {
  const online = signal(true);
  let cache: Map<string, unknown>;

  beforeEach(() => {
    online.set(true);
    cache = new Map();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ConnectivityService, useValue: { online } },
        {
          provide: LocalStore,
          useValue: {
            cache: (key: string, value: unknown) => Promise.resolve(void cache.set(key, value)),
            cached: (key: string) => Promise.resolve(cache.get(key)),
          },
        },
      ],
    });
  });

  it('loads online and keeps the state for offline use (#254)', async () => {
    const service = TestBed.inject(AiUsageService);
    const backend = TestBed.inject(HttpTestingController);

    const loading = service.load();
    backend.expectOne('/api/ai/usage').flush(OVERVIEW);
    expect(await loading).toEqual({ overview: OVERVIEW, stale: false });

    online.set(false);
    expect(await service.load()).toEqual({ overview: OVERVIEW, stale: true });
  });

  it('falls back to the last state on a server error, without one to null', async () => {
    const service = TestBed.inject(AiUsageService);
    const backend = TestBed.inject(HttpTestingController);

    const loading = service.load();
    backend.expectOne('/api/ai/usage').flush(null, { status: 503, statusText: 'Unavailable' });
    expect(await loading).toBeNull();
  });

  it('passes other errors on', async () => {
    const service = TestBed.inject(AiUsageService);
    const backend = TestBed.inject(HttpTestingController);

    const loading = service.load();
    backend.expectOne('/api/ai/usage').flush(null, { status: 403, statusText: 'Forbidden' });
    await expect(loading).rejects.toBeTruthy();
  });
});
