package app.gymprint.profile.service;

import java.util.UUID;

/**
 * Wesentliche Änderung am Fitnessprofil (#109, FA-PROG-08, FA-ONB-10): Ziel, Erfahrung, Tage pro Woche, Dauer,
 * ausgeschlossene Übungen oder (nur mit Einwilligung setzbar) Einschränkungen. Trägt keine Werte, also auch keine
 * Gesundheitsangaben; das Modul {@code program} merkt damit einen Vorschlag vor. Innerhalb der Transaktion der Änderung.
 */
public record ProfileChanged(UUID ownerId) {}
