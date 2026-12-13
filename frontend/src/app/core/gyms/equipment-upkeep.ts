import type { EquipmentStatus, GymEquipment } from './equipment';
import type { Executable } from './executability';

/**
 * Pflege nebenbei (#87, FA-GYM-10 bis FA-GYM-13, ADR 0060): Regeln für die Gerätemeldung beim Überspringen, die Frage
 * „Stimmt das noch?“ nach dem Training und den Stand einer Meldung. Die Auswahl der Frage entspricht
 * `ConfirmationQuestionRules` auf dem Server (gemeinsame Fälle in `docs/formate/bestaetigungsfrage-fixtures.json`).
 */

/** Startwerte wie `gymprint.gym.reports` (docs/03 B4). */
export const QUESTION_AFTER_DAYS = 30;
export const UNVERIFIED_DAYS = 90;
export const REPORT_EFFECTIVE_HOURS = 48;
/** Nach „Überspringen“ wird dasselbe Gerät so lange nicht erneut gefragt. */
export const QUESTION_SNOOZE_DAYS = 14;

const DAY_MS = 24 * 60 * 60_000;

/** Ein Gerät, wie die Person es sieht (Eingabe der Regel). */
export interface QuestionDevice {
  readonly id: string;
  readonly name: string;
  readonly status: string;
  readonly ownReport: string | null;
  readonly pendingByOthers: boolean;
  readonly lastConfirmedAt: string | null;
  readonly exerciseIds: readonly string[];
}

/** Wie `String.compareTo` in Java (UTF-16-Codeeinheiten). */
const byCode = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0);

/**
 * Höchstens ein Gerät für „Stimmt das noch?“: Geräte des Gyms mit einer Übung des Trainings, nicht entfernt, ohne
 * eigene offene Meldung und nicht übersprungen; offene Meldungen anderer zuerst (immer in Frage), sonst nur Geräte,
 * die nie oder vor mindestens `questionAfterDays` bestätigt wurden, am längsten nicht bestätigte zuerst.
 */
export function chooseQuestion<T extends QuestionDevice>(
  devices: readonly T[],
  sessionExercises: ReadonlySet<string>,
  excluded: ReadonlySet<string>,
  now: Date,
  questionAfterDays = QUESTION_AFTER_DAYS,
): T | null {
  const threshold = now.getTime() - questionAfterDays * DAY_MS;
  const candidates = devices.filter(
    (device) =>
      device.status !== 'removed' &&
      device.ownReport === null &&
      !excluded.has(device.id) &&
      device.exerciseIds.some((id) => sessionExercises.has(id)) &&
      (device.pendingByOthers ||
        device.lastConfirmedAt === null ||
        Date.parse(device.lastConfirmedAt) <= threshold),
  );
  const confirmed = (device: T) =>
    device.lastConfirmedAt === null ? -Infinity : Date.parse(device.lastConfirmedAt);
  return (
    [...candidates].sort(
      (a, b) =>
        Number(b.pendingByOthers) - Number(a.pendingByOthers) ||
        confirmed(a) - confirmed(b) ||
        byCode(a.name.toLowerCase(), b.name.toLowerCase()) ||
        byCode(a.id, b.id),
    )[0] ?? null
  );
}

/** Ein Gym-Gerät als Eingabe der Regel. */
export function questionDevice(item: GymEquipment): QuestionDevice {
  return {
    id: item.id,
    name: item.name,
    status: item.status,
    ownReport: item.ownReport ?? null,
    pendingByOthers: item.pendingByOthers === true,
    lastConfirmedAt: item.lastConfirmedAt ?? null,
    exerciseIds: item.exerciseIds,
  };
}

/** Antworten auf „Stimmt das noch?“ nach Zustand (Klärung #23 Punkt 2). */
export type QuestionAnswer = 'confirm' | 'defective' | 'stillDefective' | 'available' | 'removed';

export function questionAnswers(item: Pick<GymEquipment, 'status'>): readonly QuestionAnswer[] {
  return item.status === 'defective'
    ? ['stillDefective', 'available', 'removed']
    : ['confirm', 'defective', 'removed'];
}

/** Status, den eine Antwort meldet; `null` bei „Ja“ (Bestätigen). */
export function answerStatus(answer: QuestionAnswer): EquipmentStatus | null {
  switch (answer) {
    case 'confirm':
      return null;
    case 'defective':
    case 'stillDefective':
      return 'defective';
    case 'available':
      return 'available';
    case 'removed':
      return 'removed';
  }
}

/** Status einer Meldung aus dem Grund beim Überspringen (FA-GYM-10); andere Gründe melden nichts. */
export function skipStatus(reason: string): EquipmentStatus | null {
  if (reason === 'equipment_broken') return 'defective';
  if (reason === 'equipment_missing') return 'removed';
  return null;
}

/** Geräte im Gym, über die die Übung ausführbar ist (für die Person), in der Reihenfolge der Ausführbarkeit. */
export function devicesFor(
  exerciseId: string,
  executable: readonly Executable[] | null,
  equipment: readonly GymEquipment[],
): GymEquipment[] {
  const entry = executable?.find((item) => item.exerciseId === exerciseId);
  if (!entry) return [];
  return entry.equipmentIds
    .map((id) => equipment.find((item) => item.id === id))
    .filter((item): item is GymEquipment => !!item);
}

/**
 * Welches Gerät die Meldung beim Überspringen trifft: das einzige passende, sonst das zuletzt genutzte (verknüpft in
 * den Geräteeinstellungen). `ask`: mehrere ohne bekanntes, die Zusammenfassung fragt einmal nach; `none`: keins.
 */
export function skipTarget(
  candidates: readonly GymEquipment[],
  lastUsedId: string | null,
): GymEquipment | 'ask' | 'none' {
  if (candidates.length === 0) return 'none';
  if (candidates.length === 1) return candidates[0]!;
  return candidates.find((item) => item.id === lastUsedId) ?? 'ask';
}

/** „Ungeprüft“ (FA-GYM-12): nie bestätigt oder seit über 90 Tagen nicht. */
export function isUnchecked(
  item: Pick<GymEquipment, 'unverified' | 'stale' | 'lastConfirmedAt'>,
  now: Date,
): boolean {
  if (item.unverified || item.stale) return true;
  if (!item.lastConfirmedAt) return false;
  return Date.parse(item.lastConfirmedAt) < now.getTime() - UNVERIFIED_DAYS * DAY_MS;
}

/**
 * Stand einer Meldung für `GeraetBearbeiten` und die Gym-Seite: eigene offene Meldung („gilt für dich sofort“), offene
 * Meldung anderer mit „wirksam für alle ab“ oder wirksam (Status am Gerät).
 */
export type ReportState =
  | { readonly kind: 'own'; readonly status: EquipmentStatus; readonly effectiveAt: string | null }
  | {
      readonly kind: 'pending';
      readonly status: EquipmentStatus;
      readonly effectiveAt: string | null;
    }
  | { readonly kind: 'effective'; readonly status: EquipmentStatus };

export function reportState(item: GymEquipment): ReportState | null {
  if (item.ownReport && item.ownReport !== 'available')
    return { kind: 'own', status: item.ownReport, effectiveAt: item.pendingEffectiveAt ?? null };
  if (item.pendingStatus && item.pendingByOthers)
    return {
      kind: 'pending',
      status: item.pendingStatus,
      effectiveAt: item.pendingEffectiveAt ?? null,
    };
  const effective = item.effectiveStatus ?? item.status;
  if (effective !== 'available') return { kind: 'effective', status: effective };
  return null;
}

/**
 * Darf die Person das Gerät sofort für alle entfernen (ADR 0119)? Ja, wenn sie es hinzugefügt hat (`removable` vom
 * Server), es nie bestätigt wurde oder es in einem Homegym steht, das sie pflegen darf. Sonst ist „Aus dem Gym nehmen“
 * eine Stimme; die Administration entfernt über `EquipmentStore.removeAsAdmin`.
 */
export function canRemoveAtOnce(item: GymEquipment, homegym = false): boolean {
  return homegym || item.unverified || item.removable === true;
}
