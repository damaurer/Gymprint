import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { AccountService } from '../auth/account.service';
import { SessionHistory } from '../history/session-history';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import type { Plan } from '../plans/plan';
import { PlanService } from '../plans/plan.service';
import { PreferencesService } from '../preferences/preferences.service';
import {
  PLAN_PROPOSAL_ENTITY,
  PROPOSAL_CHANGE_ENTITY,
  type PlanProposal,
  PROGRAM_DAY_ENTITY,
  PROGRAM_ENTITY,
  PROGRAM_SETTINGS_ENTITY,
  PROGRAM_VERSION_ENTITY,
  type ProgramDay,
  type ProgramSettings,
  type ProgramVersion,
  type ProposalGyms,
  SCHEDULE_OVERRIDE_ENTITY,
  type ScheduleOverride,
  TODAY_WORKOUT_ENTITY,
  type TodayWorkout,
  type TrainingProgram,
  type VersionHistoryEntry,
  type WeekMove,
  dateInWeek,
  daysOf,
  planWeekMove,
  regularOtherGym,
  scheduleInputs,
  currentProposal,
  scheduleOverrideId,
  toDay,
  toOverride,
  toProgram,
  toProposal,
  toSettings,
  toTodayWorkout,
  toVersion,
  versionHistory,
  weekdayOf,
} from './program';
import {
  type ProposalChangeRecord,
  type RejectionReason,
  toProposalChange,
} from './proposal-review';
import { type ScheduleWeek, scheduleWeek } from './schedule';

/** Trainingstag mit seinem Plan, wie ihn die Programmseite und das Dashboard zeigen. */
export interface ProgramDayView extends ProgramDay {
  readonly plan: Plan | null;
  /** Geplanter Tag dieser Woche nach Verschiebungen; `null` ohne Tag oder ausgelassen. */
  readonly plannedDate: string | null;
  readonly skipped: boolean;
  readonly due: boolean;
}

/** Anforderung eines Vorschlags: ein Gym, ausdrücklich keines oder die Vorbelegung. */
export interface ProposalRequest {
  readonly gymId?: string | null;
  readonly withoutGym?: boolean;
  readonly source?: 'initial' | 'manual' | 'follow_up';
  readonly feedback?: string;
}

/** Ausgang einer Anforderung; Gründe sind Übersetzungsschlüssel unter `program.proposal.error`. */
export type ProposalRequestResult =
  | { readonly proposalId: string }
  | { readonly error: 'offline' | 'limit' | 'running' | 'unavailable' | 'gym' | 'failed' };

/** Fehler einer Entscheidung; Texte unter `programProposal.review.error.<kind>`. */
export type ProposalDecisionError =
  | {
      readonly kind:
        'offline' | 'closed' | 'expired' | 'outdated' | 'limit' | 'unavailable' | 'failed';
    }
  | { readonly kind: 'manualChanges'; readonly count: number }
  | { readonly kind: 'mix'; readonly changeId: string; readonly problem: string };

export type ProposalDecisionResult =
  { readonly ok: true } | { readonly ok: false; readonly error: ProposalDecisionError };

/** Problem Details der Entscheidung auf die Fälle der Oberfläche. */
export function decisionError(error: unknown): ProposalDecisionError {
  if (!(error instanceof HttpErrorResponse)) return { kind: 'failed' };
  if (error.status === 0) return { kind: 'offline' };
  const problem = (error.error ?? {}) as Record<string, unknown>;
  switch (problem['errorKey']) {
    case 'error.program.proposalManualChanges':
      return { kind: 'manualChanges', count: Number(problem['manualChanges'] ?? 0) };
    case 'error.program.proposalMix':
      return {
        kind: 'mix',
        changeId: String(problem['changeId'] ?? ''),
        problem: String(problem['problem'] ?? ''),
      };
    case 'error.program.proposalExpired':
      return { kind: 'expired' };
    case 'error.program.proposalOutdated':
      return { kind: 'outdated' };
    case 'error.program.proposalClosed':
      return { kind: 'closed' };
    case 'error.program.proposalLimit':
      return { kind: 'limit' };
  }
  if (error.status === 404) return { kind: 'closed' };
  if (error.status === 503 || error.status === 403) return { kind: 'unavailable' };
  if (error.status === 429) return { kind: 'limit' };
  return { kind: 'failed' };
}

/** Folgen einer Rückkehr (#110, `GET /api/program/versions/{id}/revert`). */
export interface RevertPreview {
  readonly targetVersionId: string;
  readonly targetNumber: number;
  readonly days: number;
  readonly changedExercises: number;
  readonly applied: number;
  readonly notApplied: readonly {
    readonly field: string;
    readonly exerciseId: string | null;
    readonly dayLabel: string | null;
    readonly reason: string;
  }[];
}

export type RevertError = 'offline' | 'active' | 'notRestorable' | 'failed';

export type RevertResult =
  | { readonly ok: true; readonly number: number; readonly notApplied: number }
  | { readonly ok: false; readonly error: RevertError };

/** Problem Details der Rückkehr auf die Fälle der Oberfläche. */
export function revertError(error: unknown): RevertError {
  if (!(error instanceof HttpErrorResponse)) return 'failed';
  if (error.status === 0) return 'offline';
  const key = ((error.error ?? {}) as Record<string, unknown>)['errorKey'];
  if (key === 'error.program.versionActive') return 'active';
  if (key === 'error.program.versionNotRestorable' || error.status === 404) return 'notRestorable';
  return 'failed';
}

/** So lange und so oft fragt das Gerät nach, solange ein Vorschlag erstellt wird (TNFA-11: unter 2 Minuten). */
export const PROPOSAL_POLL_MS = 4_000;
export const PROPOSAL_POLL_LIMIT_MS = 180_000;

export interface ActiveProgramView {
  readonly program: TrainingProgram;
  readonly version: ProgramVersion;
  readonly days: readonly ProgramDayView[];
  readonly week: ScheduleWeek;
  readonly dueDay: ProgramDayView | null;
  readonly settings: ProgramSettings | null;
}

/**
 * Aktives Programm der Person (#106, ADR 0079): liest aus der lokalen Kopie (auch offline) und rechnet den Wochenplan
 * auf dem Gerät (`scheduleWeek`, gleiche Regeln wie der Server). Verschieben nur für eine Woche, Auslassen, Tauschen und
 * der dauerhafte Wochentag gehen über `LocalStore.write` in die Warteschlange. Programm, Versionen und Varianten für
 * heute schreibt nur der Server.
 */
@Injectable({ providedIn: 'root' })
export class ProgramService {
  private readonly store = inject(LocalStore);
  private readonly account = inject(AccountService);
  private readonly preferences = inject(PreferencesService);
  private readonly clock = inject(LOCAL_NOW);
  private readonly sessions = inject(SessionHistory).records();
  private readonly plans = inject(PlanService).plans;
  private readonly http = inject(HttpClient);
  private readonly sync = inject(SyncService);
  private queue: Promise<unknown> = Promise.resolve();
  private polling: ReturnType<typeof setTimeout> | null = null;

  /** Uhr der Woche; `tick()` stellt sie nach (z. B. nach Mitternacht). */
  readonly now = signal(this.clock());

  private readonly programs = this.store.live(
    async (db) => (await db.records(PROGRAM_ENTITY).toArray()).map((r) => toProgram(r)!),
    null as TrainingProgram[] | null,
  );
  private readonly versions = this.store.live(
    async (db) => (await db.records(PROGRAM_VERSION_ENTITY).toArray()).map((r) => toVersion(r)!),
    [] as ProgramVersion[],
  );
  private readonly days = this.store.live(
    async (db) => (await db.records(PROGRAM_DAY_ENTITY).toArray()).map(toDay),
    [] as ProgramDay[],
  );
  private readonly overrides = this.store.live(
    async (db) =>
      (await db.records(SCHEDULE_OVERRIDE_ENTITY).toArray())
        .map(toOverride)
        .filter((o): o is ScheduleOverride => o !== null),
    [] as ScheduleOverride[],
  );
  /**
   * Gym, in dem die Person zuletzt regelmäßig statt im Gym des Programms trainiert (FA-GYM-29); nur mit aktivem
   * Programm. Die Karte auf dem Dashboard bietet an, das feste Gym zu wechseln.
   */
  readonly regularOtherGym = computed(() => {
    const sessions = this.sessions();
    if (!sessions || !this.active()) return null;
    return regularOtherGym(
      sessions.map((record) => ({
        gymId: typeof record['gymId'] === 'string' ? record['gymId'] : null,
        endedAt: typeof record['endedAt'] === 'string' ? record['endedAt'] : null,
      })),
      this.settings()?.gymId ?? null,
    );
  });

  readonly settings = this.store.live(
    async (db) => toSettings(await db.records(PROGRAM_SETTINGS_ENTITY).toCollection().first()),
    null as ProgramSettings | null,
  );
  private readonly todays = this.store.live(
    async (db) =>
      (await db.records(TODAY_WORKOUT_ENTITY).toArray())
        .map(toTodayWorkout)
        .filter((t): t is TodayWorkout => t !== null),
    [] as TodayWorkout[],
  );

  private readonly proposals = this.store.live(
    async (db) =>
      (await db.records(PLAN_PROPOSAL_ENTITY).toArray())
        .map(toProposal)
        .filter((p): p is PlanProposal => p !== null),
    [] as PlanProposal[],
  );

  /**
   * Vorschlag für Programm-Bildschirm und Dashboard (#107): laufend („Wird erstellt …“), offen oder fehlgeschlagen;
   * sonst `null`. Aus dem Spiegel, also auch offline.
   */
  readonly proposal = computed(() => currentProposal(this.proposals(), this.now().getTime()));

  /** Ein bestimmter Vorschlag aus dem Spiegel, egal in welchem Zustand (z. B. der erste nach dem Erstgespräch). */
  proposalById(id: string): PlanProposal | null {
    return this.proposals().find((proposal) => proposal.id === id) ?? null;
  }

  private readonly changeRecords = this.store.live(
    async (db) =>
      (await db.records(PROPOSAL_CHANGE_ENTITY).toArray())
        .map(toProposalChange)
        .filter((c): c is ProposalChangeRecord => c !== null),
    [] as ProposalChangeRecord[],
  );

  /** Offener, noch gültiger Vorschlag (#108): Dashboard-Karte, KI-Schaltfläche „Aktion nötig“, `Planvorschlag`. */
  readonly openProposal = computed(() => {
    const proposal = this.proposal();
    return proposal?.status === 'open' ? proposal : null;
  });

  /** Änderungen des offenen Vorschlags in ihrer Reihenfolge. */
  readonly openChanges = computed(() => {
    const open = this.openProposal();
    if (!open) return [] as ProposalChangeRecord[];
    return this.changeRecords()
      .filter((change) => change.proposalId === open.id)
      .sort((a, b) => a.position - b.position);
  });

  /**
   * Versionsverlauf des aktiven Programms, neueste zuerst (#110, FA-PROG-18); aus dem Spiegel, also auch offline.
   * `undefined`, solange die lokale Kopie lädt.
   */
  readonly history = computed<VersionHistoryEntry[] | undefined>(() => {
    const programs = this.programs();
    if (programs === null) return undefined;
    const program = programs.find((p) => p.status === 'active') ?? null;
    return versionHistory(this.versions(), program, this.proposals());
  });

  /** Änderungen des Vorschlags `proposalId` in ihrer Reihenfolge (Lesefassung im Verlauf). */
  changesOf(proposalId: string | null): ProposalChangeRecord[] {
    if (!proposalId) return [];
    return this.changeRecords()
      .filter((change) => change.proposalId === proposalId)
      .sort((a, b) => a.position - b.position);
  }

  /** Folgen einer Rückkehr zur Version `versionId`; nur online, sonst mit Fehler. */
  async revertPreview(versionId: string): Promise<RevertPreview | { error: RevertError }> {
    try {
      return await firstValueFrom(
        this.http.get<RevertPreview>(
          `/api/program/versions/${encodeURIComponent(versionId)}/revert`,
        ),
      );
    } catch (error) {
      return { error: revertError(error) };
    }
  }

  /**
   * „Zu dieser Version zurückkehren“ (FA-PROG-18): neue, angenommene Version auf dem Server; eigene Änderungen seit
   * der Zielversion bleiben, wo sie passen (FA-PROG-19). Nur online; ein laufendes Training bleibt unberührt.
   */
  async revertTo(versionId: string): Promise<RevertResult> {
    try {
      const result = await firstValueFrom(
        this.http.post<{ number: number; notApplied: readonly unknown[] }>(
          `/api/program/versions/${encodeURIComponent(versionId)}/revert`,
          {},
        ),
      );
      await this.sync.sync().catch(() => undefined);
      this.tick();
      return { ok: true, number: result.number, notApplied: result.notApplied.length };
    } catch (error) {
      return { ok: false, error: revertError(error) };
    }
  }

  /** `undefined`, solange die lokale Kopie lädt; `null` ohne aktives Programm. */
  readonly active = computed<ActiveProgramView | null | undefined>(() => {
    const programs = this.programs();
    const sessions = this.sessions();
    if (programs === null || sessions === undefined) return undefined;
    const program = programs.find((p) => p.status === 'active');
    if (!program || !program.activeVersionId) return null;
    const version = this.versions().find((v) => v.id === program.activeVersionId);
    if (!version) return null;
    const days = daysOf(this.days(), version.id);
    if (days.length === 0) return null;
    const overrides = this.overrides();
    const inputs = scheduleInputs(days, overrides, sessions);
    const week = scheduleWeek(inputs.days, inputs.overrides, inputs.sessions, {
      now: this.now(),
      zone: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC',
      weekStart: this.preferences.weekStart(),
    });
    const plans = new Map((this.plans() ?? []).map((plan) => [plan.id, plan]));
    const skipped = new Set(
      overrides
        .filter((o) => o.weekStart === week.weekStart && o.kind === 'skipped')
        .map((o) => o.programDayId),
    );
    const views = days.map<ProgramDayView>((day) => ({
      ...day,
      plan: day.planId ? (plans.get(day.planId) ?? null) : null,
      plannedDate: week.plannedDates[day.id] ?? null,
      skipped: skipped.has(day.id),
      due: day.id === week.dueDayId,
    }));
    return {
      program,
      version,
      days: views,
      week,
      dueDay: views.find((day) => day.due) ?? null,
      settings: this.settings(),
    };
  });

  /** Fällige Einheiten der Woche (Wochenziel und Streak, FA-DAY-04); ohne Programm `null`. */
  readonly weeklyTarget = computed(() => {
    const active = this.active();
    return active ? active.week.plannedCount : null;
  });

  /** Variante nur für heute zum Plan, falls der Trainer sie heute angelegt hat. */
  todayVariant(planId: string): TodayWorkout | null {
    const today = this.active()?.week.today;
    return this.todays().find((t) => t.planId === planId && t.date === today) ?? null;
  }

  /** Gyms zur Auswahl für einen Vorschlag mit Vorbelegung (FR-23); nur online, `null` ohne Verbindung. */
  async proposalGyms(): Promise<ProposalGyms | null> {
    try {
      return await firstValueFrom(this.http.get<ProposalGyms>('/api/program/proposals/gyms'));
    } catch {
      return null;
    }
  }

  /**
   * „Programm erstellen lassen“ (#107): startet die Erstellung auf dem Server im Hintergrund. Danach fragt das Gerät
   * nach, bis der Vorschlag fertig oder fehlgeschlagen ist (`watchProposal`).
   */
  async requestProposal(request: ProposalRequest): Promise<ProposalRequestResult> {
    try {
      const started = await firstValueFrom(
        this.http.post<{ proposalId: string }>('/api/program/proposals', {
          gymId: request.gymId ?? null,
          withoutGym: request.withoutGym ?? false,
          source: request.source ?? 'initial',
          feedback: request.feedback ?? null,
        }),
      );
      await this.sync.sync();
      this.watchProposal();
      return { proposalId: started.proposalId };
    } catch (error) {
      if (error instanceof HttpErrorResponse) {
        if (error.status === 0) return { error: 'offline' };
        if (error.status === 429) return { error: 'limit' };
        if (error.status === 409) return { error: 'running' };
        if (error.status === 503 || error.status === 403) return { error: 'unavailable' };
        if (error.status === 404) return { error: 'gym' };
      }
      return { error: 'failed' };
    }
  }

  /** Gleicht ab, solange ein Vorschlag erstellt wird, höchstens `PROPOSAL_POLL_LIMIT_MS` lang. */
  watchProposal(startedAt = this.clock().getTime()): void {
    if (this.polling !== null) return;
    const step = (): void => {
      this.polling = setTimeout(() => {
        this.polling = null;
        void this.sync.sync().finally(() => {
          this.tick();
          if (
            this.proposal()?.status === 'generating' &&
            this.clock().getTime() - startedAt < PROPOSAL_POLL_LIMIT_MS
          )
            step();
        });
      }, PROPOSAL_POLL_MS);
    };
    step();
  }

  /**
   * Nimmt den offenen Vorschlag an (#108); `kept` sind die Änderungen mit „Behalten“ (leer = ganz). Nur online: der
   * Server prüft gegen den aktuellen Stand. `acknowledgeManualChanges` nach dem Hinweis auf eigene Änderungen.
   */
  acceptProposal(
    id: string,
    kept: readonly string[],
    acknowledgeManualChanges = false,
  ): Promise<ProposalDecisionResult> {
    return this.decide(`/api/program/proposals/${encodeURIComponent(id)}/accept`, {
      keptChangeIds: kept,
      acknowledgeManualChanges,
    });
  }

  /** Lehnt ab, Gründe und Freitext freiwillig; die bisherige Version bleibt. */
  rejectProposal(
    id: string,
    reasons: readonly RejectionReason[],
    text: string,
  ): Promise<ProposalDecisionResult> {
    return this.decide(`/api/program/proposals/${encodeURIComponent(id)}/reject`, {
      reasons,
      text: text.trim() || null,
    });
  }

  /** Rückfrage (FA-PROG-13): der Trainer erstellt einen überarbeiteten Vorschlag, der diesen ersetzt. */
  async askAboutProposal(id: string, text: string): Promise<ProposalDecisionResult> {
    const result = await this.decide(`/api/program/proposals/${encodeURIComponent(id)}/follow-up`, {
      text: text.trim(),
    });
    if (result.ok) this.watchProposal();
    return result;
  }

  private async decide(url: string, body: unknown): Promise<ProposalDecisionResult> {
    try {
      await firstValueFrom(this.http.post(url, body));
      await this.sync.sync().catch(() => undefined);
      this.tick();
      return { ok: true };
    } catch (error) {
      return { ok: false, error: decisionError(error) };
    }
  }

  tick(): void {
    this.now.set(this.clock());
  }

  /** Ursprünglicher Tag in dieser Woche (ohne Verschiebung). */
  originalDate(day: ProgramDay, weekStart: string): string | null {
    return day.weekday === null
      ? null
      : dateInWeek(weekStart, day.weekday, this.preferences.weekStart());
  }

  /**
   * Nur diese Woche auf `target` verschieben (FA-DAY-03). Liegt dort schon ein Trainingstag, tauschen beide. Zurück auf
   * den geplanten Tag hebt die Verschiebung auf.
   */
  moveThisWeek(dayId: string, target: string): Promise<void> {
    return this.enqueue(async () => {
      const active = this.active();
      const day = active?.days.find((d) => d.id === dayId);
      if (!active || !day) return;
      const weekStart = active.week.weekStart;
      const plan = planWeekMove(
        dayId,
        target,
        this.originalDate(day, weekStart),
        active.week.plannedDates,
      );
      await this.applyMove(dayId, weekStart, plan.own);
      if (plan.otherId) {
        const other = active.days.find((d) => d.id === plan.otherId)!;
        const back =
          plan.other && plan.other.newDate === this.originalDate(other, weekStart)
            ? null
            : plan.other;
        await this.applyMove(plan.otherId, weekStart, back);
      }
    });
  }

  /**
   * Dauerhaft auf einen anderen Wochentag (FA-DAY-02); landet im Protokoll eigener Änderungen. Hat ein anderer
   * Trainingstag diesen Wochentag, tauschen beide dauerhaft (wie im Sheet angekündigt).
   */
  moveForever(dayId: string, target: string): Promise<void> {
    return this.enqueue(async () => {
      const active = this.active();
      const day = active?.days.find((d) => d.id === dayId);
      if (!active || !day) return;
      const weekStart = active.week.weekStart;
      const weekday = weekdayOf(target);
      // Eine Verschiebung dieser Woche ist damit erledigt
      await this.applyMove(dayId, weekStart, null);
      if (day.weekday === weekday) return;
      const other = active.days.find((d) => d.id !== dayId && d.weekday === weekday);
      await this.store.write({
        entity: PROGRAM_DAY_ENTITY,
        id: dayId,
        op: 'UPDATE',
        patch: { weekday },
      });
      if (!other) return;
      // Ein Tausch nur für diese Woche zwischen beiden ist mit dem dauerhaften Tausch hinfällig
      if (this.overrideOf(other.id, weekStart)?.kind === 'swapped')
        await this.applyMove(other.id, weekStart, null);
      await this.store.write({
        entity: PROGRAM_DAY_ENTITY,
        id: other.id,
        op: 'UPDATE',
        patch: { weekday: day.weekday },
      });
    });
  }

  /** In dieser Woche auslassen (FA-DAY-03); `false` nimmt es zurück. */
  skipThisWeek(dayId: string, skip = true): Promise<void> {
    return this.enqueue(async () => {
      const weekStart = this.active()?.week.weekStart;
      if (!weekStart) return;
      await this.applyMove(
        dayId,
        weekStart,
        skip ? { dayId, kind: 'skipped', newDate: null } : null,
      );
    });
  }

  /**
   * „Automatisch nach Leistung“ (FA-PROG-07, FA-PROG-20; Standard aus). Ohne Datensatz legt das Gerät ihn an (ID =
   * Profil-ID), auch offline.
   */
  setAutoUpdate(autoUpdate: boolean): Promise<void> {
    return this.enqueue(async () => {
      const settings = this.settings();
      if (settings?.autoUpdate === autoUpdate) return;
      if (settings) {
        await this.store.write({
          entity: PROGRAM_SETTINGS_ENTITY,
          id: settings.id,
          op: 'UPDATE',
          patch: { autoUpdate },
        });
        return;
      }
      const profileId = this.account.account()?.id ?? (await this.store.profileId());
      if (!profileId) return;
      await this.store.write({
        entity: PROGRAM_SETTINGS_ENTITY,
        id: profileId,
        op: 'CREATE',
        patch: { autoUpdate },
      });
    });
  }

  private overrideOf(dayId: string, weekStart: string): ScheduleOverride | undefined {
    return this.overrides().find((o) => o.programDayId === dayId && o.weekStart === weekStart);
  }

  private async applyMove(dayId: string, weekStart: string, move: WeekMove | null): Promise<void> {
    const profileId = this.account.account()?.id ?? (await this.store.profileId());
    if (!profileId) return;
    const id = await scheduleOverrideId(profileId, dayId, weekStart);
    const db = await this.store.database();
    const existing = await db.records(SCHEDULE_OVERRIDE_ENTITY).get(id);
    if (move === null) {
      if (existing) await this.store.write({ entity: SCHEDULE_OVERRIDE_ENTITY, id, op: 'DELETE' });
      return;
    }
    if (existing) {
      if (existing['kind'] === move.kind && existing['newDate'] === move.newDate) return;
      await this.store.write({
        entity: SCHEDULE_OVERRIDE_ENTITY,
        id,
        op: 'UPDATE',
        patch: { kind: move.kind, newDate: move.newDate },
      });
      return;
    }
    await this.store.write({
      entity: SCHEDULE_OVERRIDE_ENTITY,
      id,
      op: 'CREATE',
      patch: { programDayId: dayId, weekStart, kind: move.kind, newDate: move.newDate },
    });
  }

  private enqueue<T>(work: () => Promise<T>): Promise<T> {
    const result = this.queue.then(work);
    this.queue = result.catch(() => undefined);
    return result;
  }
}
