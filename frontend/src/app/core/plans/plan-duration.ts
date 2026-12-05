import type { PlanExercise, SetTemplate } from './plan';
import { groupParam } from './plan-groups';

/** Startwert der Ausführungszeit je Satz in Sekunden (FR-04), wie `PlanDuration.SECONDS_PER_SET`. */
export const SECONDS_PER_SET = 45;

type DurationExercise = Pick<PlanExercise, 'sets'> &
  Partial<Pick<PlanExercise, 'groupId' | 'groupType' | 'groupParams'>>;

/**
 * Geschätzte Dauer eines Plans in Sekunden (FR-04, FA-PLAN-06): Summe aller Pausen plus Ausführungszeit je Satz.
 * Hat ein Satz eine Dauer (Halten, Ausdauer, Intervall), zählt sie statt der festen Zeit. Runden wiederholen Ausführung
 * und Pause (Intervall: Arbeits- und Pausenphase je Runde).
 *
 * Gruppen (#61, ADR 0035): AMRAP zählt das Zeitfenster, EMOM die Minuten, jeweils plus Pause nach der Gruppe.
 * Supersatz und Zirkel zählen je Runde die Ausführung von Satz Nummer „Runde“ jeder Übung (sonst des letzten; ein
 * Satzpaar links/rechts zählt als ein Satz) plus die Pause nach der Runde; Satzpausen entfallen, nur Pausenphasen von
 * Sätzen mit Runden zählen weiter.
 *
 * Muss `PlanDuration.estimate` auf dem Server entsprechen; beide prüfen `src/test/resources/plan/duration-cases.json`.
 */
export function estimatePlanDuration(
  exercises: readonly DurationExercise[],
  secondsPerSet: number = SECONDS_PER_SET,
): number {
  let total = 0;
  let i = 0;
  while (i < exercises.length) {
    const exercise = exercises[i]!;
    const group = exercise.groupId;
    if (!group) {
      for (const set of exercise.sets) {
        const work = set.durationSeconds ?? secondsPerSet;
        const rounds = set.rounds && set.rounds > 0 ? set.rounds : 1;
        total += (work + (set.restSeconds ?? 0)) * rounds;
      }
      i++;
      continue;
    }
    let end = i;
    while (end < exercises.length && exercises[end]!.groupId === group) end++;
    total += groupDuration(exercises.slice(i, end), secondsPerSet);
    i = end;
  }
  return total;
}

function groupDuration(members: readonly DurationExercise[], secondsPerSet: number): number {
  const first = members[0]!;
  const restAfter = groupParam(first.groupParams, 'restAfterSeconds');
  switch (first.groupType) {
    case 'amrap':
      return groupParam(first.groupParams, 'timeCapSeconds') + restAfter;
    case 'emom':
      return groupParam(first.groupParams, 'minutes') * 60 + restAfter;
    default: {
      const rounds = groupParam(first.groupParams, 'rounds');
      const rows = members.map((member) => setRows(member.sets));
      let sum = 0;
      for (let round = 0; round < rounds; round++) {
        for (const memberRows of rows) {
          if (memberRows.length === 0) continue;
          for (const set of memberRows[Math.min(round, memberRows.length - 1)]!)
            sum += execution(set, secondsPerSet);
        }
        sum += restAfter;
      }
      return sum;
    }
  }
}

/** Ausführung eines Satzes in der Gruppe: ohne seine Pause, außer bei Runden (Pausenphase des Intervalls). */
function execution(set: SetTemplate, secondsPerSet: number): number {
  const work = set.durationSeconds ?? secondsPerSet;
  if (set.rounds === undefined) return work;
  return (work + (set.restSeconds ?? 0)) * set.rounds;
}

/** Sätze als Zeilen: ein Paar links, rechts ist eine Zeile, sonst jeder Satz für sich (wie auf dem Server). */
function setRows(sets: readonly SetTemplate[]): SetTemplate[][] {
  const rows: SetTemplate[][] = [];
  for (let i = 0; i < sets.length; i++) {
    const set = sets[i]!;
    const next = sets[i + 1];
    if (set.side === 'left' && next?.side === 'right') {
      rows.push([set, next]);
      i++;
    } else rows.push([set]);
  }
  return rows;
}

/** Geschätzte Dauer in ganzen Minuten für Plankarten (mindestens 1, ohne Sätze 0). */
export function planMinutes(plan: { readonly exercises: readonly DurationExercise[] }): number {
  const seconds = estimatePlanDuration(plan.exercises);
  return seconds === 0 ? 0 : Math.max(1, Math.round(seconds / 60));
}
