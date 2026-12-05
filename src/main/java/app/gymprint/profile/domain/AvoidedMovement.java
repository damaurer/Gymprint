package app.gymprint.profile.domain;

import app.gymprint.exercise.domain.WireValue;

/** Zu meidende Bewegungen (FA-FIT-07) als normierte Auswahl; Freitext bleibt im Profil. */
public enum AvoidedMovement implements WireValue {
    OVERHEAD,
    JUMPING,
    DEEP_KNEE_BEND,
    SPINAL_LOADING,
    RUNNING,
    KNEELING;
}
