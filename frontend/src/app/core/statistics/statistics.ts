import { dayString, weekStartDay } from '../dashboard/dashboard';

/**
 * Zeiträume, Kennzahlen und Wochenreihen der Statistik (#77, ADR 0050) aus den gespiegelten Wochenwerten
 * (Entität `weekly-stat`, nur lesend). Muss `StatisticsRules` auf dem Server entsprechen; beide prüfen
 * `docs/formate/statistik-fixtures.json`. Die Wochenwerte selbst rechnet nur der Server.
 */

/** Name wie `WeeklyStatSyncHandler.ENTITY`; gleichzeitig die lokale Tabelle. */
export const WEEKLY_STAT_ENTITY = 'weekly-stat';

/** Zeiträume (FA-STAT-01) in ganzen Wochen bis einschließlich der laufenden. */
export const STATISTICS_PERIODS = ['4w', '3m', '6m', '1y', 'all'] as const;
export type StatisticsPeriod = (typeof STATISTICS_PERIODS)[number];

const PERIOD_WEEKS: Record<StatisticsPeriod, number> = {
  '4w': 4,
  '3m': 13,
  '6m': 26,
  '1y': 52,
  all: 0,
};

/** Vernachlässigt ist eine Muskelgruppe mit weniger als einem Viertel der durchschnittlichen Sätze. */
export const NEGLECTED_DIVISOR = 4;

const DAY_MS = 86_400_000;

export interface MuscleGroupValues {
  readonly group: string;
  readonly sets: number;
  readonly volumeKg: number;
}

/** Wochenwerte wie im Sync-Protokoll (ohne `id`, `version`, Grundlage). */
export interface WeeklyStat {
  readonly weekStart: string;
  readonly sessionCount: number;
  readonly plannedCount: number | null;
  readonly durationSeconds: number;
  readonly strengthSeconds: number;
  readonly intervalSeconds: number;
  readonly enduranceSeconds: number;
  readonly activeSeconds: number;
  readonly setCount: number;
  readonly volumeKg: number;
  readonly distanceMeters: number;
  readonly personalRecordCount: number;
  readonly planFulfillmentSum: number;
  readonly planFulfillmentCount: number;
  readonly muscleGroups: readonly MuscleGroupValues[];
}

export interface StatisticsRange {
  readonly from: string;
  readonly to: string;
  readonly weeks: number;
}

export interface SeriesWeek {
  readonly weekStart: string;
  readonly sessionCount: number;
  readonly target: number;
  readonly fulfilled: boolean;
  readonly durationSeconds: number;
  readonly strengthSeconds: number;
  readonly intervalSeconds: number;
  readonly enduranceSeconds: number;
  readonly activeSeconds: number;
  readonly setCount: number;
  readonly volumeKg: number;
  readonly distanceMeters: number;
  readonly personalRecordCount: number;
  readonly planFulfillmentPercent: number | null;
  /** Summe und Anzahl der Planerfüllungen der Einheiten mit geplanten Sätzen (für exakte Durchschnitte). */
  readonly planFulfillmentSum: number;
  readonly planFulfillmentCount: number;
  readonly muscleGroups: readonly MuscleGroupValues[];
}

export interface StatisticsKpis {
  readonly sessionCount: number;
  readonly durationSeconds: number;
  readonly averageDurationSeconds: number | null;
  readonly activeSeconds: number;
  readonly setCount: number;
  readonly volumeKg: number;
  readonly distanceMeters: number;
  readonly personalRecordCount: number;
  readonly planFulfillmentPercent: number | null;
  readonly adherencePercent: number | null;
  readonly longestStreakWeeks: number;
}

export interface StatisticsChange {
  readonly sessionCount: number | null;
  readonly durationSeconds: number | null;
  readonly averageDurationSeconds: number | null;
  readonly activeSeconds: number | null;
  readonly setCount: number | null;
  readonly volumeKg: number | null;
  readonly distanceMeters: number | null;
  readonly personalRecordCount: number | null;
  readonly planFulfillmentPoints: number | null;
  readonly adherencePoints: number | null;
  readonly longestStreakWeeks: number | null;
}

export interface MuscleShare {
  readonly group: string;
  readonly sets: number;
  readonly volumeKg: number;
  readonly neglected: boolean;
}

export interface StatisticsStreak {
  readonly weeks: number;
  readonly currentWeekCounted: boolean;
}

function dayOf(date: string): number {
  return Math.round(Date.parse(`${date}T00:00:00Z`) / DAY_MS);
}

function tenths(value: number): number {
  return Math.round(value * 10);
}

/** Ganzzahlig, kaufmännisch gerundet (auch negativ: -2,5 wird -3), wie `StatisticsRules.roundHalfUp`. */
export function roundHalfUp(numerator: number, denominator: number): number {
  const sign = Math.sign(numerator) * Math.sign(denominator);
  const a = Math.abs(numerator);
  const b = Math.abs(denominator);
  return sign * Math.floor((2 * a + b) / (2 * b)) || 0;
}

function targetOf(week: WeeklyStat | undefined, defaultTarget: number): number {
  return Math.max(1, week?.plannedCount ?? defaultTarget);
}

/** Zeitraum bis einschließlich der laufenden Woche; „gesamt“ beginnt mit der ersten Woche mit Daten. */
export function periodRange(
  period: StatisticsPeriod,
  today: string,
  weekStart: number,
  firstWeek: string | null,
): StatisticsRange {
  const current = weekStartDay(dayOf(today), weekStart);
  let from: number;
  if (period === 'all') {
    const first = firstWeek === null ? null : dayOf(firstWeek);
    from = first === null || first > current ? current : first;
  } else {
    from = current - (PERIOD_WEEKS[period] - 1) * 7;
  }
  return { from: dayString(from), to: dayString(current + 6), weeks: (current - from) / 7 + 1 };
}

/** Gleich langer Zeitraum direkt davor; `null` für „gesamt“. */
export function previousRange(
  period: StatisticsPeriod,
  range: StatisticsRange,
): StatisticsRange | null {
  if (period === 'all') return null;
  const from = dayOf(range.from);
  return {
    from: dayString(from - range.weeks * 7),
    to: dayString(from - 1),
    weeks: range.weeks,
  };
}

/** Alle Wochen des Zeitraums der Reihe nach; Wochen ohne Werte mit Nullen. */
export function series(
  weeks: readonly WeeklyStat[],
  range: StatisticsRange,
  defaultTarget: number,
): SeriesWeek[] {
  const byStart = new Map(weeks.map((week) => [week.weekStart, week]));
  const from = dayOf(range.from);
  const result: SeriesWeek[] = [];
  for (let i = 0; i < range.weeks; i++) {
    const start = dayString(from + i * 7);
    const week = byStart.get(start);
    const target = targetOf(week, defaultTarget);
    if (!week) {
      result.push({
        weekStart: start,
        sessionCount: 0,
        target,
        fulfilled: false,
        durationSeconds: 0,
        strengthSeconds: 0,
        intervalSeconds: 0,
        enduranceSeconds: 0,
        activeSeconds: 0,
        setCount: 0,
        volumeKg: 0,
        distanceMeters: 0,
        personalRecordCount: 0,
        planFulfillmentPercent: null,
        planFulfillmentSum: 0,
        planFulfillmentCount: 0,
        muscleGroups: [],
      });
      continue;
    }
    result.push({
      weekStart: start,
      sessionCount: week.sessionCount,
      target,
      fulfilled: week.sessionCount >= target,
      durationSeconds: week.durationSeconds,
      strengthSeconds: week.strengthSeconds,
      intervalSeconds: week.intervalSeconds,
      enduranceSeconds: week.enduranceSeconds,
      activeSeconds: week.activeSeconds,
      setCount: week.setCount,
      volumeKg: tenths(week.volumeKg) / 10,
      distanceMeters: tenths(week.distanceMeters) / 10,
      personalRecordCount: week.personalRecordCount,
      planFulfillmentPercent:
        week.planFulfillmentCount === 0
          ? null
          : roundHalfUp(week.planFulfillmentSum, week.planFulfillmentCount),
      planFulfillmentSum: week.planFulfillmentSum,
      planFulfillmentCount: week.planFulfillmentCount,
      muscleGroups: week.muscleGroups,
    });
  }
  return result;
}

/**
 * Kennzahlen eines Zeitraums (FA-STAT-02). Trainingstreue: erreichte gegen geplante Einheiten, je Woche höchstens
 * das Ziel, ab der ersten Woche mit Daten (`firstWeek`); die laufende Woche zählt nur mit dem, was schon erreicht ist. Längste Streak: Folge erfüllter Wochen
 * im Zeitraum, die laufende Woche unterbricht nicht.
 */
export function kpis(
  weeks: readonly SeriesWeek[],
  currentWeek: string,
  firstWeek: string | null,
): StatisticsKpis {
  let sessions = 0;
  let duration = 0;
  let active = 0;
  let sets = 0;
  let volume = 0;
  let distance = 0;
  let records = 0;
  let fulfillmentSum = 0;
  let fulfillmentCount = 0;
  let achieved = 0;
  let planned = 0;
  let run = 0;
  let longest = 0;
  for (const week of weeks) {
    sessions += week.sessionCount;
    duration += week.durationSeconds;
    active += week.activeSeconds;
    sets += week.setCount;
    volume += tenths(week.volumeKg);
    distance += tenths(week.distanceMeters);
    records += week.personalRecordCount;
    // Durchschnitt über die Einheiten, nicht über die Wochendurchschnitte
    fulfillmentSum += week.planFulfillmentSum;
    fulfillmentCount += week.planFulfillmentCount;
    const reached = Math.min(week.sessionCount, week.target);
    const current = week.weekStart === currentWeek;
    if (firstWeek !== null && week.weekStart >= firstWeek) {
      achieved += reached;
      planned += current ? reached : week.target;
    }
    if (week.fulfilled) {
      run++;
      longest = Math.max(longest, run);
    } else if (!current) {
      run = 0;
    }
  }
  return {
    sessionCount: sessions,
    durationSeconds: duration,
    averageDurationSeconds: sessions === 0 ? null : roundHalfUp(duration, sessions),
    activeSeconds: active,
    setCount: sets,
    volumeKg: volume / 10,
    distanceMeters: distance / 10,
    personalRecordCount: records,
    planFulfillmentPercent:
      fulfillmentCount === 0 ? null : roundHalfUp(fulfillmentSum, fulfillmentCount),
    adherencePercent: planned === 0 ? null : roundHalfUp(achieved * 100, planned),
    longestStreakWeeks: longest,
  };
}

function percent(current: number, previous: number): number | null {
  return previous === 0 ? null : roundHalfUp((current - previous) * 100, previous);
}

function points(current: number | null, previous: number | null): number | null {
  return current === null || previous === null ? null : current - previous;
}

/** Veränderung zum Vorzeitraum in Prozent; Planerfüllung und Trainingstreue in Prozentpunkten. */
export function change(current: StatisticsKpis, previous: StatisticsKpis): StatisticsChange {
  return {
    sessionCount: percent(current.sessionCount, previous.sessionCount),
    durationSeconds: percent(current.durationSeconds, previous.durationSeconds),
    averageDurationSeconds:
      current.averageDurationSeconds === null || previous.averageDurationSeconds === null
        ? null
        : percent(current.averageDurationSeconds, previous.averageDurationSeconds),
    activeSeconds: percent(current.activeSeconds, previous.activeSeconds),
    setCount: percent(current.setCount, previous.setCount),
    volumeKg: percent(tenths(current.volumeKg), tenths(previous.volumeKg)),
    distanceMeters: percent(tenths(current.distanceMeters), tenths(previous.distanceMeters)),
    personalRecordCount: percent(current.personalRecordCount, previous.personalRecordCount),
    planFulfillmentPoints: points(current.planFulfillmentPercent, previous.planFulfillmentPercent),
    adherencePoints: points(current.adherencePercent, previous.adherencePercent),
    longestStreakWeeks: percent(current.longestStreakWeeks, previous.longestStreakWeeks),
  };
}

function sum(weeks: readonly SeriesWeek[]): Map<string, [number, number]> {
  const result = new Map<string, [number, number]>();
  for (const week of weeks) {
    for (const values of week.muscleGroups) {
      const sums = result.get(values.group) ?? [0, 0];
      sums[0] += values.sets;
      sums[1] += tenths(values.volumeKg);
      result.set(values.group, sums);
    }
  }
  return result;
}

/**
 * Sätze je Hauptmuskelgruppe im Zeitraum (FA-STAT-06), absteigend nach Sätzen, Volumen, Name; mit Gruppen, die
 * nur im Vorzeitraum trainiert wurden.
 */
export function muscles(
  current: readonly SeriesWeek[],
  previous: readonly SeriesWeek[] | null,
): MuscleShare[] {
  const now = sum(current);
  const basis = new Set(now.keys());
  if (previous) {
    for (const [group, values] of sum(previous)) if (values[0] > 0) basis.add(group);
  }
  let total = 0;
  for (const values of now.values()) total += values[0];
  const result = [...basis].map((group) => {
    const [sets, volume] = now.get(group) ?? [0, 0];
    return {
      group,
      sets,
      volumeKg: volume / 10,
      neglected: total > 0 && sets * NEGLECTED_DIVISOR * basis.size < total,
    };
  });
  return result.sort(
    (a, b) =>
      b.sets - a.sets ||
      b.volumeKg - a.volumeKg ||
      (a.group < b.group ? -1 : a.group > b.group ? 1 : 0),
  );
}

/** Wochen-Streak über alle Wochen (Klärung #23 Punkt 10) mit dem Ziel je Woche. */
export function streak(
  weeks: readonly WeeklyStat[],
  currentWeek: string,
  defaultTarget: number,
): StatisticsStreak {
  const byStart = new Map(weeks.map((week) => [week.weekStart, week]));
  const fulfilled = (day: number) => {
    const week = byStart.get(dayString(day));
    return week !== undefined && week.sessionCount >= targetOf(week, defaultTarget);
  };
  const current = dayOf(currentWeek);
  const counted = fulfilled(current);
  let count = counted ? 1 : 0;
  for (let week = current - 7; fulfilled(week); week -= 7) count++;
  return { weeks: count, currentWeekCounted: counted };
}
