package app.gymprint.plan.service;

import java.util.List;
import java.util.UUID;

/**
 * Die Person hat einen Plan über die Synchronisation geändert (#106, FA-PROG-19). Synchron in derselben Transaktion an
 * Spring-Listener; das Programm protokolliert damit Änderungen an Plänen seiner Trainingstage. Nur Verweise und
 * Zahlen, keine Inhalte.
 *
 * @param before Übungen vor der Änderung (Übungs-ID und Zahl der Sätze) in Reihenfolge
 * @param after Übungen danach
 */
public record PlanEdited(UUID ownerId, UUID planId, List<Item> before, List<Item> after) {
    public record Item(UUID exerciseId, int sets) {}
}
