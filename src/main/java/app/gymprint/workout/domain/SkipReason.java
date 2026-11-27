package app.gymprint.workout.domain;

import app.gymprint.exercise.domain.WireValue;

/**
 * Grund für eine übersprungene Übung (#72, docs/04 §5.19): „Gerät defekt“ und „Nicht vorhanden“ bereiten eine
 * Gerätemeldung vor (#87); alle Gründe sind Signale der Programmpflege (FR-31).
 */
public enum SkipReason implements WireValue {
    EQUIPMENT_BUSY, EQUIPMENT_BROKEN, EQUIPMENT_MISSING, PAIN, NO_TIME, NO_MOTIVATION, OTHER,
}
