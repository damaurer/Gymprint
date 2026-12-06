import { DOCUMENT } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { DestroyRef, Injectable, computed, effect, inject, signal } from '@angular/core';

import { SessionHistory, sessionTotals } from '../history/session-history';
import type { LocalRecord } from '../offline/local-db';
import { ConnectivityService } from '../offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { LOCAL_COPY_COOKIE, SYNC_STATE_KEY } from '../offline/sync.service';
import type { Plan } from '../plans/plan';
import { PlanService } from '../plans/plan.service';
import { PreferencesService } from '../preferences/preferences.service';
import { ProgramService } from '../program/program.service';
import type { MetricsTotals } from '../workout/metrics';
import {
  DEFAULT_WEEKLY_TARGET,
  type DashboardDay,
  type DashboardStreak,
  type DashboardSummary,
  type DashboardTotals,
  summarize,
} from './dashboard';

/** So viele letzte Einheiten zeigt das Dashboard (FA-DASH-06), wie `DashboardService.RECENT`. */
export const RECENT_SESSIONS = 3;

/** Neu rechnen, damit Datum, Woche und Begrüßung nach Mitternacht stimmen. */
export const DASHBOARD_TICK_MS = 60_000;

export interface RecentSession {
  readonly id: string;
  readonly startedAt: string;
  readonly planName: string | null;
  readonly totals: Pick<
    MetricsTotals,
    'durationSeconds' | 'setCount' | 'volumeKg' | 'workSeconds' | 'distanceMeters'
  >;
}

/** Alles, was das Dashboard zeigt; `source` sagt, woher die Kennzahlen kommen. */
export interface DashboardView extends DashboardSummary {
  readonly source: 'local' | 'server';
  readonly weeklyTarget: number;
  readonly recent: readonly RecentSession[];
  /** Die Person hat noch nie trainiert (lokal und, falls bekannt, auf dem Server). */
  readonly sessionCount: number;
}

/** Antwort von `GET /api/dashboard` (docs/02 §3.4). */
export interface DashboardResponse {
  readonly zone: string;
  readonly weekStart: number;
  readonly today: string;
  readonly todayTotals: DashboardTotals;
  readonly week: { readonly from: string; readonly to: string; readonly totals: DashboardTotals };
  readonly days: readonly DashboardDay[];
  readonly streak: DashboardStreak & { readonly weeklyTarget: number };
  readonly recent: readonly {
    readonly id: string;
    readonly planName: string | null;
    readonly startedAt: string;
    readonly endedAt: string;
    readonly durationSeconds: number;
    readonly setCount: number;
    readonly volumeKg: number;
    readonly workSeconds: number;
    readonly distanceMeters: number;
  }[];
  /** Nächster fälliger Trainingstag (`WeeklyPlanSource.DueDay`); `null` ohne Programm oder in vollständiger Woche. */
  readonly nextDue: {
    readonly programDayId: string;
    readonly label: string;
    readonly planId: string | null;
    readonly planName: string | null;
    readonly today: string;
    readonly weekComplete: boolean;
    readonly plannedCount: number;
  } | null;
  /** Weder Einheit noch trainierbarer Plan noch laufendes Training (FA-DASH-08, #280). */
  readonly empty?: boolean;
}

function hasCookie(document: Document, name: string): boolean {
  try {
    return document.cookie.split(';').some((part) => part.trim().startsWith(`${name}=`));
  } catch {
    return false;
  }
}

/** Zeitzone des Geräts; Tagesgrenzen liegen dort, wo die Person gerade ist. */
export function deviceZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
}

/** Letzte Einheiten, neueste zuerst (Start, wie die Historie). */
export function recentSessions(
  records: readonly LocalRecord[],
  count = RECENT_SESSIONS,
): RecentSession[] {
  return records
    .filter(
      (record) => typeof record['startedAt'] === 'string' && typeof record['endedAt'] === 'string',
    )
    .sort(
      (a, b) =>
        Date.parse(String(b['startedAt'])) - Date.parse(String(a['startedAt'])) ||
        (a.id < b.id ? 1 : -1),
    )
    .slice(0, count)
    .map((record) => ({
      id: record.id,
      startedAt: String(record['startedAt']),
      planName: typeof record['planName'] === 'string' ? record['planName'] : null,
      totals: sessionTotals(record),
    }));
}

/**
 * Vorgeschlagener Plan für den Schnellstart (FA-DASH-04), solange es kein Programm gibt (mit Programm der fällige
 * Trainingstag, #106): von den schon trainierten Plänen der, der am längsten nicht dran war (so läuft eine Reihe A, B, C von
 * selbst weiter); ohne trainierten Plan der erste. Archivierte und leere Pläne nie.
 */
export function suggestedPlan(
  plans: readonly Plan[],
  records: readonly LocalRecord[],
): Plan | null {
  const usable = plans.filter((plan) => !plan.archived && plan.exercises.length > 0);
  if (usable.length === 0) return null;
  const lastUse = new Map<string, number>();
  for (const record of records) {
    const planId = record['planId'];
    if (typeof planId !== 'string') continue;
    const at = Date.parse(String(record['startedAt']));
    if (!Number.isFinite(at)) continue;
    if (at > (lastUse.get(planId) ?? -Infinity)) lastUse.set(planId, at);
  }
  const used = usable.filter((plan) => lastUse.has(plan.id));
  if (used.length === 0) return usable[0]!;
  return used.reduce((best, plan) => (lastUse.get(plan.id)! < lastUse.get(best.id)! ? plan : best));
}

/**
 * Dashboard (#76, docs/02 §3.4, ADR 0049): rechnet aus der lokalen Kopie, damit es offline sofort steht. Solange die
 * Kopie noch nicht vollständig ist (Erstbefüllung läuft noch), gelten die Werte von `GET /api/dashboard`.
 */
@Injectable({ providedIn: 'root' })
export class DashboardService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly connectivity = inject(ConnectivityService);
  private readonly preferences = inject(PreferencesService);
  private readonly clock = inject(LOCAL_NOW);

  private readonly records = inject(SessionHistory).records();
  readonly plans = inject(PlanService).plans;
  private readonly program = inject(ProgramService);

  /** Die lokale Kopie wurde schon einmal vollständig befüllt; `undefined`, solange unbekannt. */
  private readonly complete = this.store.live<boolean | undefined>(
    async (db) => (await db.syncState.get(SYNC_STATE_KEY)) !== undefined,
    undefined,
  );

  /**
   * Lokale Kopie unvollständig: bekannt oder, solange die Datenbank noch öffnet, nach dem Cookie des Abgleichs
   * (`LOCAL_COPY_COOKIE`, #280). So steht die Antwort des Servers (mit der Seite vorgeladen) ohne diesen Umweg.
   */
  private readonly incomplete = computed(() => {
    const complete = this.complete();
    return complete === undefined ? !this.localCopyHint : !complete;
  });
  private readonly localCopyHint = hasCookie(inject(DOCUMENT), LOCAL_COPY_COOKIE);

  private readonly server = signal<DashboardResponse | null>(null);
  /** `GET /api/dashboard` ist fehlgeschlagen; dann gelten die (noch unvollständigen) lokalen Werte. */
  private readonly serverFailed = signal(false);
  private loading = false;

  /**
   * Die Erstbefüllung läuft noch und der Server ist erreichbar: Lokal fehlen womöglich Pläne und Einheiten, die es
   * gibt. Leerzustand und „Ersten Plan erstellen“ wären dann falsch.
   */
  private readonly filling = computed(() => this.incomplete() && this.connectivity.online());

  /**
   * Der Server kennt kein Training, keinen trainierbaren Plan und kein laufendes Training (#280): Der Leerzustand gilt
   * dann schon, während die Erstbefüllung noch läuft (sonst wartete er auf den ganzen Abgleich).
   */
  readonly emptyOnServer = computed(() => this.filling() && this.server()?.empty === true);

  /** Uhr des Dashboards; `tick()` stellt sie nach. */
  readonly now = signal(this.clock());

  readonly local = computed<DashboardView | undefined>(() => {
    const records = this.records();
    if (records === undefined) return undefined;
    const zone = deviceZone();
    // Mit Programm zählt eine Woche, wenn so viele Einheiten enden, wie es Trainingstage hat (FA-DAY-04)
    const weeklyTarget = this.program.weeklyTarget() ?? DEFAULT_WEEKLY_TARGET;
    const summary = summarize(
      records
        .filter((record) => typeof record['endedAt'] === 'string')
        .map((record) => ({ endedAt: String(record['endedAt']), ...sessionTotals(record) })),
      { now: this.now(), zone, weekStart: this.preferences.weekStart(), weeklyTarget },
    );
    return {
      ...summary,
      source: 'local',
      weeklyTarget,
      recent: recentSessions(records),
      sessionCount: records.length,
    };
  });

  /** Was das Dashboard zeigt: lokal, außer die Kopie ist noch unvollständig und der Server hat schon geantwortet. */
  readonly view = computed<DashboardView | undefined>(() => {
    const local = this.local();
    const server = this.server();
    if (this.incomplete()) {
      if (server) return fromServer(server);
      // Bis der Server antwortet: Gerüst statt lokaler Nullwerte (Leerzustand bei bestehendem Konto)
      if (this.filling() && !this.serverFailed()) return undefined;
    }
    return local;
  });

  /**
   * Vorgeschlagener Plan für den Schnellstart; `undefined`, solange Pläne oder Einheiten nicht gelesen sind oder die
   * Erstbefüllung sie noch bringt.
   */
  readonly suggested = computed<Plan | null | undefined>(() => {
    if (this.filling()) return undefined;
    const plans = this.plans();
    const records = this.records();
    if (plans === null || records === undefined) return undefined;
    // Mit Programm der fällige Trainingstag (FR-27), sonst der am längsten nicht trainierte Plan
    const program = this.program.active();
    if (program === undefined) return undefined;
    const due = program?.dueDay?.plan;
    if (due && !due.archived && due.exercises.length > 0) return due;
    return suggestedPlan(plans, records);
  });

  constructor() {
    effect(() => {
      if (this.incomplete() && this.connectivity.online()) void this.load();
    });
    const timer = setInterval(() => this.tick(), DASHBOARD_TICK_MS);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
  }

  tick(): void {
    this.now.set(this.clock());
    this.program.tick();
  }

  /** Werte des Servers (auch zur Gegenprobe); Fehler lassen die lokalen Werte stehen. */
  fetch(): Promise<DashboardResponse> {
    return new Promise((resolve, reject) =>
      this.http
        .get<DashboardResponse>('/api/dashboard', { params: { zone: deviceZone() } })
        .subscribe({ next: resolve, error: reject }),
    );
  }

  private async load(): Promise<void> {
    if (this.loading || this.server()) return;
    this.loading = true;
    try {
      this.server.set(await this.fetch());
      this.serverFailed.set(false);
    } catch {
      // Offline oder Fehler: Es bleibt bei der lokalen Kopie.
      this.serverFailed.set(true);
    } finally {
      this.loading = false;
    }
  }
}

function fromServer(response: DashboardResponse): DashboardView {
  return {
    today: response.today,
    todayTotals: response.todayTotals,
    week: response.week,
    days: response.days,
    streak: {
      weeks: response.streak.weeks,
      currentWeekCounted: response.streak.currentWeekCounted,
    },
    source: 'server',
    weeklyTarget: response.streak.weeklyTarget,
    recent: response.recent.map((item) => ({
      id: item.id,
      startedAt: item.startedAt,
      planName: item.planName,
      totals: item,
    })),
    sessionCount: response.recent.length,
  };
}
