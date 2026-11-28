import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';

import { provideTestTranslations } from '../../../testing/translations';
import { COACH_RECONNECT_DELAY } from '../coach/coach.service';
import { COACH_FETCH } from '../coach/coach-stream';
import { CurrentGymService } from '../gyms/current-gym.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { SyncService } from '../offline/sync.service';
import { SettingsService } from '../settings/settings.service';
import type { Onboarding, OnboardingFieldState } from './onboarding';
import { OnboardingService } from './onboarding.service';

function state(
  fields: Partial<OnboardingFieldState>[] = [],
  extra: Partial<Onboarding> = {},
): Onboarding {
  return {
    id: 'o1',
    conversationId: 'c1',
    status: 'running',
    repeated: false,
    questions: 0,
    remaining: 4,
    pending: { kind: 'open', field: null, chips: [] },
    fields: fields.map((entry) => ({
      field: 'goal',
      required: false,
      status: 'missing',
      value: null,
      confidence: null,
      quote: null,
      ...entry,
    })) as OnboardingFieldState[],
    assumptions: [],
    consent: null,
    working: false,
    proposalId: null,
    startedAt: '2026-11-28T10:00:00Z',
    endedAt: null,
    messages: [
      {
        id: 'm0',
        role: 'assistant',
        content: 'Hallo!',
        sentAt: '2026-11-28T10:00:00Z',
        status: 'done',
        errorKey: null,
        runId: null,
      },
    ],
    ...extra,
  };
}

function streamOf(events: [number, string, unknown][]): Response {
  const body = events
    .map(([id, type, data]) => `id:${id}\nevent:${type}\ndata:${JSON.stringify(data)}\n\n`)
    .join('');
  return new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } });
}

async function settle(): Promise<void> {
  for (let i = 0; i < 8; i++) {
    await new Promise((resolve) => setTimeout(resolve, 0));
    TestBed.tick();
  }
}

function setup(options: { aiEnabled?: boolean } = {}) {
  const responses: Response[] = [];
  const fetchFn = vi.fn(async () => responses.shift() ?? new Response(null, { status: 404 }));
  const currentGym = { setConsent: vi.fn(() => Promise.resolve()) };
  const sync = { sync: vi.fn(() => Promise.resolve()) };
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      provideTestTranslations(),
      { provide: SettingsService, useValue: { aiEnabled: signal(options.aiEnabled ?? true) } },
      { provide: SyncService, useValue: sync },
      { provide: CurrentGymService, useValue: currentGym },
      { provide: COACH_FETCH, useValue: fetchFn },
      { provide: COACH_RECONNECT_DELAY, useValue: () => 0 },
    ],
  });
  sessionStorage.clear();
  return {
    service: TestBed.inject(OnboardingService),
    http: TestBed.inject(HttpTestingController),
    responses,
    fetchFn,
    currentGym,
    sync,
  };
}

describe('OnboardingService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('starts a new conversation when none is open', async () => {
    const { service, http } = setup();
    const started = service.start();
    http
      .expectOne('/api/ai/onboarding/current')
      .flush(null, { status: 204, statusText: 'No Content' });
    await settle();
    const create = http.expectOne({ method: 'POST', url: '/api/ai/onboarding' });
    create.flush(state());
    expect(await started).toBe(true);
    expect(service.messages().map((message) => message.content)).toEqual(['Hallo!']);
  });

  it('continues the open conversation and picks up an answer still being written elsewhere', async () => {
    const { service, http, responses, fetchFn } = setup();
    responses.push(
      streamOf([
        [1, 'token', { text: 'Wie oft ' }],
        [2, 'token', { text: 'trainierst du?' }],
        [3, 'done', { status: 'done' }],
      ]),
    );
    const started = service.start();
    http.expectOne('/api/ai/onboarding/current').flush(
      state([], {
        working: true,
        messages: [
          {
            id: 'a1',
            role: 'assistant',
            content: '',
            sentAt: '2026-11-28T10:01:00Z',
            status: 'streaming',
            errorKey: null,
            runId: 'r1',
          },
        ],
      }),
    );
    expect(await started).toBe(true);
    await settle();
    expect(fetchFn).toHaveBeenCalledWith('/api/ai/runs/r1/events', expect.anything());
    http.expectOne('/api/ai/onboarding/o1').flush(state());
    await settle();
    expect(service.run()).toBeNull();
  });

  it('sends an answer, follows the run and remembers what it understood', async () => {
    const { service, http, responses } = setup();
    const started = service.start();
    http.expectOne('/api/ai/onboarding/current').flush(state([{ field: 'goal' }]));
    await started;

    responses.push(
      streamOf([
        [1, 'token', { text: 'Wie viel Erfahrung hast du?' }],
        [2, 'onboarding', { status: 'running' }],
        [3, 'done', { status: 'done' }],
      ]),
    );
    const sent = service.send('Muskelaufbau, 3 Tage je 60 Minuten');
    const request = http.expectOne('/api/ai/onboarding/o1/messages');
    expect(request.request.body).toEqual({
      text: 'Muskelaufbau, 3 Tage je 60 Minuten',
      chip: null,
    });
    request.flush({
      onboarding: state([{ field: 'goal' }], { working: true }),
      run: { conversationId: 'c1', userMessageId: 'u1', assistantMessageId: 'a1', runId: 'r1' },
      followUp: null,
    });
    expect(await sent).toBe(true);
    expect(service.busy()).toBe(true);
    expect(service.messages().at(-2)).toMatchObject({ id: 'u1', role: 'user' });
    await settle();
    http.expectOne('/api/ai/onboarding/o1').flush(
      state([
        { field: 'goal', status: 'recognized', value: 'hypertrophy' },
        { field: 'days_per_week', status: 'recognized', value: 3 },
      ]),
    );
    await settle();
    expect(service.understood()['u1']).toEqual(['goal', 'days_per_week']);
    expect(service.busy()).toBe(false);
  });

  it('goes straight to the summary for "that is enough" and sends the consent with its version', async () => {
    const { service, http } = setup();
    const started = service.start();
    http.expectOne('/api/ai/onboarding/current').flush(state());
    await started;

    const enough = service.send('Reicht so');
    http
      .expectOne({ method: 'POST', url: '/api/ai/onboarding/o1/enough' })
      .flush(state([], { status: 'summary' }));
    expect(await enough).toBe(true);
    expect(service.state()?.status).toBe('summary');

    const consent = service.consent(false);
    const request = http.expectOne('/api/ai/onboarding/o1/consent');
    expect(request.request.body).toEqual({ granted: false, version: 1 });
    request.flush({ onboarding: state(), run: null, followUp: null });
    expect(await consent).toBe(true);
  });

  it('confirms, writes the gym detection to the device and pulls the profile', async () => {
    const { service, http, currentGym, sync } = setup();
    const started = service.start();
    http.expectOne('/api/ai/onboarding/current').flush(state([], { status: 'summary' }));
    await started;
    const confirmed = service.confirm();
    http.expectOne('/api/ai/onboarding/o1/confirm').flush({
      onboarding: state([], { status: 'confirmed', proposalId: 'p1' }),
      proposal: { proposalId: 'p1' },
      locationDetection: true,
    });
    expect(await confirmed).toBe('p1');
    expect(currentGym.setConsent).toHaveBeenCalledWith(true);
    expect(sync.sync).toHaveBeenCalled();
  });

  it('reports a correction the server rejects and a closed conversation', async () => {
    const { service, http } = setup();
    const started = service.start();
    http.expectOne('/api/ai/onboarding/current').flush(state());
    await started;
    const corrected = service.correct('days_per_week', 9);
    http
      .expectOne({ method: 'PUT', url: '/api/ai/onboarding/o1/fields/days_per_week' })
      .flush(
        { type: 'https://gymprint.app/problems/onboarding-invalid' },
        { status: 400, statusText: 'Bad Request' },
      );
    expect(await corrected).toBe(false);
    expect(service.notice()).toBe('invalid');
  });

  it('offers nothing offline or with the coach switched off', async () => {
    const off = setup({ aiEnabled: false });
    expect(await off.service.start()).toBe(false);
    expect(off.service.notice()).toBe('unavailable');
    off.http.expectNone('/api/ai/onboarding/current');
    TestBed.resetTestingModule();

    const offline = setup();
    TestBed.inject(ConnectivityService).markUnreachable();
    expect(await offline.service.start()).toBe(false);
    expect(offline.service.notice()).toBe('offline');
  });
});
