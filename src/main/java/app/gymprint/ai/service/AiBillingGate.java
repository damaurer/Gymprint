package app.gymprint.ai.service;

import java.util.Optional;
import java.util.UUID;

/**
 * Abrechnung der KI-Kosten (#255, ADR 0112) aus Sicht des KI-Trainers: Das Modul {@code billing} meldet, ob eine Person
 * den Trainer gerade nutzen darf (gültiges Zahlungsmittel, keine offene Rechnung oder Kostenweitergabe ausgesetzt), und
 * wie viele Punkte die Administration prüfen muss. Die Schnittstelle liegt in {@code ai}, damit {@code ai} nicht von
 * {@code billing} abhängt ({@code billing} liest die Kosten aus {@code ai}); ohne Bean gibt es keine Sperre.
 */
public interface AiBillingGate {
    /** Grund der Sperre, leer = frei. */
    Optional<AiUnavailableException.Reason> blocked(UUID ownerId);

    /** Offene Punkte für die Administration (Seite KI-Konfiguration), z. B. Personen mit offener Rechnung. */
    default long openItems() {
        return 0;
    }
}
