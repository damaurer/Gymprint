import { Injectable, computed, inject, signal } from '@angular/core';

import { AccountService } from '../auth/account.service';
import { SessionHistory } from '../history/session-history';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import type { Plan } from '../plans/plan';
import { PlanService } from '../plans/plan.service';
import { PreferencesService } from '../preferences/preferences.service';
import {
  PROGRAM_DAY_ENTITY,
  PROGRAM_ENTITY,
  PROGRAM_SETTINGS_ENTITY,
  PROGRAM_VERSION_ENTITY,
  type ProgramDay,
  type ProgramSettings,
  type ProgramVersion,
  SCHEDULE_OVERRIDE_ENTITY,
  type ScheduleOverride,
  TODAY_WORKOUT_ENTITY,
  type TodayWorkout,
  type TrainingProgram,
  type WeekMove,
  dateInWeek,
  daysOf,
  planWeekMove,
  scheduleInputs,
  scheduleOverrideId,
  toDay,
  toOverride,
  toProgram,
  toSettings,
  toTodayWorkout,
  toVersion,
  weekdayOf,
} from './program';
import { type ScheduleWeek, scheduleWeek } from './schedule';

/** Trainingstag mit seinem Plan, wie ihn die Programmseite und das Dashboard zeigen. */
export interface ProgramDayView extends ProgramDay {
  readonly plan: Plan | null;
  /** Geplanter Tag dieser Woche nach Verschiebungen; `null` ohne Tag oder ausgelassen. */
  readonly plannedDate: string | null;
  readonly skipped: boolean;
  readonly due: boolean;
}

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
  private queue: Promise<unknown> = Promise.resolve();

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

  /** „Automatisch nach Leistung“ (FA-DAY-05). */
  setAutoUpdate(autoUpdate: boolean): Promise<void> {
    return this.enqueue(async () => {
      const settings = this.settings();
      if (!settings || settings.autoUpdate === autoUpdate) return;
      await this.store.write({
        entity: PROGRAM_SETTINGS_ENTITY,
        id: settings.id,
        op: 'UPDATE',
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
