import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Route, Router, TitleStrategy, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { Title } from '@angular/platform-browser';
import { fireEvent, screen, waitFor, within } from '@testing-library/angular';

import { routes } from '../app.routes';
import { AccountService } from '../core/auth/account.service';
import { PrivacyService } from '../core/privacy/privacy.service';
import { RivalOverviewService } from '../core/rivals/rival-overview.service';
import { RivalService } from '../core/rivals/rival.service';
import { registerHelpShortcut } from '../core/shortcuts/help-shortcut';
import { SHORTCUT_CATALOG } from '../core/shortcuts/shortcut-catalog';
import { expectNoA11yViolations } from '../../testing/a11y';
import { provideTestTranslations } from '../../testing/translations';
import { CoachService } from '../core/coach/coach.service';
import { ShellStateService } from './shell-state.service';
import { PwaUpdateService } from '../core/pwa/pwa-update.service';
import { ToastService } from '../shared/ui/toast/toast.service';
import { TranslatedTitleStrategy } from './title-strategy';

/**
 * Alle Routen aus docs/02 §4.3 (mit Beispielwerten für Parameter) und ihr Seitentitel. `/share/:token` liegt seit #62
 * außerhalb des Rahmens (auch ohne Anmeldung erreichbar) und hat einen eigenen Test (`shared-plan-page.spec.ts`).
 */
const DOCUMENTED: readonly [string, string][] = [
  ['/', 'Home'],
  ['/plans', 'Pläne'],
  ['/plans/new', 'Neuer Plan'],
  ['/plans/p1', 'Plan bearbeiten'],
  ['/plans/p1/exercise/e1', 'Übung einstellen'],
  ['/workout', 'Training'],
  ['/history', 'Historie'],
  ['/history/h1', 'Einheit'],
  ['/nutrition', 'Ernährung'],
  ['/coach', 'KI-Trainer'],
  ['/exercises', 'Übungsbibliothek'],
  ['/settings', 'Einstellungen'],
  ['/program', 'Mein Programm'],
  ['/program/proposal', 'Planvorschlag'],
  ['/program/history', 'Versionsverlauf'],
  ['/profile', 'Fitnessprofil'],
  ['/onboarding', 'Erstgespräch'],
  ['/gyms', 'Gyms'],
  ['/gyms/new', 'Gym anlegen'],
  ['/gyms/g1', 'Gym'],
  ['/gyms/g1/edit', 'Geräte pflegen'],
  ['/gyms/g1/history', 'Änderungsverlauf'],
  ['/rivals', 'Kontrahenten'],
  ['/rivals/connect', 'Kontrahent hinzufügen'],
  ['/rivals/r1', 'Kontrahent'],
  ['/admin', 'Administration'],
  ['/statistics', 'Statistik'],
];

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

/** Lädt die Person mit ROLE_ADMIN wirklich in den AccountService (ensureLoaded ist nur gestubbt). */
async function signInAsAdmin() {
  const loading = TestBed.inject(AccountService).load();
  TestBed.inject(HttpTestingController)
    .expectOne('/api/account')
    .flush({
      login: 'admin',
      name: 'Ada Admin',
      email: null,
      authorities: ['ROLE_USER', 'ROLE_ADMIN'],
      appVersion: null,
      id: 'p1',
      language: 'de',
      timeZone: 'Europe/Berlin',
    });
  await loading;
}

describe('Shell', () => {
  beforeEach(() => {
    // Der Rahmen ist nur angemeldet erreichbar (signedInGuard, #42)
    vi.spyOn(AccountService.prototype, 'ensureLoaded').mockResolvedValue({
      login: 'sportler1',
      name: 'Sportler Eins',
      email: null,
      authorities: ['ROLE_USER', 'ROLE_ADMIN'],
      appVersion: null,
      id: 'p1',
      language: 'de',
      timeZone: 'Europe/Berlin',
    });
    // … und die Einwilligung in die aktuellen Datenschutzhinweise (consentGuard, #45)
    vi.spyOn(PrivacyService.prototype, 'ensureStatus').mockResolvedValue({
      currentVersion: 1,
      acceptedVersion: 1,
      acceptedAt: '2026-11-20T08:00:00Z',
      required: false,
    });
    // Kontrahenten-Modus (#115): eingeschaltet, damit die Bereiche erreichbar sind; die Navigation steuert der Test
    vi.spyOn(RivalService.prototype, 'currentStatus').mockResolvedValue('active');
    vi.spyOn(RivalService.prototype, 'start').mockImplementation(() => undefined);
    vi.spyOn(RivalOverviewService.prototype, 'start').mockImplementation(() => undefined);
    TestBed.configureTestingModule({
      providers: [
        provideRouter(routes),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTestTranslations(),
        { provide: TitleStrategy, useClass: TranslatedTitleStrategy },
      ],
    });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('loads every documented area lazily and names it in the heading', async () => {
    const shellChildren = routes.find((route) => route.children)?.children ?? [];
    const areas = shellChildren.filter((route: Route) => route.path !== '');
    expect(areas.every((route) => route.loadChildren && !route.component)).toBe(true);

    const harness = await RouterTestingHarness.create();
    for (const [url, title] of DOCUMENTED) {
      await harness.navigateByUrl(url);
      const heading = harness.routeNativeElement?.ownerDocument.querySelector('h1');
      expect(heading?.textContent?.trim(), url).toBe(title);
    }
  });

  it('shows the frame with landmarks and the bottom navigation on a phone', async () => {
    const harness = await RouterTestingHarness.create('/plans');
    expect(screen.getByRole('banner')).toBeTruthy();
    expect(screen.getByRole('main')).toBeTruthy();
    const nav = screen.getByRole('navigation', { name: 'Hauptnavigation' });
    const links = within(nav)
      .getAllByRole('link')
      .map((link) => link.getAttribute('aria-label') ?? link.textContent?.trim());
    expect(links).toEqual(['Home', 'Pläne', 'KI-Trainer, bereit', 'Ernährung', 'Einstellungen']);
    expect(within(nav).getByRole('link', { name: 'Pläne' }).getAttribute('aria-current')).toBe(
      'page',
    );
    expect(TestBed.inject(Title).getTitle()).toBe('Pläne · Gymprint');
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('shows the full sidebar with statistics and rivals on a desktop', async () => {
    stubWidth(1440);
    const state = TestBed.inject(ShellStateService);
    state.rivalsEnabled.set(true);
    state.rivalsUnread.set(2);
    // Den Zustand der KI-Schaltfläche führt der KI-Store (#101)
    TestBed.inject(CoachService).requireAction('quota', {
      reason: 'coach.quota.reason',
      target: '/coach',
    });
    const harness = await RouterTestingHarness.create('/');
    harness.detectChanges();
    const nav = screen.getByRole('navigation', { name: 'Hauptnavigation' });
    expect(within(nav).getByRole('link', { name: 'Statistik' })).toBeTruthy();
    expect(
      within(nav).getByRole('link', { name: /^Kontrahenten.*2 neue Mitteilungen$/ }),
    ).toBeTruthy();
    expect(
      within(nav).getByRole('link', { name: 'KI-Trainer Aktion nötig: Tageskontingent' }),
    ).toBeTruthy();
    expect(screen.queryByRole('link', { name: 'Zurück' })).toBeNull();
  });

  it('shows the administration in the header on a phone, only for administrators', async () => {
    const harness = await RouterTestingHarness.create('/plans');
    expect(screen.queryByTestId('header-admin')).toBeNull();
    await signInAsAdmin();
    harness.detectChanges();
    const admin = within(screen.getByRole('banner')).getByRole('link', { name: 'Administration' });
    expect(admin.getAttribute('href')).toBe('/admin');
    // Die Bottom-Navigation behält ihre fünf Plätze
    const nav = screen.getByRole('navigation', { name: 'Hauptnavigation' });
    expect(within(nav).getAllByRole('link')).toHaveLength(5);
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('lists the administration last in sidebar and rail for administrators', async () => {
    stubWidth(1440);
    const harness = await RouterTestingHarness.create('/');
    const nav = screen.getByRole('navigation', { name: 'Hauptnavigation' });
    expect(within(nav).queryByRole('link', { name: 'Administration' })).toBeNull();
    await signInAsAdmin();
    harness.detectChanges();
    const labels = within(nav)
      .getAllByRole('link')
      .map((link) => link.textContent?.trim());
    expect(labels.at(-2)).toBe('Administration');
    expect(within(nav).getByRole('link', { name: 'Administration' }).getAttribute('href')).toBe(
      '/admin',
    );
    expect(screen.queryByTestId('header-admin')).toBeNull();
  });

  it('uses the rail on a tablet with the back target of a detail page', async () => {
    stubWidth(1024);
    // Ein Kontrahent (#120) als Detailseite mit Zurück zur Übersicht
    await RouterTestingHarness.create('/rivals/r1');
    const nav = screen.getByRole('navigation', { name: 'Hauptnavigation' });
    expect(within(nav).queryByRole('link', { name: 'Statistik' })).toBeNull();
    expect(screen.getByRole('link', { name: 'Zurück' }).getAttribute('href')).toBe('/rivals');
  });

  it('sends signed-out people to the welcome page and back', async () => {
    vi.mocked(AccountService.prototype.ensureLoaded).mockResolvedValue(null);
    const harness = await RouterTestingHarness.create('/plans');
    expect(TestBed.inject(Router).url).toBe('/welcome');
    expect(screen.queryByRole('navigation')).toBeNull();
    expect(screen.getByRole('button', { name: 'Anmelden' })).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('skips the welcome page when signed in', async () => {
    await RouterTestingHarness.create('/welcome');
    expect(TestBed.inject(Router).url).toBe('/');
  });

  it('asks for consent to the current privacy notice before the app and the workout', async () => {
    vi.spyOn(PrivacyService.prototype, 'ensureStatus').mockResolvedValue({
      currentVersion: 2,
      acceptedVersion: 1,
      acceptedAt: '2026-11-20T08:00:00Z',
      required: true,
    });
    const harness = await RouterTestingHarness.create();
    await harness.navigateByUrl('/plans').catch(() => undefined);
    await waitFor(() => expect(TestBed.inject(Router).url).toBe('/consent?returnUrl=%2Fplans'));
    await harness.navigateByUrl('/workout').catch(() => undefined);
    await waitFor(() => expect(TestBed.inject(Router).url).toBe('/consent?returnUrl=%2Fworkout'));
  });

  it('offers a waiting new version once as a toast besides the status bar', async () => {
    const show = vi.spyOn(ToastService.prototype, 'show');
    const activate = vi.spyOn(PwaUpdateService.prototype, 'activate').mockResolvedValue(true);
    const harness = await RouterTestingHarness.create('/plans');
    const updates = TestBed.inject(PwaUpdateService);
    updates.available.set(true);
    harness.detectChanges();
    const offers = () =>
      show.mock.calls.filter(([message]) => message === 'Eine neue Version von Gymprint ist da.');
    await waitFor(() => expect(offers()).toHaveLength(1));
    const options = offers()[0]![1]!;
    expect(options.actionLabel).toBe('Jetzt aktualisieren');
    options.action!();
    expect(activate).toHaveBeenCalledTimes(1);
    // Nicht bei jeder Änderung erneut
    updates.available.set(false);
    harness.detectChanges();
    updates.available.set(true);
    harness.detectChanges();
    expect(offers()).toHaveLength(1);
    expect(screen.getByText('Neue Version verfügbar')).toBeTruthy();
  });

  it('asks to sign in again when the session expired, without leaving the page', async () => {
    const harness = await RouterTestingHarness.create('/plans');
    const account = TestBed.inject(AccountService);
    const login = vi.spyOn(account, 'login').mockImplementation(() => undefined);
    vi.spyOn(account, 'authenticated').mockReturnValue(true);
    account.markSessionExpired();
    harness.detectChanges();
    // Die Statuszeile ist nicht der einzige Live-Bereich (die Planübersicht meldet ihr Laden)
    expect(
      screen
        .getAllByRole('status')
        .some((status) => status.textContent?.includes('Sitzung abgelaufen')),
    ).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Erneut anmelden' }));
    expect(login).toHaveBeenCalledTimes(1);
    expect(TestBed.inject(Router).url).toBe('/plans');
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('shows the workout without the frame', async () => {
    await RouterTestingHarness.create('/workout');
    expect(screen.queryByRole('navigation')).toBeNull();
    expect(screen.getByRole('main')).toBeTruthy();
  });

  it('opens the shortcut overview with ? and searches with /', async () => {
    vi.stubGlobal('matchMedia', () => ({
      matches: false,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    }));
    TestBed.runInInjectionContext(() => registerHelpShortcut());
    const harness = await RouterTestingHarness.create('/plans');
    fireEvent.keyDown(document.body, { key: '?', shiftKey: true });
    const dialog = await screen.findByRole('dialog', { name: 'Tastaturkürzel' });
    expect(within(dialog).getByText('Übersicht der Tastaturkürzel')).toBeTruthy();
    // Alle Bereiche aus dem Katalog, zuerst „Überall“ mit '/' aus dem Rahmen und '?' aus der App
    const groups = within(dialog).getAllByRole('heading', { level: 3 });
    expect(groups).toHaveLength(SHORTCUT_CATALOG.length);
    expect(groups[0].textContent).toBe('Überall');
    expect(within(dialog).getByText('Suchen')).toBeTruthy();
    fireEvent.keyDown(dialog, { key: 'Escape', keyCode: 27 });
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());

    fireEvent.keyDown(document.body, { key: '/' });
    await harness.fixture.whenStable();
    expect(TestBed.inject(Router).url).toBe('/exercises');
  });

  it('opens the shortcut overview with ? in the workout, which has no frame', async () => {
    stubWidth(390);
    TestBed.runInInjectionContext(() => registerHelpShortcut());
    await RouterTestingHarness.create('/workout');
    fireEvent.keyDown(document.body, { key: '?', shiftKey: true });
    expect(await screen.findByRole('dialog', { name: 'Tastaturkürzel' })).toBeTruthy();
  });
});
