import { TestBed } from '@angular/core/testing';
import {
  ActivatedRouteSnapshot,
  Router,
  RouterStateSnapshot,
  UrlTree,
  provideRouter,
} from '@angular/router';

import type { RivalStatus } from './rival';
import { rivalActiveGuard, rivalConsentGuard } from './rival.guard';
import { RivalService } from './rival.service';

describe('rival guards', () => {
  let current: RivalStatus = 'none';

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        { provide: RivalService, useValue: { currentStatus: () => Promise.resolve(current) } },
      ],
    });
  });

  function run(guard: typeof rivalConsentGuard, status: RivalStatus, url = '/rivals') {
    current = status;
    return TestBed.runInInjectionContext(() =>
      guard({} as ActivatedRouteSnapshot, { url } as RouterStateSnapshot),
    ) as Promise<boolean | UrlTree>;
  }

  function target(result: boolean | UrlTree): string {
    return result instanceof UrlTree ? TestBed.inject(Router).serializeUrl(result) : String(result);
  }

  it('lets consented persons in, paused ones too', async () => {
    expect(await run(rivalConsentGuard, 'active')).toBe(true);
    expect(await run(rivalConsentGuard, 'paused')).toBe(true);
  });

  it('sends everyone else to the consent, remembering connect', async () => {
    expect(target(await run(rivalConsentGuard, 'none'))).toBe('/rivals/consent');
    expect(target(await run(rivalConsentGuard, 'outdated', '/rivals/connect'))).toBe(
      '/rivals/consent?next=connect',
    );
    expect(target(await run(rivalConsentGuard, 'excluded'))).toBe('/rivals/consent');
  });

  it('opens connecting only while the mode is on', async () => {
    expect(await run(rivalActiveGuard, 'active')).toBe(true);
    expect(target(await run(rivalActiveGuard, 'paused'))).toBe('/settings/rivals');
  });
});
