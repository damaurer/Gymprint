package app.gymprint.plan.domain;

import app.gymprint.exercise.domain.WireValue;

/** Art einer Gruppe von Planübungen; Ablauf und Parameter folgen mit #61. */
public enum PlanGroupType implements WireValue {
    SUPERSET, CIRCUIT, AMRAP, EMOM,
}
