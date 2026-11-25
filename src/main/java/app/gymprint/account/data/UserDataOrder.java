package app.gymprint.account.data;

/**
 * Feste Reihenfolge der {@link UserDataContributor} (#43). Kleinere Werte werden zuerst exportiert und importiert und
 * zuletzt gelöscht. Neue Module tragen sich hier mit Abstand ein, damit Abhängigkeiten an einer Stelle sichtbar sind.
 */
public final class UserDataOrder {

    /** Das Profil selbst: Alle anderen Daten verweisen darauf. */
    public static final int PROFILE = 0;

    /** Bestätigte Datenschutzhinweise (#45); hängen nur am Profil. */
    public static final int CONSENT = 10;

    private UserDataOrder() {}
}
