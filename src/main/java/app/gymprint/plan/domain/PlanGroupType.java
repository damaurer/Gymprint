package app.gymprint.plan.domain;

import app.gymprint.exercise.domain.WireValue;

/** Art einer Gruppe von Planübungen; Parameter und Regeln in {@code PlanGroups} (#61, ADR 0035). */
public enum PlanGroupType implements WireValue {
    SUPERSET, CIRCUIT, AMRAP, EMOM,
}
