import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, waitFor } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import type { ProgramRules, ProgramRulesOverview } from './admin-api';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { routes } from './admin.routes';

const ADMIN = {
  id: 'p1',
  login: 'admin',
  name: 'Ada Admin',
  email: null,
  language: 'de',
  timeZone: 'Europe/Berlin',
  authorities: ['ROLE_ADMIN', 'ROLE_USER'],
  appVersion: null,
};

const RULES: ProgramRules = {
  nightStart: '01:00:00',
  nightEnd: '05:00:00',
  manualLimit: 10,
  validityDays: 14,
  maxExchangePercent: 34,
  acceptancePercent: 50,
  signals: {
    stagnation: true,
    exceeded_targets: true,
    low_fulfilment: true,
    often_skipped: true,
    often_replaced: true,
    low_adherence: true,
    frequent_moves: true,
    long_unchanged: true,
    low_rating: true,
  },
  thresholds: {
    stagnatingExercises: 2,
    exceedingExercises: 2,
    exceedSessions: 2,
    exceedReps: 3,
    minAdherencePercent: 60,
    adherenceWeeks: 2,
    minFulfilmentPercent: 70,
    replacedTimes: 3,
    moves: 3,
    unchangedWeeks: 8,
    maxRating: 2,
  },
};

const OVERVIEW: ProgramRulesOverview = {
  version: 0,
  rules: RULES,
  defaults: RULES,
  history: [
    {
      id: 'a1',
      at: '2026-11-27T10:00:00Z',
      actorId: 'p1',
      action: 'program.rules.change',
      targetType: 'program_rules',
      targetId: '00000000-0000-0000-0000-0000000000b1',
      detail: 'manualLimit,signals.stagnation',
    },
  ],
};

describe('Planaktualisierung (#110)', () => {
  let backend: HttpTestingController;

  beforeEach(() => {
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: Number(/min-width: (\d+)px/.exec(query)?.[1] ?? Infinity) <= 1280,
      media: query,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
    vi.spyOn(AccountService.prototype, 'ensureLoaded').mockResolvedValue(ADMIN);
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'admin', children: routes },
          { path: '', children: [] },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTestTranslations(),
      ],
    });
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  const flushI18n = () => {
    for (const area of ['admin', 'program'])
      for (const lang of ['de', 'en'])
        backend.match(`/i18n/${area}/${lang}.json`).forEach((r) => r.flush({}));
  };

  async function open$(): Promise<RouterTestingHarness> {
    const harness = RouterTestingHarness.create();
    await waitFor(() => {
      flushI18n();
      expect(backend.match('/i18n/admin/de.json')).toHaveLength(0);
    });
    const ready = await harness;
    const navigation = ready.navigateByUrl('/admin/plan-update').catch(() => undefined);
    await waitFor(() => {
      flushI18n();
      backend.expectOne('/api/admin/overview').flush({
        areas: [{ key: 'program', openItems: 0 }],
        openItems: 0,
        keycloakConsoleUrl: null,
      });
    });
    await waitFor(() => {
      flushI18n();
      backend.expectOne('/api/admin/program-rules').flush(OVERVIEW);
    });
    await navigation;
    ready.detectChanges();
    return ready;
  }

  it('zeigt Regeln mit Grenzen und Protokoll und speichert Änderungen', async () => {
    const toast = vi.spyOn(ToastService.prototype, 'show');
    const harness = await open$();
    expect(
      await screen.findByRole('heading', { level: 2, name: 'Planaktualisierung' }),
    ).toBeTruthy();
    const limit = screen.getByTestId<HTMLInputElement>('plan-update-manualLimit');
    expect(limit.value).toBe('10');
    expect(screen.getByText(/Erlaubt 1 bis 50, Standard 10/)).toBeTruthy();
    expect(screen.getByTestId<HTMLInputElement>('plan-update-night-start').value).toBe('01:00');
    expect(screen.getByTestId('plan-update-log').textContent).toContain(
      'Geändert: Manuelle Anforderungen pro Tag, Stagnation bei mehreren Übungen',
    );
    await expectNoA11yViolations(harness.routeNativeElement!);

    fireEvent.input(limit, { target: { value: '5' } });
    fireEvent.click(screen.getByRole('switch', { name: 'Lange unverändert' }));
    harness.detectChanges();
    fireEvent.click(screen.getByTestId('plan-update-save'));

    const request = backend.expectOne({ method: 'PUT', url: '/api/admin/program-rules' });
    const body = request.request.body as { version: number; rules: ProgramRules };
    expect(body.version).toBe(0);
    expect(body.rules.manualLimit).toBe(5);
    expect(body.rules.signals['long_unchanged']).toBe(false);
    expect(body.rules.nightStart).toBe('01:00');
    request.flush({
      ...OVERVIEW,
      version: 1,
      rules: { ...body.rules },
    });
    await waitFor(() =>
      expect(toast).toHaveBeenCalledWith('Gespeichert. Gilt ab dem nächsten Lauf.'),
    );
  });

  it('markiert das Feld, das der Server ablehnt', async () => {
    const harness = await open$();
    const validity = await screen.findByTestId<HTMLInputElement>('plan-update-validityDays');
    fireEvent.input(validity, { target: { value: '90' } });
    harness.detectChanges();
    fireEvent.click(screen.getByTestId('plan-update-save'));
    backend
      .expectOne({ method: 'PUT', url: '/api/admin/program-rules' })
      .flush(
        { errorKey: 'error.program.rulesInvalid', field: 'validityDays' },
        { status: 400, statusText: 'Bad Request' },
      );
    await waitFor(() => expect(screen.getByText('Wert außerhalb der Grenzen')).toBeTruthy());
  });
});
