package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;

/** Status einer Nachricht (#98) */
public enum ChatMessageStatus implements WireValue {
     Eine Antwort ist {@code streaming},
     solange ihr Lauf schreibt,
     danach {@code done} oder {@code error} (Inhalt bis dahin bleibt).:STREAMING,
    DONE,
    ERROR,
}
