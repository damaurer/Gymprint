import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { provideTestTranslations } from '../../../testing/translations';
import { ShellStateService } from '../../layout/shell-state.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AccountService } from '../auth/account.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { SettingsService } from '../settings/settings.service';
import { CHAT_MESSAGE_ENTITY, CONVERSATION_ENTITY } from './coach';
import { COACH_FETCH, SseParser } from './coach-stream';
import {
  COACH_RECONNECT_DELAY,
  COACH_STORAGE,
  CoachService,
  reconnectDelay,
} from './coach.service';

/** Ein Ereignisstrom, den der Test Stück für Stück füllt. */
class FakeStream {
  private controller!: ReadableStreamDefaultController<Uint8Array>;
  private readonly encoder = new TextEncoder();
  readonly response = new Response(
    new ReadableStream<Uint8Array>({ start: (controller) => (this.controller = controller) }),
    { status: 200, headers: { 'Content-Type': 'text/event-stream' } },
  );

  event(id: number, type: string, data: unknown): void {
    this.push(`id:${id}\nevent:${type}\ndata:${JSON.stringify(data)}\n\n`);
  }

  push(text: string): void {
    this.controller.enqueue(this.encoder.encode(text));
  }

  close(): void {
    this.controller.close();
  }

  fail(): void {
    this.controller.error(new TypeError('network'));
  }
}

interface FetchCall {
  readonly url: string;
  readonly headers: Record<string, string>;
}

function setup(options: { stored?: string; aiEnabled?: boolean } = {}) {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const calls: FetchCall[] = [];
  const responses: (FakeStream | Response)[] = [];
  const fetchFn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    calls.push({ url: String(input), headers: (init?.headers ?? {}) as Record<string, string> });
    const next = responses.shift();
    if (!next) throw new TypeError('no stream');
    return next instanceof FakeStream ? next.response : next;
  });
  const storage = new Map<string, string>();
  if (options.stored) storage.set('gymprint.coach.run', options.stored);
  const sync = { sync: vi.fn(() => Promise.resolve()) };
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      provideTestTranslations(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => new Date('2026-11-27T08:00:00Z') },
      { provide: PAGE_RELOAD, useValue: vi.fn() },
      {
        provide: AccountService,
        useValue: { account: signal({ id: 'p1' }), sessionExpired: signal(false) },
      },
      { provide: SyncService, useValue: sync },
      { provide: SettingsService, useValue: { aiEnabled: signal(options.aiEnabled ?? true) } },
      {
        provide: ShellStateService,
        useValue: { aiState: signal('ready'), aiDetail: signal<string | null>(null) },
      },
      { provide: COACH_FETCH, useValue: fetchFn },
      { provide: COACH_RECONNECT_DELAY, useValue: () => 0 },
      {
        provide: COACH_STORAGE,
        useValue: {
          getItem: (key: string) => storage.get(key) ?? null,
          setItem: (key: string, value: string) => storage.set(key, value),
          removeItem: (key: string) => storage.delete(key),
        },
      },
    ],
  });
  const store = TestBed.inject(LocalStore);
  return {
    store,
    coach: TestBed.inject(CoachService),
    http: TestBed.inject(HttpTestingController),
    shell: TestBed.inject(ShellStateService),
    toasts: TestBed.inject(ToastService),
    sync,
    calls,
    responses,
    storage,
    async open() {
      await store.open('p1');
      await settle();
    },
  };
}

async function settle(): Promise<void> {
  for (let i = 0; i < 5; i++) {
    await new Promise((resolve) => setTimeout(resolve, 0));
    TestBed.tick();
  }
}

const STARTED = {
  conversationId: 'c1',
  userMessageId: 'u1',
  assistantMessageId: 'a1',
  runId: 'r1',
};

async function send(context: ReturnType<typeof setup>, text = 'Wie trainiere ich Rücken?') {
  const sent = context.coach.send(text);
  const request = context.http.expectOne({ method: 'POST' });
  expect(request.request.url).toMatch(/^\/api\/ai\/conversations\/[0-9a-f-]+\/messages$/);
  expect(request.request.body).toEqual({ text });
  request.flush(STARTED, { status: 202, statusText: 'Accepted' });
  return sent;
}

describe('SseParser', () => {
  it('reads events across chunk boundaries and skips heartbeats', () => {
    const parser = new SseParser();
    expect(parser.feed('id:1\nevent:tok')).toEqual([]);
    expect(parser.feed('en\ndata:{"text":"Hal"}\n\n:heartbeat\n\nid: 2\nevent: token\n')).toEqual([
      { id: 1, type: 'token', data: { text: 'Hal' } },
    ]);
    expect(parser.feed('data:{"text":"lo"}\r\n\r\n')).toEqual([
      { id: 2, type: 'token', data: { text: 'lo' } },
    ]);
  });

  it('keeps going on broken data', () => {
    expect(new SseParser().feed('event:done\ndata:{kaputt\n\n')).toEqual([
      { id: null, type: 'done', data: {} },
    ]);
  });
});

describe('reconnectDelay', () => {
  it('backs off up to 15 seconds', () => {
    expect([0, 1, 2, 3, 4, 9].map(reconnectDelay)).toEqual([1000, 2000, 4000, 8000, 15000, 15000]);
  });
});

describe('CoachService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('streams an answer with chips and reports it as a toast outside the chat', async () => {
    const context = setup();
    await context.open();
    const stream = new FakeStream();
    context.responses.push(stream);

    expect(await send(context)).toBe(true);
    await settle();
    expect(context.coach.active()).toBe(true);
    expect(context.shell.aiState()).toBe('working');
    expect(context.sync.sync).toHaveBeenCalled();
    expect(context.calls[0].url).toBe('/api/ai/runs/r1/events');
    expect(context.calls[0].headers['Last-Event-ID']).toBeUndefined();

    stream.event(1, 'snapshot', { content: '', status: 'queued' });
    stream.event(2, 'queued', { position: 2 });
    await settle();
    expect(context.coach.status()).toBe('queued');
    expect(context.coach.run()?.position).toBe(2);

    stream.event(3, 'started', {});
    stream.event(4, 'token', { text: 'Dein ' });
    stream.event(5, 'tool_started', {
      name: 'generate_workout_plan',
      label: 'Trainingsplan erstellt',
    });
    await settle();
    expect(context.coach.status()).toBe('writing');
    expect(context.coach.messages().map((m) => [m.role, m.content, m.status])).toEqual([
      ['user', 'Wie trainiere ich Rücken?', 'done'],
      ['assistant', 'Dein ', 'streaming'],
    ]);
    expect(context.coach.messages()[1].actions).toEqual([
      {
        name: 'generate_workout_plan',
        label: 'Trainingsplan erstellt',
        state: 'running',
        planId: null,
      },
    ]);

    stream.event(6, 'tool_finished', {
      name: 'generate_workout_plan',
      label: 'Trainingsplan erstellt',
      success: true,
      planId: 'p-9',
    });
    stream.event(7, 'token', { text: 'Plan steht.' });
    stream.event(8, 'done', { status: 'done' });
    await settle();

    const answer = context.coach.messages()[1];
    expect(answer.content).toBe('Dein Plan steht.');
    expect(answer.status).toBe('done');
    expect(answer.actions[0]).toMatchObject({ state: 'success', planId: 'p-9' });
    expect(context.coach.active()).toBe(false);
    expect(context.shell.aiState()).toBe('ready');
    expect(context.storage.has('gymprint.coach.run')).toBe(false);
    expect(context.toasts.toasts().map((toast) => [toast.message, toast.actionLabel])).toEqual([
      ['KI hat geantwortet', 'Chat öffnen'],
    ]);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    context.toasts.toasts()[0].action?.();
    expect(navigate).toHaveBeenCalledWith('/coach');
  });

  it('shows no toast while the chat is visible and drops the run once the mirror has the answer', async () => {
    const context = setup();
    await context.open();
    const detach = context.coach.attachView();
    const stream = new FakeStream();
    context.responses.push(stream);
    await send(context, 'Hallo');
    await settle();
    stream.event(1, 'token', { text: 'Hi!' });
    stream.event(2, 'done', { status: 'done' });
    await settle();
    expect(context.toasts.toasts()).toEqual([]);
    expect(context.coach.run()).not.toBeNull();

    const db = await context.store.database();
    await db.records(CONVERSATION_ENTITY).put({
      id: 'c1',
      title: null,
      lastActivityAt: '2026-11-27T08:00:00Z',
      fieldClock: {},
    });
    await db.records(CHAT_MESSAGE_ENTITY).bulkPut([
      message('u1', 'user', 'Hallo', '2026-11-27T08:00:00Z'),
      {
        ...message('a1', 'assistant', 'Hi!', '2026-11-27T08:00:00.001Z'),
        runId: 'r1',
        actions: [{ name: 'get_statistics', success: false, planId: null }],
      },
    ]);
    await settle();
    expect(context.coach.run()).toBeNull();
    expect(context.coach.conversationId()).toBe('c1');
    expect(context.coach.messages().map((m) => m.content)).toEqual(['Hallo', 'Hi!']);
    expect(context.coach.messages()[1].actions).toEqual([
      { name: 'get_statistics', label: null, state: 'error', planId: null },
    ]);
    detach();
  });

  it('reconnects after a dropped connection with Last-Event-ID', async () => {
    const context = setup();
    await context.open();
    const first = new FakeStream();
    const second = new FakeStream();
    context.responses.push(first, second);
    await send(context);
    await settle();
    first.event(1, 'snapshot', { content: '', status: 'running' });
    first.event(2, 'token', { text: 'Teil eins, ' });
    await settle();
    first.fail();
    await settle();

    expect(context.calls.map((call) => call.headers['Last-Event-ID'])).toEqual([undefined, '2']);
    second.event(3, 'token', { text: 'Teil zwei.' });
    second.event(4, 'done', { status: 'done' });
    await settle();
    expect(context.coach.messages()[1].content).toBe('Teil eins, Teil zwei.');
  });

  it('shows an answer stopped before any text as cancelled, like the server', async () => {
    const context = setup();
    await context.open();
    const stream = new FakeStream();
    context.responses.push(stream);
    await send(context);
    await settle();
    stream.event(1, 'snapshot', { content: '', status: 'queued' });
    stream.event(2, 'done', { status: 'cancelled' });
    await settle();

    expect(context.coach.messages()[1]).toMatchObject({
      status: 'error',
      errorKey: 'cancelled',
      content: '',
    });
  });

  it('turns the button red after an error elsewhere and offers to send again', async () => {
    const context = setup();
    await context.open();
    const stream = new FakeStream();
    context.responses.push(stream);
    await send(context, 'Frage');
    await settle();
    stream.event(1, 'error', { reason: 'timeout' });
    await settle();

    expect(context.coach.messages()[1]).toMatchObject({ status: 'error', errorKey: 'timeout' });
    expect(context.shell.aiState()).toBe('error');
    context.coach.attachView();
    await settle();
    expect(context.shell.aiState()).toBe('ready');

    const again = context.coach.retry('a1');
    const request = context.http.expectOne({ method: 'POST' });
    expect(request.request.body).toEqual({ text: 'Frage' });
    request.flush({ ...STARTED, runId: 'r2', userMessageId: 'u2', assistantMessageId: 'a2' });
    expect(await again).toBe(true);
  });

  it('shows the quota with its reset time and lights the button yellow', async () => {
    const context = setup();
    await context.open();
    const sent = context.coach.send('Noch eine Frage');
    context.http.expectOne({ method: 'POST' }).flush(
      {
        type: 'https://gymprint.app/problems/ai-quota-exceeded',
        resetAt: '2099-01-01T00:00:00Z',
      },
      { status: 429, statusText: 'Too Many Requests' },
    );
    expect(await sent).toBe(false);
    await settle();

    expect(context.coach.notice()).toEqual({ kind: 'quota', resetAt: '2099-01-01T00:00:00Z' });
    expect(context.coach.canSend()).toBe(false);
    expect(context.shell.aiState()).toBe('action');
    expect(context.shell.aiDetail()).toBe('Tageskontingent');
    expect(context.coach.actionsNeeded().get('quota')).toEqual({
      reason: 'coach.quota.reason',
      target: '/coach',
    });
  });

  it('points to billing when the coach is locked for payment (#255)', async () => {
    const context = setup();
    await context.open();
    const sent = context.coach.send('Frage');
    context.http.expectOne({ method: 'POST' }).flush(
      {
        type: 'https://gymprint.app/problems/ai-unavailable',
        errorKey: 'error.ai.unavailable',
        reason: 'payment_required',
      },
      { status: 503, statusText: 'Service Unavailable' },
    );
    expect(await sent).toBe(false);
    await settle();

    expect(context.coach.notice()).toEqual({ kind: 'unavailable', reason: 'payment_required' });
    expect(context.coach.actionsNeeded().get('billing')).toEqual({
      reason: 'coach.billing.reason',
      target: '/settings/ai-usage',
    });
  });

  it('follows the run of another device on 409', async () => {
    const context = setup();
    await context.open();
    const stream = new FakeStream();
    context.responses.push(stream);
    const sent = context.coach.send('Frage');
    context.http
      .expectOne({ method: 'POST' })
      .flush(
        { type: 'https://gymprint.app/problems/ai-busy', runId: 'other' },
        { status: 409, statusText: 'Conflict' },
      );
    expect(await sent).toBe(false);
    await settle();
    expect(context.coach.notice()).toEqual({ kind: 'busy' });
    expect(context.calls[0].url).toBe('/api/ai/runs/other/events');
    stream.event(1, 'done', { status: 'done' });
    await settle();
    expect(context.coach.notice()).toBeNull();
  });

  it('picks up an answer after reloading the app (acceptance criterion 4)', async () => {
    const context = setup({
      stored: JSON.stringify({
        profileId: 'p1',
        runId: 'r1',
        conversationId: 'c1',
        userMessageId: 'u1',
        assistantMessageId: 'a1',
        userText: 'Frage',
        sentAt: '2026-11-27T08:00:00Z',
      }),
    });
    const stream = new FakeStream();
    context.responses.push(stream);
    await context.open();
    context.coach.start();
    await settle();

    expect(context.calls.map((call) => call.url)).toEqual(['/api/ai/runs/r1/events']);
    stream.event(1, 'snapshot', { content: 'Die ganze Antwort.', status: 'done' });
    stream.event(2, 'done', { status: 'done' });
    await settle();
    expect(context.coach.messages().map((m) => m.content)).toEqual(['Frage', 'Die ganze Antwort.']);
    expect(context.storage.has('gymprint.coach.run')).toBe(false);
  });

  it('connects to an answer still streaming in the mirror, but only once', async () => {
    const context = setup();
    await context.open();
    const db = await context.store.database();
    await db.records(CHAT_MESSAGE_ENTITY).put({
      ...message('a7', 'assistant', 'Halb', '2026-11-27T08:00:00Z'),
      status: 'streaming',
      runId: 'r7',
    });
    await settle();
    context.responses.push(new Response(null, { status: 404 }));
    context.coach.start();
    await settle();
    expect(context.calls.map((call) => call.url)).toEqual(['/api/ai/runs/r7/events']);

    document.dispatchEvent(new Event('visibilitychange'));
    await settle();
    expect(context.calls).toHaveLength(1);
  });

  it('leaves the conversations of the first-plan conversation out of the chat (#112)', async () => {
    const context = setup();
    await context.open();
    const db = await context.store.database();
    await db.records(CONVERSATION_ENTITY).put({
      id: 'chat',
      title: null,
      lastActivityAt: '2026-11-27T07:00:00Z',
      fieldClock: {},
    });
    await db.records(CONVERSATION_ENTITY).put({
      id: 'onb',
      title: null,
      lastActivityAt: '2026-11-27T08:00:00Z',
      onboarding: true,
      fieldClock: {},
    });
    await db.records(CHAT_MESSAGE_ENTITY).put({
      ...message('o1', 'assistant', 'Halb', '2026-11-27T08:00:00Z'),
      conversationId: 'onb',
      status: 'streaming',
      runId: 'r9',
    });
    await db.records(CHAT_MESSAGE_ENTITY).put({
      ...message('m1', 'user', 'Frage', '2026-11-27T07:00:00Z'),
      conversationId: 'chat',
    });
    await settle();
    expect(context.coach.history().map((c) => c.id)).toEqual(['chat']);
    context.coach.start();
    await settle();
    expect(context.calls).toHaveLength(0);
  });

  it('sends nothing offline or when the coach is switched off', async () => {
    const off = setup({ aiEnabled: false });
    await off.open();
    expect(await off.coach.send('Hallo')).toBe(false);
    off.http.expectNone({ method: 'POST' });
    TestBed.resetTestingModule();

    const offline = setup();
    await offline.open();
    TestBed.inject(ConnectivityService).markUnreachable();
    expect(await offline.coach.send('Hallo')).toBe(false);
    offline.http.expectNone({ method: 'POST' });
  });

  it('starts with an empty chat on opening the app and keeps earlier ones in the history', async () => {
    const context = setup();
    await context.open();
    const db = await context.store.database();
    await db.records(CONVERSATION_ENTITY).bulkPut([
      { id: 'c1', title: null, lastActivityAt: '2026-11-27T07:00:00Z', fieldClock: {} },
      { id: 'c2', title: 'Rücken', lastActivityAt: '2026-11-26T07:00:00Z', fieldClock: {} },
      { id: 'c3', title: null, lastActivityAt: '2026-11-28T07:00:00Z', fieldClock: {} },
    ]);
    await db.records(CHAT_MESSAGE_ENTITY).bulkPut([
      message(
        'u1',
        'user',
        `  Wie   trainiere\nich ${'sehr '.repeat(30)}Beine?`,
        '2026-11-27T07:00:00Z',
      ),
      message('a1', 'assistant', 'So.', '2026-11-27T07:00:00.001Z'),
      {
        ...message('u2', 'user', 'Rückenübungen?', '2026-11-26T07:00:00Z'),
        conversationId: 'c2',
      },
    ]);
    await settle();
    // Neu geöffnet: leerer Chat, frühere Konversationen in der Historie (ohne leere)
    expect(context.coach.messages()).toEqual([]);
    const history = context.coach.history();
    expect(history.map((c) => c.id)).toEqual(['c1', 'c2']);
    expect(history[0].title?.startsWith('Wie trainiere ich sehr')).toBe(true);
    expect(history[0].title?.endsWith('…')).toBe(true);
    expect(history[0].title?.length).toBe(80);
    expect(history[0].messageCount).toBe(2);
    expect(history[1].title).toBe('Rücken');

    context.coach.openConversation('c1');
    expect(context.coach.conversationId()).toBe('c1');
    expect(context.coach.messages().map((m) => m.id)).toEqual(['u1', 'a1']);

    // Weitere Fragen gehen in die geöffnete Konversation
    context.responses.push(new FakeStream());
    const sent = context.coach.send('Und Waden?');
    const request = context.http.expectOne({ method: 'POST' });
    expect(request.request.url).toBe('/api/ai/conversations/c1/messages');
    request.flush(STARTED);
    await sent;

    context.coach.newConversation();
    expect(context.coach.conversationId()).not.toBe('c1');
    expect(context.coach.messages().map((m) => m.id)).toEqual([]);
  });

  it('deletes one conversation and starts anew when it was open', async () => {
    const context = setup();
    await context.open();
    context.coach.openConversation('c1');
    const deleted = context.coach.deleteConversation('c1');
    context.http.expectOne({ method: 'DELETE', url: '/api/ai/conversations/c1' }).flush(null);
    expect(await deleted).toBe(true);
    expect(context.coach.conversationId()).not.toBe('c1');
    expect(context.sync.sync).toHaveBeenCalled();

    const failed = context.coach.deleteConversation('c2');
    context.http
      .expectOne({ method: 'DELETE', url: '/api/ai/conversations/c2' })
      .flush({}, { status: 500, statusText: 'Error' });
    expect(await failed).toBe(false);
    expect(context.coach.notice()).toEqual({ kind: 'failed' });
  });

  it('clears the history on all devices', async () => {
    const context = setup();
    await context.open();
    const before = context.coach.conversationId();
    const cleared = context.coach.clear();
    context.http.expectOne({ method: 'DELETE', url: '/api/ai/conversations' }).flush(null);
    expect(await cleared).toBe(true);
    expect(context.coach.conversationId()).not.toBe(before);
    expect(context.sync.sync).toHaveBeenCalled();
  });
});

function message(id: string, role: 'user' | 'assistant', content: string, sentAt: string) {
  return {
    id,
    conversationId: 'c1',
    role,
    content,
    sentAt,
    status: 'done',
    errorKey: null,
    runId: null,
    fieldClock: {},
  };
}
