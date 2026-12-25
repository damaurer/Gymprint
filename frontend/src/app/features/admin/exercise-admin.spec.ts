import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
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

const OVERVIEW = {
  areas: [
    { key: 'review', openItems: 1 },
    { key: 'exercises', openItems: 0 },
    { key: 'operations', openItems: 0 },
  ],
  openItems: 1,
  keycloakConsoleUrl: null,
};

function exercise(overrides: Partial<LibraryExercise>): LibraryExercise {
  return {
    id: 'e1',
    slug: 'ex-e1',
    nameDe: 'Übung',
    nameEn: 'Exercise',
    nameDeTranslated: false,
    descriptionDe: null,
    descriptionEn: null,
    aliases: [],
    category: 'pull',
    movementPattern: 'horizontal_pull',
    equipment: 'cable',
    muscleGroups: ['upper_back'],
    difficulty: null,
    defaultTrackingType: 'reps_weight',
    trackingTypes: ['reps_weight'],
    unilateral: false,
    imageUrl: null,
    active: true,
    origin: 'library',
    visibility: 'public',
    reviewStatus: 'reviewed',
    mergedIntoId: null,
    source: 'locallift',
    sourceRef: null,
    license: 'eigen',
    licenseAuthor: null,
    updatedAt: '2026-11-20T08:00:00Z',
    ...overrides,
  };
}

const PROPOSAL = exercise({
  id: 'p-1',
  nameDe: 'Kabelrudern breit',
  nameEn: 'Wide cable row',
  origin: 'member',
  reviewStatus: 'unreviewed',
});
const ROW = exercise({ id: 'row', nameDe: 'Rudern am Kabel', nameEn: 'Cable row' });
const OLD = exercise({ id: 'old', nameDe: 'Altes Rudern', nameEn: 'Old row', active: false });

function admin(e: LibraryExercise, version = 3) {
  return {
    exercise: e,
    version,
    curated: false,
    // Relativ zu heute: der Altersfilter der Prüfliste rechnet mit der echten Uhr
    proposedAt: new Date(Date.now() - 5 * 24 * 60 * 60 * 1000).toISOString(),
    memberOwned: true,
    uses: 4,
  };
}

describe('Administration der Übungsbibliothek', () => {
  let backend: HttpTestingController;
  const refresh = vi.fn().mockResolvedValue('updated');
  let toast: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: Number(/min-width: (\d+)px/.exec(query)?.[1] ?? Infinity) <= 1280,
      media: query,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
    vi.spyOn(window.history, 'back').mockImplementation(() => undefined);
    vi.spyOn(AccountService.prototype, 'ensureLoaded').mockResolvedValue(ADMIN);
    refresh.mockClear();
    toast = vi.spyOn(ToastService.prototype, 'show');
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'admin', children: routes },
          { path: '', children: [] },
        ]),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTestTranslations(),
        {
          provide: ExerciseLibraryService,
          useValue: {
            exercises: signal([PROPOSAL, ROW, OLD]),
            ownIds: () => new Set<string>(),
            refresh,
          },
        },
      ],
    });
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  async function open$(url: string): Promise<RouterTestingHarness> {
    const flushI18n = () => {
      for (const area of ['admin', 'exercises', 'gyms']) {
        backend.match(`/i18n/${area}/de.json`).forEach((r) => r.flush({}));
        backend.match(`/i18n/${area}/en.json`).forEach((r) => r.flush({}));
      }
    };
    const harness = RouterTestingHarness.create();
    await waitFor(() => {
      flushI18n();
      expect(backend.match('/i18n/admin/de.json')).toHaveLength(0);
    });
    const ready = await harness;
    const navigation = ready.navigateByUrl(url).catch(() => undefined);
    await waitFor(() => {
      flushI18n();
      backend.expectOne('/api/admin/overview').flush(OVERVIEW);
    });
    await navigation;
    flushI18n();
    return ready;
  }

  /** Prüfliste lädt Übungen und Geräte (#90) zusammen. */
  function flushReview(items: unknown[]): void {
    backend.expectOne('/api/admin/exercises/review').flush(items);
    backend.expectOne('/api/admin/equipment-models/review').flush([]);
    // Prüfliste „Beschreibungen“ (#104) lädt einmal beim Öffnen
    backend
      .match('/api/admin/exercises/descriptions')
      .forEach((r) => r.flush({ total: 0, items: [] }));
  }

  it('reviews automatic descriptions by usage: approve, edit and discard (#104)', async () => {
    const translated = exercise({
      id: 'd-1',
      nameDe: 'Kabelrudern',
      nameEn: 'Cable Row',
      descriptionDe: 'Setz dich an den Kabelzug und zieh den Griff zum Bauch.',
      descriptionEn: 'Sit at the cable station and pull the handle to your belly.',
      descriptionDeOrigin: 'translated',
      descriptionEnOrigin: 'source',
    });
    const generated = exercise({
      id: 'd-2',
      nameDe: 'Zwiebelturm-Rudern',
      nameEn: 'Onion Tower Row',
      source: 'wger',
    });
    const item1 = {
      exercise: translated,
      version: 2,
      uses: 7,
      gap: null,
      unreviewed: ['de'],
      missing: [],
    };
    const item2 = {
      exercise: generated,
      version: 1,
      uses: 0,
      gap: 'ambiguous',
      unreviewed: [],
      missing: ['de', 'en'],
    };
    const harness = await open$('/admin/review');
    await waitFor(() => {
      backend.expectOne('/api/admin/exercises/review').flush([]);
      backend.expectOne('/api/admin/equipment-models/review').flush([]);
    });
    await waitFor(() =>
      backend
        .expectOne('/api/admin/exercises/descriptions')
        .flush({ total: 2, items: [item1, item2] }),
    );
    harness.detectChanges();

    expect(await screen.findByRole('heading', { level: 3, name: /Beschreibungen/ })).toBeTruthy();
    const [first, second] = screen.getAllByTestId('description-item');
    expect(within(first).getByRole('heading', { name: 'Kabelrudern' })).toBeTruthy();
    expect(within(first).getByText(/Verwendet: 7/)).toBeTruthy();
    // Original und Übersetzung nebeneinander
    expect(within(first).getByText(/automatisch übersetzt/)).toBeTruthy();
    expect(within(first).getByText(/Sit at the cable station/)).toBeTruthy();
    expect(within(second).getByText(/Trainer war unsicher/)).toBeTruthy();
    expect(within(second).getAllByRole('button', { name: 'Text schreiben' })).toHaveLength(2);
    await expectNoA11yViolations(harness.fixture.nativeElement);

    // Freigeben
    fireEvent.click(within(first).getByRole('button', { name: 'Freigeben' }));
    const approve = await waitFor(() =>
      backend.expectOne({
        method: 'POST',
        url: '/api/admin/exercises/d-1/descriptions/de/approve',
      }),
    );
    expect(approve.request.body).toEqual({ version: 2 });
    approve.flush(admin(translated, 3));
    await waitFor(() =>
      backend
        .expectOne('/api/admin/exercises/descriptions')
        .flush({ total: 2, items: [item1, item2] }),
    );
    await waitFor(() => expect(refresh).toHaveBeenCalledWith({ force: true }));
    harness.detectChanges();

    // Bearbeiten: eigener Text, die andere Sprache als Vorlage daneben
    fireEvent.click(
      within(screen.getAllByTestId('description-item')[0]).getByRole('button', {
        name: 'Bearbeiten',
      }),
    );
    const sheet = await screen.findByRole('dialog', { name: 'Deutsche Beschreibung: Kabelrudern' });
    expect(within(sheet).getByText(/Sit at the cable station/)).toBeTruthy();
    const text = within(sheet).getByRole('textbox', { name: 'Deutscher Text' });
    fireEvent.input(text, { target: { value: '  Setz dich aufrecht an den Kabelzug.  ' } });
    fireEvent.click(within(sheet).getByRole('button', { name: 'Speichern' }));
    const edit = await waitFor(() =>
      backend.expectOne({ method: 'PUT', url: '/api/admin/exercises/d-1/descriptions/de' }),
    );
    expect(edit.request.body).toEqual({ version: 2, text: 'Setz dich aufrecht an den Kabelzug.' });
    edit.flush(admin(translated, 3));
    await waitFor(() =>
      backend
        .expectOne('/api/admin/exercises/descriptions')
        .flush({ total: 2, items: [item1, item2] }),
    );
    harness.detectChanges();

    // Verwerfen mit Rückfrage: danach gilt der englische Text
    fireEvent.click(
      within(screen.getAllByTestId('description-item')[0]).getByRole('button', {
        name: 'Verwerfen',
      }),
    );
    const ask = await screen.findByRole('dialog', { name: 'Beschreibung verwerfen?' });
    expect(within(ask).getByText(/es gilt wieder der englische/)).toBeTruthy();
    fireEvent.click(within(ask).getByRole('button', { name: 'Verwerfen' }));
    await waitFor(() =>
      backend
        .expectOne({ method: 'POST', url: '/api/admin/exercises/d-1/descriptions/de/discard' })
        .flush(admin(translated, 3)),
    );
    await waitFor(() =>
      backend.expectOne('/api/admin/exercises/descriptions').flush({ total: 1, items: [item2] }),
    );
    harness.detectChanges();
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Beschreibung verworfen.'));
    expect(screen.getAllByTestId('description-item')).toHaveLength(1);
  });

  it('shows proposals in the review list and approves, corrects, merges and discards them', async () => {
    const harness = await open$('/admin/review');
    const entry = { kind: 'exercise', item: admin(PROPOSAL), similar: [ROW] };
    await waitFor(() => flushReview([entry]));
    harness.detectChanges();

    expect(await screen.findByRole('heading', { level: 2, name: 'Prüfliste' })).toBeTruthy();
    const nav = screen.getByRole('navigation', { name: 'Bereiche der Administration' });
    expect(within(nav).getByRole('link', { name: /Prüfliste · 1/ })).toBeTruthy();
    const item = screen.getByTestId('review-item');
    expect(within(item).getByRole('heading', { name: 'Kabelrudern breit' })).toBeTruthy();
    expect(within(item).getByText(/Für alle vorgeschlagen/)).toBeTruthy();
    expect(within(item).getByText(/Verwendet: 4/)).toBeTruthy();
    expect(within(item).getByText(/ähnelt „Rudern am Kabel“/)).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    // Filter nach Alter: der Vorschlag ist jünger als ein Monat
    fireEvent.change(screen.getByRole('combobox', { name: 'Alter' }), {
      target: { value: 'month' },
    });
    harness.detectChanges();
    expect(screen.queryByTestId('review-item')).toBeNull();
    expect(screen.getByText('Keine offenen Einträge.')).toBeTruthy();
    fireEvent.change(screen.getByRole('combobox', { name: 'Alter' }), { target: { value: 'all' } });
    harness.detectChanges();

    // Freigeben
    fireEvent.click(
      within(screen.getByTestId('review-item')).getByRole('button', { name: 'Freigeben' }),
    );
    const approve = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/exercises/p-1/approve' }),
    );
    expect(approve.request.body).toEqual({ version: 3 });
    approve.flush(admin({ ...PROPOSAL, reviewStatus: 'reviewed' }, 4));
    await waitFor(() => flushReview([entry]));
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    await waitFor(() => expect(refresh).toHaveBeenCalledWith({ force: true }));
    harness.detectChanges();

    // Korrigieren: nur geänderte Felder, danach freigeben
    fireEvent.click(await screen.findByRole('button', { name: 'Korrigieren' }));
    const sheet = await screen.findByRole('dialog', { name: 'Vorschlag korrigieren' });
    const nameDe = within(sheet).getByRole('textbox', { name: /Name \(Deutsch\)/ });
    fireEvent.input(nameDe, { target: { value: 'Kabelrudern, breiter Griff' } });
    fireEvent.submit(nameDe.closest('form')!);
    const correct = await waitFor(() =>
      backend.expectOne({ method: 'PUT', url: '/api/admin/exercises/p-1' }),
    );
    expect(correct.request.body).toEqual({
      version: 3,
      fields: { nameDe: 'Kabelrudern, breiter Griff' },
      approve: true,
    });
    correct.flush(admin(PROPOSAL, 4));
    await waitFor(() => flushReview([entry]));
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    harness.detectChanges();

    // Zusammenführen: Ziel aus dem Spiegel, vorbelegt mit der ähnlichen Übung, mit Rückfrage
    fireEvent.click(await screen.findByRole('button', { name: 'Zusammenführen' }));
    const merge = await screen.findByRole('dialog', {
      name: 'Mit vorhandener Übung zusammenführen',
    });
    expect(within(merge).queryByText('Kabelrudern breit')).toBeNull();
    fireEvent.click(within(merge).getByRole('button', { name: 'Diese wählen' }));
    const ask = await screen.findByRole('dialog', { name: 'Zusammenführen?' });
    expect(within(ask).getByText(/„Kabelrudern breit“ in „Rudern am Kabel“/)).toBeTruthy();
    fireEvent.click(within(ask).getByRole('button', { name: 'Zusammenführen' }));
    const merged = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/exercises/p-1/merge' }),
    );
    expect(merged.request.body).toEqual({ version: 3, targetId: 'row' });
    merged.flush({ merged: admin(PROPOSAL, 4), target: admin(ROW), reassigned: 2 });
    await waitFor(() => flushReview([entry]));
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    await waitFor(() =>
      expect(toast).toHaveBeenCalledWith('Zusammengeführt. 2 Verweise umgehängt.'),
    );
    harness.detectChanges();

    // Verwerfen mit Rückfrage
    fireEvent.click(await screen.findByRole('button', { name: 'Verwerfen' }));
    const reject = await screen.findByRole('dialog', { name: 'Vorschlag verwerfen?' });
    expect(within(reject).getByText(/bleibt sie als eigene Übung erhalten/)).toBeTruthy();
    fireEvent.click(within(reject).getByRole('button', { name: 'Verwerfen' }));
    await waitFor(() =>
      backend
        .expectOne({ method: 'POST', url: '/api/admin/exercises/p-1/reject' })
        .flush(admin({ ...PROPOSAL, reviewStatus: 'rejected', visibility: 'private' }, 4)),
    );
    await waitFor(() => flushReview([]));
    await waitFor(() =>
      backend.expectOne('/api/admin/overview').flush({ ...OVERVIEW, openItems: 0 }),
    );
    harness.detectChanges();
    expect(await screen.findByText('Keine offenen Einträge.')).toBeTruthy();
  });

  it('deactivates exercises and imports a new exercise file after a preview', async () => {
    const harness = await open$('/admin/exercises');
    await waitFor(() => backend.expectOne('/api/admin/exercises/imports').flush([]));
    harness.detectChanges();
    expect(await screen.findByRole('heading', { level: 2, name: 'Übungsbibliothek' })).toBeTruthy();
    const table = screen.getByRole('table', { name: 'Übungen für alle' });
    expect(within(table).getByText('Deaktiviert')).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    // Nur nicht auswählbare
    fireEvent.change(screen.getByRole('combobox', { name: 'Status' }), {
      target: { value: 'inactive' },
    });
    harness.detectChanges();
    expect(within(table).queryByRole('button', { name: 'Rudern am Kabel' })).toBeNull();
    fireEvent.change(screen.getByRole('combobox', { name: 'Status' }), {
      target: { value: 'all' },
    });
    harness.detectChanges();

    // Deaktivieren: aktueller Stand vom Server, Rückfrage, dann abgleichen
    fireEvent.click(within(table).getByRole('button', { name: 'Rudern am Kabel' }));
    harness.detectChanges();
    const detail = screen.getByTestId('admin-exercise-detail');
    fireEvent.click(within(detail).getByRole('button', { name: 'Deaktivieren' }));
    const ask = await screen.findByRole('dialog', { name: 'Übung deaktivieren?' });
    expect(
      within(ask).getByText(/Bestehende Pläne und die Historie zeigen sie weiter an/),
    ).toBeTruthy();
    fireEvent.click(within(ask).getByRole('button', { name: 'Deaktivieren' }));
    await waitFor(() => backend.expectOne('/api/admin/exercises/row').flush(admin(ROW, 7)));
    const deactivate = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/exercises/row/deactivate' }),
    );
    expect(deactivate.request.body).toEqual({ version: 7 });
    deactivate.flush(admin({ ...ROW, active: false }, 8));
    await waitFor(() => expect(refresh).toHaveBeenCalledWith({ force: true }));
    await waitFor(() => backend.expectOne('/api/admin/exercises/imports').flush([]));

    // Import: hochladen, Vorschau, ausführen
    const content = '{"version":"2026-12-01","exercises":[]}';
    const input = screen.getByTestId('admin-exercise-file') as HTMLInputElement;
    Object.defineProperty(input, 'files', {
      value: [new File([content], 'uebungen.json', { type: 'application/json' })],
    });
    fireEvent.change(input);
    const upload = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/exercises/imports' }),
    );
    expect(upload.request.body).toBe(content);
    const preview = {
      id: 'imp1',
      status: 'previewed',
      dataVersion: '2026-12-01',
      currentDataVersion: '2026-11-13',
      olderThanCurrent: false,
      previewedAt: '2026-11-26T10:00:00Z',
      executedAt: null,
      preview: {
        created: 3,
        updated: 5,
        deactivated: 1,
        unchanged: 1511,
        kept: 2,
        descriptions: 4,
        conflicts: 1,
      },
      result: null,
      samples: {
        created: [{ slug: 'ex-neu', nameDe: 'Neue Übung', nameEn: 'New exercise' }],
        updated: [],
        deactivated: [],
        kept: [],
        descriptions: [],
        conflicts: [{ slug: 'ex-geprueft', nameDe: 'Geprüfte Übung', nameEn: 'Reviewed' }],
      },
    };
    upload.flush(preview);
    await waitFor(() => backend.expectOne('/api/admin/exercises/imports').flush([preview]));
    harness.detectChanges();
    const section = await screen.findByTestId('import-preview');
    expect(within(section).getByText('Vorschau für Fassung 2026-12-01')).toBeTruthy();
    expect(within(section).getByText('1.511')).toBeTruthy();
    expect(within(section).getByText(/Neue Übung \(ex-neu\)/)).toBeTruthy();
    // Geprüfte Beschreibungen überschreibt der Import nicht (#104)
    expect(within(section).getByText('Geprüfte Beschreibung, bleibt (Konflikt)')).toBeTruthy();
    expect(within(section).getByText(/Geprüfte Übung \(ex-geprueft\)/)).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    fireEvent.click(within(section).getByRole('button', { name: 'Import ausführen' }));
    const confirm = await screen.findByRole('dialog', { name: 'Import ausführen?' });
    expect(within(confirm).getByText(/3 neu, 5 geändert, 1 deaktiviert/)).toBeTruthy();
    fireEvent.click(within(confirm).getByRole('button', { name: 'Import ausführen' }));
    const executed = { ...preview, status: 'executed', result: preview.preview, samples: null };
    await waitFor(() =>
      backend
        .expectOne({ method: 'POST', url: '/api/admin/exercises/imports/imp1/execute' })
        .flush(executed),
    );
    await waitFor(() => backend.expectOne('/api/admin/exercises/imports').flush([executed]));
    harness.detectChanges();
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Import ausgeführt.'));
    expect(screen.queryByTestId('import-preview')).toBeNull();
    const log = screen.getByRole('table', { name: 'Protokoll der Imports' });
    expect(within(log).getByText('Ausgeführt')).toBeTruthy();
    expect(
      within(log).getByText('3 neu, 5 geändert, 1 deaktiviert, 2 behalten, 4 Beschreibungen'),
    ).toBeTruthy();
  });
});
