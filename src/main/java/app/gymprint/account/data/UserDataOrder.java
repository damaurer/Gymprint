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

    /**
     * Einladungen (#46, #52): verschickte Einladungen im Export; beim Löschen die eigene, angenommene Einladung. Die
     * Verweise anderer Einladungen auf die Person leert der Fremdschlüssel mit dem Profil.
     */
    public static final int INVITATIONS = 15;

    /**
     * Änderungsfolge und Idempotenzschlüssel der Synchronisation (#48). Verweisen nur auf das Profil, werden also kurz
     * nach den Einwilligungen gelöscht; Fachmodule tragen sich darüber ein (größere Werte).
     */
    public static final int SYNC = 20;

    /**
     * Domänenereignisse in der Outbox (#64): verweisen nur auf das Profil; beim Löschen nach den Fachmodulen, damit
     * auch noch nicht zugestellte Ereignisse der Person verschwinden.
     */
    public static final int EVENTS = 25;

    /** Einstellungen (#51); hängen nur am Profil. */
    public static final int SETTINGS = 30;

    /** Push-Abonnements der Geräte (#91); hängen nur am Profil. */
    public static final int NOTIFICATIONS = 32;

    /** Plan und Protokoll der Trainingserinnerungen (#92); nach den Einstellungen, aus denen der Plan entsteht. */
    public static final int REMINDERS = 33;

    /**
     * Gyms (#80): Vorlieben (festes Gym, Anbieter, Favoriten), Ausschlüsse von der Gym-Pflege und Tageszähler. Die
     * angelegten Gyms selbst bleiben (FA-GYM-01); gelöscht wird nur der Personenbezug („angelegt von“).
     */
    public static final int GYMS = 35;

    /**
     * Ernährung (#93): Tagesziele, Tage und Einträge; hängen nur am Profil. Innerhalb des Abschnitts kommen Tage vor ihren
     * Einträgen (beim Löschen danach).
     */
    public static final int NUTRITION = 38;

    /**
     * Eigene Übungen (#56): vor Plänen, Einheiten und Gyms, die auf sie verweisen; beim Löschen also nach ihnen.
     * Vorschläge für alle werden dabei anonymisiert statt gelöscht.
     */
    public static final int EXERCISES = 40;

    /**
     * Übungs- und Geräteeinstellungen (#71): verweisen auf Übungen, also nach ihnen exportiert und vor ihnen gelöscht.
     */
    public static final int EXERCISE_SETTINGS = 45;

    /**
     * Fitnessprofil (#105): Profil, Körpermessungen, Einschränkungen, Übungsvorlieben, Notizen, Herkunft und
     * Einwilligungen in Gesundheitsangaben. Vorlieben verweisen auf Übungen, also nach ihnen exportiert und vor ihnen
     * gelöscht.
     */
    public static final int FITNESS_PROFILE = 47;

    /**
     * Trainingspläne (#58): verweisen auf Übungen, also nach ihnen exportiert und vor ihnen gelöscht. Einheiten (#64)
     * verweisen auf Pläne und kommen danach.
     */
    public static final int PLANS = 50;

    /** Links auf geteilte Pläne (#62): verweisen auf Pläne, also nach ihnen exportiert und vor ihnen gelöscht. */
    public static final int SHARED_PLANS = 55;

    /**
     * Trainingsprogramm (#106): Programme, Versionen, Tage, Änderungen nur einer Woche, Einstellungen, Protokoll eigener
     * Änderungen und Varianten für heute. Tage verweisen auf Pläne, also nach ihnen exportiert und vor ihnen gelöscht;
     * Einheiten verweisen auf Tage und kommen danach.
     */
    public static final int PROGRAM = 57;

    /**
     * Aktives Training und abgeschlossene Einheiten (#64): verweisen auf Übungen und Pläne, also nach ihnen exportiert
     * und vor ihnen gelöscht.
     */
    public static final int WORKOUTS = 60;

    /**
     * KI-Trainer (#98): Konversationen, Nachrichten, Werkzeugaufrufe, Läufe und Tageszähler; hängen nur am Profil. Im
     * Abschnitt kommen Konversationen vor ihren Nachrichten (beim Löschen danach).
     */
    public static final int COACH = 70;

    /**
     * Kontrahenten-Modus (#115): Profil mit Einwilligung und Einstellungen; Verbindungen, Mitteilungen und Reaktionen
     * folgen (#117 bis #119). Hängt nur am Profil; gelöscht über den {@code RivalDataEraser}.
     */
    public static final int RIVAL = 75;

    /**
     * Abrechnung der KI-Kosten (#255): Konto, Meldungen, Rechnungen, Zeiträume ohne Weitergabe. Nach dem KI-Trainer, also
     * vor ihm gelöscht: Die Kontolöschung rechnet den noch nicht gemeldeten Verbrauch aus {@code ai_usage_cost} ab.
     */
    public static final int BILLING = 72;

    private UserDataOrder() {}
}
