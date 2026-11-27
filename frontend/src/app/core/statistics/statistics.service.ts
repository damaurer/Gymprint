import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import {
  Injectable,
  Injector,
  type Signal,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';

import { DEFAULT_WEEKLY_TARGET, dayString, localDay, weekStartDay } from '../dashboard/dashboard';
import { deviceZone } from '../dashboard/dashboard.service';
import type { LocalRecord } from '../offline/local-db';
import { ConnectivityService } from '../offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { SYNC_STATE_KEY } from '../offline/sync.service';
import { PreferencesService } from '../preferences/preferences.service';
import type { RecordKind } from '../workout/metrics';
import {
  type MuscleGroupValues,
  type MuscleShare,
  type SeriesWeek,
  type StatisticsChange,
  type StatisticsKpis,
  type StatisticsPeriod,
  type StatisticsRange,
  type StatisticsStreak,
  STATISTICS_PERIODS,
  WEEKLY_STAT_ENTITY,
  type WeeklyStat,
  change as changeOf,
  kpis as kpisOf,
  muscles as musclesOf,
  periodRange,
  previousRange,
  series,
  streak as streakOf,
} from './statistics';

/** Zuletzt geladene Antworten der Statistik bleiben so lange im Lese-Cache (FA-STAT-14). */
export const STATISTICS_CACHE_TTL_MS = 90 * 86_400_000;

/** Zeitraum ohne Angabe in der URL. */
export const DEFAULT_PERIOD: StatisticsPeriod = '4w';

/** Ab so vielen Wochen mit Training zeigt die Statistik Diagramme statt des Leerzustands. */
export const MIN_CHART_WEEKS = 2;

export function isPeriod(value: string | null | undefined): value is StatisticsPeriod {
  return (STATISTICS_PERIODS as readonly string[]).includes(value ?? '');
}

/** Kennzahlen, Wochenreihen und Muskelgruppen eines Zeitraums, wie sie der Bildschirm `Statistik` zeigt. */
export interface StatisticsSummary {
  readonly period: StatisticsPeriod;
  readonly range: StatisticsRange;
  readonly previousRange: StatisticsRange | null;
  /** Wochenbeginn der laufenden Woche. */
  readonly currentWeek: string;
  readonly weekStart: number;
  readonly weeks: readonly SeriesWeek[];
  readonly kpis: StatisticsKpis;
  readonly previousKpis: StatisticsKpis | null;
  readonly change: StatisticsChange | null;
  readonly streak: StatisticsStreak;
  readonly weeklyTarget: number;
  readonly muscles: readonly MuscleShare[];
  /** Wochen mit Training über alle Zeit; unter `MIN_CHART_WEEKS` zeigt die Statistik den Leerzustand. */
  readonly weeksWithData: number;
  /** Wochen mit Training über alle Zeit, älteste zuerst (Werteliste des Leerzustands). */
  readonly trainedWeeks: readonly SeriesWeek[];
  /** `local` aus dem Spiegel `weekly-stat`, `server` aus `GET /api/statistics`, solange der Spiegel unvollständig ist. */
  readonly source: 'local' | 'server';
  /** Stand der Daten (ISO 8601): letzter Abgleich bzw. Abruf; `null`, wenn unbekannt. */
  readonly asOf: string | null;
}

/** Antwort von `GET /api/statistics` (`StatisticsService.SummaryDto`). */
export interface SummaryResponse {
  readonly period: StatisticsPeriod;
  readonly weekStart: number;
  readonly today: string;
  readonly range: StatisticsRange;
  readonly previousRange: StatisticsRange | null;
  readonly kpis: StatisticsKpis;
  readonly previousKpis: StatisticsKpis | null;
  readonly change: StatisticsChange | null;
  readonly streak: StatisticsStreak;
  readonly weeklyTarget: number;
  readonly weeks: readonly SeriesWeek[];
  readonly muscles: readonly MuscleShare[];
}

/** Tag mit Training (`GET /api/statistics/calendar`). */
export interface CalendarResponseDay {
  readonly date: string;
  readonly sessionCount: number;
  readonly durationSeconds: number;
  readonly sessionIds: readonly string[];
}

/** Ziele der Ernährung in kcal, g und ml (#93). */
export interface NutritionGoalsResponse {
  readonly kcal: number;
  readonly proteinG: number;
  readonly carbsG: number;
  readonly fatG: number;
  readonly waterMl: number;
}

/** Ein Tag der Ernährung gegen das damals gültige Ziel (`GET /api/statistics/nutrition`, FA-STAT-12). */
export interface NutritionResponseDay {
  readonly date: string;
  readonly kcal: number;
  readonly proteinG: number;
  readonly carbsG: number;
  readonly fatG: number;
  readonly waterMl: number;
  readonly entries: number;
  readonly goals: NutritionGoalsResponse;
}

export interface NutritionResponse {
  readonly from: string;
  readonly to: string;
  readonly goals: NutritionGoalsResponse;
  readonly days: readonly NutritionResponseDay[];
}

export interface CalendarResponse {
  readonly from: string;
  readonly to: string;
  readonly days: readonly CalendarResponseDay[];
}

/** Ein Training im Verlauf einer Übung (`GET /api/statistics/exercises/{id}`). */
export interface ProgressPoint {
  readonly sessionId: string;
  readonly date: string;
  readonly endedAt: string;
  readonly trackingType: string;
  readonly values: Readonly<Partial<Record<RecordKind, number>>>;
  /** Arten, in denen das Training eine neue Bestleistung brachte. */
  readonly records: readonly string[];
}

export interface ProgressMarker {
  readonly date: string;
  readonly label: string;
}

export interface ProgressResponse {
  readonly exerciseId: string;
  readonly from: string;
  readonly to: string;
  /** Erfassungsarten der Punkte, zuletzt genutzte zuerst. */
  readonly trackingTypes: readonly string[];
  readonly points: readonly ProgressPoint[];
  /** Wechsel der Programmversion; leer bis #106. */
  readonly markers: readonly ProgressMarker[];
}

/** Aktuelle Bestleistung (`GET /api/statistics/records`). */
export interface RecordResponse {
  readonly exerciseId: string;
  readonly muscleGroup: string | null;
  readonly trackingType: string;
  readonly kind: RecordKind;
  readonly reps: number | null;
  readonly value: number;
  readonly unit: string;
  readonly sessionId: string;
  readonly achievedAt: string;
  readonly date: string;
}

/** Abfrage an den Server; der Schlüssel benennt den Eintrag im Lese-Cache. */
export interface StatisticsRequest {
  readonly key: string;
  readonly url: string;
  readonly params?: Record<string, string>;
}

/**
 * Stand einer Abfrage: `loading` ohne Daten, `ready` mit Daten (`stale`: aus dem Cache, nicht neu geladen),
 * `unavailable` ohne Daten (offline ohne Cache, Fehler), `missing` für unbekannte bzw. fremde Objekte (404).
 */
export type QueryState<T> =
  | { readonly status: 'loading' }
  | {
      readonly status: 'ready';
      readonly value: T;
      readonly fetchedAt: string;
      readonly stale: boolean;
    }
  | { readonly status: 'unavailable' }
  | { readonly status: 'missing' };

interface CacheEntry<T> {
  readonly value: T;
  readonly fetchedAt: string;
}

function weeklyStat(record: LocalRecord): WeeklyStat {
  const number = (field: string) => {
    const value = record[field];
    return typeof value === 'number' && Number.isFinite(value) ? value : 0;
  };
  return {
    weekStart: String(record['weekStart']),
    sessionCount: number('sessionCount'),
    plannedCount: typeof record['plannedCount'] === 'number' ? record['plannedCount'] : null,
    durationSeconds: number('durationSeconds'),
    strengthSeconds: number('strengthSeconds'),
    intervalSeconds: number('intervalSeconds'),
    enduranceSeconds: number('enduranceSeconds'),
    activeSeconds: number('activeSeconds'),
    setCount: number('setCount'),
    volumeKg: number('volumeKg'),
    distanceMeters: number('distanceMeters'),
    personalRecordCount: number('personalRecordCount'),
    planFulfillmentSum: number('planFulfillmentSum'),
    planFulfillmentCount: number('planFulfillmentCount'),
    muscleGroups: Array.isArray(record['muscleGroups'])
      ? (record['muscleGroups'] as MuscleGroupValues[])
      : [],
  };
}

/** Zusammenfassung aus den gespiegelten Wochenwerten (ADR 0050), gleiche Regeln wie der Server. */
export function localSummary(
  stats: readonly WeeklyStat[],
  period: StatisticsPeriod,
  options: { now: Date; zone: string; weekStart: number; asOf: string | null },
): StatisticsSummary {
  const weeks = [...stats].sort((a, b) => (a.weekStart < b.weekStart ? -1 : 1));
  const day = localDay(options.now, options.zone);
  const today = dayString(day);
  const currentWeek = dayString(weekStartDay(day, options.weekStart));
  const target = DEFAULT_WEEKLY_TARGET;
  const first = weeks[0]?.weekStart ?? null;
  const range = periodRange(period, today, options.weekStart, first);
  const previous = previousRange(period, range);
  const current = series(weeks, range, target);
  const previousWeeks = previous ? series(weeks, previous, target) : null;
  const kpis = kpisOf(current, currentWeek, first);
  const previousKpis = previousWeeks ? kpisOf(previousWeeks, currentWeek, first) : null;
  const trained = weeks.filter((week) => week.sessionCount > 0);
  return {
    period,
    range,
    previousRange: previous,
    currentWeek,
    weekStart: options.weekStart,
    weeks: current,
    kpis,
    previousKpis,
    change: previousKpis ? changeOf(kpis, previousKpis) : null,
    streak: streakOf(weeks, currentWeek, target),
    weeklyTarget: target,
    muscles: musclesOf(current, previousWeeks),
    weeksWithData: trained.length,
    trainedWeeks: trained.flatMap((week) =>
      series([week], { from: week.weekStart, to: week.weekStart, weeks: 1 }, target),
    ),
    source: 'local',
    asOf: options.asOf,
  };
}

/** Zusammenfassung aus der Serverantwort, solange der Spiegel noch nicht vollständig ist. */
export function serverSummary(response: SummaryResponse, fetchedAt: string): StatisticsSummary {
  const trained = response.weeks.filter((week) => week.sessionCount > 0);
  return {
    period: response.period,
    range: response.range,
    previousRange: response.previousRange,
    currentWeek: response.weeks.at(-1)?.weekStart ?? response.range.from,
    weekStart: response.weekStart,
    weeks: response.weeks,
    kpis: response.kpis,
    previousKpis: response.previousKpis,
    change: response.change,
    streak: response.streak,
    weeklyTarget: response.weeklyTarget,
    muscles: response.muscles,
    // Der Server kennt nur den Zeitraum; über „gesamt“ wären es alle Wochen
    weeksWithData: trained.length,
    trainedWeeks: trained,
    source: 'server',
    asOf: fetchedAt,
  };
}

/**
 * Statistik im Client (#79, docs/02 §3.4): Kennzahlen und Wochenreihen aus dem Spiegel `weekly-stat` (auch offline
 * aktuell), Kalender, Verlauf je Übung und Bestleistungen vom Server (#77), je Abfrage im Lese-Cache abgelegt. Ändern
 * sich die gespiegelten Wochenwerte (der Server hat eine Einheit gespeichert, korrigiert oder gelöscht), laden alle
 * offenen Abfragen neu.
 */
@Injectable({ providedIn: 'root' })
export class StatisticsService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly connectivity = inject(ConnectivityService);
  private readonly preferences = inject(PreferencesService);
  private readonly clock = inject(LOCAL_NOW);
  private readonly injector = inject(Injector);

  private weeksSignal?: Signal<LocalRecord[] | undefined>;
  private syncSignal?: Signal<{ at: string } | null | undefined>;

  /** Gespiegelte Wochenwerte; `undefined`, bis gelesen. Erst beim ersten Zugriff abonniert. */
  private weeks(): LocalRecord[] | undefined {
    this.weeksSignal ??= untracked(() =>
      this.store.live<LocalRecord[] | undefined>(
        (db) => db.records(WEEKLY_STAT_ENTITY).toArray(),
        undefined,
        this.injector,
      ),
    );
    return this.weeksSignal();
  }

  /** Stand der Änderungsfolge; `null` vor der ersten vollständigen Befüllung, `undefined`, bis gelesen. */
  private syncState(): { at: string } | null | undefined {
    this.syncSignal ??= untracked(() =>
      this.store.live<{ at: string } | null | undefined>(
        async (db) => (await db.syncState.get(SYNC_STATE_KEY)) ?? null,
        undefined,
        this.injector,
      ),
    );
    return this.syncSignal();
  }

  /**
   * Fassung der gespiegelten Wochenwerte: ändert sich, sobald der Server eine Woche neu berechnet hat. Abfragen hängen
   * daran, damit eine gespeicherte Einheit ohne Neuladen erscheint (Abnahmekriterium 22).
   */
  readonly revision = computed(() =>
    (this.weeks() ?? [])
      .map((week) => `${week.id}:${week.version ?? ''}`)
      .sort()
      .join(','),
  );

  /** Abfrage mit Lese-Cache im Injektionskontext des Aufrufers; `request` liefert `null` für „nichts laden“. */
  query<T>(request: () => StatisticsRequest | null, injector?: Injector): Signal<QueryState<T>> {
    const state = signal<QueryState<T>>({ status: 'loading' });
    let shownKey: string | null = null;
    let run = 0;
    const load = async (req: StatisticsRequest | null, online: boolean) => {
      const current = ++run;
      if (!req) {
        shownKey = null;
        state.set({ status: 'loading' });
        return;
      }
      if (req.key !== shownKey) {
        // Anderer Zeitraum bzw. andere Übung: zuerst den zuletzt geladenen Stand zeigen
        const cached = await this.cached<T>(req.key);
        if (current !== run) return;
        shownKey = req.key;
        state.set(
          cached
            ? { status: 'ready', value: cached.value, fetchedAt: cached.fetchedAt, stale: true }
            : online
              ? { status: 'loading' }
              : { status: 'unavailable' },
        );
      }
      if (!online) {
        if (state().status === 'loading') state.set({ status: 'unavailable' });
        return;
      }
      try {
        const value = await this.fetch<T>(req);
        if (current !== run) return;
        const fetchedAt = this.clock().toISOString();
        state.set({ status: 'ready', value, fetchedAt, stale: false });
        await this.store.cache(req.key, { value, fetchedAt }, STATISTICS_CACHE_TTL_MS);
      } catch (error) {
        if (current !== run) return;
        if (error instanceof HttpErrorResponse && error.status === 404) {
          state.set({ status: 'missing' });
        } else if (state().status !== 'ready') {
          state.set({ status: 'unavailable' });
        }
      }
    };
    effect(
      () => {
        const req = request();
        const online = this.connectivity.online();
        this.revision();
        untracked(() => void load(req, online));
      },
      injector ? { injector } : undefined,
    );
    return state.asReadonly();
  }

  /**
   * Kennzahlen und Wochenreihen des Zeitraums: aus dem Spiegel, solange er vollständig befüllt ist; sonst vom Server.
   * `undefined`, solange nichts vorliegt.
   */
  summary(
    period: Signal<StatisticsPeriod>,
    injector?: Injector,
  ): Signal<StatisticsSummary | undefined> {
    const server = this.query<SummaryResponse>(
      () =>
        this.syncState() === null
          ? {
              key: `statistics:summary:${period()}`,
              url: '/api/statistics',
              params: { period: period() },
            }
          : null,
      injector,
    );
    return computed(() => {
      const sync = this.syncState();
      const weeks = this.weeks();
      if (sync === undefined || weeks === undefined) return undefined;
      if (sync === null) {
        const response = server();
        if (response.status === 'ready') return serverSummary(response.value, response.fetchedAt);
        if (response.status === 'loading') return undefined;
      }
      return localSummary(weeks.map(weeklyStat), period(), {
        now: this.clock(),
        zone: deviceZone(),
        weekStart: this.preferences.weekStart(),
        asOf: sync?.at ?? null,
      });
    });
  }

  private async cached<T>(key: string): Promise<CacheEntry<T> | undefined> {
    try {
      return await this.store.cached<CacheEntry<T>>(key);
    } catch {
      return undefined;
    }
  }

  private fetch<T>(req: StatisticsRequest): Promise<T> {
    return new Promise((resolve, reject) =>
      this.http
        .get<T>(req.url, { params: req.params ?? {} })
        .subscribe({ next: resolve, error: reject }),
    );
  }
}
