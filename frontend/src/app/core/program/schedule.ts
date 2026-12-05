import { dayString, localDay, weekStartDay } from '../dashboard/dashboard';

/**
 * Wochenplan und nächster fälliger Trainingstag (#106, FR-27, FA-DAY-01 bis -04), offline im Gerät. Muss
 * `ScheduleRules` auf dem Server entsprechen; beide prüfen `docs/formate/faelliger-tag-fixtures.json`.
 *
 * - Tage und Wochen gelten in der Zeitzone; eine Einheit zählt am Tag ihres Endes.
 * - Die Woche beginnt am Wochenbeginn aus den Einstellungen (1 = Montag bis 7 = Sonntag).
 * - Fällig ist der erste Trainingstag in der Reihenfolge des Programms, der in dieser Woche noch nicht erledigt ist bzw.
 *   seit dem letzten Abschluss seines Vorgängers nicht mehr. Ausgelassene Tage zählen nicht mit; Tage der Vorwoche
 *   werden nicht nachgeholt, außer die Person wählt sie selbst.
 * - Ein Training an einem anderen als dem geplanten Tag zählt als erledigt (FA-DAY-04); der geplante Tag erscheint dann
 *   als verschoben. Die Woche ist erfüllt, wenn mindestens so viele Einheiten enden, wie das Programm Tage hat.
 */

export type ScheduleState = 'planned' | 'done' | 'moved' | 'skipped' | 'unplanned';
export type OverrideKind = 'moved' | 'swapped' | 'skipped';

export interface ScheduleDay {
  readonly id: string;
  /** 1 = Montag bis 7 = Sonntag; `null` ohne festen Tag. */
  readonly weekday: number | null;
}

export interface ScheduleOverrideInput {
  readonly programDayId: string;
  /** „2026-11-23“ */
  readonly weekStart: string;
  readonly kind: OverrideKind;
  readonly newDate: string | null;
}

export interface ScheduleSession {
  readonly endedAt: string;
  readonly programDayId: string | null;
}

export interface ScheduleEntry {
  readonly dayId: string | null;
  readonly state: ScheduleState;
}

export interface ScheduleCell {
  readonly date: string;
  readonly entries: readonly ScheduleEntry[];
}

export interface ScheduleWeek {
  readonly today: string;
  readonly weekStart: string;
  /** Nächster fälliger Tag; `null`, wenn die Woche schon vollständig ist. */
  readonly dueDayId: string | null;
  readonly weekComplete: boolean;
  readonly plannedCount: number;
  readonly sessionCount: number;
  readonly fulfilled: boolean;
  readonly days: readonly ScheduleCell[];
  /** Geplanter Tag je Trainingstag nach Verschiebungen; ohne Eintrag ohne Tag oder ausgelassen. */
  readonly plannedDates: Readonly<Record<string, string>>;
}

export interface ScheduleOptions {
  readonly now: Date;
  /** IANA-Zeitzone */
  readonly zone: string;
  readonly weekStart: number;
}

/** Woche, in der `now` liegt. */
export function scheduleWeek(
  days: readonly ScheduleDay[],
  overrides: readonly ScheduleOverrideInput[],
  sessions: readonly ScheduleSession[],
  options: ScheduleOptions,
): ScheduleWeek {
  const today = localDay(options.now, options.zone);
  const from = weekStartDay(today, options.weekStart);
  const to = from + 6;
  const fromText = dayString(from);
  const order = new Set(days.map((day) => day.id));
  const weekOverrides = new Map<string, ScheduleOverrideInput>();
  for (const override of overrides)
    if (override.weekStart === fromText && order.has(override.programDayId))
      weekOverrides.set(override.programDayId, override);

  const inWeek = sessions
    .map((session) => ({ session, day: localDay(session.endedAt, options.zone) }))
    .filter((item) => item.day >= from && item.day <= to)
    .sort((a, b) => Date.parse(a.session.endedAt) - Date.parse(b.session.endedAt));

  const cells = new Map<number, ScheduleEntry[]>();
  for (let day = from; day <= to; day++) cells.set(day, []);
  const done = new Map<string, number[]>();
  const lastDone = new Map<string, number>();
  const unplanned: number[] = [];
  for (const { session, day } of inWeek) {
    const id = session.programDayId;
    if (id !== null && order.has(id)) {
      const list = done.get(id) ?? [];
      list.push(day);
      done.set(id, list);
      lastDone.set(id, Date.parse(session.endedAt));
    } else {
      unplanned.push(day);
    }
  }

  const plannedDates: Record<string, string> = {};
  const skipped = new Set<string>();
  for (const day of days) {
    const original =
      day.weekday === null ? null : from + ((((day.weekday - options.weekStart) % 7) + 7) % 7);
    const override = weekOverrides.get(day.id);
    let effective = original;
    let isSkipped = false;
    if (override) {
      if (override.kind === 'skipped') {
        isSkipped = true;
        effective = null;
      } else if (override.newDate !== null) {
        const date = Math.round(Date.parse(`${override.newDate}T00:00:00Z`) / 86_400_000);
        if (date >= from && date <= to) effective = date;
      }
    }
    if (isSkipped) skipped.add(day.id);
    else if (effective !== null) plannedDates[day.id] = dayString(effective);
    const completions = done.get(day.id) ?? [];
    if (completions.length > 0) {
      for (const date of completions) cells.get(date)!.push({ dayId: day.id, state: 'done' });
      // Erledigt an einem anderen Tag: Der geplante Tag erscheint ohne eigene Aktion als verschoben
      if (original !== null && !completions.includes(original))
        cells.get(original)!.push({ dayId: day.id, state: 'moved' });
      continue;
    }
    if (isSkipped) {
      if (original !== null) cells.get(original)!.push({ dayId: day.id, state: 'skipped' });
      continue;
    }
    if (original !== null && effective !== null && original !== effective)
      cells.get(original)!.push({ dayId: day.id, state: 'moved' });
    if (effective !== null) cells.get(effective)!.push({ dayId: day.id, state: 'planned' });
  }
  for (const date of unplanned) cells.get(date)!.push({ dayId: null, state: 'unplanned' });

  // FR-27: der erste Tag in Reihenfolge, der seit dem letzten Abschluss seines Vorgängers offen ist
  let due: string | null = null;
  let previous: number | undefined;
  let first = true;
  for (const day of days) {
    if (skipped.has(day.id)) continue;
    const own = lastDone.get(day.id);
    const open = first
      ? own === undefined
      : own === undefined || (previous !== undefined && own < previous);
    if (open) {
      due = day.id;
      break;
    }
    previous = own;
    first = false;
  }
  const planned = days.length;
  return {
    today: dayString(today),
    weekStart: fromText,
    dueDayId: due,
    weekComplete: due === null && days.length > 0,
    plannedCount: planned,
    sessionCount: inWeek.length,
    fulfilled: planned > 0 && inWeek.length >= planned,
    days: [...cells.entries()].map(([date, entries]) => ({ date: dayString(date), entries })),
    plannedDates,
  };
}

/** Wichtigster Eintrag eines Tages für die Wochenleiste: erledigt vor geplant vor verschoben vor ausgelassen. */
export function primaryEntry(cell: ScheduleCell): ScheduleEntry | null {
  const rank: Record<ScheduleState, number> = {
    done: 0,
    planned: 1,
    moved: 2,
    skipped: 3,
    unplanned: 4,
  };
  return [...cell.entries].sort((a, b) => rank[a.state] - rank[b.state])[0] ?? null;
}
