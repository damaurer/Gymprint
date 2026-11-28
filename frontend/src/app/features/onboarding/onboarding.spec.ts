import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { AccountService } from '../../core/auth/account.service';
import { COACH_FETCH } from '../../core/coach/coach-stream';
import { COACH_RECONNECT_DELAY } from '../../core/coach/coach.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import {
  INDEXED_DB,
  LOCAL_NOW,
  LocalStore,
  STORAGE_MANAGER,
} from '../../core/offline/local-store.service';
import { SyncService } from '../../core/offline/sync.service';
import type { Onboarding, OnboardingFieldState } from '../../core/onboarding/onboarding';
import { SettingsService } from '../../core/settings/settings.service';
import { OnboardingPage } from './onboarding';

const OWNER = '11111111-1111-4111-8111-111111111111';

function field(
  name: OnboardingFieldState['field'],
  status: OnboardingFieldState['status'],
  value: unknown = null,
  required = false,
): OnboardingFieldState {
  return { field: name, required, status, value, confidence: null, quote: null };
}

function state(extra: Partial<Onboarding> = {}): Onboarding {
  return {
    id: 'o1',
    conversationId: 'c1',
    status: 'running',
    repeated: false,
    questions: 1,
    remaining: 3,
    pending: {
      kind: 'field',
      field: 'experience',
      chips: [
        { label: 'Einsteiger', value: 'beginner' },
        { label: 'Fortgeschritten', value: 'intermediate' },
      ],
    },
    fields: [
      field('goal', 'recognized', 'hypertrophy', true),
      field('experience', 'missing', null, true),
      field('days_per_week', 'recognized', 3, true),
      field('session_minutes', 'recognized', 60, true),
    ],
    assumptions: [],
    consent: null,
    working: false,
    proposalId: null,
    startedAt: '2026-11-28T10:00:00Z',
    endedAt: null,
    messages: [
      message('m0', 'assistant', 'Hallo! Was möchtest du erreichen?'),
      message('u1', 'user', 'Muskelaufbau, 3 Tage je 60 Minuten'),
      message('m1', 'assistant', 'Wie viel Erfahrung hast du?'),
    ],
    ...extra,
  };
}

function message(id: string, role: 'user' | 'assistant', content: string) {
  return {
    id,
    role,
    content,
    sentAt: `2026-11-28T10:0${id.at(-1)}:${role === 'user' ? '30' : '00'}Z`,
    status: 'done' as const,
    errorKey: null,
    runId: null,
  };
}

async function setup(options: { online?: boolean } = {}) {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: false,
    media: query,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  sessionStorage.clear();
  const view = await render(OnboardingPage, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => new Date('2026-11-28T10:00:00Z') },
      { provide: AccountService, useValue: { account: signal({ id: OWNER }) } },
      { provide: SyncService, useValue: { sync: vi.fn(() => Promise.resolve()) } },
      { provide: SettingsService, useValue: { aiEnabled: signal(true) } },
      { provide: CurrentGymService, useValue: { setConsent: vi.fn(() => Promise.resolve()) } },
      { provide: COACH_FETCH, useValue: vi.fn(async () => new Response(null, { status: 404 })) },
      { provide: COACH_RECONNECT_DELAY, useValue: () => 0 },
    ],
    configureTestBed: () => {
      if (options.online === false) TestBed.inject(ConnectivityService).markUnreachable();
    },
  });
  await TestBed.inject(LocalStore).open(OWNER);
  return { view, http: TestBed.inject(HttpTestingController) };
}

describe('OnboardingPage', () => {
  afterEach(() => {
    TestBed.resetTestingModule();
    vi.unstubAllGlobals();
  });

  it('shows the conversation with progress, chips, "that is enough" and what it knows so far', async () => {
    const { http, view } = await setup();
    await waitFor(() => http.expectOne('/api/ai/onboarding/current').flush(state()));
    expect(
      await within(await screen.findByTestId('onboarding-messages')).findByText(
        'Wie viel Erfahrung hast du?',
      ),
    ).toBeTruthy();
    expect(screen.getByTestId('onboarding-progress').textContent).toContain('Noch etwa 3 Fragen');
    const chips = screen.getByRole('list', { name: 'Antwortvorschläge' });
    expect(
      within(chips)
        .getAllByRole('button')
        .map((chip) => chip.textContent?.trim()),
    ).toEqual(['Einsteiger', 'Fortgeschritten', 'Reicht so, erstell den Plan']);
    const known = screen.getByTestId('onboarding-known');
    expect(within(known).getByText('Muskelaufbau')).toBeTruthy();
    expect(within(known).getByText('3 Tage')).toBeTruthy();
    await expectNoA11yViolations(view.container);

    fireEvent.click(within(chips).getByRole('button', { name: 'Einsteiger' }));
    const sent = http.expectOne('/api/ai/onboarding/o1/messages');
    expect(sent.request.body).toEqual({ text: 'Einsteiger', chip: 'beginner' });
    sent.flush({ onboarding: state(), run: null, followUp: null });

    fireEvent.click(
      within(await screen.findByRole('list', { name: 'Antwortvorschläge' })).getByRole('button', {
        name: 'Reicht so, erstell den Plan',
      }),
    );
    (await waitFor(() => http.expectOne('/api/ai/onboarding/o1/enough'))).flush(
      state({ status: 'summary' }),
    );
    view.fixture.destroy();
  });

  it('asks for consent in a card', async () => {
    const { http } = await setup();
    await waitFor(() =>
      http
        .expectOne('/api/ai/onboarding/current')
        .flush(
          state({ consent: 'open', pending: { kind: 'consent', field: 'limitations', chips: [] } }),
        ),
    );
    const card = await screen.findByTestId('onboarding-consent');
    expect(within(card).getByText(/im Fitnessprofil jederzeit ändern/)).toBeTruthy();
    expect(screen.queryByRole('list', { name: 'Antwortvorschläge' })).toBeNull();
    fireEvent.click(within(card).getByRole('button', { name: 'Ja, verwenden' }));
    const request = http.expectOne('/api/ai/onboarding/o1/consent');
    expect(request.request.body).toEqual({ granted: true, version: 1 });
  });

  it('marks assumptions in the summary and corrects a row in a sheet', async () => {
    const { http } = await setup();
    await waitFor(() =>
      http.expectOne('/api/ai/onboarding/current').flush(
        state({
          status: 'summary',
          remaining: 0,
          pending: { kind: 'summary', field: null, chips: [] },
          fields: [
            field('goal', 'recognized', 'hypertrophy', true),
            field('experience', 'assumed', 'beginner', true),
            field('days_per_week', 'recognized', 3, true),
            field('session_minutes', 'recognized', 60, true),
          ],
          assumptions: ['experience'],
        }),
      ),
    );
    const summary = await screen.findByTestId('onboarding-summary');
    const experience = summary.querySelector('[data-field="experience"]') as HTMLElement;
    expect(within(experience).getByText('Annahme')).toBeTruthy();
    expect(screen.getByTestId('onboarding-progress').textContent).toContain('Zusammenfassung');

    fireEvent.click(within(experience).getByRole('button', { name: 'Erfahrung ändern' }));
    const sheet = await screen.findByRole('dialog');
    fireEvent.click(within(sheet).getByRole('button', { name: 'Fortgeschritten' }));
    fireEvent.click(within(sheet).getByRole('button', { name: 'Übernehmen' }));
    const correction = await waitFor(() =>
      http.expectOne({ method: 'PUT', url: '/api/ai/onboarding/o1/fields/experience' }),
    );
    expect(correction.request.body).toEqual({ value: 'intermediate' });
    correction.flush(state({ status: 'summary' }));

    fireEvent.click(await screen.findByRole('button', { name: 'Stimmt so, Plan erstellen' }));
    http.expectOne('/api/ai/onboarding/o1/confirm').flush({
      onboarding: state({ status: 'confirmed', proposalId: 'p1', pending: null }),
      proposal: { proposalId: 'p1' },
      locationDetection: null,
    });
    expect(await screen.findByText('Plan wird erstellt …')).toBeTruthy();
  });

  it('is locked offline and offers the form', async () => {
    const { http } = await setup({ online: false });
    const locked = await screen.findByTestId('onboarding-locked');
    expect(within(locked).getByText(/Das Formular geht auch offline/)).toBeTruthy();
    expect(within(locked).getByRole('link', { name: 'Formular öffnen' })).toBeTruthy();
    http.expectNone('/api/ai/onboarding/current');
  });
});
