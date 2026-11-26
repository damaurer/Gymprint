package app.gymprint.workout.domain;

import app.gymprint.exercise.domain.WireValue;

/** Eingabeweg eines Satzes (docs/02 §3.3): Tippen, Sprache (FA-VOICE-10) oder Aktion der Pausen-Benachrichtigung. */
public enum InputMethod implements WireValue {
    TAP, VOICE, NOTIFICATION,
}
