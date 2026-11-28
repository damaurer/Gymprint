package app.gymprint.ai.domain;

import app.gymprint.exercise.domain.WireValue;

/** Stand eines Erstgesprächs (#111, docs/02 §3.3): läuft, Zusammenfassung offen, bestätigt, abgebrochen. */
public enum OnboardingStatus implements WireValue {
    RUNNING,
    SUMMARY,
    CONFIRMED,
    CANCELLED;

    /** Noch nicht abgeschlossen: das Gespräch lässt sich fortsetzen (FA-ONB-13). */
    public boolean open() {
        return this == RUNNING || this == SUMMARY;
    }
}
