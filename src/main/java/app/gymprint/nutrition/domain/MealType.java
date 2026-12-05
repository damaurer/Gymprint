package app.gymprint.nutrition.domain;

import app.gymprint.exercise.domain.WireValue;

/** Mahlzeit eines Eintrags (FA-NUTR-02, FA-NUTR-03), in dieser Reihenfolge in der Tages-Timeline. */
public enum MealType implements WireValue {
    BREAKFAST, LUNCH, DINNER, SNACK,
}
