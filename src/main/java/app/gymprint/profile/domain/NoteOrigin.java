package app.gymprint.profile.domain;

import app.gymprint.exercise.domain.WireValue;

/** Herkunft einer Notiz zum Training. */
public enum NoteOrigin implements WireValue {
    CONVERSATION,
    MANUAL;
}
