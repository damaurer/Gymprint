/** Name wie `GymChangeSyncHandler` (ADR 0061). */
export const GYM_CHANGE_ENTITY = 'gym-change';

/** Arten wie `GymChangeService` auf dem Server; Texte über `gyms.history.kind.<art>`. */
export const GYM_CHANGE_KINDS = [
  'gym-created',
  'gym-changed',
  'equipment-model-created',
  'equipment-model-changed',
  'equipment-model-exercises-added',
  'equipment-model-exercises-removed',
  'equipment-added',
  'equipment-changed',
  'manufacturer-data',
  'gym-manufacturers-changed',
  'equipment-removed',
  'equipment-restored',
  'equipment-status-changed',
  'exercise-override-set',
  'exercise-override-cleared',
] as const;
export type GymChangeKind = (typeof GYM_CHANGE_KINDS)[number];

/** Gründe einer Missbrauchsmeldung (`GymAbuseReports.REASONS`); Texte über `gyms.report.reason.<grund>`. */
export const ABUSE_REASONS = [
  'wrong_data',
  'vandalism',
  'not_existing',
  'duplicate',
  'other',
] as const;
export type AbuseReason = (typeof ABUSE_REASONS)[number];

/** Längster Text einer Missbrauchsmeldung (wie der Server). */
export const ABUSE_TEXT_MAX = 1000;

/**
 * Ein Eintrag im Änderungsverlauf eines Gyms (#88, FA-GYM-14). Nie mit Person: Wer geändert hat, sieht niemand (E-19,
 * E-59), nur „von einem Mitglied“.
 */
export interface GymChange {
  readonly id: string;
  readonly version?: number;
  readonly gymId: string;
  readonly equipmentId: string | null;
  /** Aktueller Name des Geräts (auch nach dem Entfernen), sonst `null`. */
  readonly equipmentName: string | null;
  readonly kind: string;
  readonly oldValue: Readonly<Record<string, unknown>> | null;
  readonly newValue: Readonly<Record<string, unknown>> | null;
  readonly changedAt: string;
  /** Eine spätere Änderung hat diese zurückgenommen. */
  readonly undone: boolean;
  /** Diese Änderung nimmt die genannte zurück. */
  readonly revertsId: string | null;
  /** Die Art lässt sich zurücknehmen (ob sich der Wert seither geändert hat, prüft erst das Rückgängig). */
  readonly revertible: boolean;
  /** Von der Administration (Moderation, #90), sonst „von einem Mitglied“. */
  readonly byAdmin: boolean;
}

/** Einträge der Moderation (#90) ohne Felder zum Vergleichen; die Art sagt alles. */
export const MODERATION_KINDS: ReadonlySet<string> = new Set([
  'moderation-kept',
  'gym-blocked',
  'gym-unblocked',
  'gym-merged',
  'equipment-model-replaced',
]);

export function toGymChange(raw: Readonly<Record<string, unknown>>): GymChange {
  return {
    id: String(raw['id']),
    version: typeof raw['version'] === 'number' ? raw['version'] : undefined,
    gymId: String(raw['gymId']),
    equipmentId: typeof raw['equipmentId'] === 'string' ? raw['equipmentId'] : null,
    equipmentName: typeof raw['equipmentName'] === 'string' ? raw['equipmentName'] : null,
    kind: String(raw['kind']),
    oldValue: objectOrNull(raw['oldValue']),
    newValue: objectOrNull(raw['newValue']),
    changedAt: String(raw['changedAt']),
    undone: raw['undone'] === true,
    revertsId: typeof raw['revertsId'] === 'string' ? raw['revertsId'] : null,
    revertible: raw['revertible'] === true,
    byAdmin: raw['byAdmin'] === true,
  };
}

/** Neueste zuerst (wie der Server), bei gleicher Zeit nach ID. */
export function newestFirst(a: GymChange, b: GymChange): number {
  if (a.changedAt !== b.changedAt) return a.changedAt < b.changedAt ? 1 : -1;
  return a.id < b.id ? 1 : a.id > b.id ? -1 : 0;
}

/** Arten, die Werte eines Geräts ändern (für „dazwischen geändert“). */
const DEVICE_KINDS = new Set([
  'equipment-added',
  'equipment-changed',
  'equipment-removed',
  'equipment-restored',
  'equipment-status-changed',
]);
const OVERRIDE_KINDS = new Set(['exercise-override-set', 'exercise-override-cleared']);

/**
 * Spätere, nicht zurückgenommene Änderungen am selben Objekt (Gerät, Stammdaten oder Anpassung derselben Übung), so
 * wie der Server sie beim Rückgängig als Konflikt meldet. Grundlage der Rückfrage vor dem Senden; der Server prüft
 * beim Eingang erneut gegen den aktuellen Wert.
 */
export function changedSince(change: GymChange, all: readonly GymChange[]): GymChange[] {
  return all
    .filter(
      (other) =>
        other.id !== change.id &&
        !other.undone &&
        other.gymId === change.gymId &&
        newestFirst(other, change) < 0 &&
        sameTarget(change, other),
    )
    .sort((a, b) => -newestFirst(a, b));
}

function sameTarget(change: GymChange, other: GymChange): boolean {
  if (OVERRIDE_KINDS.has(change.kind)) {
    return (
      OVERRIDE_KINDS.has(other.kind) &&
      other.equipmentId === change.equipmentId &&
      exerciseOf(other) === exerciseOf(change)
    );
  }
  if (change.equipmentId)
    return other.equipmentId === change.equipmentId && DEVICE_KINDS.has(other.kind);
  return change.kind === 'gym-changed' && other.kind === 'gym-changed';
}

/** Übung einer Anpassung (alte oder neue Werte). */
export function exerciseOf(change: GymChange): string | null {
  const value = change.newValue?.['exerciseId'] ?? change.oldValue?.['exerciseId'];
  return typeof value === 'string' ? value : null;
}

/** Felder, die eine Zeile als „alt → neu“ zeigt (ohne interne wie `modelId`, `reason` oder Kennzeichen). */
const HIDDEN_FIELDS = new Set([
  'id',
  'gymId',
  'equipmentId',
  'modelId',
  'reason',
  'copiedFrom',
  'exerciseId',
  'weightMinCustom',
  'weightMaxCustom',
  'weightStepCustom',
  'providerId',
  'exerciseIds',
  'adjustments',
  'exercisesAdded',
]);

/** Geänderte Felder in Anzeigereihenfolge (nur, was sich unterscheidet; Anlegen zeigt nichts davon). */
export function changedFields(change: GymChange): string[] {
  if (
    change.kind === 'equipment-added' ||
    change.kind === 'gym-created' ||
    MODERATION_KINDS.has(change.kind)
  )
    return [];
  const keys = new Set([
    ...Object.keys(change.oldValue ?? {}),
    ...Object.keys(change.newValue ?? {}),
  ]);
  return [...keys].filter(
    (key) =>
      !HIDDEN_FIELDS.has(key) &&
      JSON.stringify(change.oldValue?.[key] ?? null) !==
        JSON.stringify(change.newValue?.[key] ?? null),
  );
}

/** Tag eines Eintrags (lokales Datum, `YYYY-MM-DD`) für die Gruppierung nach Datum. */
export function dayOf(changedAt: string): string {
  const date = new Date(changedAt);
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${date.getFullYear()}-${month}-${day}`;
}

/** Nach Tag gruppiert, Reihenfolge der Einträge bleibt. */
export function groupByDay(changes: readonly GymChange[]): { day: string; changes: GymChange[] }[] {
  const groups: { day: string; changes: GymChange[] }[] = [];
  for (const change of changes) {
    const day = dayOf(change.changedAt);
    const last = groups.at(-1);
    if (last?.day === day) last.changes.push(change);
    else groups.push({ day, changes: [change] });
  }
  return groups;
}

function objectOrNull(value: unknown): Readonly<Record<string, unknown>> | null {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : null;
}
