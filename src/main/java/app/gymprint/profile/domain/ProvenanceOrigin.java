package app.gymprint.profile.domain;

import app.gymprint.exercise.domain.WireValue;

/** Herkunft einer Angabe (E-28, docs/02 §3.3 SettingProvenance). */
public enum ProvenanceOrigin implements WireValue {
    CONVERSATION,
    FORM,
    SETTINGS,
    IMPORT;
}
