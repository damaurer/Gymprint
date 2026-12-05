package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;

/** Rolle einer Nachricht im Chat (#98), {@code user} oder {@code assistant}. */
public enum ChatRole implements WireValue {
    USER,
    ASSISTANT,
}
