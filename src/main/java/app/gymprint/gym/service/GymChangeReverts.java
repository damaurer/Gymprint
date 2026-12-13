package app.gymprint.gym.service;

import app.gymprint.gym.domain.EquipmentEnums;
import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.domain.GymStatus;
import app.gymprint.gym.repository.ExecutabilityStore;
import app.gymprint.gym.repository.GymChangeStore;
import app.gymprint.gym.repository.GymChangeStore.ChangeRow;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.gym.service.GymChangeService.GymChangeDto;
import app.gymprint.web.rest.errors.NotFoundException;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Rückgängig einer Änderung (#88, FA-GYM-14, ADR 0061): stellt den alten Wert her und schreibt selbst einen Eintrag mit
 * Verweis; der zurückgenommene Eintrag trägt danach „rückgängig gemacht“. Jede Person, die das Gym lesen und pflegen
 * darf, kann zurücknehmen; es zählt für das Tageslimit ({@link GymWriteGuard}). Ein „hinzugefügt“ oder
 * „wiederhergestellt“ zurückzunehmen entfernt das Gerät: außerhalb von Homegyms nur für die Administration und wer es
 * hinzugefügt hat (ADR 0119, sonst 403 {@code gym-equipment-removal-not-allowed}).
 *
 * <p>Hat sich der Wert seither erneut geändert, ist das ein Konflikt mit den Änderungen dazwischen, außer
 * {@code force}: Der Client fragt nach, statt still zu überschreiben. Rückgängig gilt für Stammdaten, Geräte
 * (hinzugefügt, entfernt, wiederhergestellt, Anzahl, Bereich, Werte) und Zuordnungen je Gym
 * ({@link GymChangeService#REVERTIBLE}); Statusmeldungen folgen ihren eigenen Regeln (Widerspruch, #87).
 */
@Service
public class GymChangeReverts {

    /** Ergebnis: {@code conflict} leer = zurückgenommen, sonst die Änderungen dazwischen. */
    public record Outcome(GymChangeDto change, List<GymChangeDto> later, boolean conflict) {}

    /** Arten, die einen späteren Stand desselben Objekts bilden (für die Liste „dazwischen“). */
    private static final Set<String> LATER_KINDS;

    static {
        Set<String> kinds = new HashSet<>(GymChangeService.REVERTIBLE);
        kinds.add(GymChangeService.EQUIPMENT_STATUS_CHANGED);
        LATER_KINDS = Set.copyOf(kinds);
    }

    private final GymChangeStore store;
    private final GymChangeService history;
    private final GymStore gyms;
    private final GymRepository gymEntities;
    private final GymAccessPolicy policy;
    private final GymWriteGuard guard;
    private final GymService gymService;
    private final GymEquipmentService equipment;
    private final GymExerciseOverrideService overrides;
    private final ExecutabilityStore executability;

    public GymChangeReverts(
        GymChangeStore store,
        GymChangeService history,
        GymStore gyms,
        GymRepository gymEntities,
        GymAccessPolicy policy,
        GymWriteGuard guard,
        GymService gymService,
        GymEquipmentService equipment,
        GymExerciseOverrideService overrides,
        ExecutabilityStore executability
    ) {
        this.store = store;
        this.history = history;
        this.gyms = gyms;
        this.gymEntities = gymEntities;
        this.policy = policy;
        this.guard = guard;
        this.gymService = gymService;
        this.equipment = equipment;
        this.overrides = overrides;
        this.executability = executability;
    }

    /**
     * Nimmt die Änderung {@code changeId} zurück. Nicht lesbar oder kein Eintrag eines Gyms: 404; gesperrtes Gym: 409;
     * nicht umkehrbare Art oder schon zurückgenommen: 409. Bei einem Konflikt ändert sich nichts.
     */
    @Transactional
    public Outcome revert(UUID viewer, UUID changeId, boolean force) {
        ChangeRow row = store.lock(changeId).orElseThrow(NotFoundException::new);
        if (row.gymId() == null) {
            throw new NotFoundException();
        }
        GymStore.GymRow gym = gyms.find(policy.visibleTo(viewer), row.gymId()).orElseThrow(NotFoundException::new);
        if (!GymStatus.ACTIVE.wire().equals(gym.status())) {
            throw EquipmentErrors.gymNotActive();
        }
        GymAccessPolicy.requireMaintain(gym);
        if (!GymChangeService.REVERTIBLE.contains(row.kind())) {
            throw GymErrors.changeNotRevertible();
        }
        if (row.undoneBy() != null) {
            throw GymErrors.changeReverted();
        }
        if (
            (GymChangeService.EQUIPMENT_ADDED.equals(row.kind()) || GymChangeService.EQUIPMENT_RESTORED.equals(row.kind())) &&
            !GymKind.HOME.wire().equals(gym.kind()) &&
            !equipment.mayRemoveAtOnce(viewer, row.equipmentId())
        ) {
            // Zurücknehmen hieße entfernen: nur Administration und wer es hinzugefügt hat (ADR 0119)
            throw GymErrors.removalNotAllowed();
        }
        guard.check(viewer);
        Map<String, Object> oldValue = orEmpty(history.values(row.oldValue()));
        Map<String, Object> newValue = orEmpty(history.values(row.newValue()));
        List<ChangeRow> laterRows = store.later(row, LATER_KINDS).stream().filter(other -> sameTarget(row, newValue, other)).toList();
        if (!force && changedSince(row, newValue, laterRows)) {
            return new Outcome(history.dto(row), laterRows.stream().map(history::dto).toList(), true);
        }
        switch (row.kind()) {
            case GymChangeService.GYM_CHANGED -> gymService.update(viewer, row.gymId(), restricted(oldValue, GymService.MASTER_FIELDS), row.id());
            case GymChangeService.EQUIPMENT_ADDED, GymChangeService.EQUIPMENT_RESTORED -> equipment.revertStatus(viewer, row.equipmentId(), EquipmentStatus.REMOVED, row.id());
            case GymChangeService.EQUIPMENT_REMOVED -> equipment.revertStatus(viewer, row.equipmentId(), status(oldValue), row.id());
            case GymChangeService.EQUIPMENT_CHANGED -> equipment.revertValues(viewer, row.equipmentId(), oldValue, row.id());
            case GymChangeService.EXERCISE_OVERRIDE_SET, GymChangeService.EXERCISE_OVERRIDE_CLEARED -> {
                Map<String, Object> body = new LinkedHashMap<>();
                body.put("gymId", row.gymId().toString());
                body.put("exerciseId", String.valueOf(oldValue.getOrDefault("exerciseId", newValue.get("exerciseId"))));
                if (row.equipmentId() != null) {
                    body.put("equipmentId", row.equipmentId().toString());
                }
                body.put("kind", oldValue.get("kind"));
                overrides.apply(viewer, row.gymId(), null, body, row.id());
            }
            default -> throw GymErrors.changeNotRevertible();
        }
        return new Outcome(history.dto(store.find(row.id()).orElseThrow()), List.of(), false);
    }

    /** Betrifft {@code other} dasselbe Objekt (Gerät, Stammdaten oder Anpassung derselben Übung)? */
    private boolean sameTarget(ChangeRow row, Map<String, Object> newValue, ChangeRow other) {
        if (row.equipmentId() != null && !isOverride(row.kind())) {
            return !isOverride(other.kind());
        }
        if (GymChangeService.GYM_CHANGED.equals(row.kind())) {
            return GymChangeService.GYM_CHANGED.equals(other.kind());
        }
        if (!isOverride(other.kind())) {
            return false;
        }
        Map<String, Object> values = orEmpty(history.values(other.newValue()));
        return Objects.equals(text(values.get("exerciseId")), text(newValue.get("exerciseId")));
    }

    private static boolean isOverride(String kind) {
        return GymChangeService.EXERCISE_OVERRIDE_SET.equals(kind) || GymChangeService.EXERCISE_OVERRIDE_CLEARED.equals(kind);
    }

    /** Hat sich der Wert seit der Änderung erneut geändert? */
    private boolean changedSince(ChangeRow row, Map<String, Object> newValue, List<ChangeRow> laterRows) {
        return switch (row.kind()) {
            case GymChangeService.GYM_CHANGED -> differs(GymService.master(gymEntities.findById(row.gymId()).orElseThrow()), newValue);
            case GymChangeService.EQUIPMENT_ADDED -> {
                Map<String, Object> current = equipment.currentValues(row.equipmentId()).orElseThrow(NotFoundException::new);
                yield EquipmentStatus.REMOVED.wire().equals(current.get("status")) || !laterRows.isEmpty();
            }
            case GymChangeService.EQUIPMENT_REMOVED, GymChangeService.EQUIPMENT_RESTORED, GymChangeService.EQUIPMENT_CHANGED ->
                differs(equipment.currentValues(row.equipmentId()).orElseThrow(NotFoundException::new), newValue);
            case GymChangeService.EXERCISE_OVERRIDE_SET, GymChangeService.EXERCISE_OVERRIDE_CLEARED -> {
                UUID exerciseId = GymSyncHandler.uuid(String.valueOf(newValue.get("exerciseId")));
                String current = executability.findOverride(ExerciseOverrideIds.of(row.gymId(), exerciseId, row.equipmentId())).map(ExecutabilityStore.OverrideRow::kind).orElse(null);
                yield !Objects.equals(current, newValue.get("kind"));
            }
            default -> true;
        };
    }

    /** Weicht ein Feld des neuen Werts vom aktuellen ab? Zahlen vergleicht es als Text (JSON kennt keine Typen). */
    private static boolean differs(Map<String, Object> current, Map<String, Object> newValue) {
        for (Map.Entry<String, Object> field : newValue.entrySet()) {
            if ("reason".equals(field.getKey()) || "copiedFrom".equals(field.getKey())) {
                continue;
            }
            if (!Objects.equals(text(current.get(field.getKey())), text(field.getValue()))) {
                return true;
            }
        }
        return false;
    }

    private static String text(Object value) {
        return value == null ? null : value.toString();
    }

    private static Map<String, Object> restricted(Map<String, Object> values, List<String> fields) {
        Map<String, Object> result = new LinkedHashMap<>();
        values.forEach((key, value) -> {
            if (fields.contains(key)) {
                result.put(key, value);
            }
        });
        return result;
    }

    private static EquipmentStatus status(Map<String, Object> oldValue) {
        Object status = oldValue.get("status");
        try {
            EquipmentStatus parsed = EquipmentEnums.parse(EquipmentStatus.class, String.valueOf(status));
            return parsed == EquipmentStatus.REMOVED ? EquipmentStatus.AVAILABLE : parsed;
        } catch (IllegalArgumentException e) {
            return EquipmentStatus.AVAILABLE;
        }
    }

    private static Map<String, Object> orEmpty(Map<String, Object> values) {
        return values == null ? Map.of() : values;
    }
}
