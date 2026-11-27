/**
 * Reine Hilfsfunktionen der Diagrammbausteine (#78, ADR 0051): Skalen, „schöne“ Achsenteilung, Abstände,
 * Lücken und Stapel. Ohne Angular und ohne DOM, damit sie einzeln getestet werden können.
 */

/** Achsenteilung: Wertebereich der Achse und die beschrifteten Werte. */
export interface Ticks {
  readonly min: number;
  readonly max: number;
  readonly step: number;
  readonly values: readonly number[];
}

/** Lage einer Säule bzw. eines Punkts auf der waagerechten Achse. */
export interface Band {
  readonly x: number;
  readonly width: number;
  readonly center: number;
}

/** Durchgehender Abschnitt einer Linie ohne fehlende Werte (Indizes einschließlich). */
export interface Segment {
  readonly start: number;
  readonly end: number;
}

/** Unter- und Obergrenze eines gestapelten Anteils. */
export interface Stacked {
  readonly y0: number;
  readonly y1: number;
}

const NICE_FACTORS = [1, 2, 2.5, 5, 10];

/** Gerundet auf die Genauigkeit der Schrittweite, damit 0,1 + 0,2 als 0,3 erscheint. */
function tidy(value: number, step: number): number {
  const digits = Math.max(0, -Math.floor(Math.log10(step)) + 1);
  return Number(value.toFixed(Math.min(digits, 12)));
}

/** Kleinste „schöne“ Schrittweite (1, 2, 2,5 oder 5 mal Zehnerpotenz), die den Bereich mit höchstens `count` Schritten teilt. */
export function niceStep(range: number, count: number): number {
  if (!(range > 0) || !(count > 0)) return 1;
  const raw = range / count;
  const power = 10 ** Math.floor(Math.log10(raw));
  const factor = NICE_FACTORS.find((f) => f * power >= raw - 1e-12 * power) ?? 10;
  return factor * power;
}

/** Nachkommastellen einer Schrittweite (0,25 → 2), damit Achsenwerte nicht gerundet doppelt erscheinen. */
export function stepDecimals(step: number): number {
  if (!(step > 0) || !Number.isFinite(step)) return 0;
  const text = String(Number(step.toPrecision(12)));
  if (text.includes('e-')) return Number(text.split('e-')[1]);
  return text.includes('.') ? text.split('.')[1].length : 0;
}

/** Nur ganze Zahlen (Anzahlen wie Trainings je Woche): Die Achse teilt dann nicht feiner als 1. */
export function allIntegers(values: readonly (number | null | undefined)[]): boolean {
  return values.every((value) => value === null || value === undefined || Number.isInteger(value));
}

/**
 * Achsenteilung mit höchstens `count` Abschnitten. Mit `zero` beginnt die Achse bei 0 (Säulen), sonst nahe am
 * kleinsten Wert (Verlauf je Übung). Ein einzelner Wert oder lauter gleiche Werte bekommen trotzdem einen Bereich.
 * Mit `integer` ist die Schrittweite mindestens 1 (keine Achsenwerte wie „0,25 Trainings“).
 */
export function niceTicks(
  min: number,
  max: number,
  count = 4,
  zero = true,
  integer = false,
): Ticks {
  let low = zero ? Math.min(0, min) : min;
  let high = zero ? Math.max(0, max) : max;
  if (!Number.isFinite(low) || !Number.isFinite(high)) {
    low = 0;
    high = 1;
  }
  if (high === low) {
    if (high === 0) high = 1;
    else if (zero || low <= 0) high = low + Math.abs(low);
    else low = 0;
  }
  const step = integer ? Math.max(1, niceStep(high - low, count)) : niceStep(high - low, count);
  const start = tidy(Math.floor(low / step + 1e-9) * step, step);
  const end = tidy(Math.ceil(high / step - 1e-9) * step, step);
  const values: number[] = [];
  for (let i = 0; start + i * step <= end + step / 1e6; i++)
    values.push(tidy(start + i * step, step));
  return { min: start, max: end, step, values };
}

/** Lineare Skala vom Wertebereich auf Bildpunkte; ein leerer Bereich legt alles in die Mitte. */
export function linear(
  domain: readonly [number, number],
  range: readonly [number, number],
): (value: number) => number {
  const [d0, d1] = domain;
  const [r0, r1] = range;
  if (d1 === d0) return () => (r0 + r1) / 2;
  const factor = (r1 - r0) / (d1 - d0);
  return (value) => r0 + (value - d0) * factor;
}

/**
 * Teilt `width` in `count` gleich breite Bänder; `gap` ist der Anteil eines Bands, der als Abstand frei bleibt
 * (0 für Punkte einer Linie, die dann an den Rändern liegen).
 */
export function bands(count: number, width: number, gap = 0.3): readonly Band[] {
  if (count <= 0 || width <= 0) return [];
  if (gap === 0) {
    const step = count > 1 ? width / (count - 1) : 0;
    return Array.from({ length: count }, (_, i) => {
      const center = count > 1 ? i * step : width / 2;
      return { x: center, width: 0, center };
    });
  }
  const step = width / count;
  const inner = step * (1 - gap);
  return Array.from({ length: count }, (_, i) => {
    const x = i * step + (step - inner) / 2;
    return { x, width: inner, center: x + inner / 2 };
  });
}

/** Index des Bands, dessen Mitte `x` am nächsten liegt (Antippen und waagerechtes Wischen). */
export function nearestIndex(centers: readonly number[], x: number): number {
  let best = -1;
  let distance = Infinity;
  centers.forEach((center, index) => {
    const d = Math.abs(center - x);
    if (d < distance) {
      best = index;
      distance = d;
    }
  });
  return best;
}

/**
 * Höchstens `max` Indizes aus `count` Einträgen in gleichen Abständen, immer mit dem ersten und dem letzten Eintrag
 * (Beschriftung der waagerechten Achse). Ein Index, der dem letzten näher als eine Schrittweite käme, entfällt,
 * damit sich Beschriftungen nicht überlappen.
 */
export function spread(count: number, max: number): readonly number[] {
  if (count <= 0 || max <= 0) return [];
  if (count <= max) return Array.from({ length: count }, (_, i) => i);
  if (max === 1) return [count - 1];
  const step = Math.ceil((count - 1) / (max - 1));
  const result: number[] = [];
  for (let i = 0; i < count - 1 && count - 1 - i >= step; i += step) result.push(i);
  return [...result, count - 1];
}

/** Dünnt sortierte Achsenmarken auf höchstens `max` aus, gleichmäßig über ihre Reihenfolge. */
export function thin<T>(items: readonly T[], max: number): readonly T[] {
  return spread(items.length, max).map((i) => items[i]);
}

/** Durchgehende Abschnitte ohne fehlende Werte: Eine Linie hat dort Lücken, wo Werte fehlen. */
export function segments(values: readonly (number | null)[]): readonly Segment[] {
  const result: Segment[] = [];
  let start = -1;
  values.forEach((value, i) => {
    if (value === null || !Number.isFinite(value)) {
      if (start >= 0) result.push({ start, end: i - 1 });
      start = -1;
    } else if (start < 0) {
      start = i;
    }
  });
  if (start >= 0) result.push({ start, end: values.length - 1 });
  return result;
}

/**
 * Stapelt Reihen je Index übereinander (Reihenfolge der Reihen von unten nach oben). Fehlende und negative
 * Werte zählen als 0; ausgeblendete Reihen übergibt der Aufrufer gar nicht.
 */
export function stack(
  series: readonly (readonly (number | null)[])[],
): readonly (readonly Stacked[])[] {
  const length = Math.max(0, ...series.map((values) => values.length));
  const base = new Array<number>(length).fill(0);
  return series.map((values) =>
    Array.from({ length }, (_, i) => {
      const value = Math.max(0, values[i] ?? 0);
      const y0 = base[i];
      base[i] = y0 + value;
      return { y0, y1: base[i] };
    }),
  );
}

/** Summe je Index über alle Reihen (Höhe gestapelter Säulen). */
export function totals(series: readonly (readonly (number | null)[])[]): readonly number[] {
  const length = Math.max(0, ...series.map((values) => values.length));
  return Array.from({ length }, (_, i) =>
    series.reduce((sum, values) => sum + Math.max(0, values[i] ?? 0), 0),
  );
}

/**
 * Abstufung 0 bis `steps` für das Kalenderraster: 0 heißt kein Training, sonst gleich breite Stufen bis zum
 * größten Wert (vier Abstufungen der Akzentfarbe, docs/04 §5.8b).
 */
export function level(value: number | null | undefined, max: number, steps = 4): number {
  if (!value || value <= 0 || !(max > 0)) return 0;
  return Math.min(steps, Math.max(1, Math.ceil((value / max) * steps)));
}
