import type { LibraryExercise } from '../app/core/exercises/exercise-library';

/** Übung des Gesamtabzugs für Tests; Standard ist eine geprüfte Kniebeuge aus dem eigenen Bestand. */
export function libraryExercise(overrides: Partial<LibraryExercise> = {}): LibraryExercise {
  return {
    id: 'e1',
    slug: 'ex-kniebeuge',
    nameDe: 'Kniebeuge',
    nameEn: 'Squat',
    nameDeTranslated: false,
    descriptionDe: 'Füße schulterbreit, Hüfte nach hinten unten.',
    descriptionEn: null,
    aliases: [],
    category: 'legs',
    movementPattern: 'squat',
    equipment: 'barbell',
    muscleGroups: ['quads', 'glutes'],
    difficulty: 'intermediate',
    defaultTrackingType: 'reps_weight',
    trackingTypes: ['reps_weight'],
    unilateral: false,
    imageUrl: null,
    active: true,
    origin: 'library',
    visibility: 'public',
    reviewStatus: 'reviewed',
    mergedIntoId: null,
    source: 'locallift',
    sourceRef: null,
    license: 'eigen',
    licenseAuthor: null,
    updatedAt: '2026-11-26T08:00:00Z',
    ...overrides,
  };
}
