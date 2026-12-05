import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { routes } from './admin.routes';
import type {
  AdminDeviceType,
  CatalogImport,
  CatalogSuggestion,
  Manufacturer,
} from './device-catalog-api';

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

const BASE = '/api/admin/equipment-catalog';

const LEG_PRESS: AdminDeviceType = {
  type: {
    id: 'eq-leg-press-45',
    kindId: 'eq-machine',
    nameDe: '45°-Beinpresse',
    nameEn: '45° leg press',
    libraryEquipment: ['machine'],
    weightKind: 'plates',
    weightMin: 0,
    weightMax: 400,
    weightStep: 2.5,
    adjustments: [],
    synonyms: ['Leg Press'],
  },
  version: 0,
  position: 1,
  active: true,
  curatedAt: null,
  required: 3,
  optional: 0,
  models: 2,
};

const SUGGESTION: CatalogSuggestion = {
  id: 's1',
  kind: 'unknown-type',
  createdAt: '2026-12-03T02:30:00Z',
  modelId: 'm1',
  modelName: 'Beinpresse Studio',
  modelText: null,
  manufacturerText: 'gym80',
  kindId: 'eq-machine',
  suggestedDeviceTypeId: 'eq-leg-press-45',
  suggestedManufacturerId: null,
  gyms: 4,
};

const MAKER: Manufacturer = {
  id: 'f1',
  version: 0,
  slug: 'mf-gym80',
  name: 'gym80',
  country: 'DE',
  website: null,
  wikidataId: null,
  source: 'manuell',
  aliases: [],
  active: true,
};

const PREVIEW: CatalogImport = {
  id: 'i1',
  kind: 'device-types',
  status: 'previewed',
  dataVersion: '2026.12.2',
  currentVersion: '2026.12.1',
  previewedAt: '2026-12-03T08:00:00Z',
  executedAt: null,
  preview: {
    counts: {
      created: 1,
      updated: 0,
      removed: 0,
      unchanged: 134,
      kept: 0,
      skipped: 0,
      assigned: 0,
      review: 0,
      gyms: 0,
    },
    gyms: 0,
    athletes: 0,
    created: ['eq-new'],
    updated: [],
    removed: [],
  },
  result: null,
};

describe('Gerätetypen und Hersteller (#132)', () => {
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
    for (const area of ['admin', 'exercises', 'gyms'])
      for (const lang of ['de', 'en'])
        backend.match(`/i18n/${area}/${lang}.json`).forEach((r) => r.flush({}));
  };

  const flushLists = (suggestions: CatalogSuggestion[] = [SUGGESTION]) => {
    backend.expectOne(`${BASE}/device-types`).flush([LEG_PRESS]);
    backend.expectOne(`${BASE}/suggestions`).flush(suggestions);
    backend.expectOne((r) => r.url === `${BASE}/manufacturers`).flush([MAKER]);
    backend.expectOne(`${BASE}/imports`).flush([]);
  };

  async function open$(): Promise<RouterTestingHarness> {
    const harness = RouterTestingHarness.create();
    await waitFor(() => {
      flushI18n();
      expect(backend.match('/i18n/admin/de.json')).toHaveLength(0);
    });
    const ready = await harness;
    const navigation = ready.navigateByUrl('/admin/device-catalog').catch(() => undefined);
    await waitFor(() => {
      flushI18n();
      backend.expectOne('/api/admin/overview').flush({
        areas: [{ key: 'catalog', openItems: 1 }],
        openItems: 1,
        keycloakConsoleUrl: null,
      });
    });
    await navigation;
    await waitFor(() => {
      flushI18n();
      flushLists();
    });
    ready.detectChanges();
    return ready;
  }

  it('gibt einen vorgeschlagenen Gerätetyp frei', async () => {
    const toast = vi.spyOn(ToastService.prototype, 'show');
    const harness = await open$();
    expect(
      await screen.findByRole('heading', { level: 2, name: 'Gerätetypen und Hersteller' }),
    ).toBeTruthy();
    const card = screen.getByTestId('suggestion-s1');
    expect(within(card).getByText('Beinpresse Studio')).toBeTruthy();
    expect(screen.getByTestId<HTMLSelectElement>('suggestion-type-s1').value).toBe(
      'eq-leg-press-45',
    );
    expect(screen.getAllByText('gym80').length).toBeGreaterThan(0);
    await expectNoA11yViolations(harness.routeNativeElement!);

    fireEvent.click(within(card).getByRole('button', { name: 'Freigeben' }));
    const approve = backend.expectOne({ method: 'POST', url: `${BASE}/suggestions/s1/approve` });
    expect(approve.request.body).toEqual({ deviceTypeId: 'eq-leg-press-45', manufacturerId: null });
    approve.flush(SUGGESTION);
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Freigegeben.'));
  });

  it('zeigt vor dem Entfernen einer Übung die Wirkung', async () => {
    const confirm = vi.spyOn(ConfirmService.prototype, 'confirm').mockResolvedValue(true);
    const harness = await open$();
    await screen.findByTestId('suggestion-s1');
    fireEvent.click(
      screen.getAllByText('45°-Beinpresse').find((element) => element.tagName !== 'OPTION')!,
    );
    backend.expectOne(`${BASE}/device-types/eq-leg-press-45`).flush({
      type: LEG_PRESS,
      assignments: [{ exerciseId: 'ex-a', role: 'required', origin: 'file' }],
    });
    harness.detectChanges();
    const detail = await screen.findByTestId('device-type-detail');
    fireEvent.click(within(detail).getByRole('button', { name: 'ex-a entfernen' }));

    const impact = backend.expectOne({
      method: 'POST',
      url: `${BASE}/device-types/eq-leg-press-45/assignments/impact`,
    });
    expect(impact.request.body).toEqual({ exerciseId: 'ex-a', role: null });
    impact.flush({ gyms: 3, athletes: 7 });
    await waitFor(() =>
      expect(confirm).toHaveBeenCalledWith(
        expect.objectContaining({ message: 'Betrifft 3 Gyms und 7 Sportler.' }),
      ),
    );
    await waitFor(() =>
      backend
        .expectOne({
          method: 'DELETE',
          url: `${BASE}/device-types/eq-leg-press-45/assignments/ex-a`,
        })
        .flush({
          deviceTypeId: 'eq-leg-press-45',
          exerciseId: 'ex-a',
          role: null,
          impact: { gyms: 3, athletes: 7 },
        }),
    );
  });

  it('spielt eine Datei erst nach der Vorschau ein', async () => {
    await open$();
    const file = new File(['{"version":"2026.12.2","deviceTypes":[]}'], 'geraetetypen.json', {
      type: 'application/json',
    });
    fireEvent.change(await screen.findByTestId('catalog-file'), { target: { files: [file] } });
    await waitFor(() =>
      backend.expectOne({ method: 'POST', url: `${BASE}/imports` }).flush(PREVIEW),
    );
    await waitFor(() => flushLists([]));
    const preview = await screen.findByTestId('catalog-preview');
    expect(preview.textContent).toContain('1 neu, 0 geändert');
    expect(preview.textContent).toContain('+ eq-new');
    fireEvent.click(within(preview).getByRole('button', { name: 'Einspielen' }));
    backend
      .expectOne({ method: 'POST', url: `${BASE}/imports/i1/execute` })
      .flush({ ...PREVIEW, status: 'executed' });
  });
});
