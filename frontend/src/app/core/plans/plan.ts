import type { LocalRecord } from '../offline/local-db';

/** Name im Sync-Protokoll und der lokalen Tabelle (`PlanSyncHandler.ENTITY`). */
export const PLAN_ENTITY = 'plan';

/** Feste Tag-Liste (FA-PLAN-03), Reihenfolge wie `PlanTag` auf dem Server. */
export const PLAN_TAGS = [
  'strength',
  'hypertrophy',
  'endurance',
  'mobility',
  'full_body',
  'upper_body',
  'lower_body',
  'push',
  'pull',
  'legs',
] as const;
export type PlanTag = (typeof PLAN_TAGS)[number];

/** Herkunft (FA-PLAN-11); das Gerät legt nur `own` und `imported` an. */
export type PlanOrigin = 'own' | 'ai_plan' | 'ai_program' | 'shared' | 'imported';

export type PlanGroupType = 'superset' | 'circuit' | 'amrap' | 'emom';
export type IntensityUnit = 'level' | 'watt' | 'kmh';
export type SetSide = 'left' | 'right';

/** Grenzen wie `WorkoutPlan` auf dem Server. */
export const PLAN_LIMITS = {
  name: 100,
  description: 2000,
  exercises: 50,
  sets: 30,
} as const;

/** Satzvorlage (docs/02 §3.3); nur die Felder, die die Erfassungsart braucht. Gewicht in kg mit einer Nachkommastelle. */
export interface SetTemplate {
  readonly weightKg?: number;
  readonly reps?: number;
  readonly durationSeconds?: number;
  readonly distanceMeters?: number;
  readonly rounds?: number;
  readonly intensityValue?: number;
  readonly intensityUnit?: IntensityUnit;
  readonly side?: SetSide;
  readonly restSeconds?: number;
}

/** Übung im Plan; die UUID vergibt das Gerät, über sie führt der Server getrennte Änderungen zusammen (E-45). */
export interface PlanExercise {
  readonly id: string;
  readonly exerciseId: string;
  readonly trackingType?: string;
  readonly params?: Readonly<Record<string, number | string | boolean>>;
  readonly groupId?: string;
  readonly groupType?: PlanGroupType;
  readonly groupParams?: Readonly<Record<string, number | string | boolean>>;
  readonly sets: readonly SetTemplate[];
}

/** Was die Person an einem Plan bearbeitet (Felder des Sync-Protokolls). */
export interface PlanDraft {
  readonly name: string;
  readonly description?: string | null;
  readonly tags: readonly PlanTag[];
  readonly archived?: boolean;
  readonly exercises: readonly PlanExercise[];
}

export interface Plan extends PlanDraft {
  readonly id: string;
  readonly origin: PlanOrigin;
  readonly archived: boolean;
  /** Stand auf dem Server; fehlt, solange der Plan nur auf diesem Gerät liegt. */
  readonly version?: number;
}

/** Felder, die `PlanService.update` vergleicht und im Patch sendet. */
export const PLAN_DRAFT_FIELDS = ['name', 'description', 'tags', 'archived', 'exercises'] as const;

/** Lokaler Datensatz als Plan; fehlende Felder mit leeren Werten. */
export function toPlan(record: LocalRecord): Plan {
  return {
    id: record.id,
    version: record.version,
    name: (record['name'] as string | undefined) ?? '',
    description: (record['description'] as string | null | undefined) ?? null,
    tags: ((record['tags'] as PlanTag[] | undefined) ?? []).slice(),
    origin: (record['origin'] as PlanOrigin | undefined) ?? 'own',
    archived: (record['archived'] as boolean | undefined) ?? false,
    exercises: ((record['exercises'] as PlanExercise[] | undefined) ?? []).slice(),
  };
}
