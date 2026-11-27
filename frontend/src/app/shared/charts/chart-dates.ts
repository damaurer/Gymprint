/**
 * Datumsachsen und Kalenderraster der Diagrammbausteine (#78, ADR 0051). Kalendertage sind ISO-Daten
 * („2026-11-27“) ohne Uhrzeit und werden in UTC gerechnet, damit keine Zeitzone einen Tag verschiebt
 * (Tage und Wochen hat der Server bzw. `core/statistics` schon in der Zeitzone der Person gebildet).
 */

import type { IsoWeekday } from '../ui/form/weekdays';

/** Beschriftete Stelle der waagerechten Achse. */
export interface ChartTick {
  readonly index: number;
  readonly label: string;
}

const DAY_MS = 86_400_000;

/** Kalendertag als Zeitpunkt um Mitternacht UTC. */
export function parseDay(day: string): Date {
  const [y, m, d] = day.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d));
}

/** Zeitpunkt (UTC) als Kalendertag „JJJJ-MM-TT“. */
export function formatDay(date: Date): string {
  return date.toISOString().slice(0, 10);
}

/** Verschiebt einen Kalendertag um `days` Tage. */
export function addDays(day: string, days: number): string {
  return formatDay(new Date(parseDay(day).getTime() + days * DAY_MS));
}

/** Wochentag nach ISO 8601 (1 = Montag). */
export function isoDay(day: string): IsoWeekday {
  return (((parseDay(day).getUTCDay() + 6) % 7) + 1) as IsoWeekday;
}

/** Kalenderwoche nach ISO 8601 (die Woche mit dem ersten Donnerstag des Jahres ist KW 1). */
export function isoWeek(day: string): number {
  const date = parseDay(day);
  const thursday = new Date(date.getTime() + (4 - isoDay(day)) * DAY_MS);
  const yearStart = Date.UTC(thursday.getUTCFullYear(), 0, 1);
  return Math.floor((thursday.getTime() - yearStart) / DAY_MS / 7) + 1;
}

/** Erster Tag der Woche, in der `day` liegt, bei Wochenbeginn `weekStart`. */
export function startOfWeek(day: string, weekStart: IsoWeekday = 1): string {
  return addDays(day, -((isoDay(day) - weekStart + 7) % 7));
}

/**
 * Achsenmarken für Wochenreihen: jede Woche mit ihrer Kalenderwoche („KW 46“). Der Baustein dünnt sie nach
 * verfügbarer Breite aus. `days` sind die Wochenanfänge der Reihe; die Kalenderwoche zählt nach dem Donnerstag,
 * auch wenn die Woche der Person am Sonntag beginnt.
 */
export function weekTicks(
  days: readonly string[],
  label: (week: number) => string,
): readonly ChartTick[] {
  return days.map((day, index) => ({ index, label: label(isoWeek(addDays(day, 3))) }));
}

/**
 * Achsenmarken für lange Reihen: der erste Eintrag jedes Monats („Sep“, „Okt“). `label` bekommt den Kalendertag
 * des Eintrags (z. B. für `FormatService`).
 */
export function monthTicks(
  days: readonly string[],
  label: (day: string) => string,
): readonly ChartTick[] {
  const ticks: ChartTick[] = [];
  let previous = '';
  days.forEach((day, index) => {
    const month = day.slice(0, 7);
    if (month !== previous) ticks.push({ index, label: label(day) });
    previous = month;
  });
  return ticks;
}

/**
 * Kalenderraster: Wochen von der Woche mit `from` bis zur Woche mit `to`, je sieben Tage ab `weekStart`.
 * Tage außerhalb von `from` bis `to` sind `null` (leere Felder am Rand des Monats bzw. Jahres).
 */
export function calendarWeeks(
  from: string,
  to: string,
  weekStart: IsoWeekday = 1,
): readonly (readonly (string | null)[])[] {
  if (to < from) return [];
  const weeks: (string | null)[][] = [];
  for (let start = startOfWeek(from, weekStart); start <= to; start = addDays(start, 7)) {
    weeks.push(
      Array.from({ length: 7 }, (_, i) => {
        const day = addDays(start, i);
        return day < from || day > to ? null : day;
      }),
    );
  }
  return weeks;
}

/** Letzter Tag des Monats „JJJJ-MM“. */
export function endOfMonth(month: string): string {
  const [y, m] = month.split('-').map(Number);
  return formatDay(new Date(Date.UTC(y, m, 0)));
}

/** Wochentage in Anzeigereihenfolge ab `weekStart` (Spaltenköpfe des Monatsrasters). */
export function weekdayOrder(weekStart: IsoWeekday = 1): readonly IsoWeekday[] {
  return Array.from({ length: 7 }, (_, i) => (((weekStart - 1 + i) % 7) + 1) as IsoWeekday);
}

/** Kalendertag als lokaler Zeitpunkt um Mittag, für `FormatService.date` (kein Versatz durch die Zeitzone). */
export function localDate(day: string): Date {
  const [y, m, d] = day.split('-').map(Number);
  return new Date(y, m - 1, d, 12);
}
