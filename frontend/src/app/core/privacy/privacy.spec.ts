import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Route, Router, UrlTree, provideRouter } from '@angular/router';
import { firstValueFrom } from 'rxjs';

import { consentGuard } from './consent.guard';
import { consentInterceptor } from './consent.interceptor';
import { ConsentStatus, PrivacyNotice } from './privacy';
import { PrivacyService } from './privacy.service';

const notice: PrivacyNotice = {
  noticeVersion: 2,
  textDe: '# Datenschutzhinweise',
  textEn: '# Privacy notice',
  validFrom: '2026-11-20T08:00:00Z',
};
const accepted: ConsentStatus = {
  currentVersion: 2,
  acceptedVersion: 2,
  acceptedAt: '2026-11-21T08:00:00Z',
  required: false,
};
const required: ConsentStatus = { ...accepted, acceptedVersion: 1, required: true };

describe('privacy', () => {
  let backend: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(withInterceptors([consentInterceptor])),
        provideHttpClientTesting(),
      ],
    });
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => backend.verify());

  const runGuard = () =>
    TestBed.runInInjectionContext(
      () => consentGuard({} as Route, [], {} as never) as Promise<boolean | UrlTree>,
    );
  const url = (result: boolean | UrlTree) =>
    result instanceof UrlTree ? TestBed.inject(Router).serializeUrl(result) : result;

  describe('consentGuard', () => {
    it('lets people in who accepted the current version', async () => {
      const result = runGuard();
      backend.expectOne('/api/account/consent').flush(accepted);
      expect(await result).toBe(true);
    });

    it('sends everyone else to the consent page', async () => {
      const result = runGuard();
      backend.expectOne('/api/account/consent').flush(required);
      expect(url(await result)).toBe('/consent');
    });

    it('never blocks training while offline', async () => {
      const result = runGuard();
      backend.expectOne('/api/account/consent').error(new ProgressEvent('error'), { status: 0 });
      expect(await result).toBe(true);
    });

    it('never blocks while the server is down, e.g. during a deployment', async () => {
      const result = runGuard();
      backend
        .expectOne('/api/account/consent')
        .flush(null, { status: 502, statusText: 'Bad Gateway' });
      expect(await result).toBe(true);
    });

    it('asks only once per start, until the server asks again', async () => {
      const first = runGuard();
      backend.expectOne('/api/account/consent').flush(accepted);
      await first;
      expect(await runGuard()).toBe(true);
      // Der Server verlangt eine neue Zustimmung (403 consent-required): ab dann zur Abfrage
      TestBed.inject(PrivacyService).markRequired();
      expect(url(await runGuard())).toBe('/consent');
    });
  });

  describe('PrivacyService', () => {
    it('mirrors the notice for offline reading', async () => {
      const service = TestBed.inject(PrivacyService);
      const loaded = service.loadNotice();
      backend.expectOne('/api/public/privacy-notice').flush(notice);
      expect(await loaded).toEqual(notice);
      expect(JSON.parse(localStorage.getItem('gp.privacyNotice') ?? 'null')).toEqual(notice);

      // Neuer Start ohne Verbindung: der Spiegel bleibt lesbar
      TestBed.resetTestingModule();
      TestBed.configureTestingModule({
        providers: [provideHttpClient(), provideHttpClientTesting()],
      });
      backend = TestBed.inject(HttpTestingController);
      const offline = TestBed.inject(PrivacyService);
      expect(offline.notice()).toEqual(notice);
      const fallback = offline.loadNotice();
      backend
        .expectOne('/api/public/privacy-notice')
        .error(new ProgressEvent('error'), { status: 0 });
      expect(await fallback).toEqual(notice);
    });

    it('reloads notice and status when the accepted version was outdated', async () => {
      const service = TestBed.inject(PrivacyService);
      const accept = service.accept(1);
      const post = backend.expectOne('/api/account/consent');
      expect(post.request.method).toBe('POST');
      expect(post.request.body).toEqual({ noticeVersion: 1 });
      post.flush(
        { errorKey: 'error.privacy.consentOutdated' },
        { status: 409, statusText: 'Conflict' },
      );
      await Promise.resolve();
      await Promise.resolve();
      backend.expectOne('/api/public/privacy-notice').flush(notice);
      backend.expectOne({ method: 'GET', url: '/api/account/consent' }).flush(required);
      await expect(accept).rejects.toMatchObject({ status: 409 });
      expect(service.notice()?.noticeVersion).toBe(2);
      expect(service.status()?.required).toBe(true);
    });
  });

  describe('consentInterceptor', () => {
    it('leads to the consent page when the server asks for consent', async () => {
      const router = TestBed.inject(Router);
      const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
      const request = firstValueFrom(TestBed.inject(HttpClient).get('/api/plans'));
      backend
        .expectOne('/api/plans')
        .flush(
          { type: '/problems/consent-required', errorKey: 'error.privacy.consentRequired' },
          { status: 403, statusText: 'Forbidden' },
        );
      await expect(request).rejects.toMatchObject({ status: 403 });
      expect(navigate).toHaveBeenCalledWith(['/consent'], expect.anything());
      expect(TestBed.inject(PrivacyService).status()?.required).toBe(true);
    });

    it('waits for a running navigation, so the target after sign-in is not lost', async () => {
      // Nach der Anmeldung: Der Start auf „/“ leitet zum geteilten Plan weiter, während eine Anfrage 403 bekommt
      let release!: () => void;
      const gate = new Promise<boolean>((resolve) => (release = () => resolve(true)));
      const router = TestBed.inject(Router);
      router.resetConfig([
        { path: 'share/:token', canMatch: [() => gate], children: [] },
        { path: 'consent', children: [] },
      ]);
      const navigation = router.navigateByUrl('/share/abc');
      await Promise.resolve();
      expect(router.currentNavigation()).not.toBeNull();
      const navigate = vi.spyOn(router, 'navigate');
      const request = firstValueFrom(TestBed.inject(HttpClient).get('/api/push/vapid-public-key'));
      backend
        .expectOne('/api/push/vapid-public-key')
        .flush(
          { type: '/problems/consent-required', errorKey: 'error.privacy.consentRequired' },
          { status: 403, statusText: 'Forbidden' },
        );
      await expect(request).rejects.toMatchObject({ status: 403 });
      expect(navigate).not.toHaveBeenCalled();
      release();
      expect(await navigation).toBe(true);
      await vi.waitFor(() =>
        expect(navigate).toHaveBeenCalledWith(['/consent'], {
          queryParams: { returnUrl: '/share/abc' },
        }),
      );
    });

    it('never interrupts an active workout', async () => {
      const router = TestBed.inject(Router);
      vi.spyOn(router, 'url', 'get').mockReturnValue('/workout');
      const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
      const request = firstValueFrom(TestBed.inject(HttpClient).post('/api/sync/push', {}));
      backend
        .expectOne('/api/sync/push')
        .flush(
          { type: '/problems/consent-required', errorKey: 'error.privacy.consentRequired' },
          { status: 403, statusText: 'Forbidden' },
        );
      await expect(request).rejects.toMatchObject({ status: 403 });
      expect(navigate).not.toHaveBeenCalled();
      // Gefragt wird beim Verlassen des Trainings: Der Guard des Rahmens sieht den neuen Stand
      expect(TestBed.inject(PrivacyService).status()?.required).toBe(true);
    });

    it('ignores other 403 responses', async () => {
      const navigate = vi.spyOn(TestBed.inject(Router), 'navigate');
      const request = firstValueFrom(TestBed.inject(HttpClient).get('/api/admin/overview'));
      backend
        .expectOne('/api/admin/overview')
        .flush({ type: '/problems/forbidden' }, { status: 403, statusText: 'Forbidden' });
      await expect(request).rejects.toMatchObject({ status: 403 });
      expect(navigate).not.toHaveBeenCalled();
    });
  });
});
