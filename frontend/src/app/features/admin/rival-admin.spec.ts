import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { routes } from './admin.routes';
import { missingText, previewText } from './reactions';
import { reportOrigin } from './rival-reports';
import type {
  ReactionTemplate,
  ReactionTemplates,
  ReactionTexts,
  RivalReports,
  RivalSettings,
} from './rival-admin-api';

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

const texts = (de: string, en: string): ReactionTexts => ({
  deNeutral: de,
  deFemale: de,
  deMale: de,
  enNeutral: en,
  enFemale: en,
  enMale: en,
});

const template = (
  id: string,
  position: number,
  de: string,
  extra: Partial<ReactionTemplate> = {},
): ReactionTemplate => ({
  id,
  occasion: 'started',
  position,
  emoji: '💪',
  active: true,
  texts: texts(de, de + ' (en)'),
  version: 0,
  used: false,
  ...extra,
});

const TEMPLATES: ReactionTemplates = {
  templates: [
    template('t1', 1, 'Viel Erfolg!', {
      texts: {
        ...texts('Viel Erfolg!', 'Good luck!'),
        deFemale: 'Viel Erfolg, Kämpferin!',
      },
    }),
    template('t2', 2, 'Du schaffst das!'),
    template('t3', 3, 'Ich bin dran!', { active: false, used: true }),
    template('r1', 1, 'Stark!', { occasion: 'record' }),
  ],
  pushFormat: { de: 'reagiert: {0}', en: 'reacted: {0}' },
  notificationActions: 2,
};

const REPORTS: RivalReports = {
  open: [
    {
      id: 'rep1',
      reason: 'many_connections',
      source: 'auto',
      reporter: null,
      reported: { number: 4812, excluded: false, excludedUntil: null, openReports: 2 },
      note: null,
      ended: false,
      status: 'open',
      result: null,
      closure: null,
      count: 96,
      limit: 100,
      days: 2,
      createdAt: '2026-11-28T03:55:00Z',
      resolvedAt: null,
    },
    {
      id: 'rep2',
      reason: 'unwanted',
      source: 'member',
      reporter: 1207,
      reported: { number: 4812, excluded: false, excludedUntil: null, openReports: 2 },
      note: 'kennt mich nicht',
      ended: true,
      status: 'open',
      result: null,
      closure: null,
      count: null,
      limit: null,
      days: null,
      createdAt: '2026-11-27T18:00:00Z',
      resolvedAt: null,
    },
  ],
  done: [],
  openCount: 2,
};

const SETTINGS: RivalSettings = { maxRivals: 100, defaultMaxRivals: 100, version: 0, history: [] };

describe('Administration des Kontrahenten-Modus (#121)', () => {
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
    for (const area of ['admin', 'rivals'])
      for (const lang of ['de', 'en'])
        backend.match(`/i18n/${area}/${lang}.json`).forEach((r) => r.flush({}));
  };

  async function open$(url: string, load: () => void): Promise<RouterTestingHarness> {
    const harness = RouterTestingHarness.create();
    await waitFor(() => {
      flushI18n();
      expect(backend.match('/i18n/admin/de.json')).toHaveLength(0);
    });
    const ready = await harness;
    const navigation = ready.navigateByUrl(url).catch(() => undefined);
    await waitFor(() => {
      flushI18n();
      backend.expectOne('/api/admin/overview').flush({
        areas: [
          { key: 'reactions', openItems: 0 },
          { key: 'rivalReports', openItems: 2 },
        ],
        openItems: 2,
        keycloakConsoleUrl: null,
      });
    });
    await waitFor(() => {
      flushI18n();
      load();
    });
    await navigation;
    ready.detectChanges();
    return ready;
  }

  const openReactions = () =>
    open$('/admin/reactions', () => {
      backend.expectOne('/api/admin/rivals/reaction-templates').flush(TEMPLATES);
      backend.expectOne('/api/admin/rivals/reports').flush(REPORTS);
    });

  it('beschreibt die Herkunft automatischer Meldungen passend zur Art', () => {
    const t = (key: string, params?: Record<string, unknown>) =>
      key + (params ? ' ' + JSON.stringify(params) : '');
    const n = (value: number) => String(value);
    const auto = { source: 'auto' as const, reporter: null };
    expect(
      reportOrigin({ ...auto, reason: 'many_connections', count: 96, limit: 100, days: 2 }, t, n),
    ).toBe('admin.rivalReports.auto {"count":"96","limit":"100","days":2}');
    expect(
      reportOrigin({ ...auto, reason: 'many_connections', count: 60, limit: 100, days: 1 }, t, n),
    ).toMatch(/^admin\.rivalReports\.autoOneDay /);
    expect(
      reportOrigin({ ...auto, reason: 'many_reactions', count: 120, limit: 30, days: 1 }, t, n),
    ).toBe('admin.rivalReports.autoReactions {"count":"120","limit":"30","days":1}');
    expect(
      reportOrigin(
        {
          source: 'member',
          reporter: 4812,
          reason: 'unwanted',
          count: null,
          limit: null,
          days: null,
        },
        t,
        n,
      ),
    ).toBe('admin.rivalReports.by {"number":"4812"}');
  });

  it('verlangt alle sechs Fassungen', () => {
    expect(missingText(texts('a', 'b'))).toBeNull();
    expect(missingText({ ...texts('a', 'b'), enFemale: '  ' })).toBe('enFemale');
    expect(previewText('reagiert: {0}', '💪', 'Viel Erfolg!')).toBe('reagiert: 💪 Viel Erfolg!');
    expect(previewText('reacted: {0}', '', 'Good luck!')).toBe('reacted: Good luck!');
  });

  it('zeigt Listen je Anlass, Editor mit Tabelle und Vorschau und Meldungen nur mit Nummern', async () => {
    const harness = await openReactions();
    expect(
      await screen.findByRole('heading', { level: 2, name: 'Reaktionsvorlagen' }),
    ).toBeTruthy();
    const started = screen.getByTestId('reactions-list-started');
    const items = within(started).getAllByTestId('reaction-item');
    expect(items).toHaveLength(3);
    expect(items[0].textContent).toContain('in der Benachrichtigung');
    expect(items[1].textContent).toContain('in der Benachrichtigung');
    expect(items[2].textContent).toContain('aus');
    expect(screen.getByRole<HTMLInputElement>('textbox', { name: 'Deutsch, weiblich' }).value).toBe(
      'Viel Erfolg, Kämpferin!',
    );
    expect(screen.getByTestId('reaction-preview').textContent).toContain(
      'reagiert: 💪 Viel Erfolg!',
    );
    fireEvent.click(screen.getByRole('button', { name: 'weiblich' }));
    harness.detectChanges();
    expect(screen.getByTestId('reaction-preview').textContent).toContain('Kämpferin');
    fireEvent.click(screen.getByRole('button', { name: 'EN' }));
    harness.detectChanges();
    expect(screen.getByTestId('reaction-preview').textContent).toContain('reacted: 💪 Good luck!');

    const reports = screen.getAllByTestId('reaction-report');
    expect(reports[0].textContent).toContain('Auffällig viele Verbindungen');
    expect(reports[0].textContent).toContain('96 von 100 in 2 Tagen');
    expect(reports[1].textContent).toContain('Mitglied 1.207');
    await expectNoA11yViolations(harness.routeNativeElement!);
  });

  it('meldet ein leeres Feld und speichert erst, wenn alle sechs gefüllt sind', async () => {
    const toast = vi.spyOn(ToastService.prototype, 'show');
    const harness = await openReactions();
    fireEvent.click(await screen.findByTestId('reaction-add'));
    harness.detectChanges();
    fireEvent.input(screen.getByTestId('reaction-deNeutral'), { target: { value: 'Los!' } });
    harness.detectChanges();
    fireEvent.click(screen.getByTestId('reaction-save'));
    harness.detectChanges();
    expect(screen.getByTestId('reaction-invalid').textContent).toContain(
      'Bitte Deutsch, weiblich ausfüllen',
    );
    backend.expectNone({ method: 'POST', url: '/api/admin/rivals/reaction-templates' });

    for (const field of ['deFemale', 'deMale', 'enNeutral', 'enFemale', 'enMale'])
      fireEvent.input(screen.getByTestId('reaction-' + field), { target: { value: 'Go!' } });
    harness.detectChanges();
    fireEvent.click(screen.getByTestId('reaction-save'));
    const request = backend.expectOne({
      method: 'POST',
      url: '/api/admin/rivals/reaction-templates',
    });
    expect(request.request.body).toMatchObject({
      occasion: 'started',
      active: true,
      emoji: null,
      texts: { deNeutral: 'Los!', enMale: 'Go!' },
    });
    const created = template('t4', 4, 'Los!');
    request.flush(created);
    await waitFor(() =>
      backend
        .expectOne('/api/admin/rivals/reaction-templates')
        .flush({ ...TEMPLATES, templates: [...TEMPLATES.templates, created] }),
    );
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Gespeichert. Gilt ab sofort.'));
  });

  it('verschiebt per Pfeiltaste am Griff und sendet die neue Reihenfolge', async () => {
    const harness = await openReactions();
    const started = await screen.findByTestId('reactions-list-started');
    const handle = within(started).getByRole('button', {
      name: 'Du schaffst das! verschieben, Position 2 von 3',
    });
    fireEvent.keyDown(handle, { key: 'ArrowUp' });
    harness.detectChanges();
    const request = backend.expectOne({
      method: 'PUT',
      url: '/api/admin/rivals/reaction-templates/order',
    });
    expect(request.request.body).toEqual({ occasion: 'started', ids: ['t2', 't1', 't3'] });
    request.flush({
      ...TEMPLATES,
      templates: [TEMPLATES.templates[1], TEMPLATES.templates[0], ...TEMPLATES.templates.slice(2)],
    });
    harness.detectChanges();
    await waitFor(() =>
      expect(within(started).getAllByTestId('reaction-item')[0].textContent).toContain(
        'Du schaffst das!',
      ),
    );
  });

  it('zeigt Meldungen, schließt mit Ausschluss und speichert die Höchstzahl', async () => {
    const toast = vi.spyOn(ToastService.prototype, 'show');
    const harness = await open$('/admin/rival-reports', () => {
      backend.expectOne('/api/admin/rivals/reports').flush(REPORTS);
      backend
        .expectOne('/api/admin/rivals/exclusions')
        .flush([{ number: 3301, excludedAt: '2026-11-20T10:00:00Z', until: null, reason: 'Spam' }]);
      backend.expectOne('/api/admin/rivals/settings').flush(SETTINGS);
    });
    await waitFor(() =>
      backend.expectOne('/api/admin/kpis').flush({
        computedAt: '2026-11-28T10:00:00Z',
        from: '2026-10-30',
        to: '2026-11-28',
        sections: [
          {
            key: 'rivals',
            tiles: [{ key: 'active_persons', value: 42, unit: 'count' }],
            series: [],
          },
        ],
      }),
    );
    harness.detectChanges();
    expect(
      await screen.findByRole('heading', { level: 2, name: 'Kontrahenten-Meldungen' }),
    ).toBeTruthy();
    expect(screen.getByText('Kontrahenten-Meldungen · 2 offen')).toBeTruthy();
    const reports = screen.getAllByTestId('rival-report');
    expect(reports).toHaveLength(2);
    expect(within(reports[0]).getByTestId('rival-report-subject').textContent).toContain(
      'Mitglied 4.812 · 2 offene Meldungen',
    );
    expect(screen.getByTestId('rival-exclusion').textContent).toContain('3.301');
    await expectNoA11yViolations(harness.routeNativeElement!);

    fireEvent.click(within(reports[1]).getByTestId('rival-report-exclude'));
    const sheet = await screen.findByRole('dialog', {
      name: 'Vom Kontrahenten-Modus ausschließen',
    });
    fireEvent.input(within(sheet).getByTestId('rival-exclude-reason'), {
      target: { value: 'Belästigung' },
    });
    fireEvent.click(within(sheet).getByTestId('rival-exclude-save'));
    const exclude = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/rivals/reports/rep2/exclude' }),
    );
    expect((exclude.request.body as { reason: string }).reason).toBe('Belästigung');
    expect((exclude.request.body as { until: string | null }).until).not.toBeNull();
    exclude.flush({ ...REPORTS.open[1], status: 'done' });
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Ausgeschlossen, Meldung geschlossen'));
  });

  it('zeigt Meldungen über gelöschte Konten ohne Nummer und ohne Ausschluss (#122)', async () => {
    const deleted = { number: null, excluded: false, excludedUntil: null, openReports: 0 };
    const harness = await open$('/admin/rival-reports', () => {
      backend.expectOne('/api/admin/rivals/reports').flush({
        open: [{ ...REPORTS.open[1], id: 'rep3', reported: deleted }],
        done: [
          {
            ...REPORTS.open[1],
            id: 'rep4',
            reported: deleted,
            status: 'done',
            closure: 'account_deleted',
            resolvedAt: '2026-11-28T12:00:00Z',
          },
        ],
        openCount: 1,
      });
      backend.expectOne('/api/admin/rivals/exclusions').flush([]);
      backend.expectOne('/api/admin/rivals/settings').flush(SETTINGS);
    });
    await waitFor(() =>
      backend.expectOne('/api/admin/kpis').flush({
        computedAt: '2026-11-28T10:00:00Z',
        from: '2026-10-30',
        to: '2026-11-28',
        sections: [],
      }),
    );
    harness.detectChanges();
    const open = await screen.findByTestId('rival-report');
    expect(within(open).getByTestId('rival-report-subject').textContent).toContain(
      'Gemeldet: Gelöschtes Konto',
    );
    expect(within(open).queryByTestId('rival-report-exclude')).toBeNull();
    const done = screen.getByTestId('rival-report-done');
    expect(done.textContent).toContain('Gelöschtes Konto');
    expect(done.textContent).toContain('Geschlossen: Konto der gemeldeten Person gelöscht');
    await expectNoA11yViolations(harness.routeNativeElement!);
  });
});
