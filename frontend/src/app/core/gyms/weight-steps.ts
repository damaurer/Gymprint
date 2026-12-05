import type { GymEquipment } from './equipment';
import type { Executable } from './executability';

/**
 * Gewichtsschritte vom Gerät im Gym (#86, FA-LOG-02, FR-17, ADR 0059): Plus und Minus im Training und die Schritte im
 * Konfigurator folgen dem Gerät, über das die Übung im aktuellen Gym ausführbar ist. Bei mehreren Geräten das zuletzt
 * genutzte, sonst das mit dem kleinsten Schritt; ohne passendes Gerät gelten die Standardwerte je Equipment-Klasse
 * (`weightStep` in `core/plans/set-fields.ts`).
 */
export interface DeviceStep {
  /** Schrittweite in kg. */
  readonly kg: number;
  /** Name des Geräts für die Anzeige („2,5-kg-Schritte · Kabelturm“). */
  readonly device: string;
  readonly equipmentId: string;
}

/** Gerät mit Schritt für eine Übung; `null` ohne ausführbares Gerät mit Schrittweite. */
export function deviceStep(
  exerciseId: string,
  executable: readonly Executable[] | null,
  equipment: readonly GymEquipment[],
  lastUsedEquipmentId?: string | null,
): DeviceStep | null {
  const entry = executable?.find((item) => item.exerciseId === exerciseId);
  if (!entry) return null;
  const devices = equipment.filter(
    (item) =>
      entry.equipmentIds.includes(item.id) && item.weightStep !== null && item.weightStep > 0,
  );
  if (devices.length === 0) return null;
  const chosen =
    devices.find((item) => item.id === lastUsedEquipmentId) ??
    [...devices].sort(
      (a, b) =>
        a.weightStep! - b.weightStep! || a.name.localeCompare(b.name) || (a.id < b.id ? -1 : 1),
    )[0]!;
  return { kg: chosen.weightStep!, device: chosen.name, equipmentId: chosen.id };
}

/**
 * Rundet ein Gewicht auf die Schritte des Geräts (FR-17); ein Gewicht über 0 wird nie zu 0. Zwei Nachkommastellen, wie
 * Gewichte am Gerät geführt werden.
 */
export function roundToStep(valueKg: number, stepKg: number | undefined): number {
  if (!stepKg || stepKg <= 0 || !Number.isFinite(valueKg)) return valueKg;
  const rounded = Math.round(valueKg / stepKg) * stepKg;
  const result = valueKg > 0 && rounded <= 0 ? stepKg : rounded;
  return Math.round(result * 100) / 100;
}
