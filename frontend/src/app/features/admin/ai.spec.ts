import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { fireEvent, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import type { AiModelConfig, AiOverview } from './admin-api';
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

const ADMIN_OVERVIEW = {
  areas: [{ key: 'ai', openItems: 0 }],
  openItems: 0,
  keycloakConsoleUrl: null,
};

function config(overrides: Partial<AiModelConfig> = {}): AiModelConfig {
  return {
    id: 'c1',
    version: 0,
    purpose: 'chat',
    provider: 'replay',
    model: 'fixtures',
    apiKeyRef: null,
    apiKeyPresent: false,
    region: 'local',
    contextWindow: 128000,
    temperature: 0.3,
    maxIterations: 8,
    dailyQuota: 10,
    concurrency: 4,
    debugAllowed: false,
    active: true,
    tested: true,
    testedAt: '2026-11-26T10:00:00Z',
    providerAllowed: true,
    updatedAt: '2026-11-26T10:00:00Z',
    ...overrides,
  };
}

const MISTRAL = config({
  id: 'c2',
  provider: 'mistral',
  model: 'mistral-medium-3-5',
  apiKeyRef: 'GYMPRINT_AI_KEY_MISTRAL',
  apiKeyPresent: true,
  region: 'eu',
  active: false,
  tested: false,
  testedAt: null,
  providerAllowed: false,
});

function overview(overrides: Partial<AiOverview> = {}): AiOverview {
  return {
    configs: [config(), MISTRAL],
    providers: [
      {
        key: 'mistral',
        allowed: false,
        needsApiKey: true,
        regions: ['eu'],
        defaultChatModel: 'mistral-medium-3-5',
        defaultVoiceModel: 'mistral-small-2603',
        defaultPhotoModel: 'mistral-small-2603',
      },
      {
        key: 'replay',
        allowed: true,
        needsApiKey: false,
        regions: ['local'],
        defaultChatModel: 'fixtures',
        defaultVoiceModel: 'fixtures',
        defaultPhotoModel: 'fixtures',
      },
    ],
    coachEnabled: true,
    today: [{ purpose: 'chat', calls: 20, failures: 1, failing: false }],
    log: [
      {
        id: 'l1',
        at: '2026-11-26T10:00:00Z',
        actorId: 'p1',
        action: 'ai.config.activate',
        targetType: 'ai_model_config',
        targetId: 'c1',
        detail: 'purpose=chat provider=replay region=local model=fixtures',
      },
    ],
    ...overrides,
  };
}

describe('KI-Konfiguration (#96)', () => {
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
      ],
    });
    backend = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  async function open$(data: AiOverview = overview()): Promise<RouterTestingHarness> {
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
    const navigation = ready.navigateByUrl('/admin/ai').catch(() => undefined);
    await waitFor(() => {
      flushI18n();
      backend.expectOne('/api/admin/overview').flush(ADMIN_OVERVIEW);
    });
    await navigation;
    await waitFor(() => backend.expectOne('/api/admin/ai').flush(data));
    ready.detectChanges();
    return ready;
  }

  it('lists configurations, tests one and activates it only after a passed test', async () => {
    const harness = await open$();
    expect(await screen.findByRole('heading', { level: 2, name: 'KI-Konfiguration' })).toBeTruthy();
    const table = screen.getByRole('table', { name: 'Konfigurationen' });
    expect(within(table).getByText('Aktiv')).toBeTruthy();
    expect(within(table).getByText('Nicht getestet')).toBeTruthy();
    expect(screen.getByText('Konfiguration aktiviert')).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    // Mistral wählen: Schlüssel nur als Referenz, Aktivieren gesperrt (nicht getestet, Anbieter gesperrt)
    fireEvent.click(within(table).getByRole('button', { name: /Mistral AI/ }));
    harness.detectChanges();
    const reference = await screen.findByRole('textbox', { name: /Schlüssel-Referenz/ });
    expect((reference as HTMLInputElement).value).toBe('GYMPRINT_AI_KEY_MISTRAL');
    expect(screen.getByText('Im Geheimnisspeicher vorhanden.')).toBeTruthy();
    expect(
      screen.getByText(/Dieser Anbieter ist in dieser Umgebung nicht freigegeben/),
    ).toBeTruthy();
    expect(
      screen.getByText(/wechselt den Anbieter von Aufzeichnungen \(ohne Netz\) zu Mistral AI/),
    ).toBeTruthy();
    expect((screen.getByRole('button', { name: 'Aktivieren' }) as HTMLButtonElement).disabled).toBe(
      true,
    );

    fireEvent.click(screen.getByRole('button', { name: 'Verbindung testen' }));
    const test = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/ai/configs/c2/test' }),
    );
    test.flush({
      passed: false,
      config: MISTRAL,
      checks: [
        {
          check: 'reachable',
          status: 'failed',
          durationMs: 120,
          errorKey: 'error.ai.check.unauthorized',
        },
        { check: 'tool_call', status: 'skipped', durationMs: 0, errorKey: null },
        { check: 'structured_output', status: 'skipped', durationMs: 0, errorKey: null },
        { check: 'anonymization', status: 'skipped', durationMs: 0, errorKey: null },
      ],
    });
    await waitFor(() => backend.expectOne('/api/admin/ai').flush(overview()));
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Verbindungstest nicht bestanden.'));
    harness.detectChanges();
    const results = screen.getByRole('list', { name: 'Ergebnis des Verbindungstests' });
    expect(within(results).getByText('Schlüssel abgelehnt.')).toBeTruthy();
    expect(within(results).getByText('120 ms')).toBeTruthy();
    expect(within(results).getByText('Anonymisierung')).toBeTruthy();
    expect(within(results).getAllByText('Übersprungen')).toHaveLength(3);
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('creates a configuration and keeps the key out of the form values', async () => {
    const harness = await open$(overview({ configs: [] }));
    expect(await screen.findByText(/noch keine Konfiguration/)).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: 'Neue Konfiguration' }));
    harness.detectChanges();
    const model = await screen.findByRole('textbox', { name: /Modell/ });
    expect((model as HTMLInputElement).value).toBe('fixtures');
    expect(screen.queryByRole('textbox', { name: /Schlüssel-Referenz/ })).toBeNull();

    // Mistral braucht eine gültige Referenz, sonst bleibt Speichern gesperrt
    fireEvent.change(screen.getByTestId('ai-provider'), { target: { value: 'mistral' } });
    harness.detectChanges();
    const reference = screen.getByRole('textbox', { name: /Schlüssel-Referenz/ });
    fireEvent.input(reference, { target: { value: 'sk-geheim' } });
    harness.detectChanges();
    expect(screen.getByText(/Beginnt mit GYMPRINT_AI_KEY_/)).toBeTruthy();
    expect((screen.getByRole('button', { name: 'Speichern' }) as HTMLButtonElement).disabled).toBe(
      true,
    );

    fireEvent.input(reference, { target: { value: 'GYMPRINT_AI_KEY_MISTRAL' } });
    harness.detectChanges();
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    const create = await waitFor(() =>
      backend.expectOne({ method: 'POST', url: '/api/admin/ai/configs' }),
    );
    expect(create.request.body).toEqual({
      purpose: 'chat',
      config: {
        provider: 'mistral',
        region: 'eu',
        model: 'mistral-medium-3-5',
        apiKeyRef: 'GYMPRINT_AI_KEY_MISTRAL',
        temperature: 0.3,
        debugAllowed: false,
        contextWindow: 128000,
        maxIterations: 8,
        dailyQuota: 10,
        concurrency: 4,
      },
    });
    create.flush(MISTRAL);
    await waitFor(() => backend.expectOne('/api/admin/ai').flush(overview()));
    await waitFor(() => expect(toast).toHaveBeenCalledWith('Konfiguration gespeichert.'));
  });

  it('asks before switching the coach off for everyone', async () => {
    const harness = await open$();
    const coach = await screen.findByRole('switch', { name: /KI-Trainer für alle/ });
    fireEvent.click(coach);
    harness.detectChanges();
    const ask = await screen.findByRole('dialog', { name: 'KI-Trainer für alle ausschalten?' });
    fireEvent.click(within(ask).getByRole('button', { name: 'Für alle ausschalten' }));
    const put = await waitFor(() =>
      backend.expectOne({ method: 'PUT', url: '/api/admin/ai/coach' }),
    );
    expect(put.request.body).toEqual({ enabled: false });
    put.flush({ enabled: false });
    await waitFor(() =>
      backend.expectOne('/api/admin/ai').flush(overview({ coachEnabled: false })),
    );
    await waitFor(() => expect(toast).toHaveBeenCalledWith('KI-Trainer für alle ausgeschaltet.'));
  });

  it('lists recent runs of everyone with technical details only (#103)', async () => {
    const harness = await open$();
    const runs = await waitFor(() => backend.expectOne('/api/admin/ai/runs'));
    runs.flush([
      {
        ref: 'a1b2c3d4e5f6',
        queuedAt: '2026-11-27T10:00:00Z',
        purpose: 'chat',
        status: 'error',
        errorKey: 'timeout',
        iterations: 2,
        tools: ['generate_workout_plan'],
        toolErrors: ['too_few_exercises'],
        queueWaitMs: 40,
        durationMs: 2500,
        firstTokenMs: 900,
        promptTokens: 1200,
        completionTokens: 300,
      },
    ]);
    harness.detectChanges();
    const table = await screen.findByRole('table', { name: 'Letzte Läufe' });
    expect(within(table).getByText('a1b2c3d4e5f6')).toBeTruthy();
    expect(within(table).getByText('generate_workout_plan')).toBeTruthy();
    expect(within(table).getByText('timeout, too_few_exercises')).toBeTruthy();
    expect(within(table).getByText('Fehler')).toBeTruthy();
    expect(within(table).getByText('2,5 s')).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);
  });

  it('lists costs per person for a month and pages back (#254)', async () => {
    const harness = await open$();
    const first = await waitFor(() =>
      backend.expectOne((request) => request.url === '/api/admin/ai/usage'),
    );
    const month = first.request.params.get('month') ?? '';
    expect(month).toMatch(/^\d{4}-\d{2}$/);
    first.flush({
      month,
      currency: 'USD',
      totalMicros: 3_250_000,
      unpricedCalls: 2,
      people: [
        {
          displayName: 'Sam Sportler',
          email: 'sam@example.org',
          costMicros: 3_000_000,
          calls: 12,
          unpricedCalls: 0,
          tokens: { input: 1000, cacheWrite: 0, cacheRead: 500, output: 200 },
        },
        {
          displayName: null,
          email: null,
          costMicros: 250_000,
          calls: 3,
          unpricedCalls: 2,
          tokens: { input: 10, cacheWrite: 0, cacheRead: 0, output: 5 },
        },
      ],
    });
    harness.detectChanges();
    const table = await screen.findByRole('table', { name: 'Kosten je Person' });
    expect(within(table).getByText('Sam Sportler')).toBeTruthy();
    expect(within(table).getByText('sam@example.org')).toBeTruthy();
    expect(within(table).getByText('1.700')).toBeTruthy();
    expect(screen.getByText(/Summe: 3,25/)).toBeTruthy();
    expect(screen.getByText(/2 Aufrufe ohne hinterlegten Preis/)).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Nächster Monat' })).toHaveProperty('disabled', true);
    await expectNoA11yViolations(harness.fixture.nativeElement);

    fireEvent.click(screen.getByRole('button', { name: 'Voriger Monat' }));
    const previous = await waitFor(() =>
      backend.expectOne((request) => request.url === '/api/admin/ai/usage'),
    );
    const [year, value] = month.split('-').map(Number);
    const expected =
      value === 1 ? `${year - 1}-12` : `${year}-${String(value - 1).padStart(2, '0')}`;
    expect(previous.request.params.get('month')).toBe(expected);
    previous.flush({
      month: expected,
      currency: 'USD',
      totalMicros: 0,
      unpricedCalls: 0,
      people: [],
    });
    harness.detectChanges();
    expect(await screen.findByText('In diesem Monat keine Kosten.')).toBeTruthy();
  });
  it('lists billing per member and lets the operator cover the costs (#255)', async () => {
    const harness = await open$();
    const first = await waitFor(() =>
      backend.expectOne((request) => request.url === '/api/admin/billing'),
    );
    first.flush({
      enabled: true,
      configured: true,
      passThroughDefault: true,
      currency: 'EUR',
      members: [
        {
          id: 'm1',
          displayName: 'Sam Sportler',
          email: 'sam@example.org',
          passThrough: true,
          exemptSince: null,
          passThroughFrom: null,
          status: 'overdue',
          lastPaidAt: '2026-11-01T08:00:00Z',
          lastPaidCents: 734,
          openCents: 1250,
        },
        {
          id: 'm2',
          displayName: 'Ole Ohnekosten',
          email: 'ole@example.org',
          passThrough: false,
          exemptSince: '2026-10-01',
          passThroughFrom: null,
          status: 'none',
          lastPaidAt: null,
          lastPaidCents: null,
          openCents: 0,
        },
      ],
    });
    harness.detectChanges();
    const table = await screen.findByRole('table', { name: 'Abrechnung der KI-Kosten' });
    expect(within(table).getByText('Rechnung offen')).toBeTruthy();
    expect(within(table).getByText(/12,50/)).toBeTruthy();
    expect(within(table).getByText(/Trägt der Betreiber seit/)).toBeTruthy();
    expect(screen.getByText(/Neue Mitglieder: Kosten werden weitergegeben/)).toBeTruthy();
    await expectNoA11yViolations(harness.fixture.nativeElement);

    fireEvent.click(within(table).getByRole('button', { name: 'Betreiber trägt' }));
    harness.detectChanges();
    fireEvent.click(await screen.findByTestId('billing-discard'));
    fireEvent.click(screen.getByTestId('billing-save'));
    const change = await waitFor(() =>
      backend.expectOne(
        (request) =>
          request.method === 'PUT' && request.url === '/api/admin/billing/members/m1/pass-through',
      ),
    );
    expect(change.request.body).toMatchObject({ passThrough: false, discardPending: true });
    expect(change.request.body.effectiveFrom).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    change.flush({});
    await waitFor(() =>
      backend.expectOne('/api/admin/billing').flush({
        enabled: true,
        configured: true,
        passThroughDefault: true,
        currency: 'EUR',
        members: [],
      }),
    );
    expect(toast).toHaveBeenCalledWith('Gespeichert. Die Änderung steht im Protokoll.');
  });
});
