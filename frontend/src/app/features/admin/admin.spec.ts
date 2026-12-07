import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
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
    { key: 'privacy', openItems: 0 },
    { key: 'operations', openItems: 0 },
    { key: 'invitations', openItems: 0 },
    { key: 'users', openItems: 2 },
  ],
  openItems: 2,
  keycloakConsoleUrl: 'https://sso.example.test/admin/gymprint/console/',
};

function stubWidth(width: number) {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: Number(/min-width: (\d+)px/.exec(query)?.[1] ?? Infinity) <= width,
    media: query,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
}

describe('Administration', () => {
  let backend: HttpTestingController;

  beforeEach(() => {
    stubWidth(1280);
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

  /** Lädt die Seite; die Übersetzungsdatei des Bereichs liefern die Testübersetzungen schon mit. */
  async function open$(url: string): Promise<RouterTestingHarness> {
    const harness = RouterTestingHarness.create();
    await waitFor(() => backend.match('/i18n/admin/de.json').forEach((r) => r.flush({})));
    const ready = await harness;
    await ready.navigateByUrl(url).catch(() => undefined);
    backend.match('/i18n/admin/de.json').forEach((r) => r.flush({}));
    backend.match('/i18n/admin/en.json').forEach((r) => r.flush({}));
    await waitFor(() => backend.expectOne('/api/admin/overview').flush(OVERVIEW));
    return ready;
  }

  it('shows only the areas the server reports, with open items', async () => {
    const harness = await open$('/admin');
    await waitFor(() => backend.expectOne('/management/health').flush({ status: 'UP' }));
    harness.detectChanges();
    expect(TestBed.inject(Router).url).toBe('/admin/health');
    const nav = screen.getByRole('navigation', { name: 'Bereiche der Administration' });
    const links = within(nav)
      .getAllByRole('link')
      .map((link) => link.textContent?.replace(/\s+/g, ' ').trim());
    expect(links).toEqual([
      'Datenschutzhinweise',
      'Gesundheit',
      'Metriken',
      'Konfiguration',
      'Log-Level',
      'Einladungen',
      'Benutzer · 2 offene Punkte',
    ]);
    await waitFor(() =>
      expect(
        within(nav).getByRole('link', { name: 'Gesundheit' }).getAttribute('aria-current'),
      ).toBe('page'),
    );
  });

  it('shows health per service with details', async () => {
    const harness = await open$('/admin/health');
    await waitFor(() =>
      backend.expectOne('/management/health').flush({
        status: 'UP',
        components: {
          db: { status: 'UP', details: { database: 'PostgreSQL' } },
          mail: { status: 'DOWN', details: { error: 'Verbindung abgelehnt' } },
        },
      }),
    );
    harness.detectChanges();
    expect(await screen.findByRole('heading', { level: 2, name: 'Gesundheit' })).toBeTruthy();
    const table = screen.getByRole('table', { name: 'Dienste' });
    expect(within(table).getByText('Gestört')).toBeTruthy();
    fireEvent.click(within(table).getByRole('button', { name: 'mail' }));
    harness.detectChanges();
    const detail = screen.getByRole('complementary', { name: 'Details' });
    expect(within(detail).getByText('Verbindung abgelehnt')).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('shows a disturbed service although Actuator answers with 503', async () => {
    const harness = await open$('/admin/health');
    await waitFor(() =>
      backend.expectOne('/management/health').flush(
        {
          status: 'DOWN',
          components: { db: { status: 'DOWN', details: { error: 'Verbindung abgelehnt' } } },
        },
        { status: 503, statusText: 'Service Unavailable' },
      ),
    );
    harness.detectChanges();
    await waitFor(() =>
      expect(
        within(screen.getByRole('table', { name: 'Dienste' })).getByText('Gestört'),
      ).toBeTruthy(),
    );
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('resets the selection when the server rejects a log level and offers no inherit for ROOT', async () => {
    const harness = await open$('/admin/loggers');
    const loggers = {
      levels: ['OFF', 'ERROR', 'WARN', 'INFO', 'DEBUG', 'TRACE'],
      loggers: { ROOT: { configuredLevel: 'INFO', effectiveLevel: 'INFO' } },
    };
    await waitFor(() => backend.expectOne('/management/loggers').flush(loggers));
    harness.detectChanges();
    const select = screen.getByRole<HTMLSelectElement>('combobox', { name: 'Log-Level für ROOT' });
    expect(within(select).queryByRole('option', { name: 'Erben' })).toBeNull();
    expect(Array.from(select.options).map((option) => option.value)).not.toContain('');
    fireEvent.change(select, { target: { value: 'TRACE' } });
    backend
      .expectOne('/management/loggers/ROOT')
      .flush(null, { status: 500, statusText: 'Internal Server Error' });
    await waitFor(() => expect(select.value).toBe('INFO'));
  });

  it('changes a log level at once', async () => {
    const harness = await open$('/admin/loggers');
    const loggers = {
      levels: ['OFF', 'ERROR', 'WARN', 'INFO', 'DEBUG', 'TRACE'],
      loggers: {
        ROOT: { configuredLevel: 'INFO', effectiveLevel: 'INFO' },
        'app.gymprint': { configuredLevel: null, effectiveLevel: 'INFO' },
      },
    };
    await waitFor(() => backend.expectOne('/management/loggers').flush(loggers));
    harness.detectChanges();
    // Ohne Filter nur die eingestellten Logger
    expect(screen.queryByRole('rowheader', { name: 'app.gymprint' })).toBeNull();
    fireEvent.input(screen.getByRole('searchbox', { name: 'Filtern' }), {
      target: { value: 'gymprint' },
    });
    harness.detectChanges();
    const select = screen.getByRole('combobox', { name: 'Log-Level für app.gymprint' });
    fireEvent.change(select, { target: { value: 'DEBUG' } });
    const request = backend.expectOne('/management/loggers/app.gymprint');
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({ configuredLevel: 'DEBUG' });
    request.flush(null, { status: 204, statusText: 'No Content' });
    await waitFor(() => backend.expectOne('/management/loggers').flush(loggers));
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('links to the Keycloak console for users', async () => {
    const harness = await open$('/admin/users');
    harness.detectChanges();
    const link = await screen.findByRole('link', { name: /Keycloak-Konsole öffnen/ });
    expect(link.getAttribute('href')).toBe(OVERVIEW.keycloakConsoleUrl);
    expect(link.getAttribute('rel')).toContain('noopener');
    expect(screen.getByText(/nicht öffentlich erreichbar/)).toBeTruthy();
    const invite = screen.getByRole('link', { name: /Zu den Einladungen/ });
    expect(invite.getAttribute('href')).toBe('/admin/invitations');
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('shows rows as cards on a phone', async () => {
    stubWidth(390);
    const harness = await open$('/admin/metrics');
    await waitFor(() =>
      backend
        .expectOne('/management/metrics')
        .flush({ names: ['jvm.memory.used', 'http.server.requests'] }),
    );
    harness.detectChanges();
    expect(screen.queryByRole('table')).toBeNull();
    const cards = within(screen.getByRole('list', { name: 'Metriken' })).getAllByRole('listitem');
    expect(cards.map((card) => within(card).getByRole('button').textContent?.trim())).toEqual([
      'http.server.requests',
      'jvm.memory.used',
    ]);
  });

  it('maintains privacy notices as drafts and activates them after confirmation', async () => {
    vi.spyOn(window.history, 'back').mockImplementation(() => undefined);
    const active = {
      id: 'n1',
      version: 0,
      noticeVersion: 1,
      textDe: '# Datenschutzhinweise\n\nErstfassung',
      textEn: '# Privacy notice\n\nFirst version',
      validFrom: '2026-11-20T08:00:00Z',
    };
    const draft = { ...active, id: 'n2', noticeVersion: 2, validFrom: null };
    const harness = await open$('/admin/privacy');
    await waitFor(() => backend.expectOne('/api/admin/privacy-notices').flush([active]));
    harness.detectChanges();
    expect(
      await screen.findByRole('heading', { level: 2, name: 'Datenschutzhinweise' }),
    ).toBeTruthy();

    // Aktive Fassung: nur Vorschau, unveränderlich
    fireEvent.click(screen.getByRole('button', { name: '1' }));
    harness.detectChanges();
    expect(screen.getByText(/Aktivierte Fassungen sind unveränderlich/)).toBeTruthy();
    expect(screen.queryByRole('textbox', { name: /Text Deutsch/ })).toBeNull();
    expect(screen.getByRole('heading', { level: 4, name: 'Datenschutzhinweise' })).toBeTruthy();

    // Neue Fassung, vorbelegt mit der aktuellen
    fireEvent.click(screen.getByRole('button', { name: 'Neue Fassung' }));
    const create = backend.expectOne({ method: 'POST', url: '/api/admin/privacy-notices' });
    expect(create.request.body).toEqual({ textDe: active.textDe, textEn: active.textEn });
    create.flush(draft);
    await waitFor(() => backend.expectOne('/api/admin/privacy-notices').flush([draft, active]));
    backend.match('/api/admin/overview').forEach((request) => request.flush(OVERVIEW));
    harness.detectChanges();

    const textDe = await screen.findByRole('textbox', { name: /Text Deutsch/ });
    fireEvent.input(textDe, { target: { value: '# Datenschutzhinweise\n\nZweite Fassung' } });
    harness.detectChanges();
    expect(screen.getByRole('button', { name: 'Aktivieren' }).hasAttribute('disabled')).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Entwurf speichern' }));
    const change = backend.expectOne({ method: 'PUT', url: '/api/admin/privacy-notices/n2' });
    expect(change.request.body).toMatchObject({
      version: 0,
      textDe: '# Datenschutzhinweise\n\nZweite Fassung',
    });
    change.flush({ ...draft, version: 1, textDe: '# Datenschutzhinweise\n\nZweite Fassung' });
    harness.detectChanges();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Aktivieren' }).hasAttribute('disabled')).toBe(
        false,
      ),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Aktivieren' }));
    const dialog = await screen.findByRole('dialog', { name: 'Version 2 aktivieren?' });
    expect(within(dialog).getByText(/Alle müssen erneut zustimmen/)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Aktivieren' }));
    await waitFor(() =>
      backend
        .expectOne({ method: 'POST', url: '/api/admin/privacy-notices/n2/activate' })
        .flush({ ...draft, version: 2, validFrom: '2026-11-25T08:00:00Z' }),
    );
  });

  it('invites, filters by status, revokes after confirmation and changes the member quota', async () => {
    vi.spyOn(window.history, 'back').mockImplementation(() => undefined);
    const open = {
      id: 'i1',
      email: 'neu@example.org',
      status: 'OPEN',
      byAdmin: true,
      invitedByName: 'Ada Admin',
      sentAt: '2026-11-20T08:00:00Z',
      expiresAt: '2026-11-27T08:00:00Z',
      closedAt: null,
    };
    const accepted = { ...open, id: 'i2', email: 'da@example.org', status: 'ACCEPTED' };
    const harness = await open$('/admin/invitations');
    await waitFor(() => backend.expectOne('/api/admin/invitations').flush([open, accepted]));
    backend.expectOne('/api/admin/invitations/policy').flush({ memberQuota: 0 });
    harness.detectChanges();
    expect(await screen.findByRole('heading', { level: 2, name: 'Einladungen' })).toBeTruthy();
    const table = screen.getByRole('table', { name: 'Einladungen' });
    expect(await within(table).findByText('Offen')).toBeTruthy();
    expect(within(table).getAllByText('Administration (Ada Admin)')).toHaveLength(2);

    // Filter: nur angenommene
    const filter = screen.getByRole('combobox', { name: 'Status' });
    fireEvent.change(filter, { target: { value: 'ACCEPTED' } });
    harness.detectChanges();
    expect(within(table).queryByRole('button', { name: 'neu@example.org' })).toBeNull();
    expect(within(table).getByRole('button', { name: 'da@example.org' })).toBeTruthy();
    fireEvent.change(filter, { target: { value: 'ALL' } });
    harness.detectChanges();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    // Einladen über das Sheet
    fireEvent.click(screen.getByRole('button', { name: 'Person einladen' }));
    const sheet = await screen.findByRole('dialog', { name: 'Person einladen' });
    const email = within(sheet).getByRole('textbox', { name: /E-Mail-Adresse/ });
    fireEvent.input(email, { target: { value: 'kein-at' } });
    // jsdom schickt das Formular beim Klick auf die Absende-Schaltfläche nicht ab
    fireEvent.submit(email.closest('form')!);
    expect(await within(sheet).findByText('Bitte eine gültige E-Mail-Adresse.')).toBeTruthy();
    fireEvent.input(email, { target: { value: ' gast@example.org ' } });
    fireEvent.submit(email.closest('form')!);
    const invite = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/invitations' }),
    );
    expect(invite.request.body).toEqual({ email: 'gast@example.org' });
    invite.flush({ ...open, id: 'i3', email: 'gast@example.org' });
    await waitFor(() =>
      backend
        .expectOne('/api/admin/invitations')
        .flush([{ ...open, id: 'i3', email: 'gast@example.org' }, open, accepted]),
    );
    backend.expectOne('/api/admin/invitations/policy').flush({ memberQuota: 0 });
    harness.detectChanges();

    // Widerrufen mit Rückfrage
    fireEvent.click(await screen.findByRole('button', { name: 'Widerrufen' }));
    const dialog = await screen.findByRole('dialog', { name: 'Einladung widerrufen?' });
    expect(within(dialog).getByText(/gast@example.org/)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole('button', { name: 'Widerrufen' }));
    await waitFor(() =>
      backend
        .expectOne({ method: 'POST', url: '/api/admin/invitations/i3/revoke' })
        .flush({ ...open, id: 'i3', email: 'gast@example.org', status: 'REVOKED' }),
    );
    harness.detectChanges();
    await waitFor(() => expect(screen.getByText(/lassen sich nicht mehr ändern/)).toBeTruthy());

    // Kontingent für Mitglieder
    fireEvent.input(screen.getByRole('spinbutton', { name: /Kontingent je Mitglied/ }), {
      target: { value: '3' },
    });
    harness.detectChanges();
    fireEvent.click(screen.getByRole('button', { name: 'Kontingent speichern' }));
    const policy = backend.expectOne({ method: 'PUT', url: '/api/admin/invitations/policy' });
    expect(policy.request.body).toEqual({ memberQuota: 3 });
    policy.flush({ memberQuota: 3 });
    const save = () =>
      screen.getByRole('button', { name: 'Kontingent speichern' }) as HTMLButtonElement;
    await waitFor(() => {
      harness.detectChanges();
      expect(save().disabled).toBe(true);
    });

    // Ein geleertes Feld ist keine 0: nichts speichern
    const quota = screen.getByRole('spinbutton', { name: /Kontingent je Mitglied/ });
    fireEvent.input(quota, { target: { value: '5' } });
    harness.detectChanges();
    expect(save().disabled).toBe(false);
    fireEvent.input(quota, { target: { value: '' } });
    harness.detectChanges();
    expect(save().disabled).toBe(true);
  });
});
