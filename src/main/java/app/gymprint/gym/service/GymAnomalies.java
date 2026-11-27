package app.gymprint.gym.service;

import app.gymprint.gym.repository.GymChangeStore;
import app.gymprint.gym.repository.GymChangeStore.ChangeRow;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Auffälligkeitserkennung beim Schreiben (#88, ADR 0061, docs/02 §3.7.11): viele Entfernungen oder Defektmeldungen
 * einer Person in kurzer Zeit, ein großer Anteil des Bestands eines Gyms an einem Tag, wiederholtes Hin- und Herändern
 * desselben Werts. Ein Treffer legt einen Prüfpunkt für die Administration an ({@code gym_review_item}, #90) und zählt
 * {@code gymprint.gym.anomalies} mit {@code kind}; je Art und Ziel höchstens ein offener Prüfpunkt pro Fenster. Die
 * Person steht nur im Prüfpunkt, nie in Metrik oder Log. Schwellen in {@link GymAnomalyProperties}.
 */
@Component
public class GymAnomalies {

    static final String METER = "gymprint.gym.anomalies";

    static final String MANY_REMOVALS = "many_removals";
    static final String MANY_DEFECTS = "many_defects";
    static final String BULK_CHANGE = "bulk_change";
    static final String FLIP_FLOP = "flip_flop";

    /** Arten, die den Bestand eines Gyms ändern (Anlegen und Kopie zählen nicht: Einrichten ist kein Missbrauch). */
    static final Set<String> BULK_KINDS = Set.of(
        GymChangeService.EQUIPMENT_CHANGED,
        GymChangeService.EQUIPMENT_REMOVED,
        GymChangeService.EQUIPMENT_RESTORED,
        GymChangeService.EQUIPMENT_STATUS_CHANGED,
        GymChangeService.EXERCISE_OVERRIDE_SET,
        GymChangeService.EXERCISE_OVERRIDE_CLEARED
    );

    /** Arten mit Werten eines Geräts, die hin und her springen können. */
    static final Set<String> VALUE_KINDS = Set.of(
        GymChangeService.EQUIPMENT_CHANGED,
        GymChangeService.EQUIPMENT_REMOVED,
        GymChangeService.EQUIPMENT_RESTORED,
        GymChangeService.EQUIPMENT_STATUS_CHANGED
    );

    private final GymChangeStore store;
    private final GymAnomalyProperties properties;
    private final MeterRegistry meters;
    private final JsonMapper json;
    private final Clock clock;

    public GymAnomalies(GymChangeStore store, GymAnomalyProperties properties, MeterRegistry meters, JsonMapper json, Clock clock) {
        this.store = store;
        this.properties = properties;
        this.meters = meters;
        this.json = json;
        this.clock = clock;
        Gauge.builder(METER + ".open", store, GymChangeStore::countOpenReviews).description("Offene Prüfpunkte der Gym-Pflege").register(meters);
    }

    /** Nach einem Eintrag im Verlauf (in dessen Transaktion). */
    @Transactional(propagation = Propagation.MANDATORY)
    public void afterChange(UUID person, UUID gymId, UUID equipmentId, String kind) {
        Instant now = clock.instant();
        if (person != null && GymChangeService.EQUIPMENT_REMOVED.equals(kind)) {
            removals(person, now);
        }
        if (gymId != null && equipmentId != null && BULK_KINDS.contains(kind)) {
            bulk(gymId, now);
        }
        if (equipmentId != null && VALUE_KINDS.contains(kind)) {
            flipFlop(gymId, equipmentId, now);
        }
    }

    /** Nach einer Meldung „defekt“ oder „nicht mehr da“ (noch nicht wirksam, daher ohne Eintrag im Verlauf). */
    @Transactional(propagation = Propagation.MANDATORY)
    public void afterReport(UUID person, String status) {
        if (person == null) {
            return;
        }
        Instant now = clock.instant();
        if ("removed".equals(status)) {
            removals(person, now);
        } else if ("defective".equals(status)) {
            Instant since = now.minus(properties.window());
            int count = store.countStatusReports(person, "defective", since);
            if (count >= properties.defects()) {
                hit(MANY_DEFECTS, null, null, person, Map.of("count", count, "windowMinutes", properties.window().toMinutes()), since, now);
            }
        }
    }

    private void removals(UUID person, Instant now) {
        Instant since = now.minus(properties.window());
        int count = store.countByPerson(person, Set.of(GymChangeService.EQUIPMENT_REMOVED), since) + store.countStatusReports(person, "removed", since);
        if (count >= properties.removals()) {
            hit(MANY_REMOVALS, null, null, person, Map.of("count", count, "windowMinutes", properties.window().toMinutes()), since, now);
        }
    }

    private void bulk(UUID gymId, Instant now) {
        int total = store.countEquipment(gymId);
        if (total < properties.bulkMinEquipment()) {
            return;
        }
        Instant since = now.minus(Duration.ofDays(1));
        int changed = store.countChangedEquipment(gymId, BULK_KINDS, since);
        if (changed >= Math.ceil(total * properties.bulkShare())) {
            hit(BULK_CHANGE, gymId, null, null, Map.of("changed", changed, "total", total), since, now);
        }
    }

    private void flipFlop(UUID gymId, UUID equipmentId, Instant now) {
        Instant since = now.minus(properties.flipFlopWindow());
        int returns = returns(store.recentForEquipment(equipmentId, VALUE_KINDS, since));
        if (returns >= properties.flipFlops()) {
            hit(FLIP_FLOP, gymId, equipmentId, null, Map.of("returns", returns), since, now);
        }
    }

    /**
     * Wie oft ein Wert auf einen früheren Stand zurückspringt: je Feld die Folge aus erstem alten Wert und allen neuen
     * Werten; jeder neue Wert, der schon früher (nicht unmittelbar davor) vorkam, zählt.
     */
    int returns(List<ChangeRow> entries) {
        Map<String, List<Object>> sequences = new HashMap<>();
        int returns = 0;
        for (ChangeRow entry : entries) {
            Map<String, Object> oldValue = values(entry.oldValue());
            Map<String, Object> newValue = values(entry.newValue());
            for (Map.Entry<String, Object> field : newValue.entrySet()) {
                if ("reason".equals(field.getKey())) {
                    continue;
                }
                List<Object> sequence = sequences.computeIfAbsent(field.getKey(), key -> new ArrayList<>());
                if (sequence.isEmpty() && oldValue.containsKey(field.getKey())) {
                    sequence.add(oldValue.get(field.getKey()));
                }
                Object value = field.getValue();
                if (sequence.size() >= 2 && sequence.subList(0, sequence.size() - 1).stream().anyMatch(earlier -> Objects.equals(earlier, value))) {
                    returns++;
                }
                sequence.add(value);
            }
        }
        return returns;
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> values(String text) {
        return text == null ? Map.of() : json.readValue(text, LinkedHashMap.class);
    }

    private void hit(String kind, UUID gymId, UUID equipmentId, UUID subject, Map<String, Object> detail, Instant since, Instant now) {
        if (store.openReviewExists(kind, gymId, equipmentId, subject, since)) {
            return;
        }
        store.insertReview(kind, gymId, equipmentId, subject, json.writeValueAsString(detail), now);
        meters.counter(METER, "kind", kind).increment();
    }
}
