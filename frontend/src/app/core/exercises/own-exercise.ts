import { InjectionToken } from '@angular/core';

import type { LocalDb, LocalRecord } from '../offline/local-db';
import type { LibraryExercise } from './exercise-library';
import { equipmentExerciseUsage } from '../gyms/equipment-usage';
import { planExerciseUsage } from '../plans/plan-usage';
import { workoutExerciseUsage } from '../workout/workout-usage';

/** Name der Entität im Sync-Protokoll und der lokalen Tabelle (`ExerciseSyncHandler.ENTITY`, #56). */
export const OWN_EXERCISE_ENTITY = 'exercise';

/**
 * Angaben einer eigenen Übung, die die Person selbst ändert (Felder wie `ExerciseSyncHandler.FIELDS`). Beide Namen
 * sind Pflicht; das Formular übernimmt einen fehlenden Namen aus der anderen Sprache.
 */
export interface ExerciseDraft {
  nameDe: string;
  nameEn: string;
  descriptionDe: string | null;
  descriptionEn: string | null;
  aliases: string[];
  category: string;
  movementPattern: string;
  equipment: string;
  /** Hauptmuskelgruppe zuerst. */
  muscleGroups: string[];
  difficulty: string | null;
  defaultTrackingType: string;
  trackingTypes: string[];
  unilateral: boolean;
}

export const DRAFT_FIELDS: readonly (keyof ExerciseDraft)[] = [
  'nameDe',
  'nameEn',
  'descriptionDe',
  'descriptionEn',
  'aliases',
  'category',
  'movementPattern',
  'equipment',
  'muscleGroups',
  'difficulty',
  'defaultTrackingType',
  'trackingTypes',
  'unilateral',
];

/** Höchstlängen wie auf dem Server (`Exercise.MAX_NAME`, `MAX_DESCRIPTION`). */
export const MAX_NAME = 120;
export const MAX_DESCRIPTION = 4000;

/** Quelle und Lizenz eigener Übungen und Vorschläge von Mitgliedern (`Exercise.MEMBER_SOURCE`). */
export const MEMBER_SOURCE = 'member';
/** Quelle und Lizenz einer Übung vom Trainer (#102, wie `Exercise.AGENT_SOURCE`). */
export const AGENT_SOURCE = 'agent';

/**
 * Eine eigene Übung aus der lokalen Tabelle in der Form des Gesamtabzugs, damit Liste, Suche und Detail sie wie
 * jede andere Übung behandeln. Was nur der Server setzt (Herkunft, Sichtbarkeit, Prüfstatus), fehlt bis zur ersten
 * Antwort; dann gilt der Stand einer neuen eigenen Übung.
 */
export function toLibraryExercise(record: LocalRecord): LibraryExercise {
  const text = (field: string): string | null =>
    typeof record[field] === 'string' && record[field] !== '' ? (record[field] as string) : null;
  const list = (field: string): string[] =>
    Array.isArray(record[field]) ? [...(record[field] as string[])] : [];
  const clocks = Object.values(record.fieldClock ?? {}).sort();
  return {
    id: record.id,
    slug: text('slug') ?? `ex-${record.id}`,
    nameDe: text('nameDe') ?? text('nameEn') ?? '',
    nameEn: text('nameEn') ?? text('nameDe') ?? '',
    nameDeTranslated: false,
    descriptionDe: text('descriptionDe'),
    descriptionEn: text('descriptionEn'),
    aliases: list('aliases'),
    category: text('category') ?? 'conditioning',
    movementPattern: text('movementPattern') ?? 'mobility',
    equipment: text('equipment') ?? 'other',
    muscleGroups: list('muscleGroups'),
    difficulty: text('difficulty'),
    defaultTrackingType: text('defaultTrackingType') ?? 'reps_weight',
    trackingTypes: list('trackingTypes'),
    unilateral: record['unilateral'] === true,
    imageUrl: null,
    active: record['active'] !== false,
    origin: (text('origin') as LibraryExercise['origin'] | null) ?? 'member',
    visibility: (text('visibility') as LibraryExercise['visibility'] | null) ?? 'private',
    reviewStatus: (text('reviewStatus') as LibraryExercise['reviewStatus'] | null) ?? 'unreviewed',
    mergedIntoId: text('mergedIntoId'),
    source: text('origin') === 'agent' ? AGENT_SOURCE : MEMBER_SOURCE,
    sourceRef: null,
    license: text('origin') === 'agent' ? AGENT_SOURCE : MEMBER_SOURCE,
    licenseAuthor: null,
    sourceLinks: list('sourceLinks'),
    updatedAt: clocks.at(-1) ?? '',
  };
}

/** Angaben einer Übung für das Formular, z. B. „Als eigene Variante kopieren“ (FA-EXER-07). */
export function draftOf(exercise: LibraryExercise): ExerciseDraft {
  return {
    nameDe: exercise.nameDe,
    nameEn: exercise.nameEn,
    descriptionDe: exercise.descriptionDe,
    descriptionEn: exercise.descriptionEn,
    aliases: [...exercise.aliases],
    category: exercise.category,
    movementPattern: exercise.movementPattern,
    equipment: exercise.equipment,
    muscleGroups: [...exercise.muscleGroups],
    difficulty: exercise.difficulty,
    defaultTrackingType: exercise.defaultTrackingType,
    trackingTypes: exercise.trackingTypes.includes(exercise.defaultTrackingType)
      ? [...exercise.trackingTypes]
      : [exercise.defaultTrackingType],
    unilateral: exercise.unilateral,
  };
}

/** Eine Verwendung einer Übung, z. B. `{ area: 'plans', names: ['Push A'] }` (`ExerciseUsage.ExerciseUse`). */
export interface ExerciseUse {
  readonly area: string;
  readonly names: readonly string[];
}

/**
 * Löschschutz im Client (FA-EXER-06): Jedes Modul mit Verweisen auf Übungen (Pläne ab #58) meldet aus seinen lokalen
 * Tabellen, wo eine Übung steckt, auch offline. Der Server prüft dasselbe noch einmal (`ExerciseUsage`).
 */
export interface LocalExerciseUsage {
  uses(db: LocalDb, exerciseId: string): Promise<readonly ExerciseUse[]>;
}

export const EXERCISE_USAGE = new InjectionToken<readonly LocalExerciseUsage[]>('EXERCISE_USAGE', {
  factory: () => [planExerciseUsage, workoutExerciseUsage, equipmentExerciseUsage],
});
