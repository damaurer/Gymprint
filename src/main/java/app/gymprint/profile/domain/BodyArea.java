package app.gymprint.profile.domain;

import app.gymprint.exercise.domain.WireValue;

/** Körperbereiche der Einschränkungen (FA-FIT-07) als Chips; der Trainer erhält nur die Kategorie ohne Seite. */
public enum BodyArea implements WireValue {
    NECK,
    SHOULDER_LEFT,
    SHOULDER_RIGHT,
    ELBOW,
    WRIST,
    UPPER_BACK,
    LOWER_BACK,
    HIP,
    KNEE_LEFT,
    KNEE_RIGHT,
    ANKLE,
    CARDIOVASCULAR;
}
