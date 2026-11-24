/** Gewichtseinheit der Anzeige; gespeichert wird immer kg (FR-06). */
export type WeightUnit = 'kg' | 'lb';

/** Internationales Pfund, exakt. */
export const KG_PER_LB = 0.45359237;

/** Schrittweite der Gewichtseingabe je Einheit (Standard ohne Gerätedaten). */
export const WEIGHT_STEP: Record<WeightUnit, number> = { kg: 2.5, lb: 5 };

/**
 * Rundet auf eine Nachkommastelle, kaufmännisch und ohne Binärfehler (0,05 → 0,1; 82,25 → 82,3).
 * Grundlage für Volumen und Bestleistungen, deshalb an einer Stelle.
 */
export function roundTenth(value: number): number {
  const scaled = Math.round(Math.abs(value) * 10 + 1e-9) / 10;
  return Math.sign(value) * scaled || 0;
}

/** Speicherwert in kg, eine Nachkommastelle. */
export function normalizeKg(kg: number): number {
  return roundTenth(kg);
}

/** Anzeigewert in der gewählten Einheit, eine Nachkommastelle. */
export function kgToUnit(kg: number, unit: WeightUnit): number {
  return unit === 'kg' ? roundTenth(kg) : roundTenth(kg / KG_PER_LB);
}

/**
 * Eingabe in der gewählten Einheit zurück nach kg. Weil die Anzeige in lb auf 0,1 lb (≈ 0,045 kg)
 * genau ist, ergibt kg → lb → kg wieder denselben Speicherwert; der Wechsel der Einheit ändert ihn nie.
 */
export function unitToKg(value: number, unit: WeightUnit): number {
  return unit === 'kg' ? roundTenth(value) : roundTenth(value * KG_PER_LB);
}
