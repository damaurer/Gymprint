import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { DOCUMENT, DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { COACH_RECONNECT_DELAY } from '../coach/coach.service';
import { COACH_FETCH, RunStreamError, readRunEvents } from '../coach/coach-stream';
import { CurrentGymService } from '../gyms/current-gym.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { SyncService } from '../offline/sync.service';
import { HEALTH_CONSENT_VERSION } from '../profile/profile';
import { SettingsService } from '../settings/settings.service';
import {
  type Onboarding,
  type OnboardingFieldName,
  type OnboardingMessage,
  isEnough,
  understoodFields,
} from './onboarding';

const BASE = '/api/ai/onboarding';
const UNDERSTOOD_KEY = 'gymprint.onboarding.understood';
/** Höchstlänge einer Antwort wie `ChatMessage.MAX_USER_TEXT`. */
export const ONBOARDING_MAX_TEXT = 4_000;

/** Hinweis über der Eingabe; Texte unter `onboarding.notice.*`. */
export type OnboardingNotice =
  | 'unavailable'
  | 'offline'
  | 'busy'
  | 'quota'
  | 'rateLimited'
  | 'closed'
  | 'invalid'
  | 'healthConsent'
  | 'failed';

interface StartedRun {
  readonly conversationId: string;
  readonly userMessageId: string;
  readonly assistantMessageId: string;
  readonly runId: string;
}

interface TurnResult {
  readonly onboarding: Onboarding;
  readonly run: StartedRun | null;
  readonly followUp: { readonly proposalId: string } | null;
}

interface Confirmed {
  readonly onboarding: Onboarding;
  readonly proposal: { readonly proposalId: string } | null;
  readonly locationDetection: boolean | null;
}

/** Ein Lauf, den dieses Gerät verfolgt: Text aus dem Ereignisstrom, bis der Stand die fertige Antwort hat. */
export interface OnboardingRun {
  readonly runId: string;
  readonly userMessageId: string | null;
  readonly assistantMessageId: string | null;
  readonly userText: string | null;
  readonly sentAt: string;
  readonly content: string;
  readonly phase: 'running' | 'done' | 'error';
}

/**
 * Erstgespräch im Client (#112, ADR 0085): startet oder setzt das Gespräch fort (auch von einem anderen Gerät), schickt
 * Antworten und Antwortvorschläge, verfolgt den Lauf über den Ereignisstrom wie der Chat (`readRunEvents` mit
 * `Last-Event-ID`) und lädt danach den Stand. Einwilligung, „Reicht so“, Korrektur, Bestätigung und Abbruch gehen an
 * `/api/ai/onboarding` (ADR 0084). Nur online; offline bietet die Oberfläche das Formular an.
 */
@Injectable({ providedIn: 'root' })
export class OnboardingService {
  private readonly http = inject(HttpClient);
  private readonly fetchFn = inject(COACH_FETCH);
  private readonly retryDelay = inject(COACH_RECONNECT_DELAY);
  private readonly connectivity = inject(ConnectivityService);
  private readonly settings = inject(SettingsService);
  private readonly sync = inject(SyncService);
  private readonly currentGym = inject(CurrentGymService);
  private readonly document = inject(DOCUMENT);

  private readonly stateSignal = signal<Onboarding | null>(null);
  private readonly runSignal = signal<OnboardingRun | null>(null);
  private readonly noticeSignal = signal<OnboardingNotice | null>(null);
  private readonly sending = signal(false);
  private readonly loadingSignal = signal(false);
  private readonly understoodSignal = signal<Readonly<Record<string, OnboardingFieldName[]>>>(
    this.readUnderstood(),
  );
  private connection: AbortController | null = null;
  /** Stand vor der laufenden Antwort, für „Verstanden: …“. */
  private before: Onboarding | null = null;

  readonly state = this.stateSignal.asReadonly();
  readonly run = this.runSignal.asReadonly();
  readonly notice = this.noticeSignal.asReadonly();
  readonly loading = this.loadingSignal.asReadonly();
  /** Je Antwort der Person die dabei erkannten Felder. */
  readonly understood = this.understoodSignal.asReadonly();

  /** Gespräch möglich: online und Trainer an (sonst nur das Formular). */
  readonly available = computed(() => this.connectivity.online() && this.settings.aiEnabled());
  /** Ein Lauf arbeitet oder eine Anfrage ist unterwegs: Eingabe gesperrt. */
  readonly busy = computed(
    () =>
      this.sending() ||
      this.runSignal()?.phase === 'running' ||
      (this.stateSignal()?.working ?? false),
  );
  readonly open = computed(() => {
    const status = this.stateSignal()?.status;
    return status === 'running' || status === 'summary';
  });

  /** Verlauf: Stand vom Server, ergänzt um die entstehende Antwort. */
  readonly messages = computed<OnboardingMessage[]>(() => {
    const messages = [...(this.stateSignal()?.messages ?? [])];
    const run = this.runSignal();
    if (!run) return messages;
    if (
      run.userMessageId &&
      run.userText !== null &&
      !messages.some((m) => m.id === run.userMessageId)
    )
      messages.push({
        id: run.userMessageId,
        role: 'user',
        content: run.userText,
        sentAt: run.sentAt,
        status: 'done',
        errorKey: null,
        runId: null,
      });
    const index = messages.findIndex(
      (m) => m.id === run.assistantMessageId || (m.runId === run.runId && m.role === 'assistant'),
    );
    const live: OnboardingMessage = {
      id: run.assistantMessageId ?? `run-${run.runId}`,
      role: 'assistant',
      content: run.content || (index >= 0 ? messages[index].content : ''),
      sentAt:
        index >= 0 ? messages[index].sentAt : new Date(Date.parse(run.sentAt) + 1).toISOString(),
      status: run.phase === 'running' ? 'streaming' : run.phase === 'error' ? 'error' : 'done',
      errorKey: null,
      runId: run.runId,
    };
    if (index >= 0) messages[index] = live;
    else messages.push(live);
    return messages;
  });

  constructor() {
    inject(DestroyRef).onDestroy(() => this.connection?.abort());
  }

  /**
   * Öffnet das Gespräch: das offene (auch von einem anderen Gerät) oder ein neues. `false`, wenn es nicht geht
   * (offline, Trainer aus, Fehler; Hinweis in {@link notice}).
   */
  async start(): Promise<boolean> {
    if (!this.available()) {
      this.noticeSignal.set(this.connectivity.online() ? 'unavailable' : 'offline');
      return false;
    }
    this.loadingSignal.set(true);
    this.noticeSignal.set(null);
    try {
      const current = await firstValueFrom(
        this.http.get<Onboarding | null>(`${BASE}/current`, { observe: 'body' }),
      );
      const onboarding = current ?? (await firstValueFrom(this.http.post<Onboarding>(BASE, null)));
      this.adopt(onboarding);
      this.resume(onboarding);
      return true;
    } catch (error) {
      this.rejected(error);
      return false;
    } finally {
      this.loadingSignal.set(false);
    }
  }

  /** Antwort als Text oder als Antwortvorschlag (`chip` = Wert des Vorschlags, `text` = seine Beschriftung). */
  async send(text: string, chip: string | null = null): Promise<boolean> {
    const onboarding = this.stateSignal();
    const content = text.trim();
    if (!onboarding || !content || content.length > ONBOARDING_MAX_TEXT || this.busy())
      return false;
    if (onboarding.status !== 'confirmed' && (chip === 'enough' || (!chip && isEnough(content))))
      return this.enough();
    return this.turn(
      () =>
        this.http.post<TurnResult>(`${BASE}/${encodeURIComponent(onboarding.id)}/messages`, {
          text: content,
          chip,
        }),
      content,
    );
  }

  /** Einwilligungskarte (FA-ONB-05): mit der gezeigten Fassung der Erklärung. */
  consent(granted: boolean): Promise<boolean> {
    const onboarding = this.stateSignal();
    if (!onboarding || this.busy()) return Promise.resolve(false);
    return this.turn(
      () =>
        this.http.post<TurnResult>(`${BASE}/${encodeURIComponent(onboarding.id)}/consent`, {
          granted,
          version: HEALTH_CONSENT_VERSION,
        }),
      null,
    );
  }

  /** „Reicht so, erstell den Plan“ (FA-ONB-07): sofort die Zusammenfassung. */
  async enough(): Promise<boolean> {
    const onboarding = this.stateSignal();
    if (!onboarding || this.busy()) return false;
    return this.request(() =>
      this.http.post<Onboarding>(`${BASE}/${encodeURIComponent(onboarding.id)}/enough`, null),
    );
  }

  /** Korrektur eines Felds (Antippen, Zusammenfassung, Desktop-Spalte); `null` leert ein optionales Feld. */
  async correct(field: OnboardingFieldName, value: unknown): Promise<boolean> {
    const onboarding = this.stateSignal();
    if (!onboarding || this.busy()) return false;
    return this.request(() =>
      this.http.put<Onboarding>(
        `${BASE}/${encodeURIComponent(onboarding.id)}/fields/${encodeURIComponent(field)}`,
        { value },
      ),
    );
  }

  /**
   * „Stimmt so, Plan erstellen“ (FR-24): schreibt alles auf dem Server; die Zustimmung zur Gym-Erkennung bleibt auf
   * dem Gerät (`DeviceSetting`, #86). Liefert die ID des ersten Vorschlags (oder `null`, wenn er nicht starten konnte);
   * `undefined` bei Fehler.
   */
  async confirm(): Promise<string | null | undefined> {
    const onboarding = this.stateSignal();
    if (!onboarding || this.busy()) return undefined;
    this.sending.set(true);
    this.noticeSignal.set(null);
    try {
      const confirmed = await firstValueFrom(
        this.http.post<Confirmed>(`${BASE}/${encodeURIComponent(onboarding.id)}/confirm`, null),
      );
      this.adopt(confirmed.onboarding);
      if (confirmed.locationDetection !== null && confirmed.locationDetection !== undefined)
        void this.currentGym.setConsent(confirmed.locationDetection).catch(() => undefined);
      // Profil, Einstellungen und Herkunft sofort in den Spiegel holen (FA-ONB-09)
      void this.sync.sync().catch(() => undefined);
      return confirmed.proposal?.proposalId ?? null;
    } catch (error) {
      this.rejected(error);
      return undefined;
    } finally {
      this.sending.set(false);
    }
  }

  /** Bricht ab: nichts wird gespeichert. */
  async cancel(): Promise<boolean> {
    const onboarding = this.stateSignal();
    if (!onboarding || this.busy()) return false;
    return this.request(() =>
      this.http.post<Onboarding>(`${BASE}/${encodeURIComponent(onboarding.id)}/cancel`, null),
    );
  }

  dismissNotice(): void {
    this.noticeSignal.set(null);
  }

  /** Lädt den Stand neu (z. B. nach dem Ende eines Laufs). */
  async refresh(): Promise<void> {
    const onboarding = this.stateSignal();
    if (!onboarding) return;
    try {
      this.adopt(
        await firstValueFrom(
          this.http.get<Onboarding>(`${BASE}/${encodeURIComponent(onboarding.id)}`),
        ),
      );
    } catch (error) {
      this.rejected(error);
    }
  }

  // --- intern ----------------------------------------------------------------------------------------------------

  private async turn(
    call: () => ReturnType<HttpClient['post']>,
    userText: string | null,
  ): Promise<boolean> {
    this.sending.set(true);
    this.noticeSignal.set(null);
    this.before = this.stateSignal();
    try {
      const result = (await firstValueFrom(call())) as TurnResult;
      this.adopt(result.onboarding);
      if (result.run)
        this.follow({
          runId: result.run.runId,
          userMessageId: result.run.userMessageId,
          assistantMessageId: result.run.assistantMessageId,
          userText,
          sentAt: new Date().toISOString(),
        });
      return true;
    } catch (error) {
      this.rejected(error);
      return false;
    } finally {
      this.sending.set(false);
    }
  }

  private async request(call: () => ReturnType<HttpClient['post']>): Promise<boolean> {
    this.sending.set(true);
    this.noticeSignal.set(null);
    try {
      this.adopt((await firstValueFrom(call())) as Onboarding);
      return true;
    } catch (error) {
      this.rejected(error);
      return false;
    } finally {
      this.sending.set(false);
    }
  }

  private adopt(onboarding: Onboarding): void {
    this.stateSignal.set(onboarding);
  }

  /** Arbeitet beim Öffnen noch eine Antwort (dieses oder ein anderes Gerät), verbindet er sich mit ihr. */
  private resume(onboarding: Onboarding): void {
    const streaming = [...onboarding.messages]
      .reverse()
      .find((message) => message.status === 'streaming' && message.runId);
    if (streaming?.runId && this.runSignal()?.runId !== streaming.runId)
      this.follow({
        runId: streaming.runId,
        userMessageId: null,
        assistantMessageId: streaming.id,
        userText: null,
        sentAt: streaming.sentAt,
      });
  }

  private follow(run: Omit<OnboardingRun, 'content' | 'phase'>): void {
    this.connection?.abort();
    this.runSignal.set({ ...run, content: '', phase: 'running' });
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
          const update = (change: Partial<OnboardingRun>) =>
            this.runSignal.update((current) =>
              current?.runId === runId ? { ...current, ...change } : current,
            );
          if (event.type === 'snapshot')
            update({
              content: typeof event.data['content'] === 'string' ? event.data['content'] : '',
            });
          else if (event.type === 'token')
            this.runSignal.update((current) =>
              current?.runId === runId
                ? {
                    ...current,
                    content:
                      current.content +
                      (typeof event.data['text'] === 'string' ? event.data['text'] : ''),
                  }
                : current,
            );
          else if (event.type === 'done' || event.type === 'error') {
            update({ phase: event.type === 'done' ? 'done' : 'error' });
            await this.finish(runId, connection);
            return;
          }
        }
      } catch (error) {
        if (connection.signal.aborted) return;
        if (error instanceof RunStreamError && error.status >= 400 && error.status < 500) {
          await this.finish(runId, connection);
          return;
        }
      }
      await delay(this.retryDelay(attempt++), connection.signal);
    }
  }

  /** Ende des Laufs: Stand neu laden, „Verstanden: …“ festhalten, Live-Text vergessen. */
  private async finish(runId: string, connection: AbortController): Promise<void> {
    if (this.connection === connection) this.connection = null;
    const run = this.runSignal();
    await this.refresh();
    const fields = understoodFields(this.before, this.stateSignal());
    if (run?.runId === runId && run.userMessageId && fields.length > 0) {
      this.understoodSignal.update((current) => ({ ...current, [run.userMessageId!]: fields }));
      this.writeUnderstood();
    }
    this.before = null;
    if (this.runSignal()?.runId === runId) this.runSignal.set(null);
  }

  private rejected(error: unknown): void {
    if (!(error instanceof HttpErrorResponse)) {
      this.noticeSignal.set('failed');
      return;
    }
    const problem = (error.error ?? {}) as Record<string, unknown>;
    const type = typeof problem['type'] === 'string' ? problem['type'] : '';
    if (error.status === 0) {
      this.connectivity.markUnreachable();
      this.noticeSignal.set('offline');
    } else if (error.status === 503) this.noticeSignal.set('unavailable');
    else if (error.status === 429)
      this.noticeSignal.set(type.endsWith('/ai-quota-exceeded') ? 'quota' : 'rateLimited');
    else if (error.status === 409 && type.endsWith('/ai-busy')) {
      this.noticeSignal.set('busy');
      const runId = typeof problem['runId'] === 'string' ? problem['runId'] : null;
      if (runId && this.runSignal()?.runId !== runId)
        this.follow({
          runId,
          userMessageId: null,
          assistantMessageId: null,
          userText: null,
          sentAt: new Date().toISOString(),
        });
    } else if (error.status === 409) {
      this.noticeSignal.set('closed');
      void this.refresh();
    } else if (error.status === 400) this.noticeSignal.set('invalid');
    else if (error.status === 403) this.noticeSignal.set('healthConsent');
    else this.noticeSignal.set('failed');
  }

  private readUnderstood(): Record<string, OnboardingFieldName[]> {
    try {
      const raw = this.document.defaultView?.sessionStorage.getItem(UNDERSTOOD_KEY);
      const parsed: unknown = raw ? JSON.parse(raw) : {};
      return parsed && typeof parsed === 'object'
        ? (parsed as Record<string, OnboardingFieldName[]>)
        : {};
    } catch {
      return {};
    }
  }

  private writeUnderstood(): void {
    try {
      this.document.defaultView?.sessionStorage.setItem(
        UNDERSTOOD_KEY,
        JSON.stringify(this.understoodSignal()),
      );
    } catch {
      // ohne Speicher nur in dieser Sitzung
    }
  }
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
