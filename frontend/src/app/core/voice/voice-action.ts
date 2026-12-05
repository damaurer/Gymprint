import { type WeightUnit, kgToUnit, unitToKg } from '../format/weight';
import type { TrackingType } from '../plans/set-fields';
import type { PlanValueField, SetValues } from '../workout/workout';
import { type SpokenKind, type SpokenValue, seconds } from './voice-command';

/**
 * Ausführung gesprochener Werte (docs/02 §4.3a Stufe 5, FA-VOICE-04, FA-VOICE-05, #74): Welche Zahl welches Feld des
 * aktiven Satzes meint und ob sie plausibel ist. Gespeichert wird danach über dieselben Aktionen wie beim Tippen.
 */

const FIELD_OF_KIND: Readonly<Record<SpokenKind, PlanValueField>> = {
  weight: 'weightKg',
  reps: 'reps',
  time: 'durationSeconds',
  distance: 'distanceMeters',
  level: 'intensityValue',
  rounds: 'rounds',
};

/** Reihenfolge für Zahlen ohne Einheit bei Gleichstand: „acht mal achtzig“ = 8 Wiederholungen, 80 kg. */
const OPEN_ORDER: readonly PlanValueField[] = [
  'reps',
  'weightKg',
  'durationSeconds',
  'distanceMeters',
  'intensityValue',
  'rounds',
];

export interface ResolveContext {
  readonly trackingType: TrackingType;
  /** Felder der Erfassungsart (`valueFields`). */
  readonly fields: readonly PlanValueField[];
  /** Werte, gegen die Zahlen ohne Einheit zugeordnet werden (aktiver bzw. zu korrigierender Satz). */
  readonly current: SetValues;
  readonly unit: WeightUnit;
}

/** Wert in der Speicherform: Gewicht in kg, Zeit in Sekunden, Strecke in Metern. */
function stored(field: PlanValueField, spoken: SpokenValue, context: ResolveContext): number {
  switch (field) {
    case 'weightKg': {
      const unit: WeightUnit =
        spoken.unit === 'kg' ? 'kg' : spoken.unit === 'lbs' ? 'lb' : context.unit;
      return unitToKg(spoken.value, unit);
    }
    case 'durationSeconds':
      // Ausdauer zählt in Minuten, Halten und Intervall in Sekunden
      if (!spoken.unit && context.trackingType === 'endurance')
        return Math.round(spoken.value * 60);
      return spoken.value < 0 ? -seconds({ ...spoken, value: -spoken.value }) : seconds(spoken);
    case 'distanceMeters':
      return Math.round(spoken.unit === 'km' ? spoken.value * 1000 : spoken.value);
    default:
      return spoken.value;
  }
}

/** Abstand einer Zahl zum bisherigen Wert des Felds (logarithmisch); Bruchteile passen nicht zu Wiederholungen. */
function cost(field: PlanValueField, value: number, context: ResolveContext): number {
  if ((field === 'reps' || field === 'rounds') && !Number.isInteger(value)) return 100;
  const current = context.current[field];
  if (!current || current <= 0 || value <= 0) return 1;
  const shown = field === 'weightKg' ? kgToUnit(current, context.unit) : current;
  return Math.abs(Math.log(value / shown));
}

function permutations<T>(items: readonly T[], length: number): T[][] {
  if (length === 0) return [[]];
  const result: T[][] = [];
  items.forEach((item, index) => {
    const rest = [...items.slice(0, index), ...items.slice(index + 1)];
    for (const tail of permutations(rest, length - 1)) result.push([item, ...tail]);
  });
  return result;
}

/**
 * Ordnet gesprochene Werte den Feldern zu: mit Einheit bzw. Befehlswort direkt, ohne nach dem bisherigen Wert (80 kg ×
 * 8: „zwölf“ sind Wiederholungen, „fünfundachtzig“ ist das Gewicht). `delta` ändert um den Betrag (ohne Einheit das
 * Gewicht, sonst das erste Feld). `null`, wenn ein Wert zu keinem Feld der Übung passt.
 */
export function resolveValues(
  spoken: readonly SpokenValue[],
  context: ResolveContext,
  delta = false,
): SetValues | null {
  const result: Partial<Record<PlanValueField, number>> = {};
  const open: SpokenValue[] = [];
  for (const value of spoken) {
    if (!value.kind) {
      open.push(value);
      continue;
    }
    const field = FIELD_OF_KIND[value.kind];
    if (!context.fields.includes(field) || result[field] !== undefined) return null;
    result[field] = stored(field, value, context);
  }
  const candidates = OPEN_ORDER.filter(
    (field) => context.fields.includes(field) && result[field] === undefined,
  );
  if (open.length > candidates.length) return null;
  if (delta) {
    const order = candidates.includes('weightKg')
      ? ['weightKg' as const, ...candidates.filter((field) => field !== 'weightKg')]
      : candidates;
    open.forEach((value, index) => (result[order[index]!] = stored(order[index]!, value, context)));
  } else if (open.length > 0) {
    let best: PlanValueField[] = [];
    let bestCost = Infinity;
    for (const fields of permutations(candidates, open.length)) {
      const total = fields.reduce(
        (sum, field, index) => sum + cost(field, open[index]!.value, context),
        0,
      );
      if (total < bestCost - 1e-9) {
        best = fields;
        bestCost = total;
      }
    }
    best.forEach((field, index) => (result[field] = stored(field, open[index]!, context)));
  }
  if (!delta) return result;
  // Um den Betrag: zum bisherigen Wert dazu, nie unter null
  const changed: Partial<Record<PlanValueField, number>> = {};
  for (const [field, amount] of Object.entries(result) as [PlanValueField, number][]) {
    const base = context.current[field] ?? 0;
    changed[field] =
      field === 'weightKg'
        ? Math.max(
            0,
            unitToKg(kgToUnit(base, context.unit) + kgToUnit(amount, context.unit), context.unit),
          )
        : Math.max(0, base + amount);
  }
  return changed;
}

/** Grenzen und Schritte je Feld in der Anzeigeform (Gewicht in der gewählten Einheit). */
export interface PlausibilityLimits {
  readonly unit: WeightUnit;
  min(field: PlanValueField): number;
  max(field: PlanValueField): number;
  step(field: PlanValueField): number;
}

/** Ergebnis der Prüfung: plausibel, Rückfrage zu einem Feld oder außerhalb der Grenzen (nicht speicherbar). */
export type Plausibility =
  | { readonly kind: 'ok' }
  | { readonly kind: 'ask'; readonly field: PlanValueField; readonly value: number }
  | { readonly kind: 'range'; readonly field: PlanValueField };

/** Mehr Wiederholungen gelten als Verhörer (docs/02 §4.3a). */
export const MAX_PLAUSIBLE_REPS = 50;
/** Abweichung vom Vergleichsgewicht, ab der nachgefragt wird (FA-VOICE-04). */
export const MAX_WEIGHT_DEVIATION = 0.5;

/**
 * Prüft gesprochene Werte (FA-VOICE-04, FA-VOICE-05): außerhalb der Grenzen des Felds nicht speicherbar; Rückfrage bei
 * mehr als 50 Wiederholungen, bei mehr als 50 % Abweichung vom Vergleichsgewicht (letzter Satz der Übung, sonst letztes
 * Training, sonst Vorbelegung) und bei einem Gewicht abseits der Gewichtsschritte.
 */
export function checkPlausible(
  values: SetValues,
  reference: SetValues | undefined,
  limits: PlausibilityLimits,
): Plausibility {
  const fields = Object.keys(values) as PlanValueField[];
  for (const field of fields) {
    const value = values[field]!;
    const shown = field === 'weightKg' ? kgToUnit(value, limits.unit) : value;
    if (shown < limits.min(field) || shown > limits.max(field)) return { kind: 'range', field };
  }
  const reps = values.reps;
  if (reps !== undefined && reps > MAX_PLAUSIBLE_REPS)
    return { kind: 'ask', field: 'reps', value: reps };
  const weight = values.weightKg;
  if (weight !== undefined) {
    const before = reference?.weightKg;
    if (before && before > 0 && Math.abs(weight - before) / before > MAX_WEIGHT_DEVIATION)
      return { kind: 'ask', field: 'weightKg', value: weight };
    const shown = kgToUnit(weight, limits.unit);
    const step = limits.step('weightKg');
    const steps = shown / step;
    if (step > 0 && Math.abs(steps - Math.round(steps)) > 0.01)
      return { kind: 'ask', field: 'weightKg', value: weight };
  }
  return { kind: 'ok' };
}
