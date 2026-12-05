package app.gymprint.exercise.domain;

/** Erfassungsart (docs/01 §5a); Runden-Formate und Supersätze sind Planstrukturen, „einseitig“ ist ein eigenes Kennzeichen. */
public enum TrackingType implements WireValue {
    REPS_WEIGHT,
    REPS_BODYWEIGHT,
    REPS_ASSISTED,
    HOLD_TIME,
    INTERVAL,
    ENDURANCE,
    WEIGHT_DISTANCE,
}
