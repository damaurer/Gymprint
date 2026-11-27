package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;

/**
 * Status einer Nachricht (#98). Eine Antwort ist {@code streaming}, solange ihr Lauf schreibt, danach {@code done} oder
 * {@code error}; der Inhalt bis dahin bleibt.
 */
public enum ChatMessageStatus implements WireValue {
    STREAMING,
    DONE,
    ERROR,
}
