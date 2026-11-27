import { dayString, localDay } from '../dashboard/dashboard';
import { derivedId } from '../exercises/exercise-settings';
import type { LocalRecord } from '../offline/local-db';

/** Namen der Entitäten im Sync-Protokoll und der lokalen Tabellen (#93, ADR 0066). */
export const NUTRITION_DAY_ENTITY = 'nutrition-day';
export const FOOD_ENTRY_ENTITY = 'food-entry';
export const NUTRITION_GOALS_ENTITY = 'nutrition-goals';

/** Mahlzeiten in der Reihenfolge der Tages-Timeline (`MealType`). */
export const MEALS = ['breakfast', 'lunch', 'dinner', 'snack'] as const;
export type Meal = (typeof MEALS)[number];

/** Schnelltasten für Wasser in ml (FA-NUTR-04). */
export const WATER_STEPS = [250, 500, 750, 1000] as const;

/** Grenzen wie auf dem Server (`NutritionValues`). */
export const NAME_MAX = 80;
export const KCAL_MAX = 10_000;
export const GRAMS_MAX = 1000;

/** Tagesziele (FA-NUTR-05): kcal, Makronährstoffe in g, Wasser in ml. */
export interface NutritionGoals {
  readonly kcal: number;
  readonly proteinG: number;
  readonly carbsG: number;
  readonly fatG: number;
  readonly waterMl: number;
}

/** Startwerte wie in LOCALlift und auf dem Server (`GoalValues.DEFAULTS`). */
export const DEFAULT_GOALS: NutritionGoals = {
  kcal: 2500,
  proteinG: 180,
  carbsG: 280,
  fatG: 75,
  waterMl: 3000,
};

/** Grenzen der Ziele wie auf dem Server (`NutritionGoalsSyncHandler`). */
export const GOAL_LIMITS: Readonly<Record<keyof NutritionGoals, { min: number; max: number }>> = {
  kcal: { min: 500, max: KCAL_MAX },
  proteinG: { min: 0, max: 1000 },
  carbsG: { min: 0, max: 1000 },
  fatG: { min: 0, max: 1000 },
  waterMl: { min: 0, max: 10_000 },
};

export interface FoodEntry {
  readonly id: string;
  /** Kalendertag „2026-11-27“ in der Zeitzone der Person. */
  readonly date: string;
  readonly name: string;
  readonly kcal: number;
  readonly proteinG: number | null;
  readonly carbsG: number | null;
  readonly fatG: number | null;
  readonly meal: Meal;
  readonly eatenAt: string | null;
  readonly favorite: boolean;
}

/** Felder eines Eintrags, wie sie das Formular liefert. */
export type FoodInput = Pick<FoodEntry, 'name' | 'kcal' | 'proteinG' | 'carbsG' | 'fatG' | 'meal'>;

export interface NutritionDay {
  readonly id: string;
  readonly date: string;
  readonly waterMl: number;
  /** Momentaufnahme der Ziele am Tag (vom Server); fehlt, solange der Tag nur lokal existiert. */
  readonly goals: NutritionGoals | null;
}

export interface Totals {
  readonly kcal: number;
  readonly proteinG: number;
  readonly carbsG: number;
  readonly fatG: number;
}

/** Kalendertag eines Zeitpunkts in einer Zeitzone, nie das UTC-Datum (LOCALlift nutzte `toISOString()`). */
export function calendarDay(at: Date, zone: string): string {
  return dayString(localDay(at, zone));
}

/** Kalendertag als Zeitpunkt am lokalen Mittag, damit `Intl` (Gerätezeitzone) genau diesen Tag zeigt. */
export function noonOf(day: string): Date {
  const [y, m, d] = day.split('-').map(Number);
  return new Date(y!, m! - 1, d!, 12);
}

/** Tag ± `days` ohne Zeitzonen (Kalenderrechnung in UTC). */
export function shiftDay(day: string, days: number): string {
  const [y, m, d] = day.split('-').map(Number);
  return new Date(Date.UTC(y!, m! - 1, d! + days)).toISOString().slice(0, 10);
}

/** Abgeleitete ID des Tages aus Person und Datum, gleich mit `NutritionIds.day` auf dem Server. */
export function nutritionDayId(profileId: string, date: string): Promise<string> {
  return derivedId(`gymprint/nutrition-day/${profileId}/${date}`);
}

/** Mahlzeit nach Uhrzeit vorbelegen: bis 10:59 Frühstück, bis 14:59 Mittag, 17 bis 21:59 Abend, sonst Snack. */
export function mealForTime(at: Date): Meal {
  const minutes = at.getHours() * 60 + at.getMinutes();
  if (minutes < 11 * 60 && minutes >= 4 * 60) return 'breakfast';
  if (minutes >= 11 * 60 && minutes < 15 * 60) return 'lunch';
  if (minutes >= 17 * 60 && minutes < 22 * 60) return 'dinner';
  return 'snack';
}

function round1(value: number): number {
  return Math.round(value * 10) / 10;
}

export function totals(entries: readonly FoodEntry[]): Totals {
  return {
    kcal: entries.reduce((sum, entry) => sum + entry.kcal, 0),
    proteinG: round1(entries.reduce((sum, entry) => sum + (entry.proteinG ?? 0), 0)),
    carbsG: round1(entries.reduce((sum, entry) => sum + (entry.carbsG ?? 0), 0)),
    fatG: round1(entries.reduce((sum, entry) => sum + (entry.fatG ?? 0), 0)),
  };
}

/** Anteil 0 bis 1 für Fortschrittsbalken; ohne Ziel 0. Über dem Ziel bleibt der Balken voll. */
export function progress(value: number, goal: number): number {
  if (goal <= 0) return 0;
  return Math.min(1, Math.max(0, value / goal));
}

/** Einträge nach Mahlzeit, je Mahlzeit nach Zeitpunkt; leere Mahlzeiten fehlen. */
export function byMeal(entries: readonly FoodEntry[]): { meal: Meal; entries: FoodEntry[] }[] {
  return MEALS.map((meal) => ({
    meal,
    entries: entries
      .filter((entry) => entry.meal === meal)
      .sort((a, b) => (a.eatenAt ?? '').localeCompare(b.eatenAt ?? '') || a.id.localeCompare(b.id)),
  })).filter((group) => group.entries.length > 0);
}

/** Ein Eintrag der Liste „Häufig“ (FA-NUTR-07): die zuletzt genutzte Fassung und wie oft. */
export interface FrequentFood {
  readonly key: string;
  readonly template: FoodEntry;
  readonly count: number;
  readonly favorite: boolean;
}

function foodKey(entry: FoodEntry): string {
  return `${entry.name.trim().toLocaleLowerCase()}|${entry.kcal}`;
}

/**
 * Häufige Einträge: gleiche Bezeichnung und Kalorien zählen zusammen; Favoriten zuerst, dann nach Anzahl, dann zuletzt
 * genutzt. Ein Favorit erscheint schon nach einmal, sonst ab zweimal.
 */
export function frequentFoods(entries: readonly FoodEntry[], limit = 8): FrequentFood[] {
  const groups = new Map<string, { template: FoodEntry; count: number; favorite: boolean }>();
  for (const entry of entries) {
    const key = foodKey(entry);
    const group = groups.get(key);
    if (!group) {
      groups.set(key, { template: entry, count: 1, favorite: entry.favorite });
      continue;
    }
    group.count++;
    group.favorite ||= entry.favorite;
    if (latest(entry) > latest(group.template)) group.template = entry;
  }
  return [...groups.entries()]
    .map(([key, group]) => ({ key, ...group }))
    .filter((group) => group.favorite || group.count >= 2)
    .sort(
      (a, b) =>
        Number(b.favorite) - Number(a.favorite) ||
        b.count - a.count ||
        latest(b.template).localeCompare(latest(a.template)),
    )
    .slice(0, limit);
}

function latest(entry: FoodEntry): string {
  return `${entry.date}T${entry.eatenAt ?? ''}`;
}

function numberOr(value: unknown, fallback: number): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback;
}

function gramsOf(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null;
}

export function toFoodEntry(record: LocalRecord): FoodEntry {
  const meal = record['meal'];
  return {
    id: record.id,
    date: String(record['date'] ?? ''),
    name: String(record['name'] ?? ''),
    kcal: numberOr(record['kcal'], 0),
    proteinG: gramsOf(record['proteinG']),
    carbsG: gramsOf(record['carbsG']),
    fatG: gramsOf(record['fatG']),
    meal: MEALS.includes(meal as Meal) ? (meal as Meal) : 'snack',
    eatenAt: typeof record['eatenAt'] === 'string' ? record['eatenAt'] : null,
    favorite: record['favorite'] === true,
  };
}

export function toGoals(value: unknown): NutritionGoals | null {
  if (!value || typeof value !== 'object') return null;
  const goals = value as Record<string, unknown>;
  return {
    kcal: numberOr(goals['kcal'], DEFAULT_GOALS.kcal),
    proteinG: numberOr(goals['proteinG'], DEFAULT_GOALS.proteinG),
    carbsG: numberOr(goals['carbsG'], DEFAULT_GOALS.carbsG),
    fatG: numberOr(goals['fatG'], DEFAULT_GOALS.fatG),
    waterMl: numberOr(goals['waterMl'], DEFAULT_GOALS.waterMl),
  };
}

export function toNutritionDay(record: LocalRecord): NutritionDay {
  return {
    id: record.id,
    date: String(record['date'] ?? ''),
    waterMl: numberOr(record['waterMl'], 0),
    goals: toGoals(record['goals']),
  };
}

/** Ziele eines Tages: heute und später die aktuellen, vergangene Tage ihre Momentaufnahme (sonst die aktuellen). */
export function goalsFor(
  day: NutritionDay | undefined,
  current: NutritionGoals,
  date: string,
  today: string,
): NutritionGoals {
  if (date >= today) return current;
  return day?.goals ?? current;
}

/** Prüft ein Formular; liefert die Felder mit Fehler (leer = gültig). */
export function invalidFields(input: FoodInput): (keyof FoodInput)[] {
  const invalid: (keyof FoodInput)[] = [];
  const name = input.name.trim();
  if (name.length === 0 || name.length > NAME_MAX) invalid.push('name');
  if (!Number.isInteger(input.kcal) || input.kcal < 0 || input.kcal > KCAL_MAX)
    invalid.push('kcal');
  for (const field of ['proteinG', 'carbsG', 'fatG'] as const) {
    const value = input[field];
    if (value !== null && (!Number.isFinite(value) || value < 0 || value > GRAMS_MAX))
      invalid.push(field);
  }
  return invalid;
}

/** Gramm auf eine Nachkommastelle wie auf dem Server. */
export function normalizeGrams(value: number | null): number | null {
  return value === null ? null : round1(value);
}
