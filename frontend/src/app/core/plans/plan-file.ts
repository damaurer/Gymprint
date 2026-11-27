import {
  CATEGORIES,
  DIFFICULTIES,
  EQUIPMENT,
  type LibraryExercise,
  MOVEMENT_PATTERNS,
  MUSCLE_GROUPS,
  isListed,
  resolveMergedId,
} from '../exercises/exercise-library';
import { normalizeSearchText } from '../exercises/exercise-search';
import { type ExerciseDraft, MAX_DESCRIPTION, MAX_NAME } from '../exercises/own-exercise';
import { normalizeKg, unitToKg } from '../format/weight';
import {
  PLAN_LIMITS,
  PLAN_TAGS,
  type PlanDraft,
  type PlanExercise,
  type PlanGroupType,
  type PlanTag,
  type SetTemplate,
} from './plan';
import { GROUP_TYPES, groupsConsistent } from './plan-groups';
import {
  INTENSITY_UNITS,
  type SetField,
  TRACKING_TYPES,
  type TrackingType,
  fieldMax,
  fieldMin,
  isTrackingType,
  shapeSet,
} from './set-fields';

/** Eigenes Format (#63, FA-PLAN-09, Schema `docs/formate/gymprint-plan.schema.json`). */
export const PLAN_FILE_TYPE = 'gymprint-plan';
export const PLAN_FILE_VERSION = 1;
/** Format der Plandateien aus LOCALlift (`ShareablePlan` in `src/types/workout.types.ts`). */
export const LOCALIFT_FILE_TYPE = 'localift-plan';

/** Dateiendung beim Export: `.json` am Ende, damit Android und iOS die Datei als `application/json` erkennen (Share Target). */
export const PLAN_FILE_EXTENSION = '.gymprint.json';
export const PLAN_FILE_ACCEPT = '.gymprint,.localift,.json,application/json';
/** Größer ist keine Plandatei (50 Übungen mit je 30 Sätzen und Definitionen bleiben weit darunter). */
export const PLAN_FILE_MAX_BYTES = 1024 * 1024;

/** Eine Planübung in der Datei: Übung per Slug-ID, Gruppe per Schlüssel innerhalb der Datei, ohne UUIDs. */
export interface PlanFileExercise {
  readonly exercise: string;
  readonly trackingType?: string;
  readonly params?: Readonly<Record<string, number | string | boolean>>;
  readonly group?: string;
  readonly groupType?: PlanGroupType;
  readonly groupParams?: Readonly<Record<string, number | string | boolean>>;
  readonly sets: readonly SetTemplate[];
}

/** Definition einer eigenen Übung, die der Plan verwendet; globale Übungen stehen nur als Slug-ID im Plan. */
export interface PlanFileExerciseDefinition extends ExerciseDraft {
  readonly slug: string;
}

export interface PlanFile {
  readonly type: typeof PLAN_FILE_TYPE;
  readonly version: typeof PLAN_FILE_VERSION;
  readonly exportedAt: string;
  readonly plan: {
    readonly name: string;
    readonly description: string | null;
    readonly tags: readonly PlanTag[];
    readonly exercises: readonly PlanFileExercise[];
  };
  readonly exercises: readonly PlanFileExerciseDefinition[];
}

export type PlanFileErrorCode =
  | 'tooLarge'
  | 'notJson'
  | 'unknownFormat'
  | 'unsupportedVersion'
  | 'invalid'
  | 'tooManyExercises'
  | 'unknownExercise'
  | 'libraryMissing';

/** Die Datei lässt sich nicht importieren; `code` wählt die Meldung (`plans.import.error.<code>`). */
export class PlanFileError extends Error {
  constructor(readonly code: PlanFileErrorCode) {
    super(code);
    this.name = 'PlanFileError';
  }
}

// --- Export ------------------------------------------------------------------------------------------------------

/**
 * Plandatei aus einem Plan. `lookup` liefert jede Übung des Plans (Spiegel oder eigene), `ownIds` sagt, welche eigene
 * sind: Nur deren Definitionen kommen mit, globale Übungen nur per Slug-ID. UUIDs von Plan, Planübungen und Gruppen
 * bleiben auf dem Gerät; Gruppen heißen in der Datei `g1`, `g2`, … in Reihenfolge.
 */
export function buildPlanFile(
  plan: PlanDraft,
  lookup: (id: string) => LibraryExercise | undefined,
  ownIds: ReadonlySet<string>,
  now: Date,
): PlanFile {
  const groups = new Map<string, string>();
  const definitions = new Map<string, PlanFileExerciseDefinition>();
  const exercises = plan.exercises.map((item): PlanFileExercise => {
    const exercise = lookup(item.exerciseId);
    if (!exercise) throw new PlanFileError('unknownExercise');
    if (ownIds.has(exercise.id) && !definitions.has(exercise.slug))
      definitions.set(exercise.slug, definitionOf(exercise));
    let group: string | undefined;
    if (item.groupId) {
      group = groups.get(item.groupId) ?? `g${groups.size + 1}`;
      groups.set(item.groupId, group);
    }
    return compact({
      exercise: exercise.slug,
      trackingType: item.trackingType,
      params: item.params,
      group,
      groupType: group ? item.groupType : undefined,
      groupParams: group ? item.groupParams : undefined,
      sets: item.sets.map((set) => compact({ ...set })),
    });
  });
  return {
    type: PLAN_FILE_TYPE,
    version: PLAN_FILE_VERSION,
    exportedAt: now.toISOString(),
    plan: {
      name: plan.name,
      description: plan.description?.trim() ? plan.description.trim() : null,
      tags: PLAN_TAGS.filter((tag) => plan.tags.includes(tag)),
      exercises,
    },
    exercises: [...definitions.values()],
  };
}

function definitionOf(exercise: LibraryExercise): PlanFileExerciseDefinition {
  return {
    slug: exercise.slug,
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

/** Dateiname aus dem Plannamen: Buchstaben, Ziffern und Bindestriche, sonst `plan`. */
export function planFileName(name: string): string {
  const base = name
    .normalize('NFKD')
    .replace(/\p{M}+/gu, '')
    .replace(/[^\p{L}\p{N}]+/gu, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60)
    .toLowerCase();
  return (base || 'plan') + PLAN_FILE_EXTENSION;
}

// --- Lesen ---------------------------------------------------------------------------------------------------------

/** Verweis einer Planübung auf ihre Übung, bevor sie mit der Bibliothek der Person abgeglichen ist. */
export type ExerciseRef =
  | { readonly kind: 'slug'; readonly slug: string }
  | { readonly kind: 'definition'; readonly slug: string; readonly draft: ExerciseDraft }
  | {
      readonly kind: 'localift';
      readonly localiftId: string;
      readonly names: readonly string[];
      readonly draft: ExerciseDraft;
    };

export interface ParsedEntry {
  readonly ref: ExerciseRef;
  /** Ohne `id` und `exerciseId`; bei LOCALlift ohne Erfassungsart, die erst der Abgleich festlegt. */
  readonly exercise: Omit<PlanExercise, 'id' | 'exerciseId'>;
}

export interface ParsedPlanFile {
  readonly format: 'gymprint' | 'localift';
  readonly name: string;
  readonly description: string | null;
  readonly tags: readonly PlanTag[];
  readonly entries: readonly ParsedEntry[];
}

/**
 * Liest eine Plandatei (`gymprint-plan` oder `localift-plan`, je Version 1) vollständig oder gar nicht: Jede
 * Abweichung ergibt einen `PlanFileError`, damit nie ein halber Plan entsteht.
 */
export function parsePlanFile(text: string): ParsedPlanFile {
  if (text.length > PLAN_FILE_MAX_BYTES) throw new PlanFileError('tooLarge');
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new PlanFileError('notJson');
  }
  if (!isObject(data)) throw new PlanFileError('unknownFormat');
  if (data['type'] === PLAN_FILE_TYPE) {
    if (data['version'] !== PLAN_FILE_VERSION) throw new PlanFileError('unsupportedVersion');
    return parseGymprint(data);
  }
  if (data['type'] === LOCALIFT_FILE_TYPE) {
    if (data['version'] !== 1) throw new PlanFileError('unsupportedVersion');
    return parseLocalift(data);
  }
  throw new PlanFileError('unknownFormat');
}

function parseGymprint(data: Record<string, unknown>): ParsedPlanFile {
  const plan = object(data['plan']);
  const definitions = new Map<string, ExerciseDraft>();
  for (const raw of array(data['exercises'] ?? [])) {
    const item = object(raw);
    const slug = slugOf(item['slug']);
    if (definitions.has(slug)) invalid();
    definitions.set(slug, parseDraft(item));
  }
  const items = array(plan['exercises']);
  if (items.length > PLAN_LIMITS.exercises) throw new PlanFileError('tooManyExercises');
  const entries = items.map((raw): ParsedEntry => {
    const item = object(raw);
    const slug = slugOf(item['exercise']);
    const draft = definitions.get(slug);
    const trackingType = item['trackingType'];
    if (
      trackingType !== undefined &&
      (typeof trackingType !== 'string' || !isTrackingType(trackingType))
    )
      invalid();
    const group = optionalString(item['group'], 40);
    const groupType = item['groupType'];
    if (group !== undefined && !GROUP_TYPES.includes(groupType as PlanGroupType)) invalid();
    const exercise = compact({
      trackingType: trackingType as string | undefined,
      params: optionalParams(item['params']),
      groupId: group,
      groupType: group !== undefined ? (groupType as PlanGroupType) : undefined,
      groupParams: group !== undefined ? optionalParams(item['groupParams']) : undefined,
      sets: parseSets(
        item['sets'],
        isTrackingType(trackingType as string) ? (trackingType as TrackingType) : undefined,
      ),
    }) as unknown as ParsedEntry['exercise'];
    return { ref: draft ? { kind: 'definition', slug, draft } : { kind: 'slug', slug }, exercise };
  });
  if (!groupsConsistent(entries.map((entry) => entry.exercise as PlanExercise))) invalid();
  return {
    format: 'gymprint',
    name: planName(plan['name']),
    description: description(plan['description']),
    tags: tags(plan['tags']),
    entries,
  };
}

function parseSets(value: unknown, type: TrackingType | undefined): SetTemplate[] {
  const sets = array(value);
  if (sets.length > PLAN_LIMITS.sets) invalid();
  return sets.map((raw) => {
    const set = object(raw);
    const result: Record<string, unknown> = {};
    for (const field of NUMBER_FIELDS) {
      const number = set[field];
      if (number === undefined || number === null) continue;
      if (typeof number !== 'number' || !Number.isFinite(number)) invalid();
      if (number < fieldMin(field) || number > fieldMax(field)) invalid();
      result[field] = field === 'weightKg' ? normalizeKg(number) : number;
    }
    if (set['intensityUnit'] !== undefined) {
      if (!INTENSITY_UNITS.includes(set['intensityUnit'] as never)) invalid();
      result['intensityUnit'] = set['intensityUnit'];
    }
    if (set['side'] !== undefined) {
      if (set['side'] !== 'left' && set['side'] !== 'right') invalid();
      result['side'] = set['side'];
    }
    return type ? shapeSet(result as SetTemplate, type) : (result as SetTemplate);
  });
}

const NUMBER_FIELDS: readonly SetField[] = [
  'weightKg',
  'reps',
  'durationSeconds',
  'distanceMeters',
  'rounds',
  'intensityValue',
  'restSeconds',
];

function parseDraft(item: Record<string, unknown>): ExerciseDraft {
  const nameDe = optionalString(item['nameDe'], MAX_NAME);
  const nameEn = optionalString(item['nameEn'], MAX_NAME);
  if (!nameDe && !nameEn) invalid();
  const defaultTrackingType = item['defaultTrackingType'];
  if (typeof defaultTrackingType !== 'string' || !isTrackingType(defaultTrackingType)) invalid();
  const trackingTypes = enumList(item['trackingTypes'] ?? [defaultTrackingType], TRACKING_TYPES);
  const aliases = array(item['aliases'] ?? []).map((alias) => {
    const text = optionalString(alias, MAX_NAME);
    if (!text) invalid();
    return text;
  });
  if (aliases.length > 10) invalid();
  const difficulty = item['difficulty'];
  if (
    difficulty !== undefined &&
    difficulty !== null &&
    !DIFFICULTIES.includes(difficulty as never)
  )
    invalid();
  return {
    nameDe: (nameDe || nameEn)!,
    nameEn: (nameEn || nameDe)!,
    descriptionDe: optionalString(item['descriptionDe'], MAX_DESCRIPTION) || null,
    descriptionEn: optionalString(item['descriptionEn'], MAX_DESCRIPTION) || null,
    aliases,
    category: enumValue(item['category'], CATEGORIES),
    movementPattern: enumValue(item['movementPattern'], MOVEMENT_PATTERNS),
    equipment: enumValue(item['equipment'], EQUIPMENT),
    muscleGroups: enumList(item['muscleGroups'] ?? [], MUSCLE_GROUPS, 8),
    difficulty: (difficulty as string | null | undefined) ?? null,
    defaultTrackingType,
    trackingTypes: trackingTypes.includes(defaultTrackingType)
      ? trackingTypes
      : [defaultTrackingType, ...trackingTypes],
    unilateral: item['unilateral'] === true,
  };
}

// --- LOCALlift -----------------------------------------------------------------------------------------------------

/**
 * Muskelgruppen aus LOCALlift (englisch und deutsch aus `public/exercises.json`) auf normierte Werte (docs/02 §3.9),
 * Schlüssel normalisiert wie die Suche ohne Leerzeichen. Gleiche Tabelle wie der Backup-Import auf dem Server (#95,
 * `LocalliftMuscles`); beide prüfen gegen `docs/formate/localift-muskelgruppen.json`.
 */
export const LOCALIFT_MUSCLES: Readonly<Record<string, string>> = {
  chest: 'chest',
  back: 'lats',
  shoulders: 'side_delts',
  biceps: 'biceps',
  triceps: 'triceps',
  abs: 'core',
  legs: 'quads',
  glutes: 'glutes',
  brust: 'chest',
  oberebrust: 'upper_chest',
  ruecken: 'lats',
  untererruecken: 'lower_back',
  wirbelsaeule: 'lower_back',
  brustwirbelsaeule: 'upper_back',
  trapez: 'traps',
  schultern: 'side_delts',
  seitlicheschultern: 'side_delts',
  vordereschultern: 'front_delts',
  hintereschultern: 'rear_delts',
  rotatorenmanschette: 'rear_delts',
  bizeps: 'biceps',
  brachialis: 'biceps',
  trizeps: 'triceps',
  unterarme: 'forearms',
  bauch: 'core',
  bauchmuskulatur: 'core',
  unterebauchmuskulatur: 'core',
  core: 'core',
  seitenrumpf: 'obliques',
  hueftbeuger: 'hip_flexors',
  beine: 'quads',
  oberschenkel: 'quads',
  vorderseiteoberschenkel: 'quads',
  hamstrings: 'hamstrings',
  innenoberschenkel: 'adductors',
  gesaess: 'glutes',
  huefte: 'glutes',
  piriformis: 'glutes',
  waden: 'calves',
  ganzkoerper: 'full_body',
};

/** Kategorien aus LOCALlift (deutsch); „Arme“, „Schultern“ und „Import“ folgen der Muskelgruppe. */
export const LOCALIFT_CATEGORIES: Readonly<Record<string, string>> = {
  druecken: 'push',
  ziehen: 'pull',
  beine: 'legs',
  hinge: 'hinge',
  core: 'core',
  olympisch: 'olympic',
  kettlebell: 'kettlebell',
  calisthenics: 'calisthenics',
  cardio: 'conditioning',
  mobilitaet: 'mobility',
};

/** Normierte Muskelgruppe eines LOCALlift-Werts oder `undefined`. */
export function localiftMuscle(value: string): string | undefined {
  return LOCALIFT_MUSCLES[normalizeSearchText(value).replaceAll(' ', '')];
}

/** Kategorie und Bewegungsmuster einer neuen eigenen Übung aus der ersten Muskelgruppe; die Person kann beides ändern. */
const BY_MUSCLE: Readonly<Record<string, readonly [string, string]>> = {
  chest: ['push', 'horizontal_press'],
  upper_chest: ['push', 'horizontal_press'],
  front_delts: ['push', 'vertical_press'],
  side_delts: ['push', 'vertical_press'],
  triceps: ['push', 'elbow_extension'],
  rear_delts: ['pull', 'shoulder_raise'],
  traps: ['pull', 'shoulder_raise'],
  lats: ['pull', 'horizontal_pull'],
  upper_back: ['pull', 'horizontal_pull'],
  biceps: ['pull', 'elbow_flexion'],
  forearms: ['pull', 'elbow_flexion'],
  quads: ['legs', 'squat'],
  hamstrings: ['legs', 'knee_flexion'],
  glutes: ['legs', 'hinge'],
  calves: ['legs', 'calf_raise'],
  adductors: ['legs', 'hip_adduction'],
  abductors: ['legs', 'hip_abduction'],
  lower_back: ['hinge', 'hinge'],
  core: ['core', 'core_flexion'],
  hip_flexors: ['core', 'core_flexion'],
  obliques: ['core', 'rotation'],
  full_body: ['conditioning', 'cardio'],
};

function parseLocalift(data: Record<string, unknown>): ParsedPlanFile {
  const plan = object(data['plan']);
  const definitions = new Map<string, Record<string, unknown>>();
  for (const raw of array(data['exercises'])) {
    const item = object(raw);
    const id = requiredString(item['id'], 200);
    definitions.set(id, item);
  }
  const items = array(plan['exercises'])
    .map((raw) => object(raw))
    .map((item, index) => ({
      item,
      order: typeof item['order'] === 'number' ? item['order'] : index,
    }))
    .sort((a, b) => a.order - b.order)
    .map(({ item }) => item);
  if (items.length > PLAN_LIMITS.exercises) throw new PlanFileError('tooManyExercises');
  const entries = items.map((item): ParsedEntry => {
    const localiftId = requiredString(item['exerciseId'], 200);
    const definition = definitions.get(localiftId);
    if (!definition) invalid();
    const name = requiredString(definition['name'], 500).slice(0, MAX_NAME).trim();
    const sets = array(item['sets']);
    if (sets.length > PLAN_LIMITS.sets) invalid();
    return {
      ref: { kind: 'localift', localiftId, names: [name], draft: localiftDraft(definition, name) },
      exercise: { sets: sets.map((raw) => localiftSet(object(raw))) },
    };
  });
  return {
    format: 'localift',
    name: planName(plan['name']),
    description: description(plan['description']),
    tags: tags(plan['tags']),
    entries,
  };
}

function localiftSet(set: Record<string, unknown>): SetTemplate {
  const number = (value: unknown, field: SetField): number | undefined => {
    if (value === undefined || value === null) return undefined;
    if (typeof value !== 'number' || !Number.isFinite(value) || value < 0) invalid();
    return Math.min(fieldMax(field), Math.max(fieldMin(field), Math.round(value)));
  };
  const unit = set['weightUnit'] === 'lbs' ? 'lb' : 'kg';
  const weight = set['weight'];
  if (
    weight !== undefined &&
    (typeof weight !== 'number' || !Number.isFinite(weight) || weight < 0)
  )
    invalid();
  const kg = typeof weight === 'number' && weight > 0 ? unitToKg(weight, unit) : undefined;
  return compact({
    weightKg: kg === undefined ? undefined : Math.min(fieldMax('weightKg'), normalizeKg(kg)),
    reps: number(set['reps'], 'reps'),
    restSeconds: number(set['restSeconds'], 'restSeconds'),
  }) as SetTemplate;
}

function localiftDraft(item: Record<string, unknown>, name: string): ExerciseDraft {
  const muscles = [
    ...new Set(
      (Array.isArray(item['muscleGroups']) ? item['muscleGroups'] : [])
        .filter((value): value is string => typeof value === 'string')
        .map((value) => localiftMuscle(value))
        .filter((value): value is string => value !== undefined),
    ),
  ].slice(0, 8);
  // Gymprint verlangt mindestens eine Muskelgruppe (wie der Backup-Import auf dem Server)
  if (muscles.length === 0) muscles.push('full_body');
  const equipment = EQUIPMENT.includes(item['equipment'] as never)
    ? (item['equipment'] as string)
    : 'other';
  const rawCategory =
    typeof item['category'] === 'string' ? normalizeSearchText(item['category']) : '';
  const [muscleCategory, pattern] = BY_MUSCLE[muscles[0] ?? ''] ?? ['conditioning', 'mobility'];
  const category = CATEGORIES.includes(rawCategory as never)
    ? rawCategory
    : (LOCALIFT_CATEGORIES[rawCategory.replaceAll(' ', '')] ?? muscleCategory);
  const descriptionText =
    typeof item['description'] === 'string' && item['description'].trim()
      ? item['description'].trim().slice(0, MAX_DESCRIPTION)
      : null;
  const tracking = equipment === 'bodyweight' ? 'reps_bodyweight' : 'reps_weight';
  return {
    nameDe: name,
    nameEn: name,
    descriptionDe: descriptionText,
    descriptionEn: descriptionText,
    aliases: [],
    category,
    movementPattern: pattern,
    equipment,
    muscleGroups: muscles,
    difficulty: null,
    defaultTrackingType: tracking,
    trackingTypes: [tracking],
    unilateral: false,
  };
}

// --- Abgleich ------------------------------------------------------------------------------------------------------

/** Neue eigene Übung, die der Import anlegt. */
export interface NewOwnExercise {
  readonly id: string;
  readonly draft: ExerciseDraft;
}

/** Ergebnis des trockenen Laufs: was entsteht, was zugeordnet wird. */
export interface ResolvedImport {
  readonly format: ParsedPlanFile['format'];
  readonly draft: PlanDraft;
  /** Eigene Übungen, die neu angelegt werden, in Reihenfolge des Plans. */
  readonly create: readonly NewOwnExercise[];
  /** Übungen aus der Datei, die auf eine vorhandene Übung gleichen Namens zeigen (Dubletten vermieden). */
  readonly matched: readonly LibraryExercise[];
}

/**
 * Gleicht die Übungen einer gelesenen Datei mit den Übungen der Person ab (Spiegel und eigene), wie die Übernahme
 * geteilter Pläne (`ExerciseService.adoptShared`) und später der Backup-Import (#95):
 * - Slug-ID: die Übung mit dieser Slug-ID (zusammengeführte zeigen auf ihr Ziel); fehlt sie, scheitert der Import.
 * - Eigene Übung des Absenders: gleiche Slug-ID, sonst gleicher Name (eigene zuerst), sonst eine neue eigene Übung.
 * - LOCALlift: gleiche ID als Slug-ID oder Quelle `locallift`, sonst gleicher Name oder Alias, sonst neu.
 * Neue Planübungen und Gruppen bekommen neue UUIDs.
 */
export function resolveImport(
  parsed: ParsedPlanFile,
  exercises: readonly LibraryExercise[],
  ownIds: ReadonlySet<string>,
): ResolvedImport {
  const byId = new Map(exercises.map((exercise) => [exercise.id, exercise]));
  const bySlug = new Map(exercises.map((exercise) => [exercise.slug, exercise]));
  const byLocalift = new Map(
    exercises
      .filter((exercise) => exercise.source === 'locallift' && exercise.sourceRef)
      .map((exercise) => [exercise.sourceRef!, exercise]),
  );
  // Eigene vor Übungen für alle; nur sichtbare, damit keine abgelehnte oder zusammengeführte gewählt wird
  const byName = new Map<string, LibraryExercise>();
  const candidates = [
    ...exercises.filter(
      (exercise) => ownIds.has(exercise.id) && exercise.reviewStatus !== 'merged',
    ),
    ...exercises.filter((exercise) => !ownIds.has(exercise.id) && isListed(exercise)),
  ];
  for (const withAliases of [false, true])
    for (const exercise of candidates)
      for (const name of [
        exercise.nameDe,
        exercise.nameEn,
        ...(withAliases ? exercise.aliases : []),
      ]) {
        const key = normalizeSearchText(name);
        if (key && !byName.has(key)) byName.set(key, exercise);
      }

  const target = (exercise: LibraryExercise): LibraryExercise =>
    byId.get(resolveMergedId(exercise.id, byId)) ?? exercise;
  const created = new Map<string, NewOwnExercise>();
  const matched = new Map<string, LibraryExercise>();
  const findByName = (names: readonly string[]): LibraryExercise | undefined => {
    for (const name of names) {
      const found = byName.get(normalizeSearchText(name));
      if (found) return target(found);
    }
    return undefined;
  };
  const createOwn = (key: string, draft: ExerciseDraft): NewOwnExercise => {
    const existing = created.get(key);
    if (existing) return existing;
    const own = { id: crypto.randomUUID(), draft };
    created.set(key, own);
    return own;
  };

  const groups = new Map<string, string>();
  const planExercises = parsed.entries.map((entry): PlanExercise => {
    let exerciseId: string;
    let library: Pick<LibraryExercise, 'defaultTrackingType' | 'trackingTypes'>;
    const ref = entry.ref;
    if (ref.kind === 'slug') {
      const found = bySlug.get(ref.slug);
      if (!found) throw new PlanFileError('unknownExercise');
      library = target(found);
      exerciseId = target(found).id;
    } else {
      const direct =
        ref.kind === 'definition'
          ? bySlug.get(ref.slug)
          : (bySlug.get(ref.localiftId) ?? byLocalift.get(ref.localiftId));
      const names = ref.kind === 'definition' ? [ref.draft.nameDe, ref.draft.nameEn] : ref.names;
      const found = direct ? target(direct) : findByName(names);
      if (found) {
        matched.set(found.id, found);
        library = found;
        exerciseId = found.id;
      } else {
        const own = createOwn(
          ref.kind === 'definition' ? `d:${ref.slug}` : `l:${ref.localiftId}`,
          ref.draft,
        );
        library = own.draft;
        exerciseId = own.id;
      }
    }
    const exercise =
      parsed.format === 'localift' ? localiftTracking(entry.exercise, library) : entry.exercise;
    const groupId = exercise.groupId
      ? (groups.get(exercise.groupId) ??
        groups.set(exercise.groupId, crypto.randomUUID()).get(exercise.groupId))
      : undefined;
    return compact({
      ...exercise,
      id: crypto.randomUUID(),
      exerciseId,
      groupId,
    }) as unknown as PlanExercise;
  });

  return {
    format: parsed.format,
    draft: {
      name: parsed.name,
      description: parsed.description,
      tags: parsed.tags,
      exercises: planExercises,
    },
    create: [...created.values()],
    matched: [...matched.values()],
  };
}

const REPS_TYPES: readonly TrackingType[] = ['reps_weight', 'reps_bodyweight', 'reps_assisted'];

/** LOCALlift kannte nur Wiederholungen mit Gewicht: die passende Wiederholungsart der zugeordneten Übung. */
function localiftTracking(
  exercise: ParsedEntry['exercise'],
  library: Pick<LibraryExercise, 'defaultTrackingType' | 'trackingTypes'>,
): ParsedEntry['exercise'] {
  const type =
    [library.defaultTrackingType, ...library.trackingTypes].find(
      (candidate): candidate is TrackingType => REPS_TYPES.includes(candidate as TrackingType),
    ) ?? 'reps_weight';
  return { ...exercise, trackingType: type, sets: exercise.sets.map((set) => shapeSet(set, type)) };
}

// --- Hilfen --------------------------------------------------------------------------------------------------------

function invalid(): never {
  throw new PlanFileError('invalid');
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function object(value: unknown): Record<string, unknown> {
  if (!isObject(value)) invalid();
  return value;
}

function array(value: unknown): unknown[] {
  if (!Array.isArray(value)) invalid();
  return value;
}

function optionalString(value: unknown, max: number): string | undefined {
  if (value === undefined || value === null) return undefined;
  if (typeof value !== 'string' || value.trim().length > max) invalid();
  return value.trim();
}

function requiredString(value: unknown, max: number): string {
  const text = optionalString(value, max);
  if (!text) invalid();
  return text;
}

function slugOf(value: unknown): string {
  const slug = requiredString(value, 200);
  if (!/^[a-z0-9][a-z0-9-]*$/.test(slug)) invalid();
  return slug;
}

function planName(value: unknown): string {
  return requiredString(value, PLAN_LIMITS.name);
}

function description(value: unknown): string | null {
  return optionalString(value, PLAN_LIMITS.description) || null;
}

/** Unbekannte Tags (LOCALlift kannte freie Tags) fallen weg. */
function tags(value: unknown): PlanTag[] {
  const list = array(value ?? []).filter((tag): tag is string => typeof tag === 'string');
  const known = new Set(list.map((tag) => normalizeSearchText(tag).replaceAll(' ', '_')));
  return PLAN_TAGS.filter((tag) => known.has(tag));
}

function enumValue(value: unknown, allowed: readonly string[]): string {
  if (typeof value !== 'string' || !allowed.includes(value)) invalid();
  return value;
}

function enumList(value: unknown, allowed: readonly string[], max = allowed.length): string[] {
  const list = array(value).map((item) => enumValue(item, allowed));
  if (list.length > max || new Set(list).size !== list.length) invalid();
  return list;
}

function optionalParams(value: unknown): Record<string, number | string | boolean> | undefined {
  if (value === undefined || value === null) return undefined;
  const params = object(value);
  if (Object.keys(params).length > 20) invalid();
  for (const [key, item] of Object.entries(params)) {
    if (!/^[a-zA-Z][a-zA-Z0-9]{0,39}$/.test(key)) invalid();
    if (
      typeof item === 'number'
        ? !Number.isFinite(item)
        : !['string', 'boolean'].includes(typeof item)
    )
      invalid();
    if (typeof item === 'string' && item.length > 100) invalid();
  }
  return params as Record<string, number | string | boolean>;
}

function compact<T extends object>(value: T): T {
  return Object.fromEntries(
    Object.entries(value).filter(([, item]) => item !== undefined && item !== null),
  ) as T;
}
