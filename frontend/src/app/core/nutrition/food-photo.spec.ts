import { type FoodPhotoValues, foodPhotoInput, foodPhotoInputs, foodPhotoRows } from './food-photo';

const VALUES: FoodPhotoValues = {
  source: 'usda',
  name: 'Rice, white, cooked',
  url: 'https://fdc.nal.usda.gov/food-details/12/nutrients',
  kcal: 129,
  proteinG: 2.7,
  carbsG: 27.5,
  fatG: null,
};

describe('food photo', () => {
  it('scales the values per 100 g to the amount and keeps unknown ones empty', () => {
    const [row] = foodPhotoRows({ foods: [{ name: 'Reis', grams: 180, per100: [VALUES] }] });
    expect(foodPhotoInput(row!, 'lunch')).toEqual({
      name: 'Reis (180 g)',
      kcal: 232,
      proteinG: 4.9,
      carbsG: 49.5,
      fatG: null,
      meal: 'lunch',
    });
  });

  it('shortens long names so that the amount still fits', () => {
    const [row] = foodPhotoRows({
      foods: [{ name: 'x'.repeat(200), grams: 1200, per100: [VALUES] }],
    });
    const { name } = foodPhotoInput(row!, 'snack');
    expect(name).toHaveLength(80);
    expect(name.endsWith(' (1200 g)')).toBe(true);
  });

  it('logs only marked rows and nothing while a marked one is invalid', () => {
    const [rice, sauce] = foodPhotoRows({
      foods: [
        { name: 'Reis', grams: 180, per100: [VALUES] },
        { name: 'Soße', grams: 40, per100: [VALUES] },
        { name: 'Ohne Werte', grams: 10, per100: [] },
      ],
    });
    expect(foodPhotoInputs([rice!, { ...sauce!, include: false }], 'lunch')).toHaveLength(1);
    expect(foodPhotoInputs([rice!, { ...sauce!, grams: Number.NaN }], 'lunch')).toEqual([]);
    expect(
      foodPhotoInputs([rice!, { ...sauce!, grams: Number.NaN, include: false }], 'lunch'),
    ).toHaveLength(1);
    expect(foodPhotoInputs([{ ...rice!, include: false }], 'lunch')).toEqual([]);
  });
});
