package app.gymprint.workout.domain;

import app.gymprint.exercise.domain.WireValue;

/** Wie das Gym einer Einheit bestimmt wurde (docs/02 §3.3, §3.7.13): Standort, selbst gewählt, festes Gym, ohne Gym. */
public enum GymSource implements WireValue {
    LOCATION, CHOSEN, FIXED, NONE,
}
