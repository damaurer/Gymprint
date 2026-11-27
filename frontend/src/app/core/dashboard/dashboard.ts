/**
 * Rechenregeln des Dashboards (#76, ADR 0049), offline im Gerät: Werte von heute und der Woche, Tage der Woche und
 * Wochen-Streak. Muss `DashboardRules` auf dem Server entsprechen; beide prüfen `docs/formate/dashboard-fixtures.json`.
 *
 * - Eine Einheit zählt am Kalendertag ihres Endes in der Zeitzone der Person (FR-03).
 * - Die Woche beginnt am Wochenbeginn aus den Einstellungen (1 = Montag bis 7 = Sonntag, E-39).
 * - Wochen-Streak (Klärung #23 Punkt 10): Eine Woche zählt, wenn mindestens `weeklyTarget` Einheiten in ihr enden
 *   (ohne Programm eine). Gezählt werden zusammenhängende Wochen bis zur Vorwoche; die laufende Woche zählt mit, sobald
 *   sie erfüllt ist, und unterbricht nichts, solange sie es noch nicht ist.
 * - Volumen und Strecke in ganzen Zehnteln wie die Einheiten; Ausdauerwerte getrennt (FR-25).
 */

/** Einheiten je Woche ohne Programm (#106 liefert die geplante Zahl). */
export const DEFAULT_WEEKLY_TARGET = 1;

export interface DashboardSession {
  readonly endedAt: string;
  readonly durationSeconds: number;
  readonly setCount: number;
  readonly volumeKg: number;
  readonly workSeconds: number;
  readonly distanceMeters: number;
}

export interface DashboardTotals {
  readonly sessionCount: number;
  readonly durationSeconds: number;
  readonly setCount: number;
  readonly volumeKg: number;
  readonly workSeconds: number;
  readonly distanceMeters: number;
}

export interface DashboardDay {
  /** „2026-11-26“ */
  readonly date: string;
  readonly sessionCount: number;
  readonly durationSeconds: number;
  readonly volumeKg: number;
}

export interface DashboardStreak {
  readonly weeks: number;
  readonly currentWeekCounted: boolean;
}

export interface DashboardSummary {
  readonly today: string;
  readonly todayTotals: DashboardTotals;
  readonly week: { readonly from: string; readonly to: string; readonly totals: DashboardTotals };
  readonly days: readonly DashboardDay[];
  readonly streak: DashboardStreak;
}

export interface SummaryOptions {
  readonly now: Date;
  /** IANA-Zeitzone, z. B. „Europe/Berlin“ */
  readonly zone: string;
  readonly weekStart: number;
  readonly weeklyTarget?: number;
}

interface Sum {
  sessionCount: number;
  durationSeconds: number;
  setCount: number;
  volumeTenths: number;
  workSeconds: number;
  distanceTenths: number;
}

const DAY_MS = 86_400_000;
const formatters = new Map<string, Intl.DateTimeFormat>();

/** Kalendertag eines Zeitpunkts in der Zeitzone als Tageszahl seit 1970-01-01. */
export function localDay(at: Date | string, zone: string): number {
  let formatter = formatters.get(zone);
  if (!formatter) {
    formatter = new Intl.DateTimeFormat('en-US', {
      timeZone: zone,
      year: 'numeric',
      month: 'numeric',
      day: 'numeric',
    });
    formatters.set(zone, formatter);
  }
  const parts = formatter.formatToParts(typeof at === 'string' ? new Date(at) : at);
  const part = (type: string) => Number(parts.find((item) => item.type === type)?.value);
  return Math.round(Date.UTC(part('year'), part('month') - 1, part('day')) / DAY_MS);
}

/** ISO-Wochentag (1 = Montag) einer Tageszahl; der 1.1.1970 war ein Donnerstag. */
export function isoWeekday(day: number): number {
  return ((((day + 3) % 7) + 7) % 7) + 1;
}

/** Erster Tag der Woche, in der `day` liegt. */
export function weekStartDay(day: number, weekStart: number): number {
  return day - ((isoWeekday(day) - weekStart + 7) % 7);
}

export function dayString(day: number): string {
  return new Date(day * DAY_MS).toISOString().slice(0, 10);
}

function empty(): Sum {
  return {
    sessionCount: 0,
    durationSeconds: 0,
    setCount: 0,
    volumeTenths: 0,
    workSeconds: 0,
    distanceTenths: 0,
  };
}

function add(sum: Sum, session: DashboardSession): void {
  sum.sessionCount++;
  sum.durationSeconds += session.durationSeconds;
  sum.setCount += session.setCount;
  sum.volumeTenths += Math.round((session.volumeKg || 0) * 10);
  sum.workSeconds += session.workSeconds;
  sum.distanceTenths += Math.round((session.distanceMeters || 0) * 10);
}

function totalsOf(sum: Sum): DashboardTotals {
  return {
    sessionCount: sum.sessionCount,
    durationSeconds: sum.durationSeconds,
    setCount: sum.setCount,
    volumeKg: sum.volumeTenths / 10,
    workSeconds: sum.workSeconds,
    distanceMeters: sum.distanceTenths / 10,
  };
}

export function summarize(
  sessions: readonly DashboardSession[],
  options: SummaryOptions,
): DashboardSummary {
  const target = Math.max(1, options.weeklyTarget ?? DEFAULT_WEEKLY_TARGET);
  const today = localDay(options.now, options.zone);
  const from = weekStartDay(today, options.weekStart);
  const to = from + 6;
  const todaySum = empty();
  const weekSum = empty();
  const perDay = new Map<number, Sum>();
  const perWeek = new Map<number, number>();
  for (const session of sessions) {
    const day = localDay(session.endedAt, options.zone);
    const week = weekStartDay(day, options.weekStart);
    perWeek.set(week, (perWeek.get(week) ?? 0) + 1);
    if (day < from || day > to) continue;
    add(weekSum, session);
    let sum = perDay.get(day);
    if (!sum) perDay.set(day, (sum = empty()));
    add(sum, session);
    if (day === today) add(todaySum, session);
  }
  const days: DashboardDay[] = [];
  for (let day = from; day <= to; day++) {
    const sum = perDay.get(day) ?? empty();
    days.push({
      date: dayString(day),
      sessionCount: sum.sessionCount,
      durationSeconds: sum.durationSeconds,
      volumeKg: sum.volumeTenths / 10,
    });
  }
  const current = (perWeek.get(from) ?? 0) >= target;
  let weeks = current ? 1 : 0;
  for (let week = from - 7; (perWeek.get(week) ?? 0) >= target; week -= 7) weeks++;
  return {
    today: dayString(today),
    todayTotals: totalsOf(todaySum),
    week: { from: dayString(from), to: dayString(to), totals: totalsOf(weekSum) },
    days,
    streak: { weeks, currentWeekCounted: current },
  };
}
