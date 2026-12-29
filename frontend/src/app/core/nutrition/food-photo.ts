import {
  type FoodInput,
  GRAMS_MAX,
  KCAL_MAX,
  type Meal,
  NAME_MAX,
  normalizeGrams,
} from './nutrition';

/**
 * Essen per Foto (ADR 0128): Regeln der Vorschau ohne Angular. Werte je 100 g wie `FoodPhotoService.Result` auf dem
 * Server, die beste Quelle zuerst.
 */

/** Herkunft der Werte: Tabelle auf der Packung, Datenbanken im Internet oder nur vom Modell geschätzt. */
export type FoodSource = 'label' | 'open_food_facts' | 'usda' | 'estimate';

export interface FoodPhotoValues {
  readonly source: FoodSource;
  /** Bezeichnung und Seite in der Quelle, nur bei Treffern im Internet. */
  readonly name: string | null;
  readonly url: string | null;
  readonly kcal: number;
  readonly proteinG: number | null;
  readonly carbsG: number | null;
  readonly fatG: number | null;
}

export interface FoodPhotoItem {
  readonly name: string;
  readonly grams: number;
  readonly per100: readonly FoodPhotoValues[];
}

export interface FoodPhotoResult {
  readonly foods: readonly FoodPhotoItem[];
}

/** Größte Menge eines Lebensmittels in g wie auf dem Server (`FoodPhotoPrompt.MAX_GRAMS`). */
export const PHOTO_GRAMS_MAX = 3000;

/** Eine Zeile der Vorschau: Name, Menge, gewählte Werte und ob sie eingetragen wird. */
export interface FoodPhotoRow {
  readonly key: string;
  readonly name: string;
  /** Menge in g; `NaN`, solange im Feld nichts Brauchbares steht. */
  readonly grams: number;
  /** Menge, wie sie im Feld steht. */
  readonly gramsText: string;
  readonly include: boolean;
  readonly choices: readonly FoodPhotoValues[];
  readonly chosen: number;
}

export function foodPhotoRows(result: FoodPhotoResult): FoodPhotoRow[] {
  return result.foods
    .filter((food) => food.per100.length > 0)
    .map((food, index) => ({
      key: `food-${index}`,
      name: food.name,
      grams: food.grams,
      gramsText: String(food.grams),
      include: true,
      choices: food.per100,
      chosen: 0,
    }));
}

export function chosenValues(row: FoodPhotoRow): FoodPhotoValues {
  return row.choices[row.chosen] ?? row.choices[0]!;
}

export function validGrams(grams: number): boolean {
  return Number.isFinite(grams) && grams > 0 && grams <= PHOTO_GRAMS_MAX;
}

export function validRow(row: FoodPhotoRow): boolean {
  return row.name.trim().length > 0 && validGrams(row.grams);
}

/** Eintrag aus einer Zeile: Werte auf die Menge gerechnet, Menge am Namen („Reis (180 g)“). */
export function foodPhotoInput(row: FoodPhotoRow, meal: Meal): FoodInput {
  const values = chosenValues(row);
  const factor = row.grams / 100;
  const scale = (value: number | null) =>
    value === null ? null : normalizeGrams(Math.min(GRAMS_MAX, value * factor));
  const amount = ` (${Math.round(row.grams)} g)`;
  return {
    name:
      row.name
        .trim()
        .slice(0, NAME_MAX - amount.length)
        .trim() + amount,
    kcal: Math.min(KCAL_MAX, Math.round(values.kcal * factor)),
    proteinG: scale(values.proteinG),
    carbsG: scale(values.carbsG),
    fatG: scale(values.fatG),
    meal,
  };
}

/** Einträge der markierten Zeilen; leer, wenn nichts markiert oder eine markierte Zeile ungültig ist. */
export function foodPhotoInputs(rows: readonly FoodPhotoRow[], meal: Meal): FoodInput[] {
  const included = rows.filter((row) => row.include);
  return included.every(validRow) ? included.map((row) => foodPhotoInput(row, meal)) : [];
}
