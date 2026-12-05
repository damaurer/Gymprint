package app.gymprint.settings.domain;

import app.gymprint.exercise.domain.WireValue;

/** Woher der letzte Stand einer Übungseinstellung kommt (docs/02 §3.3): Training, Konfigurator oder Agent (ab #106). */
public enum SettingSource implements WireValue {
    WORKOUT, CONFIGURATOR, AGENT,
}
