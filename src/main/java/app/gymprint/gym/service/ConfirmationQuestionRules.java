package app.gymprint.gym.service;

import java.time.Duration;
import java.time.Instant;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.Set;

/**
 * Regel für „Stimmt das noch?“ nach einem Training (#87, FA-GYM-11, docs/02 §3.7.11, ADR 0060). Server und Client
 * ({@code core/gyms/confirmation-question.ts}) wählen gleich; beide werden gegen
 * {@code docs/formate/bestaetigungsfrage-fixtures.json} getestet.
 *
 * IDs als Text, damit die Rangfolge bei Gleichstand auf beiden Seiten gleich ist.
 *
 * <ul>
 *   <li>In Frage kommen Geräte des Gyms, die die Person im Training benutzt hat oder hätte benutzen können: mindestens
 *       eine Übung des Geräts kam im Training vor.
 *   <li>Nicht: entfernte Geräte (Status für die Person), Geräte mit eigener offener Meldung und Geräte, die die Person in
 *       den letzten 14 Tagen übersprungen hat ({@code excluded}, kennt nur ihr Gerät).
 *   <li>Geräte mit offener Meldung anderer haben Vorrang, weil die Antwort sie entscheidet; sie kommen immer in Frage.
 *       Sonst nur Geräte, die noch nie oder vor mehr als {@code questionAfter} bestätigt wurden.
 *   <li>Rangfolge: offene Meldung anderer, dann am längsten nicht bestätigt (nie zuerst), dann Name, dann ID.
 * </ul>
 */
public final class ConfirmationQuestionRules {

    private ConfirmationQuestionRules() {}

    /** Ein Gerät, wie die Person es sieht. */
    public record Device(String id, String name, String status, String ownReport, boolean pendingByOthers, Instant lastConfirmedAt, Collection<String> exerciseIds) {}

    private static final Comparator<Device> ORDER = Comparator.<Device, Boolean>comparing(device -> !device.pendingByOthers())
        .thenComparing(Device::lastConfirmedAt, Comparator.nullsFirst(Comparator.naturalOrder()))
        .thenComparing(device -> device.name().toLowerCase(Locale.ROOT))
        .thenComparing(Device::id);

    /** Höchstens ein Gerät. */
    public static Optional<Device> choose(List<Device> devices, Set<String> sessionExercises, Set<String> excluded, Instant now, Duration questionAfter) {
        Instant threshold = now.minus(questionAfter);
        return devices
            .stream()
            .filter(device -> !"removed".equals(device.status()))
            .filter(device -> device.ownReport() == null)
            .filter(device -> !excluded.contains(device.id()))
            .filter(device -> device.exerciseIds().stream().anyMatch(sessionExercises::contains))
            .filter(device -> device.pendingByOthers() || device.lastConfirmedAt() == null || !device.lastConfirmedAt().isAfter(threshold))
            .min(ORDER);
    }
}
