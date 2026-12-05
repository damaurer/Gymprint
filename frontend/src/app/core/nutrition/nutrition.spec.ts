import {
  DEFAULT_GOALS,
  type FoodEntry,
  byMeal,
  calendarDay,
  frequentFoods,
  goalsFor,
  invalidFields,
  mealForTime,
  nutritionDayId,
  progress,
  shiftDay,
  toFoodEntry,
  totals,
} from './nutrition';

const OWNER = '11111111-1111-4111-8111-111111111111';

function entry(overrides: Partial<FoodEntry> = {}): FoodEntry {
  return {
    id: 'e1',
    date: '2026-11-27',
    name: 'Quark',
    kcal: 150,
    proteinG: 20,
    carbsG: 8,
    fatG: null,
    meal: 'breakfast',
    eatenAt: '2026-11-27T07:40:00Z',
    favorite: false,
    ...overrides,
  };
}

describe('nutrition rules (#93)', () => {
  it('derives the same day ids as the server (NutritionIdsTest)', async () => {
    expect(await nutritionDayId(OWNER, '2026-11-27')).toBe('5159472c-b75e-8795-8b74-be2d3bdcd6e6');
  });

  it('puts an entry shortly after midnight on the local day, not the UTC day', () => {
    // 00:10 in Berlin ist 23:10 UTC am Vortag; LOCALlift landete über toISOString() am Vortag
    const at = new Date('2026-11-26T23:10:00Z');
    expect(at.toISOString().slice(0, 10)).toBe('2026-11-26');
    expect(calendarDay(at, 'Europe/Berlin')).toBe('2026-11-27');
    expect(calendarDay(at, 'America/New_York')).toBe('2026-11-26');
  });

  it('shifts days across months and years', () => {
    expect(shiftDay('2026-12-31', 1)).toBe('2027-01-01');
    expect(shiftDay('2026-03-01', -1)).toBe('2026-02-28');
  });

  it.each([
    ['07:40', 'breakfast'],
    ['12:30', 'lunch'],
    ['16:10', 'snack'],
    ['19:00', 'dinner'],
    ['23:30', 'snack'],
    ['02:00', 'snack'],
  ] as const)('prefills the meal at %s with %s', (time, meal) => {
    const [h, m] = time.split(':').map(Number);
    expect(mealForTime(new Date(2026, 10, 27, h, m))).toBe(meal);
  });

  it('sums entries and caps progress bars at full', () => {
    const sum = totals([entry(), entry({ id: 'e2', kcal: 780, proteinG: 40.25, carbsG: null })]);
    expect(sum).toEqual({ kcal: 930, proteinG: 60.3, carbsG: 8, fatG: 0 });
    expect(progress(3500, 3000)).toBe(1);
    expect(progress(1500, 3000)).toBe(0.5);
    expect(progress(10, 0)).toBe(0);
  });

  it('groups entries by meal in timeline order and leaves out empty meals', () => {
    const groups = byMeal([
      entry({ id: 'a', meal: 'snack' }),
      entry({ id: 'b', meal: 'breakfast', eatenAt: '2026-11-27T08:00:00Z' }),
      entry({ id: 'c', meal: 'breakfast', eatenAt: '2026-11-27T07:00:00Z' }),
    ]);
    expect(groups.map((group) => group.meal)).toEqual(['breakfast', 'snack']);
    expect(groups[0]!.entries.map((item) => item.id)).toEqual(['c', 'b']);
  });

  it('lists frequent foods with favourites first, then by count (FA-NUTR-07)', () => {
    const foods = frequentFoods([
      entry({ id: '1', name: 'Quark' }),
      entry({ id: '2', name: ' quark ', date: '2026-11-28' }),
      entry({ id: '3', name: 'Reis', kcal: 780 }),
      entry({ id: '4', name: 'Shake', kcal: 300, favorite: true }),
      entry({ id: '5', name: 'Reis', kcal: 780, date: '2026-11-26' }),
      entry({ id: '6', name: 'Reis', kcal: 780, date: '2026-11-25' }),
      entry({ id: '7', name: 'Einmal', kcal: 10 }),
    ]);
    expect(foods.map((food) => [food.template.name, food.count])).toEqual([
      ['Shake', 1],
      ['Reis', 3],
      [' quark ', 2],
    ]);
  });

  it('uses the snapshot of past days and the current goals from today on', () => {
    const snapshot = { ...DEFAULT_GOALS, kcal: 2000 };
    const current = { ...DEFAULT_GOALS, kcal: 2400 };
    const day = { id: 'd', date: '2026-11-26', waterMl: 0, goals: snapshot };
    expect(goalsFor(day, current, '2026-11-26', '2026-11-27')).toBe(snapshot);
    expect(goalsFor(day, current, '2026-11-27', '2026-11-27')).toBe(current);
    expect(goalsFor(undefined, current, '2026-11-20', '2026-11-27')).toBe(current);
  });

  it('validates the form like the server', () => {
    const valid = {
      name: 'Lachs',
      kcal: 640,
      proteinG: 42,
      carbsG: null,
      fatG: 31.5,
      meal: 'dinner' as const,
    };
    expect(invalidFields(valid)).toEqual([]);
    expect(
      invalidFields({ ...valid, name: ' ', kcal: 1.5, proteinG: 1001, carbsG: Number.NaN }),
    ).toEqual(['name', 'kcal', 'proteinG', 'carbsG']);
  });

  it('reads local records defensively', () => {
    expect(toFoodEntry({ id: 'x', fieldClock: {}, meal: 'brunch', kcal: 'viel' })).toEqual({
      id: 'x',
      date: '',
      name: '',
      kcal: 0,
      proteinG: null,
      carbsG: null,
      fatG: null,
      meal: 'snack',
      eatenAt: null,
      favorite: false,
    });
  });
});
