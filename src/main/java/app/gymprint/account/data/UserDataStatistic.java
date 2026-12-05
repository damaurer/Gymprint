package app.gymprint.account.data;

/**
 * Kennzahlen in den Einstellungen (FA-SET-08, #51). Module, die solche Datensätze führen, melden sie über
 * {@link UserDataContributor#statistics(java.util.UUID)}; Einheiten kommen mit #61, Pläne mit #57, eigene Übungen mit
 * #55.
 */
public enum UserDataStatistic {
    /** Abgeschlossene Trainingseinheiten. */
    WORKOUTS,
    /** Eigene Trainingspläne. */
    PLANS,
    /** Selbst angelegte Übungen. */
    EXERCISES,
}
