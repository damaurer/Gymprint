import type { LocalExportSection } from '../data/user-data-export';
import { FOOD_ENTRY_ENTITY, NUTRITION_DAY_ENTITY, NUTRITION_GOALS_ENTITY } from './nutrition';

const GOAL_FIELDS = ['kcal', 'proteinG', 'carbsG', 'fatG', 'waterMl'] as const;
const ENTRY_FIELDS = [
  'date',
  'name',
  'kcal',
  'proteinG',
  'carbsG',
  'fatG',
  'meal',
  'eatenAt',
  'favorite',
] as const;

function goalsOf(value: unknown): Record<string, unknown> | null {
  if (!value || typeof value !== 'object') return null;
  const goals = value as Record<string, unknown>;
  return Object.fromEntries(GOAL_FIELDS.map((field) => [field, goals[field] ?? null]));
}

/**
 * Abschnitt `nutrition` der Datenauskunft ohne Server (#93), wie `NutritionDataContributor`: Ziele, Tage (Wasser und
 * Momentaufnahme der Ziele, ohne ID) und Einträge (mit ID), Tage und Einträge nach Datum.
 */
export const nutritionExportSection: LocalExportSection = {
  section: 'nutrition',
  async build(db): Promise<Record<string, unknown[]>> {
    const goals = await db.records(NUTRITION_GOALS_ENTITY).toArray();
    const days = await db.records(NUTRITION_DAY_ENTITY).orderBy('date').toArray();
    const entries = await db.records(FOOD_ENTRY_ENTITY).orderBy('date').toArray();
    const result: Record<string, unknown[]> = {};
    if (goals.length > 0) result['goals'] = goals.map(goalsOf);
    if (days.length > 0)
      result['day'] = days.map((day) => ({
        date: day['date'],
        waterMl: day['waterMl'] ?? 0,
        goals: goalsOf(day['goals']),
      }));
    if (entries.length > 0)
      result['entry'] = entries
        .sort(
          (a, b) => String(a['date']).localeCompare(String(b['date'])) || a.id.localeCompare(b.id),
        )
        .map((entry) => ({
          id: entry.id,
          ...Object.fromEntries(
            ENTRY_FIELDS.map((field) => [
              field,
              entry[field] ?? (field === 'favorite' ? false : null),
            ]),
          ),
        }));
    return result;
  },
};
