package app.gymprint.gym.service;

import app.gymprint.gym.repository.GymChangeStore;
import app.gymprint.gym.repository.GymChangeStore.ChangeRow;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Änderungsverlauf der Gyms (#83, #88, docs/02 §3.3 „GymChangeLog“, FA-GYM-14, FA-GYM-32, ADR 0061): Jede Änderung an
 * einem Gym, einem Gym-Gerät oder einem Gerätedatensatz schreibt hier, in der Transaktion der Änderung, Art, alten und
 * neuen Wert (nur die geänderten Felder) und intern die Person. Einträge eines Gyms stehen als {@code gym-change} im
 * Bereich {@code gym:<id>} (gespiegelt, offline lesbar); ein Rückgängig verweist auf den zurückgenommenen Eintrag, der
 * dadurch „rückgängig gemacht“ trägt. Nach außen nie die Person (E-19, E-59), nur „von einem Mitglied“.
 *
 * <p>Der Verlauf steht nie im Log; er enthält keine Trainings- oder Standortinhalte, nur Gerätedaten.
 */
@Service
public class GymChangeService {

    /** Name in der Änderungsfolge und in der Warteschlange. */
    public static final String ENTITY = "gym-change";

    /** Arten der Änderung (Schlüssel {@code gyms.history.kind.<art>} im Client). */
    public static final String GYM_CREATED = "gym-created";
    /** Stammdaten eines Gyms geändert (#88): Name, Anbieter, Adresse, Postleitzahl, Ort. */
    public static final String GYM_CHANGED = "gym-changed";
    public static final String MODEL_CREATED = "equipment-model-created";
    public static final String MODEL_CHANGED = "equipment-model-changed";
    public static final String MODEL_EXERCISES_ADDED = "equipment-model-exercises-added";
    /** Übung fiel weg, weil die eigene Übung mit dem Konto gelöscht wurde (ohne Person). */
    public static final String MODEL_EXERCISES_REMOVED = "equipment-model-exercises-removed";
    public static final String EQUIPMENT_ADDED = "equipment-added";
    public static final String EQUIPMENT_CHANGED = "equipment-changed";
    public static final String EQUIPMENT_REMOVED = "equipment-removed";
    /** Ein entferntes Gerät ist wieder da (Rückgängig eines Entfernens, #88). */
    public static final String EQUIPMENT_RESTORED = "equipment-restored";
    public static final String EQUIPMENT_STATUS_CHANGED = "equipment-status-changed";
    /** Moderation (#90): Meldung zu einer Änderung geprüft, Wert bleibt („So lassen“). */
    public static final String MODERATION_KEPT = "moderation-kept";
    /** Moderation (#90): Gym gesperrt bzw. entsperrt. */
    public static final String GYM_BLOCKED = "gym-blocked";
    public static final String GYM_UNBLOCKED = "gym-unblocked";
    /** Moderation (#90): ein anderes Gym wurde in dieses zusammengeführt bzw. dieses in ein anderes. */
    public static final String GYM_MERGED = "gym-merged";
    /** Moderation (#90): Gerätedatensatz in einen anderen zusammengeführt; das Gym-Gerät zeigt jetzt auf das Ziel. */
    public static final String EQUIPMENT_MODEL_REPLACED = "equipment-model-replaced";
    /** Übung im Gym ergänzt oder ausgeschlossen (#85), alter und neuer Wert mit {@code kind}. */
    public static final String EXERCISE_OVERRIDE_SET = "exercise-override-set";
    /** Anpassung aufgehoben (#85). */
    public static final String EXERCISE_OVERRIDE_CLEARED = "exercise-override-cleared";
    /**
     * Herstellerabfrage (#133, FA-HERST-04): Werte des Herstellermodells haben sich geändert und gelten für dieses Gerät,
     * soweit sie nicht als abweichend markiert sind. Ohne Person; im Verlauf als „Herstellerdaten“.
     */
    public static final String MANUFACTURER_DATA = "manufacturer-data";
    /**
     * Hersteller des Gyms geändert (#135): alter und neuer Wert als {@code manufacturers} (Namen in Reihenfolge). Nicht
     * rückgängig zu machen; die Zuweisung steuert nur Auswahl und Suche beim Einrichten.
     */
    public static final String GYM_MANUFACTURERS_CHANGED = "gym-manufacturers-changed";

    /**
     * Arten, die jede Person rückgängig machen kann (FA-GYM-14): Stammdaten, Geräte und Zuordnungen. Anlegen eines Gyms
     * und Statusmeldungen nicht (eigene Regeln: Meldung „gibt es nicht“ bzw. Widerspruch, #87); Gerätedatensätze gelten
     * für alle Gyms und gehören in die Moderation (#90).
     */
    public static final Set<String> REVERTIBLE = Set.of(
        GYM_CHANGED,
        EQUIPMENT_ADDED,
        EQUIPMENT_CHANGED,
        EQUIPMENT_REMOVED,
        EQUIPMENT_RESTORED,
        EXERCISE_OVERRIDE_SET,
        EXERCISE_OVERRIDE_CLEARED
    );

    /** Zähler {@code gymprint.gym.changes} mit {@code type} ({@code change}, {@code revert}), je Tag über die Abfrage. */
    static final String METER = "gymprint.gym.changes";

    /** Erstbefüllung: so viele jüngste Einträge je gespiegeltem Gym, ältere lädt der Verlauf über REST nach. */
    static final int MIRROR_PER_GYM = 200;

    /** Höchstzahl je Seite. */
    public static final int MAX_PAGE = 100;

    private final GymChangeStore store;
    private final GymStore gyms;
    private final GymAccessPolicy policy;
    private final GymMirror mirror;
    private final SyncChangeRecorder changes;
    private final GymAnomalies anomalies;
    private final MeterRegistry meters;
    private final JsonMapper json;
    private final Clock clock;

    public GymChangeService(
        GymChangeStore store,
        GymStore gyms,
        GymAccessPolicy policy,
        GymMirror mirror,
        SyncChangeRecorder changes,
        GymAnomalies anomalies,
        MeterRegistry meters,
        JsonMapper json,
        Clock clock
    ) {
        this.store = store;
        this.gyms = gyms;
        this.policy = policy;
        this.mirror = mirror;
        this.changes = changes;
        this.anomalies = anomalies;
        this.meters = meters;
        this.json = json;
        this.clock = clock;
    }

    /**
     * Eine Änderung; {@code gymId} oder {@code modelId} ist gesetzt, alte bzw. neue Werte dürfen fehlen.
     *
     * @param reverts der Eintrag, den diese Änderung rückgängig macht, oder leer
     */
    public record Change(UUID gymId, UUID modelId, UUID equipmentId, String kind, Map<String, Object> oldValue, Map<String, Object> newValue, UUID reverts) {
        public Change(UUID gymId, UUID modelId, UUID equipmentId, String kind, Map<String, Object> oldValue, Map<String, Object> newValue) {
            this(gymId, modelId, equipmentId, kind, oldValue, newValue, null);
        }
    }

    /**
     * Eintrag in den Verlauf, in der Transaktion der Änderung. Ein Rückgängig markiert den zurückgenommenen Eintrag.
     * Liefert die ID des neuen Eintrags.
     */
    @Transactional(propagation = Propagation.MANDATORY)
    public UUID record(UUID changedBy, Change change) {
        if (change.gymId() == null && change.modelId() == null) {
            throw new IllegalArgumentException("gymId or modelId");
        }
        UUID id = UUID.randomUUID();
        boolean byAdmin = GymModerationScope.active();
        store.insert(
            id,
            change.gymId(),
            change.modelId(),
            change.equipmentId(),
            changedBy,
            clock.instant(),
            change.kind(),
            change.oldValue() == null ? null : json.writeValueAsString(change.oldValue()),
            change.newValue() == null ? null : json.writeValueAsString(change.newValue()),
            change.reverts(),
            byAdmin
        );
        if (change.gymId() != null) {
            changes.recordScoped(GymService.scope(change.gymId()), ENTITY, id, SyncChangeKind.CREATED, 1);
        }
        if (change.reverts() != null) {
            long version = store.markUndone(change.reverts(), id);
            store
                .find(change.reverts())
                .map(ChangeRow::gymId)
                .ifPresent(gymId -> changes.recordScoped(GymService.scope(gymId), ENTITY, change.reverts(), SyncChangeKind.UPDATED, version));
        }
        meters.counter(METER, "type", change.reverts() == null ? "change" : "revert").increment();
        if (!byAdmin) {
            anomalies.afterChange(changedBy, change.gymId(), change.equipmentId(), change.kind());
        }
        return id;
    }

    /**
     * Ein Eintrag im Verlauf, ohne Person. {@code undone}: eine spätere Änderung hat ihn rückgängig gemacht;
     * {@code revertsId}: dieser Eintrag ist selbst ein Rückgängig; {@code revertible}: die Art lässt sich zurücknehmen
     * (ob sich der Wert inzwischen geändert hat, prüft erst das Rückgängig).
     */
    public record GymChangeDto(
        UUID id,
        long version,
        UUID gymId,
        UUID equipmentId,
        String equipmentName,
        String kind,
        Map<String, Object> oldValue,
        Map<String, Object> newValue,
        Instant changedAt,
        boolean undone,
        UUID revertsId,
        boolean revertible,
        boolean byAdmin
    ) {
        /** Stand für Änderungsfolge und Warteschlange. */
        public Map<String, Object> state() {
            Map<String, Object> state = new LinkedHashMap<>();
            state.put("id", id);
            state.put("version", version);
            state.put("gymId", gymId);
            state.put("equipmentId", equipmentId);
            state.put("equipmentName", equipmentName);
            state.put("kind", kind);
            state.put("oldValue", oldValue);
            state.put("newValue", newValue);
            state.put("changedAt", changedAt);
            state.put("undone", undone);
            state.put("revertsId", revertsId);
            state.put("revertible", revertible);
            state.put("byAdmin", byAdmin);
            return state;
        }
    }

    /** Eine Seite des Verlaufs; {@code next} ist die Marke für die nächste Seite oder leer. */
    public record GymChangePageDto(List<GymChangeDto> items, String next) {}

    /**
     * Verlauf eines lesbaren Gyms (nicht lesbar: 404), neueste zuerst, optional nur ein Gerät. {@code before} ist die
     * Marke {@code next} einer vorigen Seite.
     */
    @Transactional(readOnly = true)
    public GymChangePageDto page(UUID viewer, UUID gymId, UUID equipmentId, String before, int size) {
        gyms.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
        int limit = Math.max(1, Math.min(size, MAX_PAGE));
        Instant beforeAt = null;
        UUID beforeId = null;
        if (before != null && !before.isBlank()) {
            String[] parts = before.split("_", 2);
            try {
                long micros = Long.parseLong(parts[0]);
                beforeAt = Instant.ofEpochSecond(Math.floorDiv(micros, 1_000_000L), Math.floorMod(micros, 1_000_000L) * 1_000L);
                beforeId = UUID.fromString(parts[1]);
            } catch (RuntimeException e) {
                throw GymErrors.invalid();
            }
        }
        List<ChangeRow> rows = store.page(gymId, equipmentId, beforeAt, beforeId, limit);
        String next = null;
        if (rows.size() > limit) {
            rows = rows.subList(0, limit);
            ChangeRow last = rows.getLast();
            next = cursor(last);
        }
        return new GymChangePageDto(rows.stream().map(this::dto).toList(), next);
    }

    /** Ein Eintrag, wenn die Person sein Gym lesen darf (Warteschlange, Änderungsfolge). */
    @Transactional(readOnly = true)
    public Optional<GymChangeDto> readable(UUID viewer, UUID id) {
        return store.find(id).filter(row -> row.gymId() != null && gyms.find(policy.visibleTo(viewer), row.gymId()).isPresent()).map(this::dto);
    }

    /** Die jüngsten Einträge der gespiegelten Gyms (Erstbefüllung). */
    @Transactional(readOnly = true)
    public void snapshot(UUID viewer, Consumer<Map<String, Object>> sink) {
        Collection<UUID> gymIds = mirror.gymIds(viewer);
        store.latest(gymIds, MIRROR_PER_GYM).forEach(row -> sink.accept(dto(row).state()));
    }

    GymChangeDto dto(ChangeRow row) {
        return new GymChangeDto(
            row.id(),
            row.version(),
            row.gymId(),
            row.equipmentId(),
            row.equipmentName(),
            row.kind(),
            values(row.oldValue()),
            values(row.newValue()),
            row.changedAt(),
            row.undoneBy() != null,
            row.revertsId(),
            row.gymId() != null && REVERTIBLE.contains(row.kind()),
            row.byAdmin()
        );
    }

    @SuppressWarnings("unchecked")
    Map<String, Object> values(String text) {
        return text == null ? null : json.readValue(text, LinkedHashMap.class);
    }

    /** Marke aus Zeitpunkt in Mikrosekunden (Genauigkeit von PostgreSQL) und ID. */
    private static String cursor(ChangeRow row) {
        Instant at = row.changedAt();
        return (at.getEpochSecond() * 1_000_000L + at.getNano() / 1_000L) + "_" + row.id();
    }
}
