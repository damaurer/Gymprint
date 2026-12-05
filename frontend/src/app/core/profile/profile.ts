import { derivedId } from '../exercises/exercise-settings';
import type { LocalRecord } from '../offline/local-db';

/** Namen wie die SyncHandler im Modul `profile` (#105, ADR 0078). */
export const FITNESS_PROFILE_ENTITY = 'fitness-profile';
export const BODY_MEASUREMENT_ENTITY = 'body-measurement';
export const LIMITATION_ENTITY = 'limitation';
export const EXERCISE_PREFERENCE_ENTITY = 'exercise-preference';
export const TRAINING_NOTE_ENTITY = 'training-note';
export const HEALTH_CONSENT_ENTITY = 'health-data-consent';
export const PROVENANCE_ENTITY = 'setting-provenance';

/** Fassung der Einwilligungserklärung, gleich `HealthDataConsent.CURRENT_VERSION` auf dem Server. */
export const HEALTH_CONSENT_VERSION = 1;

export const FITNESS_GOALS = [
  'strength',
  'hypertrophy',
  'fat_loss',
  'endurance',
  'general_fitness',
  'mobility',
] as const;
export type FitnessGoal = (typeof FITNESS_GOALS)[number];

export const EXPERIENCE_LEVELS = ['beginner', 'intermediate', 'advanced', 'expert'] as const;
export type ExperienceLevel = (typeof EXPERIENCE_LEVELS)[number];

export const SEXES = ['female', 'male', 'diverse'] as const;
export type Sex = (typeof SEXES)[number];

export const BODY_AREAS = [
  'neck',
  'shoulder_left',
  'shoulder_right',
  'elbow',
  'wrist',
  'upper_back',
  'lower_back',
  'hip',
  'knee_left',
  'knee_right',
  'ankle',
  'cardiovascular',
] as const;
export type BodyArea = (typeof BODY_AREAS)[number];

export const AVOIDED_MOVEMENTS = [
  'overhead',
  'jumping',
  'deep_knee_bend',
  'spinal_loading',
  'running',
  'kneeling',
] as const;
export type AvoidedMovement = (typeof AVOIDED_MOVEMENTS)[number];

export const PREFERENCE_KINDS = ['favorite', 'disliked', 'excluded'] as const;
export type PreferenceKind = (typeof PREFERENCE_KINDS)[number];

/** Grundübungen für bekannte Maxima (Slugs der Bibliothek, gleich `ProfileValues.BASE_LIFTS`). */
export const BASE_LIFTS = [
  'ex-squat',
  'ex-bench-press',
  'ex-deadlift',
  'ex-barbell-shoulder-press',
] as const;

/** Abschnitte des Profils in der Reihenfolge des Bildschirms; Körperdaten und Einschränkungen sind Gesundheitsangaben. */
export const PROFILE_SECTIONS = [
  'goal',
  'experience',
  'availability',
  'body',
  'performance',
  'limitations',
  'preferences',
  'notes',
] as const;
export type ProfileSection = (typeof PROFILE_SECTIONS)[number];
export const HEALTH_SECTIONS: readonly ProfileSection[] = ['body', 'limitations'];

/** Grenzen wie `FitnessProfileSyncHandler` bzw. `ProfileValues`. */
export const PROFILE_LIMITS = {
  trainingYears: { min: 0, max: 80 },
  daysPerWeek: { min: 1, max: 7 },
  sessionMinutes: { min: 10, max: 300 },
  birthYear: { min: 1900, max: new Date().getFullYear() },
  heightCm: { min: 80, max: 250 },
  weightKg: { min: 20, max: 400 },
  bodyFatPct: { min: 2, max: 75 },
  knownMax: { min: 0, max: 600 },
  note: { max: 500 },
} as const;

export interface FitnessProfile {
  readonly id: string;
  readonly mainGoal: FitnessGoal | null;
  readonly secondaryGoal: FitnessGoal | null;
  readonly experience: ExperienceLevel | null;
  readonly trainingYears: number | null;
  readonly daysPerWeek: number | null;
  /** Bitmaske Montag = 1 bis Sonntag = 64 (`maskFromDays`). */
  readonly preferredWeekdays: number | null;
  readonly sessionMinutes: number | null;
  readonly birthYear: number | null;
  readonly heightCm: number | null;
  readonly sex: Sex | null;
  /** Bekanntes Maximum in kg je Grundübung (Slug). */
  readonly knownMaxes: Readonly<Record<string, number>>;
}

export type ProfileFields = Omit<FitnessProfile, 'id'>;

export const EMPTY_PROFILE: ProfileFields = {
  mainGoal: null,
  secondaryGoal: null,
  experience: null,
  trainingYears: null,
  daysPerWeek: null,
  preferredWeekdays: null,
  sessionMinutes: null,
  birthYear: null,
  heightCm: null,
  sex: null,
  knownMaxes: {},
};

export interface BodyMeasurement {
  readonly id: string;
  readonly date: string;
  readonly weightKg: number | null;
  readonly bodyFatPct: number | null;
}

export interface Limitation {
  readonly id: string;
  readonly bodyAreas: readonly BodyArea[];
  readonly avoidedMovements: readonly AvoidedMovement[];
  readonly note: string | null;
  readonly activeSince: string | null;
}

export interface ExercisePreference {
  readonly id: string;
  readonly exerciseId: string;
  readonly kind: PreferenceKind;
}

export interface TrainingNote {
  readonly id: string;
  readonly text: string;
  readonly origin: 'conversation' | 'manual';
  readonly active: boolean;
  readonly createdAt: string | null;
}

export interface HealthConsent {
  readonly id: string;
  readonly consentVersion: number;
  readonly grantedAt: string;
  /** Widerrufen; offline vorgemerkt, bis der Server den Zeitpunkt bestätigt. */
  readonly revoked: boolean;
  readonly revokedAt: string | null;
}

export interface Provenance {
  readonly id: string;
  readonly section: ProfileSection;
  readonly origin: 'conversation' | 'form' | 'settings' | 'import';
  readonly recordedAt: string;
  readonly quote: string | null;
}

/** Abgeleitete ID der Messung aus Person und Datum, gleich mit `ProfileIds.bodyMeasurement` auf dem Server. */
export function bodyMeasurementId(profileId: string, date: string): Promise<string> {
  return derivedId(`gymprint/body-measurement/${profileId}/${date}`);
}

/** Abgeleitete ID der Vorliebe aus Person und Übung, gleich mit `ProfileIds.exercisePreference` auf dem Server. */
export function exercisePreferenceId(profileId: string, exerciseId: string): Promise<string> {
  return derivedId(`gymprint/exercise-preference/${profileId}/${exerciseId}`);
}

/** Gültige Einwilligung: neueste, aktuelle Fassung, nicht widerrufen. */
export function consentActive(consent: HealthConsent | null): boolean {
  return (
    consent !== null &&
    !consent.revoked &&
    consent.revokedAt === null &&
    consent.consentVersion >= HEALTH_CONSENT_VERSION
  );
}

/** Ob ein Abschnitt etwas enthält („keine Angabe“ sonst). */
export function sectionFilled(
  section: ProfileSection,
  profile: ProfileFields,
  data: {
    readonly measurements: readonly BodyMeasurement[];
    readonly limitation: Limitation | null;
    readonly preferences: readonly ExercisePreference[];
    readonly notes: readonly TrainingNote[];
  },
): boolean {
  switch (section) {
    case 'goal':
      return profile.mainGoal !== null || profile.secondaryGoal !== null;
    case 'experience':
      return profile.experience !== null || profile.trainingYears !== null;
    case 'availability':
      return (
        profile.daysPerWeek !== null ||
        (profile.preferredWeekdays ?? 0) !== 0 ||
        profile.sessionMinutes !== null
      );
    case 'body':
      return (
        profile.birthYear !== null ||
        profile.heightCm !== null ||
        profile.sex !== null ||
        data.measurements.length > 0
      );
    case 'performance':
      return Object.keys(profile.knownMaxes).length > 0;
    case 'limitations':
      return (
        data.limitation !== null &&
        (data.limitation.bodyAreas.length > 0 ||
          data.limitation.avoidedMovements.length > 0 ||
          !!data.limitation.note)
      );
    case 'preferences':
      return data.preferences.length > 0;
    case 'notes':
      return data.notes.length > 0;
  }
}

/** Neueste Messung mit Gewicht bzw. Körperfett. */
export function latestMeasurement(
  measurements: readonly BodyMeasurement[],
  field: 'weightKg' | 'bodyFatPct',
): BodyMeasurement | null {
  for (let i = measurements.length - 1; i >= 0; i--) {
    if (measurements[i]![field] !== null) return measurements[i]!;
  }
  return null;
}

/** Nur geänderte Felder (je Feld gewinnt der neueste Stand, ein unveränderter Wert würde fremde Änderungen überschreiben). */
export function changedFields(
  current: ProfileFields,
  next: Partial<ProfileFields>,
): Partial<ProfileFields> {
  return Object.fromEntries(
    Object.entries(next).filter(
      ([field, value]) =>
        JSON.stringify(current[field as keyof ProfileFields] ?? null) !==
        JSON.stringify(value ?? null),
    ),
  ) as Partial<ProfileFields>;
}

/** Wert für den Server: leere bekannte Maxima als `null`. */
export function wireFields(fields: Partial<ProfileFields>): Record<string, unknown> {
  const wire: Record<string, unknown> = { ...fields };
  if ('knownMaxes' in fields) {
    const maxes = fields.knownMaxes ?? {};
    wire['knownMaxes'] = Object.keys(maxes).length === 0 ? null : maxes;
  }
  return wire;
}

function numberOrNull(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

function oneOf<T extends string>(values: readonly T[], value: unknown): T | null {
  return values.includes(value as T) ? (value as T) : null;
}

function listOf<T extends string>(values: readonly T[], value: unknown): T[] {
  return Array.isArray(value) ? values.filter((entry) => value.includes(entry)) : [];
}

export function toProfile(record: LocalRecord | undefined): ProfileFields {
  if (!record) return EMPTY_PROFILE;
  const maxes = record['knownMaxes'];
  const knownMaxes: Record<string, number> = {};
  if (maxes && typeof maxes === 'object') {
    for (const lift of BASE_LIFTS) {
      const value = numberOrNull((maxes as Record<string, unknown>)[lift]);
      if (value !== null) knownMaxes[lift] = value;
    }
  }
  return {
    mainGoal: oneOf(FITNESS_GOALS, record['mainGoal']),
    secondaryGoal: oneOf(FITNESS_GOALS, record['secondaryGoal']),
    experience: oneOf(EXPERIENCE_LEVELS, record['experience']),
    trainingYears: numberOrNull(record['trainingYears']),
    daysPerWeek: numberOrNull(record['daysPerWeek']),
    preferredWeekdays: numberOrNull(record['preferredWeekdays']),
    sessionMinutes: numberOrNull(record['sessionMinutes']),
    birthYear: numberOrNull(record['birthYear']),
    heightCm: numberOrNull(record['heightCm']),
    sex: oneOf(SEXES, record['sex']),
    knownMaxes,
  };
}

export function toMeasurement(record: LocalRecord): BodyMeasurement {
  return {
    id: record.id,
    date: String(record['date'] ?? ''),
    weightKg: numberOrNull(record['weightKg']),
    bodyFatPct: numberOrNull(record['bodyFatPct']),
  };
}

export function toLimitation(record: LocalRecord | undefined): Limitation | null {
  if (!record) return null;
  return {
    id: record.id,
    bodyAreas: listOf(BODY_AREAS, record['bodyAreas']),
    avoidedMovements: listOf(AVOIDED_MOVEMENTS, record['avoidedMovements']),
    note: typeof record['note'] === 'string' && record['note'] ? record['note'] : null,
    activeSince: typeof record['activeSince'] === 'string' ? record['activeSince'] : null,
  };
}

export function toPreference(record: LocalRecord): ExercisePreference | null {
  const kind = oneOf(PREFERENCE_KINDS, record['kind']);
  const exerciseId = record['exerciseId'];
  return kind && typeof exerciseId === 'string' ? { id: record.id, exerciseId, kind } : null;
}

export function toNote(record: LocalRecord): TrainingNote {
  return {
    id: record.id,
    text: String(record['text'] ?? ''),
    origin: record['origin'] === 'conversation' ? 'conversation' : 'manual',
    active: record['active'] !== false,
    createdAt: typeof record['createdAt'] === 'string' ? record['createdAt'] : null,
  };
}

export function toConsent(record: LocalRecord): HealthConsent {
  return {
    id: record.id,
    consentVersion: numberOrNull(record['consentVersion']) ?? 0,
    grantedAt: String(record['grantedAt'] ?? ''),
    revoked: record['revoked'] === true,
    revokedAt: typeof record['revokedAt'] === 'string' ? record['revokedAt'] : null,
  };
}

export function toProvenance(record: LocalRecord): Provenance | null {
  const section = oneOf(PROFILE_SECTIONS, record['section']);
  if (!section || typeof record['recordedAt'] !== 'string') return null;
  const origin = record['origin'];
  return {
    id: record.id,
    section,
    origin:
      origin === 'conversation' || origin === 'form' || origin === 'settings' || origin === 'import'
        ? origin
        : 'form',
    recordedAt: record['recordedAt'],
    quote: typeof record['quote'] === 'string' ? record['quote'] : null,
  };
}

/** Neueste Einwilligung nach Erteilung. */
export function latestConsent(consents: readonly HealthConsent[]): HealthConsent | null {
  return [...consents].sort((a, b) => b.grantedAt.localeCompare(a.grantedAt))[0] ?? null;
}
