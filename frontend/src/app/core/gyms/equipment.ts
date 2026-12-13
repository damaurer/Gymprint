import { normalizeSearchText } from '../exercises/exercise-search';

/** Namen wie `GymEquipmentSyncHandler` und `EquipmentModelSyncHandler` (ADR 0056). */
export const GYM_EQUIPMENT_ENTITY = 'gym-equipment';
export const EQUIPMENT_MODEL_ENTITY = 'equipment-model';

/** Die fünf Arten (`EquipmentType`); Namen über `gyms.type.<id>`. */
export const EQUIPMENT_TYPE_IDS = [
  'eq-free-weight',
  'eq-machine',
  'eq-cable',
  'eq-cardio',
  'eq-other',
] as const;
export type EquipmentTypeId = (typeof EQUIPMENT_TYPE_IDS)[number];

export type WeightKind = 'plates' | 'stack' | 'set' | 'bodyweight';
export const WEIGHT_KINDS: readonly WeightKind[] = ['plates', 'stack', 'set', 'bodyweight'];

/** Wirksamer Status am Gerät; für die Person geht ihre eigene Meldung vor (`ownReport`). */
export type EquipmentStatus = 'available' | 'defective' | 'removed';
export const EQUIPMENT_STATUSES: readonly EquipmentStatus[] = ['available', 'defective', 'removed'];

/** Art mit den passenden Equipment-Werten der Bibliothek (`GET /api/equipment-types`, FA-GYM-33). */
export interface EquipmentType {
  readonly id: string;
  readonly libraryEquipment: readonly string[];
}

/**
 * Zuordnung wie `EquipmentType.libraryEquipment()` auf dem Server. Gilt, bis die Antwort von
 * `GET /api/equipment-types` da ist, und ohne Verbindung.
 */
export const DEFAULT_EQUIPMENT_TYPES: readonly EquipmentType[] = [
  {
    id: 'eq-free-weight',
    libraryEquipment: ['barbell', 'ez_bar', 'trap_bar', 'dumbbell', 'kettlebell', 'bodyweight'],
  },
  { id: 'eq-machine', libraryEquipment: ['machine'] },
  { id: 'eq-cable', libraryEquipment: ['cable'] },
  { id: 'eq-cardio', libraryEquipment: ['cardio_machine'] },
  {
    id: 'eq-other',
    libraryEquipment: [
      'pull_up_bar',
      'rings',
      'suspension_trainer',
      'band',
      'medicine_ball',
      'exercise_ball',
      'foam_roller',
      'ab_wheel',
      'box',
      'rope',
      'sled',
      'strongman_implement',
      'other',
    ],
  },
];

export interface Adjustment {
  readonly name: string;
  readonly steps: string | null;
}

/** Gerätedatensatz wie `EquipmentModelDto` (Suche und Detail) bzw. sein Stand in der Warteschlange. */
export interface EquipmentModel {
  readonly id: string;
  readonly version?: number;
  readonly name: string;
  readonly typeId: string;
  /** Feiner Gerätetyp aus dem Katalog (#132, ADR 0104); fehlt, solange keiner freigegeben ist. */
  readonly deviceTypeId?: string | null;
  readonly manufacturerText: string | null;
  readonly modelText: string | null;
  readonly weightKind: WeightKind | null;
  readonly weightMin: number | null;
  readonly weightMax: number | null;
  readonly weightStep: number | null;
  readonly origin?: string;
  readonly reviewStatus?: string;
  readonly adjustments: readonly Adjustment[];
  /** Übungen; die Suche liefert `exercises`, der Stand der Warteschlange `exerciseIds`. */
  readonly exerciseIds: readonly string[];
  readonly exercisesMissing: boolean;
  /** In so vielen Gyms (nur aus der Suche). */
  readonly gymCount?: number;
  /** In einem Gym desselben Anbieters wie das angefragte (nur aus der Suche). */
  readonly sameProvider?: boolean;
  readonly updatedAt?: string | null;
  /** Herstellerquelle (#133); ihre Quellenangabe steht im Spiegel des Gerätekatalogs. */
  readonly sourceId?: string | null;
  /** Stand der Herstellerdaten (Datum, FA-HERST-07). */
  readonly sourceAsOf?: string | null;
}

/** Gerät im Gym wie `GymEquipmentDto`; offline übernommene tragen die Angaben ihres Datensatzes. */
export interface GymEquipment {
  readonly id: string;
  /** Fehlt, solange das Gerät nur auf diesem Gerät übernommen ist. */
  readonly version?: number;
  readonly gymId: string;
  readonly modelId: string;
  readonly name: string;
  readonly typeId: string;
  /** Feiner Gerätetyp des Datensatzes (#132); seine notwendigen Übungen gelten zusätzlich (`EquipmentCatalogService`). */
  readonly deviceTypeId?: string | null;
  readonly manufacturerText: string | null;
  readonly modelText: string | null;
  readonly weightKind: WeightKind | null;
  readonly origin?: string;
  readonly reviewStatus?: string;
  readonly modelUpdatedAt?: string | null;
  /** Herstellerquelle und Stand der Herstellerdaten (#133, FA-HERST-07). */
  readonly sourceId?: string | null;
  readonly sourceAsOf?: string | null;
  readonly exerciseIds: readonly string[];
  readonly exercisesMissing: boolean;
  readonly adjustments: readonly Adjustment[];
  readonly quantity: number;
  readonly area: string | null;
  readonly weightMin: number | null;
  readonly weightMax: number | null;
  readonly weightStep: number | null;
  readonly weightMinCustom: boolean;
  readonly weightMaxCustom: boolean;
  readonly weightStepCustom: boolean;
  /** Status für die Person: ihre offene Meldung geht dem wirksamen vor. */
  readonly status: EquipmentStatus;
  readonly effectiveStatus?: EquipmentStatus;
  readonly ownReport?: EquipmentStatus | null;
  readonly statusChangedAt?: string | null;
  readonly lastConfirmedAt?: string | null;
  /** Noch nie bestätigt (z. B. aus einer Kopie): „Stimmt“ bestätigt mit einem Tippen. */
  readonly unverified: boolean;
  /** Seit über 90 Tagen nicht bestätigt (FA-GYM-12); wie `unverified` „ungeprüft“ (`isUnchecked`). */
  readonly stale?: boolean;
  /** Offene, noch nicht für alle wirksame Meldung (#87): zuletzt gemeldeter Status. */
  readonly pendingStatus?: EquipmentStatus | null;
  /** Wirksam für alle ab (ISO 8601), wenn niemand widerspricht. */
  readonly pendingEffectiveAt?: string | null;
  /** Andere als die Person haben gemeldet (dann entscheidet ihre Antwort mit). */
  readonly pendingByOthers?: boolean;
  /** Die Person darf das Gerät sofort entfernen: selbst hinzugefügt oder nie bestätigt (ADR 0119). */
  readonly removable?: boolean;
  /** Ihre Stimme zum Entfernen zählt: Gym ist ihr festes Gym oder Favorit (ADR 0119). */
  readonly removalVoter?: boolean;
  /** Offene Stimmen zum Entfernen von Personen mit Bezug zum Gym. */
  readonly removalVotes?: number;
  /** So viele Stimmen entfernen das Gerät für alle. */
  readonly removalVotesNeeded?: number;
  readonly updatedAt?: string | null;
}

/** Geräte eines Bereichs; `area` leer = ohne Bereich (steht zuletzt), wie `AreaDto`. */
export interface EquipmentArea {
  readonly area: string | null;
  readonly items: readonly GymEquipment[];
}

/** Gewichtsfelder, die am Gym-Gerät vom Datensatz abweichen können (FR-19). */
export const WEIGHT_FIELDS = ['weightMin', 'weightMax', 'weightStep'] as const;
export type WeightField = (typeof WEIGHT_FIELDS)[number];

/** Grenzen wie `EquipmentInput` auf dem Server. */
export const EQUIPMENT_LIMITS = {
  text: 200,
  area: 100,
  adjustments: 20,
  exercises: 50,
  quantity: 999,
  weight: 1000,
  batch: 100,
} as const;

/** Angaben der ersten Erfassung (`POST /api/equipment-models`). */
export interface EquipmentModelDraft {
  readonly name: string;
  readonly typeId: string;
  readonly manufacturerText?: string | null;
  readonly modelText?: string | null;
  readonly weightKind?: WeightKind | null;
  readonly weightMin?: number | null;
  readonly weightMax?: number | null;
  readonly weightStep?: number | null;
  readonly adjustments?: readonly Adjustment[];
  readonly exerciseIds?: readonly string[];
}

/** Angaben beim Übernehmen und Ändern; Gewichte nur, wenn sie vom Datensatz abweichen sollen. */
export interface EquipmentValues {
  readonly quantity?: number;
  readonly area?: string | null;
  readonly weightMin?: number | null;
  readonly weightMax?: number | null;
  readonly weightStep?: number | null;
}

/** Stand eines Datensatzes aus der Antwort (`exercises` → `exerciseIds`, Zahlen statt Text). */
export function toEquipmentModel(raw: Record<string, unknown>): EquipmentModel {
  const exercises = raw['exercises'];
  const exerciseIds = Array.isArray(raw['exerciseIds'])
    ? (raw['exerciseIds'] as string[])
    : Array.isArray(exercises)
      ? (exercises as { exerciseId: string }[]).map((item) => item.exerciseId)
      : [];
  return {
    ...(raw as unknown as EquipmentModel),
    weightKind: (raw['weightKind'] as WeightKind | null | undefined) ?? null,
    weightMin: numberOrNull(raw['weightMin']),
    weightMax: numberOrNull(raw['weightMax']),
    weightStep: numberOrNull(raw['weightStep']),
    manufacturerText: (raw['manufacturerText'] as string | null | undefined) ?? null,
    modelText: (raw['modelText'] as string | null | undefined) ?? null,
    adjustments: (raw['adjustments'] as Adjustment[] | undefined) ?? [],
    exerciseIds,
    exercisesMissing: exerciseIds.length === 0,
  };
}

/** Stand eines Gym-Geräts aus Antwort, Spiegel oder lokalem Datensatz (Zahlen statt Text, Standardwerte). */
export function toGymEquipment(raw: Record<string, unknown>): GymEquipment {
  const exerciseIds = (raw['exerciseIds'] as string[] | undefined) ?? [];
  return {
    ...(raw as unknown as GymEquipment),
    area: (raw['area'] as string | null | undefined) ?? null,
    quantity: Number(raw['quantity'] ?? 1),
    weightMin: numberOrNull(raw['weightMin']),
    weightMax: numberOrNull(raw['weightMax']),
    weightStep: numberOrNull(raw['weightStep']),
    weightMinCustom: raw['weightMinCustom'] === true,
    weightMaxCustom: raw['weightMaxCustom'] === true,
    weightStepCustom: raw['weightStepCustom'] === true,
    manufacturerText: (raw['manufacturerText'] as string | null | undefined) ?? null,
    modelText: (raw['modelText'] as string | null | undefined) ?? null,
    weightKind: (raw['weightKind'] as WeightKind | null | undefined) ?? null,
    adjustments: (raw['adjustments'] as Adjustment[] | undefined) ?? [],
    exerciseIds,
    exercisesMissing: exerciseIds.length === 0,
    status: (raw['status'] as EquipmentStatus | undefined) ?? 'available',
    unverified: raw['unverified'] === true,
    stale: raw['stale'] === true,
    pendingStatus: (raw['pendingStatus'] as EquipmentStatus | null | undefined) ?? null,
    pendingEffectiveAt: (raw['pendingEffectiveAt'] as string | null | undefined) ?? null,
    pendingByOthers: raw['pendingByOthers'] === true,
  };
}

/**
 * Lokaler Stand eines Geräts, das gerade aus einem Datensatz übernommen wird (wie `GymEquipmentDto.of`): Werte des
 * Datensatzes, eigene Werte als „abweichend“. Übernehmen gilt als Bestätigung (FR-20).
 */
export function adoptedEquipment(
  gymId: string,
  model: EquipmentModel,
  values: EquipmentValues,
): Omit<GymEquipment, 'id'> {
  const custom = (field: WeightField) =>
    values[field] !== undefined && values[field] !== null && values[field] !== model[field];
  return {
    gymId,
    modelId: model.id,
    name: model.name,
    typeId: model.typeId,
    deviceTypeId: model.deviceTypeId ?? null,
    manufacturerText: model.manufacturerText,
    modelText: model.modelText,
    weightKind: model.weightKind,
    origin: model.origin ?? 'member',
    reviewStatus: model.reviewStatus ?? 'unreviewed',
    modelUpdatedAt: model.updatedAt ?? null,
    sourceId: model.sourceId ?? null,
    sourceAsOf: model.sourceAsOf ?? null,
    exerciseIds: [...model.exerciseIds],
    exercisesMissing: model.exerciseIds.length === 0,
    adjustments: [...model.adjustments],
    quantity: values.quantity ?? 1,
    area: blankToNull(values.area),
    weightMin: custom('weightMin') ? values.weightMin! : model.weightMin,
    weightMax: custom('weightMax') ? values.weightMax! : model.weightMax,
    weightStep: custom('weightStep') ? values.weightStep! : model.weightStep,
    weightMinCustom: custom('weightMin'),
    weightMaxCustom: custom('weightMax'),
    weightStepCustom: custom('weightStep'),
    status: 'available',
    effectiveStatus: 'available',
    ownReport: null,
    lastConfirmedAt: new Date().toISOString(),
    unverified: false,
  };
}

/** Nach Bereich gruppiert, Bereiche nach Name, ohne Bereich zuletzt, darin nach Name (wie `GymEquipmentService.group`). */
export function groupByArea(items: readonly GymEquipment[]): EquipmentArea[] {
  const areas = new Map<string | null, GymEquipment[]>();
  for (const item of items) {
    const key = blankToNull(item.area);
    areas.set(key, [...(areas.get(key) ?? []), item]);
  }
  return [...areas.entries()]
    .sort(([a], [b]) => (a === null ? 1 : b === null ? -1 : a.localeCompare(b)))
    .map(([area, list]) => ({
      area,
      items: [...list].sort((a, b) => a.name.localeCompare(b.name)),
    }));
}

/** Zählt für den Bestand: nicht entfernt (für die Person). */
export function inInventory(item: Pick<GymEquipment, 'status'>): boolean {
  return item.status !== 'removed';
}

/**
 * Suche ohne Verbindung über bekannte Datensätze (#84): Jedes Wort muss in Bezeichnung, Hersteller- oder Modelltext
 * vorkommen (wie die Gym-Suche im Spiegel; der Server sucht mit Trigrammen).
 */
export function matchesModel(
  model: Pick<EquipmentModel, 'name' | 'manufacturerText' | 'modelText'>,
  query: string,
): boolean {
  const words = normalizeSearchText(query).split(' ').filter(Boolean);
  if (words.length === 0) return true;
  const text = normalizeSearchText(
    [model.name, model.manufacturerText, model.modelText].filter(Boolean).join(' '),
  );
  return words.every((word) => text.includes(word));
}

/** Datensatz, wie ihn ein Gym-Gerät kennt (für die Suche ohne Verbindung und „Wert des Datensatzes“). */
export function modelOf(item: GymEquipment): EquipmentModel {
  return {
    id: item.modelId,
    name: item.name,
    typeId: item.typeId,
    manufacturerText: item.manufacturerText,
    modelText: item.modelText,
    weightKind: item.weightKind,
    // Abweichende Werte sind nicht die des Datensatzes
    weightMin: item.weightMinCustom ? null : item.weightMin,
    weightMax: item.weightMaxCustom ? null : item.weightMax,
    weightStep: item.weightStepCustom ? null : item.weightStep,
    origin: item.origin,
    reviewStatus: item.reviewStatus,
    adjustments: item.adjustments,
    exerciseIds: item.exerciseIds,
    exercisesMissing: item.exercisesMissing,
    updatedAt: item.modelUpdatedAt ?? null,
    sourceId: item.sourceId ?? null,
    sourceAsOf: item.sourceAsOf ?? null,
  };
}

export function blankToNull(value: string | null | undefined): string | null {
  const trimmed = value?.trim().replace(/\s+/g, ' ') ?? '';
  return trimmed === '' ? null : trimmed;
}

function numberOrNull(value: unknown): number | null {
  if (value === null || value === undefined || value === '') return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
}
