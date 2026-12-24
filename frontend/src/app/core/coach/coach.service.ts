import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  DOCUMENT,
  DestroyRef,
  Injectable,
  InjectionToken,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { Router } from '@angular/router';
import { TranslateService } from '@ngx-translate/core';
import { firstValueFrom } from 'rxjs';

import { AccountService } from '../auth/account.service';
import { BILLING_REASONS, BILLING_ROUTE } from '../billing/billing';
import { ConnectivityService } from '../offline/connectivity.service';
import { LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { SettingsService } from '../settings/settings.service';
import { ShellStateService } from '../../layout/shell-state.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import {
  CHAT_MESSAGE_ENTITY,
  CONVERSATION_ENTITY,
  byLastActivity,
  bySentAt,
  type ChatMessageRecord,
  type ConversationRecord,
} from './coach';
import { COACH_FETCH, RunStreamError, readRunEvents, type RunStreamEvent } from './coach-stream';

/** Höchstlänge einer Nachricht wie `ChatMessage.MAX_USER_TEXT`. */
export const COACH_MAX_TEXT = 4_000;

/** Wartezeit vor dem nächsten Verbindungsversuch: 1 s, 2 s, 4 s … höchstens 15 s. */
export function reconnectDelay(attempt: number): number {
  return Math.min(15_000, 1_000 * 2 ** Math.min(attempt, 4));
}

/** Wartezeit je Versuch (Tests: sofort). */
export const COACH_RECONNECT_DELAY = new InjectionToken<(attempt: number) => number>(
  'COACH_RECONNECT_DELAY',
  { providedIn: 'root', factory: () => reconnectDelay },
);

/** Ein Chip unter einer Antwort (FA-AI-07). `label` kommt live vom Server, aus dem Spiegel über `coach.tool.<name>`. */
export interface CoachAction {
  readonly name: string;
  readonly label: string | null;
  readonly state: 'running' | 'success' | 'error';
  readonly planId: string | null;
  /** Ausgang des Werkzeugs (#102), z. B. `proposed`; wählt den Text `coach.tool.<name>_<outcome>`. */
  readonly outcome?: string | null;
}

export interface CoachMessage {
  readonly id: string;
  readonly role: 'user' | 'assistant';
  readonly content: string;
  readonly sentAt: string;
  readonly status: 'streaming' | 'done' | 'error';
  readonly errorKey: string | null;
  readonly actions: readonly CoachAction[];
}

export type RunPhase = 'queued' | 'running' | 'done' | 'cancelled' | 'error';

/** Ein Lauf, den dieses Gerät verfolgt: Text und Chips aus dem Ereignisstrom, bis der Spiegel den Endstand hat. */
export interface LiveRun {
  readonly runId: string;
  readonly conversationId: string | null;
  readonly userMessageId: string | null;
  readonly assistantMessageId: string | null;
  readonly userText: string | null;
  readonly sentAt: string;
  readonly content: string;
  readonly actions: readonly CoachAction[];
  readonly phase: RunPhase;
  readonly position: number | null;
  readonly errorKey: string | null;
}

/** Hinweis, der den Eingabebereich ergänzt oder ersetzt (FA-AI-16). */
export type CoachNotice =
  | { readonly kind: 'quota'; readonly resetAt: string }
  | { readonly kind: 'busy' }
  | { readonly kind: 'rateLimited' }
  | { readonly kind: 'unavailable'; readonly reason: string | null }
  | { readonly kind: 'failed' };

/**
 * „Aktion nötig“ (gelb, FA-AI-13): Grund als Übersetzungsschlüssel und Ziel als Route. Erster Grund ist das
 * erschöpfte Tageskontingent; #102 (Übungsvorschlag) und #108 (Planvorschlag) melden ihre über
 * {@link CoachService.requireAction} an.
 */
export interface CoachActionNeeded {
  readonly reason: string;
  readonly target: string;
}

export type CoachStatus = 'ready' | 'writing' | 'queued';

/** Eintrag der Chat-Historie: eine frühere Konversation mit Titel aus der ersten Frage. */
export interface CoachConversation {
  readonly id: string;
  /** Titel des Servers, sonst die erste eigene Nachricht; `null` ohne beides. */
  readonly title: string | null;
  readonly lastActivityAt: string;
  readonly messageCount: number;
}

/** Höchstlänge eines abgeleiteten Titels in der Historie. */
export const COACH_TITLE_LENGTH = 80;

/** Speicher für den verfolgten Lauf (überlebt Neuladen, Abnahmekriterium 4); Tests geben einen eigenen. */
export const COACH_STORAGE = new InjectionToken<
  Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>
>('COACH_STORAGE', {
  providedIn: 'root',
  factory: () => {
    const view = inject(DOCUMENT).defaultView;
    return {
      getItem: (key) => {
        try {
          return view?.localStorage.getItem(key) ?? null;
        } catch {
          return null;
        }
      },
      setItem: (key, value) => {
        try {
          view?.localStorage.setItem(key, value);
        } catch {
          // ohne Speicher hilft der Spiegel (Status „streaming“)
        }
      },
      removeItem: (key) => {
        try {
          view?.localStorage.removeItem(key);
        } catch {
          // siehe oben
        }
      },
    };
  },
});

const RUN_KEY = 'gymprint.coach.run';
/** Ab dieser Länge des verbleibenden Tages kein Zeitgeber für die Freigabe (setTimeout-Grenze, Ruhezustand). */
const MAX_TIMER_MS = 24 * 60 * 60_000;

/** Antwort von `POST /api/ai/conversations/{id}/messages`. */
interface StartedRun {
  readonly conversationId: string;
  readonly userMessageId: string;
  readonly assistantMessageId: string;
  readonly runId: string;
}

interface StoredRun {
  readonly profileId: string | null;
  readonly runId: string;
  readonly conversationId: string | null;
  readonly userMessageId: string | null;
  readonly assistantMessageId: string | null;
  readonly userText: string | null;
  readonly sentAt: string;
}

const ACTIVE: ReadonlySet<RunPhase> = new Set(['queued', 'running']);

/**
 * KI-Store (#101, docs/02 §4.2): Verlauf aus dem Spiegel (auch offline lesbar, FA-AI-10, FA-AI-15), dazu der Lauf,
 * den dieses Gerät verfolgt. Senden, Abbrechen und „Chat leeren“ gehen an die API aus #98; den Text liefert der
 * Ereignisstrom mit Wiederaufnahme über `Last-Event-ID`. Beim Start, bei Rückkehr in den Vordergrund und wenn die
 * Verbindung zurückkommt, verbindet er sich mit einem noch laufenden Lauf (Abnahmekriterium 4). Er speist die
 * KI-Schaltfläche (FA-AI-13) und meldet fertige Antworten außerhalb des Chats als Toast.
 */
@Injectable({ providedIn: 'root' })
export class CoachService {
  private readonly http = inject(HttpClient);
  private readonly fetchFn = inject(COACH_FETCH);
  private readonly retryDelay = inject(COACH_RECONNECT_DELAY);
  private readonly storage = inject(COACH_STORAGE);
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly connectivity = inject(ConnectivityService);
  private readonly settings = inject(SettingsService);
  private readonly account = inject(AccountService);
  private readonly shell = inject(ShellStateService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly document = inject(DOCUMENT);

  /** Alle gespiegelten Konversationen, auch die der Erstgespräche (#112). */
  private readonly allConversations = this.store.live<ConversationRecord[]>(
    async (db) =>
      ((await db.records(CONVERSATION_ENTITY).toArray()) as unknown as ConversationRecord[]).sort(
        byLastActivity,
      ),
    [],
  );
  /** Konversationen des Chats: Erstgespräche führt `/onboarding` (#112). */
  private readonly conversations = computed(() =>
    this.allConversations().filter((conversation) => !conversation.onboarding),
  );
  private readonly onboardingConversations = computed(
    () =>
      new Set(
        this.allConversations()
          .filter((conversation) => conversation.onboarding)
          .map((conversation) => conversation.id),
      ),
  );
  private readonly mirror = this.store.live<ChatMessageRecord[] | null>(
    async (db) =>
      ((await db.records(CHAT_MESSAGE_ENTITY).toArray()) as unknown as ChatMessageRecord[]).sort(
        bySentAt,
      ),
    null,
  );

  /** Neue Konversation, solange keine gewählt ist; die ID wählt der Client. */
  private readonly fresh = signal(crypto.randomUUID());
  /**
   * Gewählte Konversation. Beim Öffnen der App leer: der Chat beginnt neu, frühere Gespräche stehen in der
   * {@link history} (ADR 0124). Gesetzt beim Senden, beim Öffnen aus der Historie und beim Verfolgen eines Laufs.
   */
  private readonly selected = signal<string | null>(null);
  private readonly runState = signal<LiveRun | null>(null);
  private readonly noticeState = signal<CoachNotice | null>(null);
  private readonly needed = signal<ReadonlyMap<string, CoachActionNeeded>>(new Map());
  private readonly unseenError = signal(false);
  private readonly viewers = signal(0);
  private readonly sending = signal(false);

  private connection: AbortController | null = null;
  /** Läufe, die in dieser Sitzung schon zu Ende verfolgt wurden: kein zweites Verbinden über einen veralteten Spiegel. */
  private readonly finished = new Set<string>();
  /** Läufe, deren Antwort der Absender selbst zeigt (kein Toast). */
  private readonly quietRuns = new Set<string>();
  private quotaTimer?: ReturnType<typeof setTimeout>;
  private started = false;

  /** Aktuelle Konversation: die gewählte, sonst eine neue (ADR 0124). */
  readonly conversationId = computed(() => this.selected() ?? this.fresh());

  /** Chat-Historie: frühere Konversationen des Chats, zuletzt aktive zuerst (ohne Erstgespräche). */
  readonly history = computed<CoachConversation[]>(() => {
    const byConversation = new Map<string, ChatMessageRecord[]>();
    for (const message of this.mirror() ?? []) {
      const list = byConversation.get(message.conversationId);
      if (list) list.push(message);
      else byConversation.set(message.conversationId, [message]);
    }
    return this.conversations()
      .map((conversation) => {
        const messages = byConversation.get(conversation.id) ?? [];
        return {
          id: conversation.id,
          title: conversationTitle(conversation, messages),
          lastActivityAt: conversation.lastActivityAt,
          messageCount: messages.length,
        };
      })
      .filter((conversation) => conversation.messageCount > 0);
  });
  readonly run = this.runState.asReadonly();
  readonly notice = this.noticeState.asReadonly();
  readonly actionsNeeded = this.needed.asReadonly();
  /** `null`, solange die Datenbank nicht offen ist. */
  readonly loaded = computed(() => this.mirror() !== null);
  readonly active = computed(() => {
    const run = this.runState();
    return this.sending() || (run !== null && ACTIVE.has(run.phase));
  });
  readonly status = computed<CoachStatus>(() => {
    const run = this.runState();
    if (run?.phase === 'queued' && run.position !== null && run.position > 0) return 'queued';
    return this.active() ? 'writing' : 'ready';
  });
  /** Senden geht: online, Trainer an, kein Lauf, Kontingent nicht erschöpft. */
  readonly canSend = computed(
    () =>
      this.connectivity.online() &&
      this.settings.aiEnabled() &&
      !this.active() &&
      this.noticeState()?.kind !== 'quota',
  );

  /** Verlauf der aktuellen Konversation: Spiegel, ergänzt um den verfolgten Lauf. */
  readonly messages = computed<CoachMessage[]>(() => {
    const conversationId = this.conversationId();
    const mirrored = (this.mirror() ?? [])
      .filter((message) => message.conversationId === conversationId)
      .map(fromRecord);
    const run = this.runState();
    if (!run || (run.conversationId !== null && run.conversationId !== conversationId))
      return mirrored;
    const result = [...mirrored];
    if (
      run.userMessageId &&
      run.userText !== null &&
      !result.some((m) => m.id === run.userMessageId)
    )
      result.push({
        id: run.userMessageId,
        role: 'user',
        content: run.userText,
        sentAt: run.sentAt,
        status: 'done',
        errorKey: null,
        actions: [],
      });
    const answerId = answerIdOf(run, this.mirror() ?? []);
    const index = result.findIndex((m) => m.id === answerId);
    const settled = index >= 0 && result[index].status !== 'streaming' && !ACTIVE.has(run.phase);
    if (!settled) {
      // Gestoppt, bevor Text kam: wie auf dem Server eine Antwort mit Fehler „cancelled“
      const stoppedEmpty = run.phase === 'cancelled' && !run.content;
      const live: CoachMessage = {
        id: answerId,
        role: 'assistant',
        content: run.content || (index >= 0 ? result[index].content : ''),
        sentAt: index >= 0 ? result[index].sentAt : afterMillis(run.sentAt),
        status: ACTIVE.has(run.phase)
          ? 'streaming'
          : stoppedEmpty || run.phase === 'error'
            ? 'error'
            : 'done',
        errorKey: stoppedEmpty ? 'cancelled' : run.errorKey,
        actions: run.actions.length > 0 || index < 0 ? run.actions : result[index].actions,
      };
      if (index >= 0) result[index] = live;
      else result.push(live);
    }
    return result.sort(
      (a, b) => Date.parse(a.sentAt) - Date.parse(b.sentAt) || a.id.localeCompare(b.id),
    );
  });

  constructor() {
    // KI-Schaltfläche: blau arbeitet, rot Fehler, gelb Aktion nötig (FA-AI-13)
    effect(() => {
      const working = this.active();
      const error = this.unseenError();
      const needed = [...this.needed().values()];
      untracked(() => {
        this.shell.aiState.set(
          working ? 'working' : error ? 'error' : needed.length ? 'action' : 'ready',
        );
        this.shell.aiDetail.set(
          !working && !error && needed.length ? this.translate.instant(needed[0].reason) : null,
        );
      });
    });
    // Den Lauf vergessen, sobald der Spiegel den Endstand der Antwort hat
    effect(() => {
      const run = this.runState();
      const mirror = this.mirror();
      if (!run || ACTIVE.has(run.phase) || !mirror) return;
      const answerId = answerIdOf(run, mirror);
      const answer = mirror.find((message) => message.id === answerId);
      if (answer && answer.status !== 'streaming') untracked(() => this.runState.set(null));
    });
    // Verbindung zurück, Trainer wieder an oder Datenbank offen: laufende Antwort wieder aufnehmen
    effect(() => {
      if (!this.started || !this.connectivity.online() || !this.settings.aiEnabled()) return;
      if (this.mirror() === null) return;
      untracked(() => this.resume());
    });
    const onVisible = () => {
      if (this.started && this.document.visibilityState === 'visible') this.resume();
    };
    this.document.addEventListener('visibilitychange', onVisible);
    inject(DestroyRef).onDestroy(() => {
      this.document.removeEventListener('visibilitychange', onVisible);
      this.connection?.abort();
      clearTimeout(this.quotaTimer);
    });
  }

  /** Einmal aus dem App-Rahmen: Wiederaufnahme beim Öffnen und bei Rückkehr in den Vordergrund. */
  start(): void {
    if (this.started) return;
    this.started = true;
    this.resume();
  }

  /** Der Chat ist sichtbar (Seite oder Panel): kein Toast, Fehler gilt als gesehen. Rückgabe meldet ab. */
  attachView(): () => void {
    this.viewers.update((count) => count + 1);
    this.unseenError.set(false);
    return () => this.viewers.update((count) => Math.max(0, count - 1));
  }

  /**
   * Schickt eine Nachricht; `false`, wenn nichts gesendet wurde (Hinweis in {@link notice}). `quiet`: kein Toast bei
   * der Antwort, weil der Absender sie selbst zeigt (Frage aus dem Training, #113).
   */
  async send(text: string, options: { readonly quiet?: boolean } = {}): Promise<boolean> {
    const content = text.trim();
    if (!content || content.length > COACH_MAX_TEXT || !this.canSend()) return false;
    const conversationId = this.conversationId();
    this.selected.set(conversationId);
    this.sending.set(true);
    this.noticeState.set(null);
    this.unseenError.set(false);
    try {
      const started = await firstValueFrom(
        this.http.post<StartedRun>(
          `/api/ai/conversations/${encodeURIComponent(conversationId)}/messages`,
          { text: content },
        ),
      );
      this.selected.set(started.conversationId);
      this.resolveAction('quota');
      this.resolveAction('billing');
      if (options.quiet) this.quietRuns.add(started.runId);
      this.follow({
        runId: started.runId,
        conversationId: started.conversationId,
        userMessageId: started.userMessageId,
        assistantMessageId: started.assistantMessageId,
        userText: content,
        sentAt: new Date().toISOString(),
      });
      // Nachricht und entstehende Antwort in den Spiegel holen (andere Geräte sehen sie über die Änderungsfolge)
      void this.sync.sync().catch(() => undefined);
      return true;
    } catch (error) {
      this.rejected(error);
      return false;
    } finally {
      this.sending.set(false);
    }
  }

  /** „Stopp“ während eines Laufs; das Ende meldet der Ereignisstrom. */
  async cancel(): Promise<void> {
    const run = this.runState();
    if (!run || !ACTIVE.has(run.phase)) return;
    try {
      await firstValueFrom(
        this.http.post<void>(`/api/ai/runs/${encodeURIComponent(run.runId)}/cancel`, null),
      );
    } catch {
      this.noticeState.set({ kind: 'failed' });
    }
  }

  /** „Erneut senden“ nach einem Fehler: die Frage vor der Antwort noch einmal. */
  async retry(answerId: string): Promise<boolean> {
    const messages = this.messages();
    const index = messages.findIndex((message) => message.id === answerId);
    const question = messages
      .slice(0, Math.max(0, index))
      .reverse()
      .find((message) => message.role === 'user');
    return question ? this.send(question.content) : false;
  }

  /** „Neuer Chat“: leerer Verlauf, die bisherige Konversation bleibt in der Historie. */
  newConversation(): void {
    if (this.selected() === null) return;
    this.selected.set(null);
    this.fresh.set(crypto.randomUUID());
    this.noticeState.set(null);
  }

  /** Öffnet eine Konversation aus der Historie; weitere Fragen gehen in sie. */
  openConversation(id: string): void {
    if (this.selected() === id) return;
    this.selected.set(id);
    this.noticeState.set(null);
  }

  /** Löscht eine Konversation auf allen Geräten; war sie offen, beginnt ein neuer Chat. `false` bei Fehler. */
  async deleteConversation(id: string): Promise<boolean> {
    try {
      await firstValueFrom(
        this.http.delete<void>(`/api/ai/conversations/${encodeURIComponent(id)}`),
      );
    } catch (error) {
      // Schon gelöscht (anderes Gerät): wie Erfolg
      if (!(error instanceof HttpErrorResponse && error.status === 404)) {
        this.noticeState.set({ kind: 'failed' });
        return false;
      }
    }
    if (this.selected() === id) this.newConversation();
    await this.sync.sync().catch(() => undefined);
    return true;
  }

  /** „Verlauf löschen“: alle Konversationen des Chats auf allen Geräten (#98); `false` bei Fehler. */
  async clear(): Promise<boolean> {
    try {
      await firstValueFrom(this.http.delete<void>('/api/ai/conversations'));
    } catch {
      this.noticeState.set({ kind: 'failed' });
      return false;
    }
    this.connection?.abort();
    this.connection = null;
    this.forgetRun();
    this.selected.set(null);
    this.fresh.set(crypto.randomUUID());
    this.noticeState.set(null);
    this.unseenError.set(false);
    await this.sync.sync().catch(() => undefined);
    return true;
  }

  dismissNotice(): void {
    this.noticeState.set(null);
  }

  /** Meldet „Aktion nötig“ an (gelbe Schaltfläche); derselbe Schlüssel ersetzt einen älteren Grund. */
  requireAction(key: string, action: CoachActionNeeded): void {
    this.needed.update((current) => new Map(current).set(key, action));
  }

  resolveAction(key: string): void {
    if (!this.needed().has(key)) return;
    this.needed.update((current) => {
      const next = new Map(current);
      next.delete(key);
      return next;
    });
  }

  // --- Lauf verfolgen --------------------------------------------------------------------------------------------

  /** Läuft auf diesem oder einem anderen Gerät eine Antwort, verbindet er sich mit ihr. */
  private resume(): void {
    if (this.connection || !this.connectivity.online() || !this.settings.aiEnabled()) return;
    const stored = this.storedRun();
    if (stored && !this.finished.has(stored.runId)) {
      this.follow(stored);
      return;
    }
    const onboarding = this.onboardingConversations();
    const streaming = [...(this.mirror() ?? [])]
      .reverse()
      .find(
        (message) =>
          message.status === 'streaming' &&
          message.runId &&
          !this.finished.has(message.runId) &&
          !onboarding.has(message.conversationId),
      );
    if (streaming?.runId)
      this.follow({
        runId: streaming.runId,
        conversationId: streaming.conversationId,
        userMessageId: null,
        assistantMessageId: streaming.id,
        userText: null,
        sentAt: streaming.sentAt,
      });
  }

  private follow(run: Omit<StoredRun, 'profileId'>): void {
    this.connection?.abort();
    // Eine noch laufende Antwort (Neuladen, anderes Gerät) zeigt ihre Konversation, solange keine gewählt ist
    if (run.conversationId && this.selected() === null) this.selected.set(run.conversationId);
    this.runState.set({
      ...run,
      content: '',
      actions: [],
      phase: 'queued',
      position: null,
      errorKey: null,
    });
    this.storage.setItem(
      RUN_KEY,
      JSON.stringify({ ...run, profileId: this.account.account()?.id ?? null } satisfies StoredRun),
    );
    const connection = new AbortController();
    this.connection = connection;
    void this.listen(run.runId, connection);
  }

  private async listen(runId: string, connection: AbortController): Promise<void> {
    let lastEventId: number | null = null;
    let attempt = 0;
    while (!connection.signal.aborted) {
      try {
        for await (const event of readRunEvents(
          this.fetchFn,
          runId,
          lastEventId,
          connection.signal,
        )) {
          if (event.id !== null) lastEventId = event.id;
          attempt = 0;
          if (this.apply(runId, event)) {
            this.end(runId, connection);
            return;
          }
        }
      } catch (error) {
        if (connection.signal.aborted) return;
        if (error instanceof RunStreamError && error.status >= 400 && error.status < 500) {
          // 404: Lauf gelöscht (Chat geleert) oder fremd; 401/403: ohne Sitzung nicht weiter versuchen
          if (error.status === 404) this.runState.set(null);
          this.end(runId, connection);
          return;
        }
      }
      // Abriss ohne Endereignis: neu verbinden, der Server schickt Verpasstes ab `Last-Event-ID`
      await delay(this.retryDelay(attempt++), connection.signal);
    }
  }

  /** Wendet ein Ereignis an; `true` beim Endereignis. */
  private apply(runId: string, event: RunStreamEvent): boolean {
    const update = (change: (run: LiveRun) => Partial<LiveRun>) =>
      this.runState.update((run) =>
        run && run.runId === runId ? { ...run, ...change(run) } : run,
      );
    const data = event.data;
    switch (event.type) {
      case 'snapshot':
        update(() => ({
          content: text(data['content']),
          phase: data['status'] === 'running' ? 'running' : 'queued',
        }));
        return false;
      case 'queued':
        update(() => ({ phase: 'queued', position: numberOrNull(data['position']) }));
        return false;
      case 'started':
        update(() => ({ phase: 'running', position: null }));
        return false;
      case 'token':
        update((run) => ({
          phase: 'running',
          position: null,
          content: run.content + text(data['text']),
        }));
        return false;
      case 'tool_started':
        update((run) => ({
          actions: [
            ...run.actions,
            {
              name: text(data['name']),
              label: textOrNull(data['label']),
              state: 'running',
              planId: null,
            },
          ],
        }));
        return false;
      case 'tool_finished':
        update((run) => ({ actions: finishAction(run.actions, data) }));
        return false;
      case 'done':
        update(() => ({
          phase: data['status'] === 'cancelled' ? 'cancelled' : 'done',
          position: null,
        }));
        return true;
      case 'error':
        update(() => ({ phase: 'error', errorKey: textOrNull(data['reason']), position: null }));
        return true;
      default:
        return false;
    }
  }

  private end(runId: string, connection: AbortController): void {
    this.finished.add(runId);
    if (this.noticeState()?.kind === 'busy') this.noticeState.set(null);
    if (this.connection === connection) this.connection = null;
    this.storage.removeItem(RUN_KEY);
    const run = this.runState();
    const elsewhere = this.viewers() === 0;
    if (run?.runId === runId && run.phase === 'error' && elsewhere) this.unseenError.set(true);
    const quiet = this.quietRuns.delete(runId);
    if (run?.runId === runId && run.phase === 'done' && elsewhere && !quiet) {
      // „KI hat geantwortet · Chat öffnen“ über der Navigation (Push bei geschlossener App kommt vom Server)
      this.toasts.show(this.translate.instant('coach.toast.answered'), {
        actionLabel: this.translate.instant('coach.toast.open'),
        action: () => {
          if (run.conversationId) this.openConversation(run.conversationId);
          void this.router.navigateByUrl('/coach');
        },
      });
    }
    void this.sync.sync().catch(() => undefined);
  }

  private forgetRun(): void {
    this.storage.removeItem(RUN_KEY);
    this.runState.set(null);
  }

  private storedRun(): StoredRun | null {
    const raw = this.storage.getItem(RUN_KEY);
    if (!raw) return null;
    try {
      const stored = JSON.parse(raw) as StoredRun;
      const profileId = this.account.account()?.id ?? null;
      if (typeof stored.runId !== 'string' || (stored.profileId && stored.profileId !== profileId))
        return null;
      return stored;
    } catch {
      return null;
    }
  }

  private rejected(error: unknown): void {
    if (!(error instanceof HttpErrorResponse)) {
      this.noticeState.set({ kind: 'failed' });
      return;
    }
    const problem = (error.error ?? {}) as Record<string, unknown>;
    const type = typeof problem['type'] === 'string' ? problem['type'] : '';
    if (error.status === 429 && type.endsWith('/ai-quota-exceeded')) {
      const resetAt = text(problem['resetAt']);
      this.noticeState.set({ kind: 'quota', resetAt });
      this.requireAction('quota', { reason: 'coach.quota.reason', target: '/coach' });
      this.scheduleQuotaReset(resetAt);
    } else if (error.status === 429) {
      this.noticeState.set({ kind: 'rateLimited' });
    } else if (error.status === 409) {
      this.noticeState.set({ kind: 'busy' });
      // Ein Lauf auf einem anderen Gerät: mitlesen
      const runId = textOrNull(problem['runId']);
      void this.sync.sync().catch(() => undefined);
      if (runId && !this.finished.has(runId))
        this.follow({
          runId,
          conversationId: null,
          userMessageId: null,
          assistantMessageId: null,
          userText: null,
          sentAt: new Date().toISOString(),
        });
    } else if (error.status === 503) {
      const reason = textOrNull(problem['reason']);
      this.noticeState.set({ kind: 'unavailable', reason });
      // Abrechnung (#255): ohne Zahlungsmittel oder bei offener Rechnung führt „Aktion nötig“ zur Abrechnung
      if (reason && BILLING_REASONS.includes(reason)) {
        this.requireAction('billing', { reason: 'coach.billing.reason', target: BILLING_ROUTE });
      }
    } else {
      if (error.status === 0) this.connectivity.markUnreachable();
      this.noticeState.set({ kind: 'failed' });
    }
  }

  private scheduleQuotaReset(resetAt: string): void {
    clearTimeout(this.quotaTimer);
    const wait = Date.parse(resetAt) - Date.now();
    if (!Number.isFinite(wait) || wait > MAX_TIMER_MS) return;
    this.quotaTimer = setTimeout(
      () => {
        this.resolveAction('quota');
        if (this.noticeState()?.kind === 'quota') this.noticeState.set(null);
      },
      Math.max(0, wait),
    );
  }
}

/** Titel für die Historie: der des Servers, sonst die erste eigene Nachricht in einer Zeile, gekürzt. */
export function conversationTitle(
  conversation: ConversationRecord,
  messages: readonly ChatMessageRecord[],
): string | null {
  if (conversation.title?.trim()) return conversation.title.trim();
  const first = messages.find((message) => message.role === 'user' && message.content?.trim());
  if (!first) return null;
  const line = first.content.replace(/\s+/g, ' ').trim();
  return line.length > COACH_TITLE_LENGTH
    ? `${line.slice(0, COACH_TITLE_LENGTH - 1).trimEnd()}…`
    : line;
}

/** ID der Antwort eines Laufs; ohne bekannte ID (Lauf eines anderen Geräts) über `runId` im Spiegel. */
function answerIdOf(run: LiveRun, mirror: readonly ChatMessageRecord[]): string {
  return (
    run.assistantMessageId ??
    mirror.find((message) => message.runId === run.runId && message.role === 'assistant')?.id ??
    `run-${run.runId}`
  );
}

function fromRecord(record: ChatMessageRecord): CoachMessage {
  return {
    id: record.id,
    role: record.role,
    content: record.content ?? '',
    sentAt: record.sentAt,
    status: record.status,
    errorKey: record.errorKey ?? null,
    actions: (record.actions ?? []).map((action) => ({
      name: action.name,
      label: null,
      state: action.success ? 'success' : 'error',
      planId: action.planId ?? null,
      ...(action.outcome ? { outcome: action.outcome } : {}),
    })),
  };
}

/** Schließt den letzten laufenden Chip desselben Werkzeugs (oder legt ihn an, wenn der Anfang verpasst wurde). */
function finishAction(
  actions: readonly CoachAction[],
  data: Readonly<Record<string, unknown>>,
): CoachAction[] {
  const name = text(data['name']);
  const outcome = textOrNull(data['outcome']);
  const finished: CoachAction = {
    name,
    label: textOrNull(data['label']),
    state: data['success'] === false ? 'error' : 'success',
    planId: textOrNull(data['planId']),
    ...(outcome ? { outcome } : {}),
  };
  const result = [...actions];
  for (let i = result.length - 1; i >= 0; i--) {
    if (result[i].name === name && result[i].state === 'running') {
      result[i] = finished;
      return result;
    }
  }
  result.push(finished);
  return result;
}

function text(value: unknown): string {
  return typeof value === 'string' ? value : '';
}

function textOrNull(value: unknown): string | null {
  return typeof value === 'string' && value ? value : null;
}

function numberOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

/** Antwort eine Millisekunde nach der Frage, wie auf dem Server. */
function afterMillis(sentAt: string): string {
  const time = Date.parse(sentAt);
  return Number.isFinite(time) ? new Date(time + 1).toISOString() : sentAt;
}

function delay(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, ms);
    signal.addEventListener(
      'abort',
      () => {
        clearTimeout(timer);
        resolve();
      },
      { once: true },
    );
  });
}
