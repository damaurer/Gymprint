import { derivedId } from '../exercises/exercise-settings';
import type { LocalRecord } from '../offline/local-db';
import type { Plan, PlanExercise } from '../plans/plan';
import type { OverrideKind, ScheduleDay, ScheduleOverrideInput, ScheduleSession } from './schedule';
import { type ProposedDay, proposedDays } from './proposal-review';

/** Namen wie die SyncHandler im Modul `program` (#106, ADR 0079). */
export const PROGRAM_ENTITY = 'training-program';
export const PROGRAM_VERSION_ENTITY = 'program-version';
export const PROGRAM_DAY_ENTITY = 'program-day';
export const SCHEDULE_OVERRIDE_ENTITY = 'schedule-override';
export const PROGRAM_SETTINGS_ENTITY = 'program-settings';
export const TODAY_WORKOUT_ENTITY = 'today-workout';

export interface TrainingProgram {
  readonly id: string;
  readonly name: string;
  readonly status: 'active' | 'ended';
  readonly activeVersionId: string | null;
}

export interface ProgramVersion {
  readonly id: string;
  readonly programId: string;
  readonly number: number;
  /** „2026-10-20“ */
  readonly validFrom: string;
  readonly explanation: string | null;
  readonly split: string | null;
  readonly durationWeeks: number | null;
  readonly endedAt: string | null;
  /** Herkunft (#110): `agent` (aus einem Vorschlag), `manual` oder `reverted` (Rückkehr zu einer früheren Version). */
  readonly origin: VersionOrigin;
  /** Vorschlag, aus dem die Version entstand (Änderungskarten im Verlauf). */
  readonly proposalId: string | null;
  /** Bei einer Rückkehr die Zielversion. */
  readonly revertedFromId: string | null;
  readonly revertReport: RevertReport | null;
  /** Inhalt gespeichert: Rückkehr möglich (Versionen vor #110 nicht). */
  readonly restorable: boolean;
  /** Tage zum Beginn der Version mit Übung und Satzzahl. */
  readonly days: readonly VersionDay[];
}

export type VersionOrigin = 'agent' | 'manual' | 'reverted';

export interface VersionDay {
  readonly label: string;
  readonly weekday: number | null;
  readonly exercises: readonly { readonly exerciseId: string; readonly sets: number }[];
}

/** Eigene Änderung, die bei einer Rückkehr nicht mehr passte (FA-PROG-19). */
export interface RevertNotApplied {
  readonly field: string;
  readonly exerciseId: string | null;
  readonly dayLabel: string | null;
  readonly reason: 'day_missing' | 'exercise_missing' | 'exercise_unavailable';
}

/** Bericht einer Rückkehr; schreibt nur der Server. */
export interface RevertReport {
  readonly targetNumber: number;
  readonly applied: number;
  readonly changedExercises: number;
  readonly notApplied: readonly RevertNotApplied[];
}

export interface ProgramDay {
  readonly id: string;
  readonly versionId: string;
  readonly planId: string | null;
  readonly label: string;
  /** 1 = Montag bis 7 = Sonntag; `null` ohne festen Tag. */
  readonly weekday: number | null;
  readonly position: number;
}

export interface ScheduleOverride extends ScheduleOverrideInput {
  readonly id: string;
}

export interface ProgramSettings {
  readonly id: string;
  readonly autoUpdate: boolean;
  /** Begründung der letzten nächtlichen Entscheidung (#109); leer ohne Modellaufruf. */
  readonly lastDecision: string | null;
  /** `proposal`, `none` (kein Anlass) oder `no_signal` (keine Auffälligkeiten). */
  readonly lastDecisionOutcome: 'proposal' | 'none' | 'no_signal' | null;
  readonly lastDecisionSignals: readonly string[];
  readonly lastDecisionAt: string | null;
  /** Manuelle Anforderungen am Tag `manualTriggersOn` (Zeitzone der Person, FR-32). */
  readonly manualTriggers: number;
  readonly manualTriggersOn: string | null;
  /** Gym des Programms (FR-23); leer = ohne Gym. */
  readonly gymId: string | null;
  /** Höchstzahl je Tag aus der Administration (#110); fehlt bei älteren Ständen. */
  readonly manualLimit?: number | null;
}

/** Standard der Höchstzahl manueller Anforderungen je Tag (FR-32, `ProgramProposalService.MANUAL_LIMIT`). */
export const MANUAL_LIMIT = 10;

/** Höchstzahl je Tag: aus der Administration, sonst der Standard. */
export function manualLimit(settings: ProgramSettings | null): number {
  return settings?.manualLimit ?? MANUAL_LIMIT;
}

/** Noch mögliche Anforderungen heute (`today` als `YYYY-MM-DD` in der Zeitzone der Person). */
export function manualTriggersLeft(settings: ProgramSettings | null, today: string): number {
  const limit = manualLimit(settings);
  if (!settings || settings.manualTriggersOn !== today) return limit;
  return Math.max(0, limit - settings.manualTriggers);
}

export interface TodayWorkoutItem {
  readonly planExerciseId: string;
  readonly exerciseId: string;
  readonly sets: number;
  readonly restSeconds: number | null;
}

/** Kürzere Variante nur für heute (`adapt_today_workout`); Plan und Programm bleiben unverändert. */
export interface TodayWorkout {
  readonly id: string;
  readonly planId: string;
  readonly programDayId: string | null;
  readonly date: string;
  readonly budgetMinutes: number;
  readonly estimatedDurationSeconds: number;
  readonly exercises: readonly TodayWorkoutItem[];
}

export function toProgram(record: LocalRecord | undefined): TrainingProgram | null {
  if (!record) return null;
  return {
    id: record.id,
    name: String(record['name'] ?? ''),
    status: record['status'] === 'ended' ? 'ended' : 'active',
    activeVersionId: (record['activeVersionId'] as string | null | undefined) ?? null,
  };
}

export function toVersion(record: LocalRecord | undefined): ProgramVersion | null {
  if (!record) return null;
  return {
    id: record.id,
    programId: String(record['programId'] ?? ''),
    number: Number(record['number'] ?? 1),
    validFrom: String(record['validFrom'] ?? ''),
    explanation: (record['explanation'] as string | null | undefined) ?? null,
    split: (record['split'] as string | null | undefined) ?? null,
    durationWeeks: (record['durationWeeks'] as number | null | undefined) ?? null,
    endedAt: (record['endedAt'] as string | null | undefined) ?? null,
    origin:
      record['origin'] === 'manual' || record['origin'] === 'reverted' ? record['origin'] : 'agent',
    proposalId: typeof record['proposalId'] === 'string' ? record['proposalId'] : null,
    revertedFromId: typeof record['revertedFromId'] === 'string' ? record['revertedFromId'] : null,
    revertReport: toRevertReport(record['revertReport']),
    restorable: record['restorable'] === true,
    days: Array.isArray(record['days'])
      ? (record['days'] as Record<string, unknown>[]).map((day) => ({
          label: String(day['label'] ?? ''),
          weekday: typeof day['weekday'] === 'number' ? day['weekday'] : null,
          exercises: Array.isArray(day['exercises'])
            ? (day['exercises'] as Record<string, unknown>[])
                .filter((item) => typeof item['exerciseId'] === 'string')
                .map((item) => ({
                  exerciseId: item['exerciseId'] as string,
                  sets: typeof item['sets'] === 'number' ? item['sets'] : 0,
                }))
            : [],
        }))
      : [],
  };
}

const NOT_APPLIED_REASONS: readonly RevertNotApplied['reason'][] = [
  'day_missing',
  'exercise_missing',
  'exercise_unavailable',
];

function toRevertReport(value: unknown): RevertReport | null {
  if (!value || typeof value !== 'object') return null;
  const report = value as Record<string, unknown>;
  const list = Array.isArray(report['notApplied'])
    ? (report['notApplied'] as Record<string, unknown>[])
    : [];
  return {
    targetNumber: typeof report['targetNumber'] === 'number' ? report['targetNumber'] : 0,
    applied: typeof report['applied'] === 'number' ? report['applied'] : 0,
    changedExercises:
      typeof report['changedExercises'] === 'number' ? report['changedExercises'] : 0,
    notApplied: list
      .filter((item) => NOT_APPLIED_REASONS.includes(item['reason'] as RevertNotApplied['reason']))
      .map((item) => ({
        field: String(item['field'] ?? ''),
        exerciseId: typeof item['exerciseId'] === 'string' ? item['exerciseId'] : null,
        dayLabel: typeof item['dayLabel'] === 'string' ? item['dayLabel'] : null,
        reason: item['reason'] as RevertNotApplied['reason'],
      })),
  };
}

/** Ein Eintrag im Versionsverlauf (#110, FA-PROG-18): gültig von bis, Herkunft, Anlass. */
export interface VersionHistoryEntry {
  readonly version: ProgramVersion;
  readonly active: boolean;
  /** Letzter Tag der Gültigkeit (`YYYY-MM-DD`, UTC-Datum des Endes); leer für die aktive. */
  readonly validTo: string | null;
  /** Anlass des Vorschlags (`trigger`), aus dem die Version entstand. */
  readonly trigger: string | null;
  /** Anlass im Detail (`triggerRule`), z. B. `stagnation`. */
  readonly triggerRule: string | null;
  /** Bei einer Rückkehr: Nummer der Zielversion. */
  readonly revertedToNumber: number | null;
}

/** Vorschlag für den Verlauf: nur Auslöser und Anlass. */
export interface VersionProposalInfo {
  readonly id: string;
  readonly trigger: string;
  readonly triggerRule?: string | null;
}

/**
 * Verlauf aller Versionen eines Programms, neueste zuerst (#110). Angenommene Versionen bleiben mit Erklärung und
 * Änderungen einsehbar, auch offline (Spiegel `program-version`, `plan-proposal`, `proposal-change`).
 */
export function versionHistory(
  versions: readonly ProgramVersion[],
  program: TrainingProgram | null,
  proposals: readonly VersionProposalInfo[],
): VersionHistoryEntry[] {
  if (!program) return [];
  const numbers = new Map(versions.map((v) => [v.id, v.number]));
  const byId = new Map(proposals.map((p) => [p.id, p]));
  return versions
    .filter((v) => v.programId === program.id)
    .sort((a, b) => b.number - a.number)
    .map((version) => {
      const proposal = version.proposalId ? (byId.get(version.proposalId) ?? null) : null;
      return {
        version,
        active: version.id === program.activeVersionId,
        validTo: version.endedAt ? version.endedAt.slice(0, 10) : null,
        trigger: proposal?.trigger ?? null,
        triggerRule: proposal?.triggerRule ?? null,
        revertedToNumber: version.revertedFromId
          ? (numbers.get(version.revertedFromId) ?? version.revertReport?.targetNumber ?? null)
          : null,
      };
    });
}

export function toDay(record: LocalRecord): ProgramDay {
  const weekday = record['weekday'];
  return {
    id: record.id,
    versionId: String(record['versionId'] ?? ''),
    planId: (record['planId'] as string | null | undefined) ?? null,
    label: String(record['label'] ?? ''),
    weekday: typeof weekday === 'number' && weekday >= 1 && weekday <= 7 ? weekday : null,
    position: Number(record['position'] ?? 0),
  };
}

export function toOverride(record: LocalRecord): ScheduleOverride | null {
  const kind = record['kind'];
  if (kind !== 'moved' && kind !== 'swapped' && kind !== 'skipped') return null;
  if (typeof record['programDayId'] !== 'string' || typeof record['weekStart'] !== 'string')
    return null;
  return {
    id: record.id,
    programDayId: record['programDayId'],
    weekStart: record['weekStart'],
    kind,
    newDate: typeof record['newDate'] === 'string' ? record['newDate'] : null,
  };
}

export function toSettings(record: LocalRecord | undefined): ProgramSettings | null {
  if (!record) return null;
  return {
    id: record.id,
    autoUpdate: record['autoUpdate'] === true,
    lastDecision: (record['lastDecision'] as string | null | undefined) ?? null,
    lastDecisionOutcome: decisionOutcome(record['lastDecisionOutcome']),
    lastDecisionSignals:
      typeof record['lastDecisionSignals'] === 'string' && record['lastDecisionSignals']
        ? record['lastDecisionSignals'].split(',')
        : [],
    lastDecisionAt: (record['lastDecisionAt'] as string | null | undefined) ?? null,
    manualTriggers: typeof record['manualTriggers'] === 'number' ? record['manualTriggers'] : 0,
    manualTriggersOn:
      typeof record['manualTriggersOn'] === 'string' ? record['manualTriggersOn'] : null,
    gymId: typeof record['gymId'] === 'string' ? record['gymId'] : null,
    manualLimit:
      typeof record['manualLimit'] === 'number' && record['manualLimit'] > 0
        ? record['manualLimit']
        : null,
  };
}

function decisionOutcome(value: unknown): ProgramSettings['lastDecisionOutcome'] {
  return value === 'proposal' || value === 'none' || value === 'no_signal' ? value : null;
}

export function toTodayWorkout(record: LocalRecord | undefined): TodayWorkout | null {
  if (!record || typeof record['planId'] !== 'string' || typeof record['date'] !== 'string')
    return null;
  return {
    id: record.id,
    planId: record['planId'],
    programDayId: (record['programDayId'] as string | null | undefined) ?? null,
    date: record['date'],
    budgetMinutes: Number(record['budgetMinutes'] ?? 0),
    estimatedDurationSeconds: Number(record['estimatedDurationSeconds'] ?? 0),
    exercises: ((record['exercises'] as TodayWorkoutItem[] | undefined) ?? []).slice(),
  };
}

/** Abgeleitete ID einer Änderung nur für eine Woche, gleich `ProgramIds.scheduleOverride` auf dem Server. */
export function scheduleOverrideId(
  profileId: string,
  programDayId: string,
  weekStart: string,
): Promise<string> {
  return derivedId(`gymprint/schedule-override/${profileId}/${programDayId}/${weekStart}`);
}

/** Tage der Version in Reihenfolge des Programms. */
export function daysOf(days: readonly ProgramDay[], versionId: string | null): ProgramDay[] {
  return days
    .filter((day) => day.versionId === versionId)
    .sort((a, b) => a.position - b.position || a.id.localeCompare(b.id));
}

/** Eingaben für `scheduleWeek` aus den lokalen Datensätzen. */
export function scheduleInputs(
  days: readonly ProgramDay[],
  overrides: readonly ScheduleOverride[],
  sessions: readonly LocalRecord[],
): {
  days: ScheduleDay[];
  overrides: ScheduleOverrideInput[];
  sessions: ScheduleSession[];
} {
  return {
    days: days.map((day) => ({ id: day.id, weekday: day.weekday })),
    overrides: [...overrides],
    sessions: sessions
      .filter((record) => typeof record['endedAt'] === 'string')
      .map((record) => ({
        endedAt: String(record['endedAt']),
        programDayId:
          typeof record['programDayId'] === 'string' ? (record['programDayId'] as string) : null,
      })),
  };
}

/**
 * Änderung nur für die Woche (FA-DAY-03): Ziel `target` ist ein Tag der Woche. Liegt dort schon ein anderer
 * Trainingstag, tauschen beide (`swapped`); sonst wird verschoben (`moved`). Zurück auf den geplanten Tag hebt die
 * Änderung auf (`null`).
 */
export interface WeekMove {
  readonly dayId: string;
  readonly kind: OverrideKind;
  readonly newDate: string | null;
}

export function planWeekMove(
  dayId: string,
  target: string,
  originalDate: string | null,
  plannedDates: Readonly<Record<string, string>>,
): { own: WeekMove | null; other: WeekMove | null; otherId: string | null } {
  const occupant = Object.entries(plannedDates).find(
    ([id, date]) => id !== dayId && date === target,
  )?.[0];
  const ownDate = plannedDates[dayId] ?? originalDate;
  const own: WeekMove | null =
    target === originalDate
      ? null
      : { dayId, kind: occupant ? 'swapped' : 'moved', newDate: target };
  if (!occupant) return { own, other: null, otherId: null };
  return {
    own,
    other: ownDate ? { dayId: occupant, kind: 'swapped', newDate: ownDate } : null,
    otherId: occupant,
  };
}

/** Datum des Wochentags `weekday` in der Woche ab `weekStart` (beide „2026-11-23“ bzw. 1 bis 7). */
export function dateInWeek(weekStart: string, weekday: number, firstWeekday: number): string {
  const offset = (((weekday - firstWeekday) % 7) + 7) % 7;
  const day = new Date(`${weekStart}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() + offset);
  return day.toISOString().slice(0, 10);
}

/** Wochentag 1 bis 7 (Montag = 1) eines Datums „2026-11-24“. */
export function weekdayOf(date: string): number {
  const day = new Date(`${date}T00:00:00Z`).getUTCDay();
  return day === 0 ? 7 : day;
}

/**
 * Plan in der Fassung nur für heute: Übungen in der Reihenfolge der Variante, Sätze gekürzt, längere Pausen auf die
 * gekürzte Pause. Übungen, die der Plan nicht mehr hat, fallen weg; der gespeicherte Plan bleibt unverändert.
 */
export function applyTodayVariant(plan: Plan, variant: TodayWorkout): Plan {
  const byId = new Map(plan.exercises.map((exercise) => [exercise.id, exercise]));
  const exercises: PlanExercise[] = [];
  for (const item of variant.exercises) {
    const exercise = byId.get(item.planExerciseId);
    if (!exercise) continue;
    const sets = exercise.sets
      .slice(0, Math.max(1, item.sets))
      .map((set) =>
        item.restSeconds !== null && (set.restSeconds ?? 0) > item.restSeconds
          ? { ...set, restSeconds: item.restSeconds }
          : set,
      );
    exercises.push({ ...exercise, sets });
  }
  return exercises.length === 0 ? plan : { ...plan, exercises };
}

// --- Programmvorschläge (#107, ADR 0080) -----------------------------------------------------------------------------

export const PLAN_PROPOSAL_ENTITY = 'plan-proposal';
export const PROPOSAL_CHANGE_ENTITY = 'proposal-change';

export type ProposalStatus =
  | 'generating'
  | 'open'
  | 'superseded'
  | 'failed'
  | 'accepted'
  | 'rejected'
  | 'partially_accepted'
  | 'expired';

/** Tag der vorgeschlagenen Version: Bezeichnung, Wochentag und Zahl der Übungen. */
export interface ProposalDay {
  readonly label: string;
  readonly weekday: number | null;
  readonly exerciseCount: number;
}

/** Programmvorschlag aus dem Spiegel; schreibt nur der Server. */
export interface PlanProposal {
  readonly id: string;
  readonly status: ProposalStatus;
  readonly trigger: string;
  /** Anlass im Detail, z. B. `stagnation` (#109). */
  readonly triggerRule?: string | null;
  readonly kind: 'new' | 'intensity' | 'rebuild';
  readonly gymId: string | null;
  readonly validUntil: string | null;
  readonly explanation: string | null;
  readonly failureReason: string | null;
  readonly startedAt: string;
  readonly name: string | null;
  readonly gymChecked: boolean;
  readonly days: readonly ProposalDay[];
  /** Vorgeschlagene Version je Tag mit Übungen (#108, Vergleich auf `Planvorschlag`). */
  readonly proposedDays: readonly ProposedDay[];
}

const PROPOSAL_STATUSES: readonly ProposalStatus[] = [
  'generating',
  'open',
  'superseded',
  'failed',
  'accepted',
  'rejected',
  'partially_accepted',
  'expired',
];

export function toProposal(record: LocalRecord | undefined): PlanProposal | null {
  if (!record || typeof record['startedAt'] !== 'string') return null;
  const status = record['status'] as ProposalStatus;
  if (!PROPOSAL_STATUSES.includes(status)) return null;
  const kind =
    record['kind'] === 'intensity' || record['kind'] === 'rebuild' ? record['kind'] : 'new';
  const version = (record['proposedVersion'] ?? {}) as Record<string, unknown>;
  const rawDays = Array.isArray(version['days'])
    ? (version['days'] as Record<string, unknown>[])
    : [];
  return {
    id: record.id,
    status,
    trigger: String(record['trigger'] ?? ''),
    triggerRule: typeof record['triggerRule'] === 'string' ? record['triggerRule'] : null,
    kind,
    gymId: (record['gymId'] as string | null | undefined) ?? null,
    validUntil: (record['validUntil'] as string | null | undefined) ?? null,
    explanation: (record['explanation'] as string | null | undefined) ?? null,
    failureReason: (record['failureReason'] as string | null | undefined) ?? null,
    startedAt: record['startedAt'],
    name: typeof version['name'] === 'string' ? version['name'] : null,
    gymChecked: version['gymChecked'] === true,
    proposedDays: proposedDays(version),
    days: rawDays.map((day) => ({
      label: String(day['label'] ?? ''),
      weekday: typeof day['weekday'] === 'number' ? day['weekday'] : null,
      exerciseCount: Array.isArray(day['exercises']) ? day['exercises'].length : 0,
    })),
  };
}

/**
 * Vorschlag für die Anzeige: ein laufender zuerst, sonst ein offener, der noch gilt, sonst der zuletzt begonnene,
 * wenn er fehlgeschlagen ist (dann mit „Erneut versuchen“). Erledigte (angenommen, abgelehnt, ersetzt) zeigen nichts.
 */
export function currentProposal(
  proposals: readonly PlanProposal[],
  now: number,
): PlanProposal | null {
  const generating = proposals.find((p) => p.status === 'generating');
  if (generating) return generating;
  const open = proposals.find(
    (p) => p.status === 'open' && (p.validUntil === null || Date.parse(p.validUntil) > now),
  );
  if (open) return open;
  const latest = [...proposals].sort((a, b) => b.startedAt.localeCompare(a.startedAt))[0];
  return latest?.status === 'failed' ? latest : null;
}

/** Gym für den Vorschlag; `source` `fixed`, `provider` oder `home` (FR-23). */
export interface ProposalGymOption {
  readonly gymId: string;
  readonly name: string;
  readonly city: string | null;
  readonly source: 'fixed' | 'provider' | 'home';
}

export interface ProposalGyms {
  readonly options: readonly ProposalGymOption[];
  readonly defaultGymId: string | null;
}

/** FA-GYM-29: so viele der letzten Einheiten … */
export const OTHER_GYM_WINDOW = 4;
/** … in demselben anderen Gym gelten als „trainiert regelmäßig woanders“. */
export const OTHER_GYM_MIN = 3;

/**
 * Gym, in dem die Person zuletzt regelmäßig trainiert, wenn es nicht das Gym des Programms ist (FA-GYM-29, #109): drei
 * der letzten vier Einheiten im selben anderen Gym. `null` sonst (auch bei weniger als vier Einheiten).
 */
export function regularOtherGym(
  sessions: readonly { readonly gymId: string | null; readonly endedAt: string | null }[],
  programGymId: string | null,
): string | null {
  const recent = sessions
    .filter((s) => typeof s.endedAt === 'string' && s.endedAt !== '')
    .slice()
    .sort((a, b) => Date.parse(b.endedAt!) - Date.parse(a.endedAt!))
    .slice(0, OTHER_GYM_WINDOW);
  if (recent.length < OTHER_GYM_WINDOW) return null;
  const counts = new Map<string, number>();
  for (const session of recent)
    if (session.gymId) counts.set(session.gymId, (counts.get(session.gymId) ?? 0) + 1);
  for (const [gymId, count] of counts)
    if (count >= OTHER_GYM_MIN && gymId !== programGymId) return gymId;
  return null;
}
