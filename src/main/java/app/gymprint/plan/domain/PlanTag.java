package app.gymprint.plan.domain;

import app.gymprint.exercise.domain.WireValue;

/** Tag aus der festen Liste (FA-PLAN-03). */
public enum PlanTag implements WireValue {
    STRENGTH, HYPERTROPHY, ENDURANCE, MOBILITY, FULL_BODY, UPPER_BODY, LOWER_BODY, PUSH, PULL, LEGS,
}
