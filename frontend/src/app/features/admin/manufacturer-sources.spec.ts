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
import {
  activationMissing,
  fileProblem,
  formatColumnMapping,
  parseColumnMapping,
  sourceStatus,
} from './manufacturer-sources';
import type { ManufacturerSource, RunDetail, SyncRun } from './manufacturer-sources-api';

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
  openReviews: 0,
  running: false,
  endedAt: null,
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
    columns: [
      { column: 'model_name', fileColumn: 'Bezeichnung', samples: ['Beinpresse BW 400'] },
      { column: 'article_number', fileColumn: null, samples: [] },
    ],
    unmapped: ['Farbe'],
    samples: { created: ['Beinpresse BW 400'], updated: ['Latzug BW 200'] },
    rowErrors: [{ row: 7, reason: 'formula' }],
    gyms: 3,
    equipment: 5,
  },
};

const DETAIL: RunDetail = {
  run: { ...TRIAL, id: 'r2', trial: false, trigger: 'manual', status: 'success', errors: 0 },
  changes: [
    {
      kind: 'updated',
      modelId: 'm1',
      name: 'Latzug BW 200',
      before: { weightMax: '120' },
      after: { weightMax: '150' },
      equipment: 4,
    },
    {
      kind: 'discontinued',
      modelId: 'm2',
      name: 'Altgerät',
      before: { status: 'current' },
      after: { status: 'discontinued' },
      equipment: 0,
    },
  ],
  changesTruncated: false,
  reviews: [
    {
      id: 'v1',
      kind: 'unknown-type',
      status: 'open',
      modelName: 'Glute X',
      detailText: 'Hip Thrust Pro',
    },
  ],
};

describe('Herstellerquellen (#133, #134)', () => {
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

  const flushLists = (sources = [SOURCE]) => {
    backend.expectOne(BASE).flush(sources);
    backend.expectOne((r) => r.url === '/api/admin/equipment-catalog/manufacturers').flush([MAKER]);
  };

  async function open$(sources = [SOURCE]): Promise<RouterTestingHarness> {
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
      flushLists(sources);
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
    expect(screen.getByTestId('source-missing').textContent).toContain('Probelauf');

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
    await waitFor(() => flushLists([{ ...SOURCE, trialPassed: true }]));
    backend.expectOne(`${BASE}/q1/runs`).flush([TRIAL]);
    harness.detectChanges();

    const preview = await screen.findByTestId('source-preview');
    expect(preview.textContent).toContain('2 neu, 1 geändert, 0 eingestellt, 1 zur Prüfung');
    expect(preview.textContent).toContain('3 Gyms, 5 Geräte');
    expect(preview.textContent).toContain('+ Beinpresse BW 400');
    expect(preview.textContent).toContain('Zeile 7: Formel abgewiesen');
    // Spaltenvorschau mit den ersten Werten und nicht zugeordneten Spalten
    const columns = within(preview).getByTestId('source-columns');
    expect(columns.textContent).toContain('Bezeichnung');
    expect(columns.textContent).toContain('nicht gefunden');
    expect(preview.textContent).toContain('Farbe');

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

  it('zeigt den Status als Text und das Detail einer Abfrage mit Vorher und Nachher', async () => {
    const active: ManufacturerSource = {
      ...SOURCE,
      state: 'active',
      trialPassed: true,
      openReviews: 12,
      lastRunAt: '2026-12-03T02:00:00Z',
    };
    const harness = await open$([active]);
    expect((await screen.findAllByTestId('source-status'))[0].textContent).toContain(
      '12 Änderungen offen',
    );
    fireEvent.click(screen.getAllByText('Beispielwerk').find((e) => e.tagName !== 'OPTION')!);
    backend.expectOne(`${BASE}/q1/runs`).flush([DETAIL.run]);
    harness.detectChanges();
    const link = await screen.findByTestId('source-open-reviews');
    expect(link.getAttribute('href')).toBe('/admin/review?source=q1');

    fireEvent.click(await screen.findByRole('button', { name: /von Hand/ }));
    backend.expectOne(`${BASE}/q1/runs/r2`).flush(DETAIL);
    harness.detectChanges();
    const detail = await screen.findByTestId('run-detail');
    expect(detail.textContent).toContain('Latzug BW 200');
    expect(detail.textContent).toContain('Geändert');
    expect(detail.textContent).toContain('bis: 120');
    expect(detail.textContent).toContain('bis: 150');
    expect(detail.textContent).toContain('Eingestellt');
    expect(detail.textContent).toContain('Unbekannter Gerätetyp: Glute X');
    await expectNoA11yViolations(harness.routeNativeElement!);
  });

  it('beendet eine Quelle erst nach der Rückfrage mit Anzahl', async () => {
    const confirm = vi.spyOn(ConfirmService.prototype, 'confirm').mockResolvedValue(true);
    const toast = vi.spyOn(ToastService.prototype, 'show');
    const harness = await open$([{ ...SOURCE, state: 'active', trialPassed: true }]);
    fireEvent.click(screen.getAllByText('Beispielwerk').find((e) => e.tagName !== 'OPTION')!);
    backend.expectOne(`${BASE}/q1/runs`).flush([]);
    harness.detectChanges();
    fireEvent.click(await screen.findByTestId('source-end'));
    backend.expectOne(`${BASE}/q1/end-impact`).flush({ models: 8, equipment: 3 });
    await waitFor(() =>
      expect(confirm).toHaveBeenCalledWith(
        expect.objectContaining({
          message: expect.stringContaining('8 Modelle') as unknown,
          danger: true,
        }),
      ),
    );
    await waitFor(() => {
      const end = backend.expectOne({ method: 'POST', url: `${BASE}/q1/end` });
      expect(end.request.body).toEqual({ models: 8 });
      end.flush({ ...SOURCE, state: 'ended' });
    });
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Quelle beendet.'));
  });

  it('prüft Format und Größe vor dem Hochladen', async () => {
    const toast = vi.spyOn(ToastService.prototype, 'show');
    const harness = await open$();
    fireEvent.click(screen.getAllByText('Beispielwerk').find((e) => e.tagName !== 'OPTION')!);
    backend.expectOne(`${BASE}/q1/runs`).flush([]);
    harness.detectChanges();
    const file = new File(['%PDF'], 'liste.pdf', { type: 'application/pdf' });
    fireEvent.change(await screen.findByTestId('source-file'), { target: { files: [file] } });
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Nur CSV- oder Excel-Dateien (xlsx).'));
    backend.expectNone(`${BASE}/q1/files`);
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

describe('Regeln der Herstellerquellen (#134)', () => {
  it('fasst den Status einer Quelle zusammen', () => {
    const active = { ...SOURCE, state: 'active' as const };
    expect(sourceStatus(active)).toEqual({ key: 'admin.sources.status.current', tone: 'up' });
    expect(sourceStatus({ ...active, openReviews: 3 }).key).toBe('admin.sources.status.open');
    expect(sourceStatus({ ...active, lastResult: 'failed' }).tone).toBe('down');
    expect(sourceStatus({ ...active, state: 'paused' }).key).toBe('admin.sources.state.paused');
    expect(sourceStatus({ ...active, running: true }).key).toBe('admin.sources.status.running');
    expect(sourceStatus({ ...SOURCE, state: 'ended' }).tone).toBe('off');
  });

  it('erklärt, was zum Aktivieren fehlt', () => {
    expect(activationMissing({ ...SOURCE, licenseRef: 'docs/hersteller/quellen.md#' })).toEqual([
      'admin.sources.missing.license',
      'admin.sources.missing.trial',
    ]);
    expect(activationMissing({ ...SOURCE, trialPassed: true, targetAllowed: false })).toEqual([
      'admin.sources.missing.target',
    ]);
    expect(activationMissing({ ...SOURCE, trialPassed: true })).toEqual([]);
  });

  it('lässt nur CSV und xlsx bis 10 MB zu', () => {
    expect(fileProblem({ name: 'liste.CSV', size: 10 })).toBeNull();
    expect(fileProblem({ name: 'liste.xlsx', size: 10 })).toBeNull();
    expect(fileProblem({ name: 'liste.xls', size: 10 })).toBe('admin.sources.fileFormat');
    expect(fileProblem({ name: 'liste.csv', size: 0 })).toBe('admin.sources.reason.empty');
    expect(fileProblem({ name: 'liste.csv', size: 11 * 1024 * 1024 })).toBe(
      'admin.sources.reason.too-large',
    );
  });
});

describe('Spaltenzuordnung', () => {
  it('liest und schreibt eine Zeile je Spalte', () => {
    const mapping = parseColumnMapping(' model_name = Bezeichnung \n\nweight_min=Von\nfoo = bar');
    expect(mapping).toEqual({ model_name: 'Bezeichnung', weight_min: 'Von' });
    expect(formatColumnMapping(mapping)).toBe('model_name = Bezeichnung\nweight_min = Von');
  });
});
