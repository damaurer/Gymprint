import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import type { KpiOverview } from './admin-api';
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

function days(values: readonly (number | null)[]) {
  return values.map((value, index) => ({
    day: `2026-11-${String(index + 1).padStart(2, '0')}`,
    value,
  }));
}

const KPIS: KpiOverview = {
  computedAt: '2026-11-28T09:15:00Z',
  from: '2026-11-01',
  to: '2026-11-03',
  sections: [
    {
      key: 'accounts',
      tiles: [
        { key: 'active_7d', value: 12, unit: 'count' },
        { key: 'active_30d', value: 30, unit: 'count' },
      ],
      series: [{ key: 'active_daily', unit: 'count', points: days([4, 6, 5]) }],
    },
    {
      key: 'ai',
      tiles: [
        { key: 'requests_today', value: 9, unit: 'count' },
        { key: 'error_rate_30d', value: 2.5, unit: 'percent' },
        { key: 'queue_size', value: 0, unit: 'count' },
        { key: 'first_token_7d', value: null, unit: 'milliseconds' },
        { key: 'quota_rejections_30d', value: 1, unit: 'count' },
      ],
      series: [
        { key: 'requests', unit: 'count', points: days([3, 0, 9]) },
        { key: 'error_rate', unit: 'percent', points: days([0, null, 10]) },
      ],
    },
    {
      key: 'push',
      tiles: [
        { key: 'delivery_rate_30d', value: 97.5, unit: 'percent' },
        { key: 'deliveries_30d', value: 40, unit: 'count' },
      ],
      series: [{ key: 'delivery_rate', unit: 'percent', points: days([100, 95, null]) }],
    },
  ],
};

describe('Kennzahlen (#103)', () => {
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

  async function open$(): Promise<RouterTestingHarness> {
    const flushI18n = () => {
      backend.match('/i18n/admin/de.json').forEach((r) => r.flush({}));
      backend.match('/i18n/admin/en.json').forEach((r) => r.flush({}));
    };
    const harness = RouterTestingHarness.create();
    await waitFor(() => {
      flushI18n();
      expect(backend.match('/i18n/admin/de.json')).toHaveLength(0);
    });
    const ready = await harness;
    const navigation = ready.navigateByUrl('/admin/kpis').catch(() => undefined);
    await waitFor(() => {
      flushI18n();
      backend
        .expectOne('/api/admin/overview')
        .flush({ areas: [{ key: 'kpis', openItems: 0 }], openItems: 0, keycloakConsoleUrl: null });
    });
    await navigation;
    await waitFor(() => backend.expectOne('/api/admin/kpis').flush(KPIS));
    ready.detectChanges();
    return ready;
  }

  it('shows tiles per section and the history of the chosen figure', async () => {
    const harness = await open$();
    expect(await screen.findByRole('heading', { level: 2, name: 'Kennzahlen' })).toBeTruthy();
    const accounts = screen.getByRole('region', { name: 'Konten' });
    expect(within(accounts).getByText('Aktiv in 7 Tagen')).toBeTruthy();
    expect(within(accounts).getByText('12')).toBeTruthy();
    const ai = screen.getByRole('region', { name: 'KI-Trainer' });
    expect(within(ai).getByText('2,5 %')).toBeTruthy();
    // Ohne Werte ein Strich statt 0
    expect(within(ai).getByText('–')).toBeTruthy();
    const push = screen.getByRole('region', { name: 'Push-Benachrichtigungen' });
    expect(within(push).getByText('97,5 %')).toBeTruthy();

    const table = screen.getByRole('table', { name: 'Verlauf über 30 Tage' });
    expect(within(table).getByText('Aktive Konten je Tag')).toBeTruthy();
    // Standard: die erste Reihe im Detailbereich
    const detail = screen.getByRole('complementary', { name: 'Details' });
    expect(within(detail).getByRole('heading', { name: 'Aktive Konten je Tag' })).toBeTruthy();

    fireEvent.click(within(table).getByRole('button', { name: /Push-Zustellquote/ }));
    harness.detectChanges();
    expect(within(detail).getByRole('heading', { name: 'Push-Zustellquote' })).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('shows the page in the navigation only when the server reports the area', async () => {
    await open$();
    expect(screen.getByRole('link', { name: 'Kennzahlen' }).getAttribute('href')).toBe(
      '/admin/kpis',
    );
  });
});
