package app.gymprint.rival.service;

import app.gymprint.rival.repository.RivalEventStore;
import app.gymprint.rival.repository.RivalEventStore.RecordRow;
import app.gymprint.workout.event.PersonalRecordAchieved;
import app.gymprint.workout.event.RecordDetail;
import app.gymprint.workout.event.WorkoutRecordsChanged;
import app.gymprint.workout.event.WorkoutStarted;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import tools.jackson.databind.json.JsonMapper;

/**
 * Entstehen der Mitteilungen (#118, docs/02 §3.8a, ADR 0091). Hört auf die Ereignisse des Trainings aus der Outbox
 * (#64): Die Listener laufen in der Transaktion der Zustellung, ein Fehler stellt das Ereignis später erneut zu; die
 * eindeutigen Indizes machen das wiederholbar.
 *
 * <ul>
 *   <li>Start ({@link WorkoutStarted}): genau eine Mitteilung je Training (FR-34), sofort veröffentlicht und nach dem
 *       Commit gesendet; über 15 Minuten nach dem Start nur im Verlauf (FA-RIVAL-21).
 *   <li>Bestleistungen im laufenden Training ({@link WorkoutRecordsChanged}, vollständige Liste) und beim Abschluss
 *       ({@link PersonalRecordAchieved}, z. B. nach einem Training ganz ohne Verbindung): nur nach FR-33
 *       ({@link RivalEventRules#shareable}), gesammelt je Training über das Sammelfenster (FA-RIVAL-11). Eine
 *       zurückgenommene Bestleistung verschwindet aus der Sammlung; je Übung und Art zählt die jüngste. Jede
 *       Bestleistung (Satz und Art) entsteht höchstens einmal.
 *   <li>Kein Ereignis, wenn der Modus des Absenders aus ist oder er ausgeschlossen ist. Importe, Korrekturen und das
 *       Ende eines Trainings erzeugen keine Ereignisse, die hier ankommen.
 * </ul>
 */
@Service
public class RivalEventService {

    private final RivalEventStore store;
    private final RivalAccessPolicy access;
    private final RivalDispatcher dispatcher;
    private final RivalProperties properties;
    private final JsonMapper json;
    private final Clock clock;
    private final MeterRegistry meters;

    private final RivalCounters counters;

    RivalEventService(
        RivalEventStore store,
        RivalAccessPolicy access,
        RivalDispatcher dispatcher,
        RivalProperties properties,
        JsonMapper json,
        Clock clock,
        MeterRegistry meters,
        RivalCounters counters
    ) {
        this.counters = counters;
        this.store = store;
        this.access = access;
        this.dispatcher = dispatcher;
        this.properties = properties;
        this.json = json;
        this.clock = clock;
        this.meters = meters;
    }

    @EventListener
    @Transactional
    public void onStarted(WorkoutStarted event) {
        if (!access.isActive(event.ownerId())) {
            return;
        }
        Instant now = clock.instant();
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("planName", event.planName());
        data.put("exerciseCount", event.exerciseCount());
        boolean late = RivalEventRules.late(event.startedAt(), now, properties.events().lateStart());
        UUID id = UUID.randomUUID();
        if (!store.insertStarted(id, event.ownerId(), event.workoutId(), event.startedAt(), json.writeValueAsString(data), late, now)) {
            meters.counter("gymprint.rival.duplicates", "kind", "started").increment();
            return;
        }
        dispatcher.createDeliveries(store.find(id).orElseThrow(), now);
        counters.count(RivalCounters.EVENTS, now);
        afterCommit(() -> dispatcher.sendNow(id));
    }

    @EventListener
    @Transactional
    public void onRecordsChanged(WorkoutRecordsChanged event) {
        collect(event.ownerId(), event.workoutId(), event.records(), true);
    }

    @EventListener
    @Transactional
    public void onRecordAchieved(PersonalRecordAchieved event) {
        UUID workoutId = event.workoutId() == null ? event.sessionId() : event.workoutId();
        collect(event.ownerId(), workoutId, List.of(event.detail()), false);
    }

    /**
     * Sammelt Bestleistungen eines Trainings. Mit {@code replace} ist {@code records} die vollständige aktuelle Liste
     * (fehlende sind zurückgenommen), sonst kommen sie hinzu. Schon veröffentlichte bleiben, wie sie sind.
     */
    void collect(UUID ownerId, UUID workoutId, List<RecordDetail> records, boolean replace) {
        if (!access.isActive(ownerId)) {
            return;
        }
        List<RecordDetail> shareable = records
            .stream()
            .filter(record -> RivalEventRules.shareable(record.kind(), record.value(), record.previousValue(), record.priorSessions()))
            .toList();
        UUID collecting = store.lockCollecting(ownerId, workoutId).orElse(null);
        List<UUID> setIds = new ArrayList<>(shareable.stream().map(RecordDetail::setId).toList());
        Map<String, UUID> known = store.recordEvents(ownerId, setIds);
        Map<String, RecordRow> wanted = new LinkedHashMap<>();
        if (!replace && collecting != null) {
            store.records(collecting).forEach(row -> wanted.put(row.exerciseId() + "/" + row.kind(), row));
        }
        for (RecordDetail record : shareable) {
            UUID existing = known.get(RivalEventStore.recordKey(record.setId(), record.kind()));
            if (existing != null && !existing.equals(collecting)) {
                // Schon in einer veröffentlichten Mitteilung (oder doppelt zugestellt): nicht noch einmal
                meters.counter("gymprint.rival.duplicates", "kind", "record").increment();
                continue;
            }
            wanted.put(
                record.exerciseId() + "/" + record.kind(),
                new RecordRow(record.setId(), record.kind(), record.exerciseId(), name(record.exerciseName()), record.reps(), record.value(), record.unit(), record.achievedAt())
            );
        }
        if (wanted.isEmpty()) {
            if (collecting != null && replace) {
                // Alles zurückgenommen oder das Training verworfen, bevor die Mitteilung hinausging (FA-RIVAL-11)
                store.deleteEvent(collecting);
            }
            return;
        }
        Instant now = clock.instant();
        Instant due = now.plus(properties.events().collectWindow());
        UUID id;
        if (collecting == null) {
            id = store.insertCollecting(UUID.randomUUID(), ownerId, workoutId, due, now);
        } else {
            id = collecting;
            // Jede neue Bestleistung bekommt ihr volles Sammelfenster, damit ein Rückgängig sie noch verhindert (ADR 0091)
            Set<String> before = new HashSet<>();
            store.records(collecting).forEach(row -> before.add(RivalEventStore.recordKey(row.setId(), row.kind())));
            if (wanted.values().stream().anyMatch(row -> !before.contains(RivalEventStore.recordKey(row.setId(), row.kind())))) {
                store.extendDue(collecting, due);
            }
        }
        store.replaceRecords(id, ownerId, List.copyOf(wanted.values()));
    }

    private static String name(String exerciseName) {
        if (exerciseName == null) {
            return null;
        }
        return exerciseName.length() > 200 ? exerciseName.substring(0, 200) : exerciseName;
    }

    static void afterCommit(Runnable action) {
        if (!TransactionSynchronizationManager.isSynchronizationActive()) {
            action.run();
            return;
        }
        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    action.run();
                }
            }
        );
    }
}
