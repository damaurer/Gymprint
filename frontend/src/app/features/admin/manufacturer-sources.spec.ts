import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { routes } from './admin.routes';
import type { Manufacturer } from './device-catalog-api';
import { formatColumnMapping, parseColumnMapping } from './manufacturer-sources';
import type { ManufacturerSource, SourceReview, SyncRun } from './manufacturer-sources-api';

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

const BASE = '/api/admin/manufacturer-sources';

const MAKER: Manufacturer = {
  id: 'f1',
  version: 0,
  slug: 'mf-beispielwerk',
  name: 'Beispielwerk',
  country: 'DE',
  website: null,
  wikidataId: null,
  source: 'manuell',
  aliases: [],
  active: true,
};

const SOURCE: ManufacturerSource = {
  id: 'q1',
  version: 1,
  manufacturerId: 'f1',
  manufacturerName: 'Beispielwerk',
  kind: 'file',
  address: null,
  credentialRef: null,
  intervalDays: 7,
  licenseRef: 'docs/hersteller/quellen.md#beispielwerk',
  attribution: 'Gerätedaten: Beispielwerk GmbH',
  columnMapping: { model_name: 'Bezeichnung' },
  state: 'inactive',
  lastRunAt: null,
  lastResult: null,
  nextRunAt: null,
  consecutiveFailures: 0,
  pausedAt: null,
  pendingDataAsOf: null,
  pendingUploadedAt: null,
  trialPassed: false,
  targetAllowed: true,
};

const TRIAL: SyncRun = {
  id: 'r1',
  sourceId: 'q1',
  startedAt: '2026-12-03T08:00:00Z',
  finishedAt: '2026-12-03T08:00:01Z',
  dataAsOf: '2026-11-30',
  status: 'partial',
  trigger: 'upload',
  trial: true,
  created: 2,
  updated: 1,
  discontinued: 0,
  review: 1,
  errors: 1,
  errorKind: null,
  preview: {
    samples: { created: ['Beinpresse BW 400'], updated: ['Latzug BW 200'] },
    rowErrors: [{ row: 7, reason: 'formula' }],
    gyms: 3,
    equipment: 5,
  },
};

const DUPLICATE: SourceReview = {
  id: 'v1',
  kind: 'manufacturer-duplicate',
  createdAt: '2026-12-03T02:30:00Z',
  modelId: 'm-member',
  modelName: 'Beispielwerk Beinpresse',
  manufacturerText: 'Beispielwerk',
  modelText: null,
  suggestedModelId: 'm-maker',
  suggestedModelName: 'Beinpresse BW 400',
  suggestedExerciseId: null,
  detailText: null,
  gyms: 2,
};

describe('Herstellerquellen (#133)', () => {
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
    vi.spyOn(ExerciseLibraryService.prototype, 'refresh').mockResolvedValue('unchanged');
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

  const flushLists = (sources = [SOURCE], reviews: SourceReview[] = [DUPLICATE]) => {
    backend.expectOne(BASE).flush(sources);
    backend.expectOne(`${BASE}/reviews`).flush(reviews);
    backend.expectOne((r) => r.url === '/api/admin/equipment-catalog/manufacturers').flush([MAKER]);
  };

  async function open$(): Promise<RouterTestingHarness> {
    const harness = RouterTestingHarness.create();
    await waitFor(() => {
      flushI18n();
      expect(backend.match('/i18n/admin/de.json')).toHaveLength(0);
    });
    const ready = await harness;
    const navigation = ready.navigateByUrl('/admin/manufacturer-sources').catch(() => undefined);
    await waitFor(() => {
      flushI18n();
      backend.expectOne('/api/admin/overview').flush({
        areas: [{ key: 'manufacturer-sources', openItems: 1 }],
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

  it('lädt eine Datei hoch und zeigt den Probelauf vor dem Aktivieren', async () => {
    const harness = await open$();
    expect(
      await screen.findByRole('heading', { level: 2, name: 'Herstellerquellen' }),
    ).toBeTruthy();
    await expectNoA11yViolations(harness.routeNativeElement!);

    fireEvent.click(screen.getAllByText('Beispielwerk').find((e) => e.tagName !== 'OPTION')!);
    backend.expectOne(`${BASE}/q1/runs`).flush([]);
    harness.detectChanges();
    const detail = await screen.findByTestId('source-detail');
    expect(
      within(detail).getByRole<HTMLButtonElement>('button', { name: 'Einschalten' }).disabled,
    ).toBe(true);

    fireEvent.input(screen.getByTestId('source-data-as-of'), { target: { value: '2026-11-30' } });
    const file = new File(['article_number;model_name\nBW-400;Beinpresse BW 400\n'], 'bw.csv', {
      type: 'text/csv',
    });
    fireEvent.change(screen.getByTestId('source-file'), { target: { files: [file] } });
    await waitFor(() => {
      const upload = backend.expectOne((r) => r.method === 'POST' && r.url === `${BASE}/q1/files`);
      expect(upload.request.params.get('dataAsOf')).toBe('2026-11-30');
      upload.flush(TRIAL);
    });
    await waitFor(() => flushLists([{ ...SOURCE, trialPassed: true }], []));
    backend.expectOne(`${BASE}/q1/runs`).flush([TRIAL]);
    harness.detectChanges();

    const preview = await screen.findByTestId('source-preview');
    expect(preview.textContent).toContain('2 neu, 1 geändert, 0 eingestellt, 1 zur Prüfung');
    expect(preview.textContent).toContain('3 Gyms, 5 Geräte');
    expect(preview.textContent).toContain('+ Beinpresse BW 400');
    expect(preview.textContent).toContain('Zeile 7: Formel abgewiesen');

    const activate = () =>
      within(screen.getByTestId('source-detail')).getByRole<HTMLButtonElement>('button', {
        name: 'Einschalten',
      });
    await waitFor(() => expect(activate().disabled).toBe(false));
    fireEvent.click(activate());
    backend
      .expectOne({ method: 'POST', url: `${BASE}/q1/activate` })
      .flush({ ...SOURCE, state: 'active', trialPassed: true });
  });

  it('führt eine Dublette erst nach der Rückfrage zusammen', async () => {
    const confirm = vi.spyOn(ConfirmService.prototype, 'confirm').mockResolvedValue(true);
    const toast = vi.spyOn(ToastService.prototype, 'show');
    await open$();
    const card = await screen.findByTestId('source-review-v1');
    expect(card.textContent).toContain('Beinpresse BW 400');
    fireEvent.click(within(card).getByRole('button', { name: 'Zusammenführen' }));
    await waitFor(() =>
      expect(confirm).toHaveBeenCalledWith(
        expect.objectContaining({ title: 'Datensätze zusammenführen?' }),
      ),
    );
    await waitFor(() => {
      const approve = backend.expectOne({ method: 'POST', url: `${BASE}/reviews/v1/approve` });
      expect(approve.request.body).toEqual({ exerciseId: null });
      approve.flush(null);
    });
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Freigegeben.'));
  });

  it('legt eine Quelle mit Spaltenzuordnung an', async () => {
    await open$();
    fireEvent.change(await screen.findByTestId('source-manufacturer'), {
      target: { value: 'f1' },
    });
    fireEvent.input(screen.getByTestId('new-license'), {
      target: { value: 'docs/hersteller/quellen.md#beispielwerk' },
    });
    fireEvent.input(screen.getByTestId('new-mapping'), {
      target: { value: 'model_name = Bezeichnung\nunbekannt = X' },
    });
    await waitFor(() =>
      expect(screen.getByTestId<HTMLButtonElement>('source-create').disabled).toBe(false),
    );
    fireEvent.click(screen.getByTestId('source-create'));
    const create = backend.expectOne({ method: 'POST', url: BASE });
    expect(create.request.body).toEqual(
      expect.objectContaining({
        manufacturerId: 'f1',
        kind: 'file',
        licenseRef: 'docs/hersteller/quellen.md#beispielwerk',
        columnMapping: { model_name: 'Bezeichnung' },
      }),
    );
    create.flush(SOURCE);
  });
});

describe('Spaltenzuordnung', () => {
  it('liest und schreibt eine Zeile je Spalte', () => {
    const mapping = parseColumnMapping(' model_name = Bezeichnung \n\nweight_min=Von\nfoo = bar');
    expect(mapping).toEqual({ model_name: 'Bezeichnung', weight_min: 'Von' });
    expect(formatColumnMapping(mapping)).toBe('model_name = Bezeichnung\nweight_min = Von');
  });
});
