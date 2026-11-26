import type { LibraryExercise } from '../exercises/exercise-library';
import type { PlanExercise, SetTemplate } from './plan';
import { TRACKING_SPECS, isTrackingType, isUnilateral, toRows, withSides } from './set-fields';

/** Startsätze je Erfassungsart, bis der Konfigurator (#60) sie anpasst; nur Felder, die die Art braucht. */
const STARTER_SETS: Readonly<Record<string, { count: number; set: SetTemplate }>> = {
  reps_weight: { count: 3, set: { reps: 10, restSeconds: 90 } },
  reps_bodyweight: { count: 3, set: { reps: 10, restSeconds: 90 } },
  reps_assisted: { count: 3, set: { reps: 10, restSeconds: 90 } },
  hold_time: { count: 3, set: { durationSeconds: 30, restSeconds: 60 } },
  interval: { count: 1, set: { durationSeconds: 20, rounds: 8, restSeconds: 10 } },
  endurance: { count: 1, set: { durationSeconds: 1200 } },
  weight_distance: { count: 3, set: { distanceMeters: 20, restSeconds: 90 } },
};

/**
 * Neue Planübung mit eigener UUID (E-45), der Standard-Erfassungsart der Übung und Startsätzen. Einseitige Übungen
 * (Kennzeichen der Bibliothek) beginnen mit Werten je Seite, wenn die Art das kennt (FA-TYPE-07).
 */
export function newPlanExercise(
  exercise: Pick<LibraryExercise, 'id' | 'defaultTrackingType'> &
    Partial<Pick<LibraryExercise, 'unilateral'>>,
): PlanExercise {
  const starter = STARTER_SETS[exercise.defaultTrackingType] ?? STARTER_SETS['reps_weight']!;
  const sets = Array.from({ length: starter.count }, () => ({ ...starter.set }));
  const type = exercise.defaultTrackingType;
  const sides = !!exercise.unilateral && isTrackingType(type) && TRACKING_SPECS[type].sides;
  return {
    id: crypto.randomUUID(),
    exerciseId: exercise.id,
    trackingType: exercise.defaultTrackingType,
    sets: sides ? withSides(sets, true) : sets,
  };
}

/** Kurzinfo einer Planübung: Satzzahl und Ziel, falls alle Sätze dasselbe haben, dazu die Pause. */
export interface SetSummary {
  readonly sets: number;
  /** Gleiche Wiederholungen in allen Sätzen. */
  readonly reps?: number;
  /** Gleiche Dauer in allen Sätzen (Sekunden). */
  readonly durationSeconds?: number;
  /** Gleiche Runden in allen Sätzen. */
  readonly rounds?: number;
  /** Gleiche Pause in allen Sätzen (Sekunden); fehlt bei unterschiedlichen Pausen. */
  readonly restSeconds?: number;
  /** Werte je Seite: ein Satz ist ein Paar links/rechts, die Pause steht nach der rechten Seite. */
  readonly perSide?: boolean;
}

export function summarizeSets(all: readonly SetTemplate[]): SetSummary {
  const perSide = isUnilateral(all);
  // Einseitig zählt das Paar als ein Satz: Werte der linken Seite, Pause nach der rechten
  const sets = perSide
    ? toRows(all).map((row) => ({ ...row.left, restSeconds: row.right?.restSeconds }))
    : all;
  const same = <K extends keyof SetTemplate>(key: K): SetTemplate[K] | undefined => {
    const first = sets[0]?.[key];
    return first !== undefined && sets.every((set) => set[key] === first) ? first : undefined;
  };
  return {
    sets: sets.length,
    reps: same('reps'),
    durationSeconds: same('durationSeconds'),
    rounds: same('rounds'),
    restSeconds: same('restSeconds'),
    ...(perSide ? { perSide } : {}),
  };
}

/** Verschiebt ein Element; Grenzen werden eingehalten, die Eingabe bleibt unverändert. */
export function moveItem<T>(items: readonly T[], from: number, to: number): T[] {
  const result = items.slice();
  const target = Math.max(0, Math.min(result.length - 1, to));
  if (from < 0 || from >= result.length || from === target) return result;
  const [item] = result.splice(from, 1);
  result.splice(target, 0, item!);
  return result;
}

/**
 * Kurzinfo als Text: „3 × 10 · 1:30 Pause“, „3 × 30 s“, „8 Runden · 20 s“ oder „4 Sätze“ (Schlüssel
 * `plans.edit.sets.*`). Übersetzen und Dauern formatieren übernimmt der Aufrufer.
 */
export function describeSets(
  sets: readonly SetTemplate[],
  text: (key: string, params?: Record<string, unknown>) => string,
  duration: (seconds: number) => string,
): string {
  const s = summarizeSets(sets);
  if (s.sets === 0) return text('plans.edit.sets.none');
  let main: string;
  if (s.rounds && s.rounds > 1 && s.durationSeconds !== undefined && s.sets === 1)
    main = text('plans.edit.sets.rounds', {
      rounds: s.rounds,
      duration: duration(s.durationSeconds),
    });
  else if (s.reps !== undefined)
    main = text('plans.edit.sets.reps', { sets: s.sets, reps: s.reps });
  else if (s.durationSeconds !== undefined)
    main = text('plans.edit.sets.duration', {
      sets: s.sets,
      duration: duration(s.durationSeconds),
    });
  else
    main =
      s.sets === 1
        ? text('plans.edit.sets.countOne')
        : text('plans.edit.sets.count', { sets: s.sets });
  if (s.perSide) main = `${main} ${text('plans.edit.sets.perSide')}`;
  if (!s.restSeconds) return main;
  return `${main} · ${text('plans.edit.sets.rest', { rest: duration(s.restSeconds) })}`;
}
