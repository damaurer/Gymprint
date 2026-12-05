package app.gymprint.notification.service;

import java.time.Duration;

/**
 * Anlässe für Web Push (#91, docs/02 §3.8) mit Dringlichkeit, Lebensdauer beim Push-Dienst und Thema. Das Thema
 * ({@code Topic}) ersetzt eine noch nicht zugestellte Nachricht desselben Anlasses, statt sie zu stapeln. Spätere
 * Aufgaben (Erinnerungen #92, Planvorschläge, KI-Antworten, Kontrahenten) nutzen ihren Anlass von hier.
 *
 * @param kind Art in der Nutzlast; der Service Worker kennt sie nicht einzeln
 * @param urgency Kopf {@code Urgency} (RFC 8030 §5.3)
 * @param ttl Kopf {@code TTL}: so lange hält der Push-Dienst die Nachricht für ein Gerät ohne Verbindung
 */
public enum PushOccasion {
    /** „Test senden“ in den Einstellungen. */
    TEST("test", Urgency.NORMAL, Duration.ofMinutes(10)),
    /** Trainingserinnerung (#92): nach einem halben Tag ist sie überholt. */
    REMINDER("reminder", Urgency.NORMAL, Duration.ofHours(12)),
    /** Neuer Planvorschlag (#108). */
    PLAN_PROPOSAL("plan-proposal", Urgency.LOW, Duration.ofDays(1)),
    /** Planvorschlag läuft bald ab (#109); eigener Schalter in den Einstellungen (#92). */
    PLAN_PROPOSAL_EXPIRING("plan-proposal-expiring", Urgency.LOW, Duration.ofDays(1)),
    /** Fertige Antwort des KI-Trainers (FA-AI-09). */
    COACH_ANSWER("coach-answer", Urgency.NORMAL, Duration.ofHours(1)),
    /** Kontrahent hat ein Training gestartet: nützt nur sofort (TNFA-15). */
    RIVAL_STARTED("rival-started", Urgency.HIGH, Duration.ofMinutes(15)),
    /** Bestleistung eines Kontrahenten (bis 24 Stunden nachgemeldet). */
    RIVAL_RECORD("rival-record", Urgency.NORMAL, Duration.ofHours(24)),
    /** Reaktion eines Kontrahenten. */
    RIVAL_REACTION("rival-reaction", Urgency.HIGH, Duration.ofMinutes(15));

    private final String kind;
    private final Urgency urgency;
    private final Duration ttl;

    PushOccasion(String kind, Urgency urgency, Duration ttl) {
        this.kind = kind;
        this.urgency = urgency;
        this.ttl = ttl;
    }

    public String kind() {
        return kind;
    }

    public Urgency urgency() {
        return urgency;
    }

    public Duration ttl() {
        return ttl;
    }

    /** Werte des Kopfes {@code Urgency}. */
    public enum Urgency {
        VERY_LOW("very-low"),
        LOW("low"),
        NORMAL("normal"),
        HIGH("high");

        private final String header;

        Urgency(String header) {
            this.header = header;
        }

        public String header() {
            return header;
        }
    }
}
