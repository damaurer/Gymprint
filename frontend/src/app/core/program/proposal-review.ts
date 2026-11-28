import type { LocalRecord } from '../offline/local-db';
import type { Plan } from '../plans/plan';

/**
 * Vergleich eines Planvorschlags mit dem bisherigen Stand (#108, docs/04 §5.16, Artboard `Planvorschlag`): je Tag
 * die Änderungen mit bisheriger und neuer Belastung, die unveränderten Übungen und Zähler. Reine Funktionen; die
 * Änderungen und die vorgeschlagene Version kommen aus dem Spiegel (`proposal-change`, `plan-proposal`), der bisherige
 * Stand aus den Plänen der Person. Entschieden wird auf dem Server gegen den aktuellen Stand.
 */

export type ProposalChangeKind = 'day' | 'exchange' | 'intensity' | 'remove';

/** Gründe einer Änderung (FR-15) plus `new_program` für Tage eines neuen Programms (ADR 0080). */
export const CHANGE_REASONS = [
  'stagnation',
  'equipment_unavailable',
  'new_limitation',
  'goal_change',
  'variety',
  'often_skipped',
  'user_request',
  'new_program',
] as const;

/** Gründe einer Ablehnung (Chips im Sheet `PlanAblehnen`); gleiche Liste wie `ProposalDecisions.REJECTION_REASONS`. */
export const REJECTION_REASONS = [
  'too_many_changes',
  'exercises_disliked',
  'too_hard',
  'too_easy',
  'schedule',
  'equipment',
  'other',
] as const;
export type RejectionReason = (typeof REJECTION_REASONS)[number];

export interface ProposalChangeRecord {
  readonly id: string;
  readonly proposalId: string;
  readonly position: number;
  readonly kind: ProposalChangeKind;
  readonly dayIndex: number | null;
  readonly dayLabel: string | null;
  readonly slotKey: string | null;
  readonly oldExerciseId: string | null;
  readonly newExerciseId: string | null;
  readonly reason: string;
  readonly explanation: string;
  readonly decision: 'open' | 'accepted' | 'rejected';
}

const KINDS: readonly ProposalChangeKind[] = ['day', 'exchange', 'intensity', 'remove'];

export function toProposalChange(record: LocalRecord | undefined): ProposalChangeRecord | null {
  if (!record || typeof record['proposalId'] !== 'string') return null;
  const kind = record['kind'] as ProposalChangeKind;
  if (!KINDS.includes(kind)) return null;
  const decision = record['decision'];
  return {
    id: record.id,
    proposalId: record['proposalId'],
    position: typeof record['position'] === 'number' ? record['position'] : 0,
    kind,
    dayIndex: typeof record['dayIndex'] === 'number' ? record['dayIndex'] : null,
    dayLabel: stringOrNull(record['dayLabel']),
    slotKey: stringOrNull(record['slotKey']),
    oldExerciseId: stringOrNull(record['oldExerciseId']),
    newExerciseId: stringOrNull(record['newExerciseId']),
    reason: String(record['reason'] ?? ''),
    explanation: String(record['explanation'] ?? ''),
    decision: decision === 'accepted' || decision === 'rejected' ? decision : 'open',
  };
}

/** Eine Übung der vorgeschlagenen Version. */
export interface ProposedExercise {
  readonly exerciseId: string;
  readonly slotKey: string | null;
  readonly sets: number;
  readonly reps: number | null;
  readonly restSeconds: number | null;
  readonly targetWeightKg: number | null;
  readonly previousExerciseId: string | null;
}

/** Ein Tag der vorgeschlagenen Version; `programDayId` leer = neuer Tag. */
export interface ProposedDay {
  readonly index: number;
  readonly programDayId: string | null;
  readonly planId: string | null;
  readonly label: string;
  readonly weekday: number | null;
  readonly exercises: readonly ProposedExercise[];
}

/** Tage aus `proposedVersion` (JSON des Servers); Ungültiges entfällt. */
export function proposedDays(version: unknown): ProposedDay[] {
  const days = (version as { days?: unknown } | null)?.days;
  if (!Array.isArray(days)) return [];
  return days.map((raw: Record<string, unknown>, position) => ({
    index: typeof raw['index'] === 'number' ? raw['index'] : position,
    programDayId: stringOrNull(raw['programDayId']),
    planId: stringOrNull(raw['planId']),
    label: String(raw['label'] ?? ''),
    weekday: typeof raw['weekday'] === 'number' ? raw['weekday'] : null,
    exercises: (Array.isArray(raw['exercises'])
      ? (raw['exercises'] as Record<string, unknown>[])
      : []
    )
      .filter((item) => typeof item['exerciseId'] === 'string')
      .map((item) => ({
        exerciseId: item['exerciseId'] as string,
        slotKey: stringOrNull(item['slotKey']),
        sets: typeof item['sets'] === 'number' ? item['sets'] : 1,
        reps: numberOrNull(item['reps']),
        restSeconds: numberOrNull(item['restSeconds']),
        targetWeightKg: numberOrNull(item['targetWeightKg']),
        previousExerciseId: stringOrNull(item['previousExerciseId']),
      })),
  }));
}

/** Belastung einer Übung: Sätze, Wiederholungen und Gewicht des ersten Satzes. */
export interface Load {
  readonly exerciseId: string;
  readonly sets: number;
  readonly reps: number | null;
  readonly weightKg: number | null;
}

/** Eine Änderung mit bisherigem und neuem Stand; `direction` bei angepasster Belastung. */
export interface ReviewChange {
  readonly change: ProposalChangeRecord;
  readonly before: Load | null;
  readonly after: Load | null;
  readonly direction: 'up' | 'down' | null;
}

export interface ReviewDay {
  readonly index: number;
  readonly label: string;
  readonly weekday: number | null;
  /** Tag eines neuen Programms (keine Auswahl je Änderung). */
  readonly isNew: boolean;
  /** Begründung eines neuen Tags. */
  readonly dayChange: ProposalChangeRecord | null;
  readonly changes: readonly ReviewChange[];
  /** Unveränderte bzw. bei neuen Tagen alle Übungen. */
  readonly unchanged: readonly Load[];
}

export interface ReviewCounts {
  readonly replaced: number;
  readonly adjusted: number;
  readonly removed: number;
  readonly unchanged: number;
}

export interface ProposalReview {
  readonly days: readonly ReviewDay[];
  readonly counts: ReviewCounts;
  /** Änderungen mit Auswahl „Übernehmen“/„Behalten“ in Reihenfolge der Tage. */
  readonly choices: readonly ProposalChangeRecord[];
}

/**
 * Vergleich je Tag. `planOf` liefert den bisherigen Plan eines Programmtags (aus `PlanService`); fehlt er, steht die
 * Änderung trotzdem da, nur ohne bisherige Sätze.
 */
export function proposalReview(
  days: readonly ProposedDay[],
  changes: readonly ProposalChangeRecord[],
  planOf: (planId: string) => Plan | undefined,
): ProposalReview {
  const result: ReviewDay[] = [];
  const choices: ProposalChangeRecord[] = [];
  let replaced = 0;
  let adjusted = 0;
  let removed = 0;
  let unchangedCount = 0;
  const sorted = [...changes].sort((a, b) => a.position - b.position);
  for (const day of days) {
    const own = sorted.filter((change) => change.dayIndex === day.index);
    if (!day.programDayId) {
      result.push({
        index: day.index,
        label: day.label,
        weekday: day.weekday,
        isNew: true,
        dayChange: own.find((change) => change.kind === 'day') ?? null,
        changes: [],
        unchanged: day.exercises.map(proposedLoad),
      });
      continue;
    }
    const plan = day.planId ? planOf(day.planId) : undefined;
    const current = plan?.exercises ?? [];
    const touched = new Set<string>();
    const used = new Set<number>();
    const reviewed: ReviewChange[] = [];
    for (const change of own) {
      if (change.kind === 'day') continue;
      const before = currentLoad(current, change.oldExerciseId);
      if (change.oldExerciseId) touched.add(change.oldExerciseId);
      let after: Load | null = null;
      if (change.kind !== 'remove') {
        const index = matching(day.exercises, used, change.oldExerciseId, change.slotKey);
        if (index >= 0) {
          used.add(index);
          after = proposedLoad(day.exercises[index]);
        }
      }
      if (change.kind === 'exchange') replaced++;
      else if (change.kind === 'intensity') adjusted++;
      else removed++;
      reviewed.push({ change, before, after, direction: direction(before, after) });
      choices.push(change);
    }
    const unchanged = current
      .filter((exercise) => !touched.has(exercise.exerciseId))
      .map((exercise) => planLoad(exercise));
    unchangedCount += unchanged.length;
    result.push({
      index: day.index,
      label: day.label,
      weekday: day.weekday,
      isNew: false,
      dayChange: null,
      changes: reviewed,
      unchanged,
    });
  }
  return {
    days: result,
    counts: { replaced, adjusted, removed, unchanged: unchangedCount },
    choices,
  };
}

/** Tage bis zum Ablauf, aufgerundet; 0 = heute letzter Tag oder abgelaufen. */
export function daysLeft(validUntil: string | null, now: number): number | null {
  if (!validUntil) return null;
  const end = Date.parse(validUntil);
  if (Number.isNaN(end)) return null;
  return Math.max(0, Math.ceil((end - now) / 86_400_000));
}

/** Zahl der übernommenen Änderungen bei der Auswahl `kept` („Behalten“). */
export function acceptedCount(
  choices: readonly ProposalChangeRecord[],
  kept: ReadonlySet<string>,
): number {
  return choices.filter((change) => !kept.has(change.id)).length;
}

function matching(
  exercises: readonly ProposedExercise[],
  used: ReadonlySet<number>,
  previous: string | null,
  slotKey: string | null,
): number {
  if (!previous) return -1;
  const free = exercises
    .map((exercise, index) => ({ exercise, index }))
    .filter(({ exercise, index }) => !used.has(index) && exercise.previousExerciseId === previous);
  const bySlot = free.find(({ exercise }) => slotKey !== null && exercise.slotKey === slotKey);
  return (bySlot ?? free[0])?.index ?? -1;
}

function currentLoad(exercises: Plan['exercises'], exerciseId: string | null): Load | null {
  if (!exerciseId) return null;
  const found = exercises.find((exercise) => exercise.exerciseId === exerciseId);
  return found ? planLoad(found) : { exerciseId, sets: 0, reps: null, weightKg: null };
}

function planLoad(exercise: Plan['exercises'][number]): Load {
  const first = exercise.sets[0];
  return {
    exerciseId: exercise.exerciseId,
    sets: exercise.sets.length,
    reps: first?.reps ?? null,
    weightKg: first?.weightKg ?? null,
  };
}

function proposedLoad(exercise: ProposedExercise): Load {
  return {
    exerciseId: exercise.exerciseId,
    sets: exercise.sets,
    reps: exercise.reps,
    weightKg: exercise.targetWeightKg,
  };
}

/** Pfeil bei angepasster Belastung: Gewicht zuerst, sonst Sätze × Wiederholungen. */
function direction(before: Load | null, after: Load | null): 'up' | 'down' | null {
  if (!before || !after || before.exerciseId !== after.exerciseId) return null;
  if (before.weightKg !== null && after.weightKg !== null && before.weightKg !== after.weightKg)
    return after.weightKg > before.weightKg ? 'up' : 'down';
  const volume = (load: Load): number => load.sets * (load.reps ?? 1);
  if (volume(after) === volume(before)) return null;
  return volume(after) > volume(before) ? 'up' : 'down';
}

function stringOrNull(value: unknown): string | null {
  return typeof value === 'string' && value.length > 0 ? value : null;
}

function numberOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}
