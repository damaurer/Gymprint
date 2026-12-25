import type { LibraryExercise } from '../exercises/exercise-library';
import { normalizeKg } from '../format/weight';
import { PLAN_LIMITS, type PlanDraft, type PlanExercise, type SetTemplate } from '../plans/plan';
import { newPlanExercise } from '../plans/plan-exercise';
import {
  TRACKING_SPECS,
  type TrackingType,
  isTrackingType,
  shapeSet,
  withSides,
} from '../plans/set-fields';

/**
 * Regeln für „Trainingsplan vom Foto“ (ADR 0122): Antwort des Servers (`PlanPhotoService.Result`), Auswahl je Übung
 * und daraus der Entwurf eines Plans. Ohne Kamera, Speicher oder Server, damit Sheet und Tests dieselben Regeln nutzen.
 */

/** Lange Kante des Bildes, das an den Server geht; mehr als bei Geräten, damit Schrift lesbar bleibt. */
export const PLAN_PHOTO_MAX_EDGE = 1568;

export type PlanPhotoMatch = 'same' | 'similar' | 'none';

/** Übung der Bibliothek oder eigene Übung, wie `PlanPhotoService.ExerciseRef`. */
export interface PlanPhotoExerciseRef {
  readonly id: string;
  readonly nameDe: string | null;
  readonly nameEn: string | null;
}

/** Satz wie `PlanPhotoService.SetDto`; Gewicht in kg. */
export interface PlanPhotoSet {
  readonly reps: number | null;
  readonly weightKg: number | null;
  readonly durationSeconds: number | null;
  readonly distanceMeters: number | null;
}

export interface PlanPhotoExercise {
  /** Wie auf dem Foto geschrieben. */
  readonly text: string;
  readonly sets: readonly PlanPhotoSet[];
  readonly restSeconds: number | null;
  readonly match: PlanPhotoMatch;
  readonly exercise: PlanPhotoExerciseRef | null;
  readonly alternatives: readonly PlanPhotoExerciseRef[];
}

export interface PlanPhotoPlan {
  readonly name: string | null;
  readonly exercises: readonly PlanPhotoExercise[];
}

export interface PlanPhotoResult {
  readonly plans: readonly PlanPhotoPlan[];
}

/** Eine Übung in der Vorschau: Zuordnung der Person (anfangs der Vorschlag des Servers), `null` = nicht übernehmen. */
export interface PlanPhotoRow {
  readonly key: string;
  readonly source: PlanPhotoExercise;
  readonly exerciseId: string | null;
  /** Von Hand gewählt: dann zählt die Zuordnung als geprüft. */
  readonly chosen: boolean;
}

/** Ein Plan in der Vorschau. */
export interface PlanPhotoView {
  readonly key: string;
  readonly name: string;
  readonly adopt: boolean;
  readonly rows: readonly PlanPhotoRow[];
}

/**
 * Anfangszustand der Vorschau: je Plan der Name vom Foto (sonst `fallbackName` mit Nummer bei mehreren), alle Pläne
 * zum Übernehmen markiert, je Übung der Vorschlag des Servers. Ähnliche Treffer stehen schon drin, die Vorschau
 * markiert sie zum Prüfen; ohne Treffer bleibt die Übung leer.
 */
export function planPhotoViews(
  result: PlanPhotoResult,
  fallbackName: (number: number | null) => string,
): PlanPhotoView[] {
  const many = result.plans.length > 1;
  return result.plans.map((plan, index) => ({
    key: `p${index}`,
    name: (plan.name?.trim() || fallbackName(many ? index + 1 : null)).slice(0, PLAN_LIMITS.name),
    adopt: true,
    rows: plan.exercises.map((exercise, row) => ({
      key: `p${index}-${row}`,
      source: exercise,
      exerciseId: exercise.exercise?.id ?? null,
      chosen: false,
    })),
  }));
}

/** Muss die Person diese Zuordnung prüfen: nur ähnlich und noch nicht selbst gewählt. */
export function needsReview(row: PlanPhotoRow): boolean {
  return row.exerciseId !== null && !row.chosen && row.source.match === 'similar';
}

/** Übungen, die übernommen werden (mit Zuordnung, höchstens {@link PLAN_LIMITS.exercises}). */
export function adoptedRows(view: PlanPhotoView): PlanPhotoRow[] {
  return view.rows.filter((row) => row.exerciseId !== null).slice(0, PLAN_LIMITS.exercises);
}

/** Kann übernommen werden: mindestens ein markierter Plan mit Name und mindestens einer zugeordneten Übung. */
export function canAdopt(views: readonly PlanPhotoView[]): boolean {
  const marked = views.filter((view) => view.adopt);
  return (
    marked.length > 0 &&
    marked.every((view) => view.name.trim().length > 0 && adoptedRows(view).length > 0)
  );
}

/**
 * Erfassungsart für die Werte vom Foto: Standard der Übung; stehen auf dem Foto nur Zeiten bzw. Strecken, eine Art der
 * Übung, die sie kennt (Halten, Ausdauer, Gewicht und Strecke).
 */
export function photoTrackingType(
  exercise: Pick<LibraryExercise, 'defaultTrackingType' | 'trackingTypes'>,
  sets: readonly PlanPhotoSet[],
): string {
  const known = [exercise.defaultTrackingType, ...exercise.trackingTypes].filter(isTrackingType);
  const fits = (type: TrackingType) => {
    const fields = TRACKING_SPECS[type].fields;
    return sets.every(
      (set) =>
        (set.reps === null || fields.includes('reps')) &&
        (set.durationSeconds === null || fields.includes('durationSeconds')) &&
        (set.distanceMeters === null || fields.includes('distanceMeters')),
    );
  };
  return known.find(fits) ?? exercise.defaultTrackingType;
}

/**
 * Planübung aus einer Zeile: ohne Sätze vom Foto die Startsätze der Übung, sonst die Sätze vom Foto in der passenden
 * Erfassungsart (fehlende Pflichtwerte setzt `shapeSet`, die Pause vom Foto gilt für jeden Satz). Einseitige Übungen
 * bekommen Werte je Seite wie beim Hinzufügen von Hand.
 */
export function photoPlanExercise(
  exercise: Pick<LibraryExercise, 'id' | 'defaultTrackingType' | 'trackingTypes' | 'unilateral'>,
  source: PlanPhotoExercise,
): PlanExercise {
  if (source.sets.length === 0) {
    const started = newPlanExercise(exercise);
    if (source.restSeconds === null) return started;
    return {
      ...started,
      sets: started.sets.map((set) =>
        'restSeconds' in set ? { ...set, restSeconds: source.restSeconds! } : set,
      ),
    };
  }
  const type = photoTrackingType(exercise, source.sets);
  const sets: SetTemplate[] = source.sets.slice(0, PLAN_LIMITS.sets).map((set) => {
    const raw: SetTemplate = {
      ...(set.reps !== null ? { reps: set.reps } : {}),
      ...(set.weightKg !== null ? { weightKg: normalizeKg(set.weightKg) } : {}),
      ...(set.durationSeconds !== null ? { durationSeconds: set.durationSeconds } : {}),
      ...(set.distanceMeters !== null ? { distanceMeters: set.distanceMeters } : {}),
      ...(source.restSeconds !== null ? { restSeconds: source.restSeconds } : {}),
    };
    return isTrackingType(type) ? shapeSet(raw, type) : raw;
  });
  const sides = exercise.unilateral && isTrackingType(type) && TRACKING_SPECS[type].sides;
  return {
    id: crypto.randomUUID(),
    exerciseId: exercise.id,
    trackingType: type,
    sets: sides ? withSides(sets, true).slice(0, PLAN_LIMITS.sets) : sets,
  };
}

/** Entwurf eines Plans aus einer Vorschau; Übungen, die das Gerät nicht kennt, fallen weg. */
export function photoPlanDraft(
  view: PlanPhotoView,
  lookup: (id: string) => LibraryExercise | undefined,
): PlanDraft {
  const exercises: PlanExercise[] = [];
  for (const row of adoptedRows(view)) {
    const exercise = lookup(row.exerciseId!);
    if (exercise) exercises.push(photoPlanExercise(exercise, row.source));
  }
  return { name: view.name.trim().slice(0, PLAN_LIMITS.name), tags: [], exercises };
}
