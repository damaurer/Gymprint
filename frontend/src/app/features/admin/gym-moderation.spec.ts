import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import type {
  AdminEquipmentModel,
  AdminEquipmentType,
  EquipmentReviewItem,
  ModerationQueue,
} from './admin-api';
import { routes } from './admin.routes';
import { banUntil } from './moderation-sheets';
import { parseWeight } from './equipment-sheets';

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
    { key: 'moderation', openItems: 2 },
    { key: 'catalog', openItems: 0 },
  ],
  openItems: 3,
  keycloakConsoleUrl: null,
};

const GYM = { id: 'g1', name: 'Studio Mitte', city: 'Köln', status: 'active' as const };

const QUEUE: ModerationQueue = {
  reports: [
    {
      id: 'r1',
      createdAt: '2026-11-26T10:00:00Z',
      gym: GYM,
      reason: 'vandalism',
      text: 'Alles gelöscht',
      change: {
        id: 'c1',
        gymId: 'g1',
        equipmentId: 'e1',
        equipmentName: 'Beinpresse',
        kind: 'equipment-changed',
        oldValue: { quantity: 2, status: 'available' },
        newValue: { quantity: 2, status: 'removed' },
        changedAt: '2026-11-26T09:00:00Z',
        undone: false,
        revertible: true,
      },
      subject: { pseudonym: 'P-7K2Q9M', otherChanges: 4, banned: false, bannedUntil: null },
    },
  ],
  anomalies: [
    {
      id: 'a1',
      createdAt: '2026-11-26T11:00:00Z',
      kind: 'many_removals',
      gym: null,
      equipmentId: null,
      equipmentName: null,
      detail: { count: 6, windowMinutes: 60 },
      subject: { pseudonym: 'P-7K2Q9M', otherChanges: 4, banned: false, bannedUntil: null },
    },
  ],
};

function model(overrides: Partial<AdminEquipmentModel['model']> = {}, version = 2) {
  return {
    model: {
      id: 'm1',
      name: 'Beinpresse 45°',
      typeId: 'eq-machine',
      manufacturerText: 'Gym80',
      modelText: null,
      weightKind: 'stack',
      weightMin: 10,
      weightMax: 200,
      weightStep: 10,
      exercises: [{ exerciseId: 'leg-press', origin: 'member' }],
      gymCount: 1,
      ...overrides,
    },
    version,
    createdAt: '2026-11-24T10:00:00Z',
    reviewStatus: 'unreviewed',
    mergedIntoId: null,
    equipmentCount: 0,
  } satisfies AdminEquipmentModel;
}

const REVIEW: EquipmentReviewItem = {
  kind: 'equipment',
  item: model(),
  gym: { id: 'g1', name: 'Studio Mitte', city: 'Köln' },
  similar: [
    {
      id: 'm2',
      name: 'Beinpresse',
      typeId: 'eq-machine',
      weightKind: 'stack',
      weightMin: 10,
      weightMax: 300,
      rangeDiffers: true,
    },
  ],
};

const TYPE: AdminEquipmentType = {
  id: 'eq-cable',
  libraryEquipment: ['cable'],
  weightKind: 'stack',
  weightMin: null,
  weightMax: null,
  weightStep: null,
  version: 1,
};

describe('Moderation, Geräteprüfung und Gerätekatalog (#90)', () => {
  let backend: HttpTestingController;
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
            exercises: signal([
              { id: 'leg-press', nameDe: 'Beinpresse', nameEn: 'Leg press', muscleGroups: [] },
            ]),
            ownIds: () => new Set<string>(),
            refresh: vi.fn().mockResolvedValue('updated'),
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

  function flushModeration(queue: ModerationQueue = QUEUE): void {
    backend.expectOne('/api/admin/gyms/moderation').flush(queue);
    backend.expectOne('/api/admin/gyms/bans').flush([]);
  }

  it('shows reported changes with before and after and handles revert, keep and ban', async () => {
    const harness = await open$('/admin/moderation');
    await waitFor(() => flushModeration());
    harness.detectChanges();

    expect(await screen.findByRole('heading', { level: 2, name: 'Moderation' })).toBeTruthy();
    const report = screen.getByTestId('moderation-report');
    expect(within(report).getByRole('heading', { name: 'Studio Mitte · Köln' })).toBeTruthy();
    expect(within(report).getByText(/Absichtlich verfälscht/)).toBeTruthy();
    expect(within(report).getByText('Gerät geändert: Beinpresse')).toBeTruthy();
    const row = within(report).getByRole('row', { name: /Status/ });
    expect(within(row).getByText('In Betrieb')).toBeTruthy();
    expect(within(row).getByText('Nicht mehr da')).toBeTruthy();
    // Nur geänderte Felder, Person nur als Pseudonym
    expect(within(report).queryByRole('row', { name: /Anzahl/ })).toBeNull();
    expect(within(report).getByText(/Von P-7K2Q9M · 4 weitere Änderungen/)).toBeTruthy();
    expect(screen.getByText('6 Geräte in 60 Minuten entfernt')).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    // Rückgängig: Konflikt, nach Rückfrage mit force
    fireEvent.click(within(report).getByRole('button', { name: 'Rückgängig machen' }));
    const first = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/gyms/reports/r1/revert' }),
    );
    expect(first.request.body).toEqual({ force: false });
    first.flush({ errorKey: 'error.gym.changeConflict' }, { status: 409, statusText: 'Conflict' });
    const ask = await screen.findByRole('dialog', { name: 'Seither geändert' });
    fireEvent.click(within(ask).getByRole('button', { name: 'Trotzdem zurücksetzen' }));
    const forced = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/gyms/reports/r1/revert' }),
    );
    expect(forced.request.body).toEqual({ force: true });
    forced.flush({ id: 'r1', resolution: 'reverted', change: null });
    await waitFor(() => flushModeration());
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Änderung zurückgenommen.'));
    harness.detectChanges();

    // So lassen
    fireEvent.click(await screen.findByRole('button', { name: 'So lassen' }));
    await waitFor(() =>
      backend
        .expectOne({ method: 'POST', url: '/api/admin/gyms/reports/r1/keep' })
        .flush({ id: 'r1', resolution: 'kept', change: null }),
    );
    await waitFor(() => flushModeration());
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    harness.detectChanges();

    // Ausschließen mit Grund und Dauer
    fireEvent.click(
      within(await screen.findByTestId('moderation-report')).getByRole('button', {
        name: 'Person ausschließen',
      }),
    );
    const sheet = await screen.findByRole('dialog', { name: 'Person ausschließen' });
    expect(within(sheet).getByText(/P-7K2Q9M kann/)).toBeTruthy();
    const save = within(sheet).getByRole('button', { name: 'Ausschließen' });
    fireEvent.click(save);
    expect(await within(sheet).findByText('Bitte einen Grund angeben.')).toBeTruthy();
    fireEvent.input(within(sheet).getByRole('textbox', { name: /Grund/ }), {
      target: { value: 'Vandalismus' },
    });
    fireEvent.change(within(sheet).getByRole('combobox', { name: 'Dauer' }), {
      target: { value: 'permanent' },
    });
    fireEvent.click(save);
    const ban = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/gyms/bans' }),
    );
    expect(ban.request.body).toEqual({ pseudonym: 'P-7K2Q9M', reason: 'Vandalismus', until: null });
    ban.flush({
      id: 'b1',
      pseudonym: 'P-7K2Q9M',
      reason: 'Vandalismus',
      until: null,
      createdAt: '',
    });
    await waitFor(() => {
      backend.expectOne('/api/admin/gyms/moderation').flush({ reports: [], anomalies: [] });
      backend
        .expectOne('/api/admin/gyms/bans')
        .flush([
          { id: 'b1', pseudonym: 'P-7K2Q9M', reason: 'Vandalismus', until: null, createdAt: '' },
        ]);
    });
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    harness.detectChanges();

    // Ausschluss aufheben
    const entry = await screen.findByTestId('moderation-ban');
    expect(within(entry).getByText(/dauerhaft · Vandalismus/)).toBeTruthy();
    fireEvent.click(within(entry).getByRole('button', { name: 'Aufheben' }));
    await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/gyms/bans/b1/lift' }).flush({}),
    );
    await waitFor(() => flushModeration({ reports: [], anomalies: [] }));
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    harness.detectChanges();
    expect(await screen.findByText('Keine offenen Meldungen.')).toBeTruthy();
    expect(screen.getByText('Keine geltenden Ausschlüsse.')).toBeTruthy();
  });

  it('blocks and merges gyms from the gym search', async () => {
    const harness = await open$('/admin/moderation');
    await waitFor(() => flushModeration({ reports: [], anomalies: [] }));
    harness.detectChanges();

    fireEvent.input(await screen.findByTestId('moderation-gym-search'), {
      target: { value: 'Studio' },
    });
    const twin = { id: 'g2', name: 'Studio Mitte (alt)', city: 'Köln', status: 'active' };
    await waitFor(() =>
      backend
        .expectOne((r) => r.url === '/api/admin/gyms' && r.params.get('q') === 'Studio')
        .flush({ items: [twin, { ...GYM, providerName: null }] }),
    );
    harness.detectChanges();
    const rows = await screen.findAllByTestId('moderation-gym');
    expect(rows).toHaveLength(2);

    // Sperren mit Rückfrage
    fireEvent.click(within(rows[0]).getByRole('button', { name: 'Gym sperren' }));
    const ask = await screen.findByRole('dialog', { name: 'Gym sperren?' });
    fireEvent.click(within(ask).getByRole('button', { name: 'Gym sperren' }));
    const block = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/gyms/g2/block' }),
    );
    expect(block.request.body).toEqual({ blocked: true, reportId: undefined });
    block.flush({ ...twin, status: 'blocked' });
    await waitFor(() => flushModeration({ reports: [], anomalies: [] }));
    await waitFor(() =>
      backend
        .expectOne((r) => r.url === '/api/admin/gyms')
        .flush({ items: [{ ...twin, status: 'blocked' }, GYM] }),
    );
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    harness.detectChanges();
    expect(await screen.findByRole('button', { name: 'Sperre aufheben' })).toBeTruthy();

    // Zusammenführen: Ziel suchen (ohne die Quelle), Rückfrage
    fireEvent.click(
      within((await screen.findAllByTestId('moderation-gym'))[0]).getByRole('button', {
        name: 'Zusammenführen',
      }),
    );
    const sheet = await screen.findByRole('dialog', { name: 'Zusammenführen mit …' });
    fireEvent.input(within(sheet).getByTestId('gym-merge-search'), { target: { value: 'Mitte' } });
    await waitFor(() =>
      backend
        .expectOne((r) => r.url === '/api/admin/gyms' && r.params.get('q') === 'Mitte')
        .flush({ items: [{ ...twin, status: 'blocked' }, GYM] }),
    );
    const choices = await within(sheet).findAllByRole('button', { name: 'Wählen' });
    expect(choices).toHaveLength(1);
    fireEvent.click(choices[0]);
    const confirm = await screen.findByRole('dialog', { name: 'Gyms zusammenführen?' });
    expect(
      within(confirm).getByText(/„Studio Mitte \(alt\)“ geht in „Studio Mitte“ auf/),
    ).toBeTruthy();
    fireEvent.click(within(confirm).getByRole('button', { name: 'Zusammenführen' }));
    const merge = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/gyms/g2/merge' }),
    );
    expect(merge.request.body).toEqual({ targetId: 'g1' });
    merge.flush({ movedEquipment: 3, combinedEquipment: 1, movedOverrides: 0, reassigned: 5 });
    await waitFor(() => flushModeration({ reports: [], anomalies: [] }));
    await waitFor(() => backend.expectOne((r) => r.url === '/api/admin/gyms').flush({ items: [] }));
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    await waitFor(() =>
      expect(toast).toHaveBeenCalledWith('Zusammengeführt: 4 Geräte, 5 Verweise umgehängt.'),
    );
  });

  it('lists new equipment records in the review list and corrects and merges them', async () => {
    const harness = await open$('/admin/review');
    await waitFor(() => {
      backend.expectOne('/api/admin/exercises/review').flush([]);
      backend.expectOne('/api/admin/equipment-models/review').flush([REVIEW]);
    });
    harness.detectChanges();

    const item = await screen.findByTestId('review-equipment');
    expect(within(item).getByRole('heading', { name: 'Beinpresse 45°' })).toBeTruthy();
    expect(within(item).getByText(/Neues Gerät · Studio Mitte · Köln/)).toBeTruthy();
    expect(within(item).getByText(/ähnelt „Beinpresse“/)).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    // Korrigieren: Name und Übung entfernen, danach freigeben
    fireEvent.click(within(item).getByRole('button', { name: 'Korrigieren' }));
    const sheet = await screen.findByRole('dialog', { name: 'Gerätedatensatz korrigieren' });
    fireEvent.input(within(sheet).getByTestId('equipment-name'), {
      target: { value: 'Beinpresse 45 Grad' },
    });
    fireEvent.click(within(sheet).getByRole('button', { name: 'Beinpresse' }));
    fireEvent.click(within(sheet).getByRole('button', { name: 'Speichern und freigeben' }));
    const put = await waitFor(() =>
      backend.expectOne({ method: 'PUT', url: '/api/admin/equipment-models/m1' }),
    );
    expect(put.request.body).toEqual({
      version: 2,
      fields: { name: 'Beinpresse 45 Grad' },
      removeExerciseIds: ['leg-press'],
      approve: true,
    });
    put.flush(model({}, 3));
    await waitFor(() => {
      backend.expectOne('/api/admin/exercises/review').flush([]);
      backend.expectOne('/api/admin/equipment-models/review').flush([REVIEW]);
    });
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    harness.detectChanges();

    // Zusammenführen mit dem ähnlichen Datensatz
    fireEvent.click(
      within(await screen.findByTestId('review-equipment')).getByRole('button', {
        name: 'Zusammenführen',
      }),
    );
    const pick = await screen.findByRole('dialog', { name: 'Zusammenführen mit …' });
    expect(within(pick).getByText(/anderer Gewichtsbereich/)).toBeTruthy();
    fireEvent.click(within(pick).getByRole('button', { name: 'Wählen' }));
    const ask = await screen.findByRole('dialog', { name: 'Zusammenführen?' });
    fireEvent.click(within(ask).getByRole('button', { name: 'Zusammenführen' }));
    const merge = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/equipment-models/m1/merge' }),
    );
    expect(merge.request.body).toEqual({ version: 2, targetId: 'm2' });
    merge.flush({ merged: model({}, 3), target: model({ id: 'm2' }), reassigned: 1 });
    await waitFor(() => {
      backend.expectOne('/api/admin/exercises/review').flush([]);
      backend.expectOne('/api/admin/equipment-models/review').flush([]);
    });
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    await waitFor(() =>
      expect(toast).toHaveBeenCalledWith('Zusammengeführt, 1 Gym-Geräte umgehängt.'),
    );
  });

  it('maintains types and searches device records in the equipment catalog', async () => {
    const harness = await open$('/admin/catalog');
    await waitFor(() => {
      backend.expectOne('/api/admin/equipment-types').flush([TYPE]);
      backend
        .expectOne((r) => r.url === '/api/admin/equipment-models')
        .flush({ items: [model()], page: 0, size: 20 });
    });
    harness.detectChanges();

    expect(await screen.findByRole('heading', { level: 2, name: 'Gerätekatalog' })).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    // Art bearbeiten: Equipment-Klasse ergänzen, Standardbereich setzen
    fireEvent.click(await screen.findByRole('button', { name: /Kabelzug/ }));
    const sheet = await screen.findByRole('dialog', { name: 'Kabelzug' });
    fireEvent.click(within(sheet).getByRole('button', { name: 'Seil' }));
    fireEvent.input(within(sheet).getByRole('textbox', { name: /Größtes Gewicht/ }), {
      target: { value: '120,5' },
    });
    fireEvent.click(within(sheet).getByRole('button', { name: 'Speichern' }));
    const put = await waitFor(() =>
      backend.expectOne({ method: 'PUT', url: '/api/admin/equipment-types/eq-cable' }),
    );
    expect(put.request.body).toEqual({
      version: 1,
      libraryEquipment: ['cable', 'rope'],
      weightKind: 'stack',
      weightMin: null,
      weightMax: 120.5,
      weightStep: null,
    });
    put.flush({ ...TYPE, version: 2 });
    await waitFor(() => {
      backend.expectOne('/api/admin/equipment-types').flush([TYPE]);
      backend
        .expectOne((r) => r.url === '/api/admin/equipment-models')
        .flush({ items: [model()], page: 0, size: 20 });
    });
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Art gespeichert.'));
    harness.detectChanges();

    // Datensatz suchen und verwerfen
    fireEvent.input(screen.getByTestId('catalog-search'), { target: { value: 'Bein' } });
    await waitFor(() =>
      backend
        .expectOne((r) => r.url === '/api/admin/equipment-models' && r.params.get('q') === 'Bein')
        .flush({ items: [model()], page: 0, size: 20 }),
    );
    harness.detectChanges();
    fireEvent.click(await screen.findByRole('button', { name: /Beinpresse 45°/ }));
    const detail = await screen.findByTestId('catalog-detail');
    fireEvent.click(within(detail).getByRole('button', { name: 'Verwerfen' }));
    const ask = await screen.findByRole('dialog', { name: 'Datensatz verwerfen?' });
    fireEvent.click(within(ask).getByRole('button', { name: 'Verwerfen' }));
    const discard = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/equipment-models/m1/discard' }),
    );
    expect(discard.request.body).toEqual({ version: 2 });
  });

  it('parses weights and ban durations', () => {
    expect(parseWeight('')).toBeNull();
    expect(parseWeight('12,345')).toBe(12.35);
    expect(parseWeight('-1')).toBeUndefined();
    expect(parseWeight('abc')).toBeUndefined();
    expect(banUntil('permanent')).toBeNull();
    expect(banUntil('7', Date.UTC(2026, 10, 1))).toBe('2026-11-08T00:00:00.000Z');
  });
});
