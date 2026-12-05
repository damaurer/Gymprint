package app.gymprint.gym.service;

import app.gymprint.gym.domain.GymKind;
import app.gymprint.gym.repository.GymRepository;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.gym.service.GymDtos.DuplicateCandidateDto;
import app.gymprint.gym.service.GymDtos.GymDto;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOperationType;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.web.rest.errors.NotFoundException;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;

/**
 * Gyms in der Synchronisation (#80, ADR 0053). Gym-Daten sind gemeinsame Daten: Änderungen stehen mit dem Bereich
 * {@code gym:<id>} in der Änderungsfolge, gespiegelt wird der Umfang aus {@link GymMirror}.
 *
 * <p>Aus der Warteschlange kommt bisher nur das Anlegen, als Gemeinschaftsoperation ({@code op: community}) mit
 * der vom Gerät vergebenen ID. Der Handler prüft beim Eingang erneut auf Dubletten: Ein Treffer ist ein Konflikt mit
 * dem vorhandenen Gym ({@code server} = dessen Stand, andere ID), außer {@code createDespiteDuplicates} ist gesetzt.
 * Stammdaten ändern (#88): {@code action: update} mit den Feldern aus {@link GymService#MASTER_FIELDS} für ein
 * vorhandenes Gym, in Eingangsreihenfolge (kein Versionsvergleich; der Verlauf hält jede Änderung fest).
 * Homegyms (#89): Anlegen mit {@code kind: home} (nur Name und Zeitzone), Löschen mit {@code action: delete} (nur
 * der Eigentümer).
 */
@Component
public class GymSyncHandler implements SyncHandler {

    static final Set<String> FIELDS = Set.of(
        "name",
        "providerId",
        "address",
        "postalCode",
        "city",
        "country",
        "latitude",
        "longitude",
        "timeZone",
        "createDespiteDuplicates",
        "action",
        "kind"
    );

    /** {@code action} einer Gemeinschaftsoperation, die Stammdaten eines vorhandenen Gyms ändert (#88). */
    static final String UPDATE = "update";

    /** {@code action}: eigenes Homegym löschen (#89, nur als gelöscht markiert). */
    static final String DELETE = "delete";

    private final GymService service;
    private final GymRepository gyms;
    private final GymStore store;
    private final GymAccessPolicy policy;
    private final GymMirror mirror;
    private final HomegymSharing homegyms;

    public GymSyncHandler(GymService service, GymRepository gyms, GymStore store, GymAccessPolicy policy, GymMirror mirror, HomegymSharing homegyms) {
        this.service = service;
        this.gyms = gyms;
        this.store = store;
        this.policy = policy;
        this.mirror = mirror;
        this.homegyms = homegyms;
    }

    @Override
    public String entity() {
        return GymService.ENTITY;
    }

    @Override
    public ConflictRule conflictRule() {
        return ConflictRule.COMMUNITY;
    }

    @Override
    public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
        if (operation.op() != SyncOperationType.COMMUNITY) {
            throw SyncErrors.operationNotAllowed();
        }
        Map<String, Object> patch = operation.patchOrEmpty();
        for (String field : patch.keySet()) {
            if (!FIELDS.contains(field)) {
                throw SyncErrors.unknownField();
            }
        }
        var existing = gyms.findById(operation.id());
        if (existing.isPresent() && DELETE.equals(patch.get("action"))) {
            // Auch eine Wiederholung nach dem Löschen (dann nicht mehr lesbar) bestätigt nur
            homegyms.delete(ownerId, operation.id());
            return SyncOutcome.deleted();
        }
        if (existing.isPresent()) {
            if (!policy.canRead(ownerId, existing.get())) {
                throw new NotFoundException();
            }
            if (patch.containsKey("action") && !UPDATE.equals(patch.get("action"))) {
                throw GymErrors.invalid();
            }
            if (UPDATE.equals(patch.get("action"))) {
                Map<String, Object> fields = new java.util.LinkedHashMap<>(patch);
                fields.remove("action");
                GymDto updated = service.update(ownerId, operation.id(), fields, null);
                return SyncOutcome.applied(updated.version(), updated.state(), List.of());
            }
            if (ownerId.equals(existing.get().getCreatedBy())) {
                // Eigenes Anlegen kam schon an (Quittung verloren, neue Operation): nichts Neues
                GymDto current = service.readable(ownerId, operation.id()).orElseThrow(NotFoundException::new);
                return SyncOutcome.applied(current.version(), current.state(), List.of());
            }
            throw SyncErrors.operationNotAllowed();
        }
        if (UPDATE.equals(patch.get("action")) || DELETE.equals(patch.get("action"))) {
            // Ändern oder Löschen eines Gyms, das es (für diese Person) nicht gibt
            throw new NotFoundException();
        }
        if (patch.containsKey("action")) {
            throw GymErrors.invalid();
        }
        if (patch.containsKey("kind") && !"public".equals(patch.get("kind"))) {
            if (!GymKind.HOME.wire().equals(patch.get("kind"))) {
                throw GymErrors.invalid();
            }
            // Homegym (#89): nur Name und Zeitzone, keine Dublettenprüfung
            GymDto created = service.insertHomeFromSync(ownerId, operation.id(), input(patch));
            return SyncOutcome.applied(created.version(), created.state(), List.of());
        }
        GymInput input = service.validatedForSync(ownerId, input(patch));
        if (!input.createDespiteDuplicates()) {
            List<DuplicateCandidateDto> candidates = service.candidates(ownerId, input);
            if (!candidates.isEmpty()) {
                GymDto duplicate = candidates.getFirst().gym();
                return SyncOutcome.conflict(duplicate.version(), duplicate.state());
            }
        }
        GymDto created = service.insertFromSync(ownerId, operation.id(), input);
        return SyncOutcome.applied(created.version(), created.state(), List.of());
    }

    @Override
    public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
        return service.readable(ownerId, id).map(GymDto::state);
    }

    @Override
    public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
        store.findAll(policy.visibleTo(ownerId), mirror.gymIds(ownerId)).forEach(row -> sink.accept(GymDto.of(row).state()));
    }

    private static GymInput input(Map<String, Object> patch) {
        return new GymInput(
            text(patch.get("name")),
            uuid(patch.get("providerId")),
            text(patch.get("address")),
            text(patch.get("postalCode")),
            text(patch.get("city")),
            text(patch.get("country")),
            number(patch.get("latitude")),
            number(patch.get("longitude")),
            text(patch.get("timeZone")),
            Boolean.TRUE.equals(flag(patch.get("createDespiteDuplicates")))
        );
    }

    private static String text(Object value) {
        if (value == null || value instanceof String) {
            return (String) value;
        }
        throw GymErrors.invalid();
    }

    private static Double number(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof Number number) {
            return number.doubleValue();
        }
        throw GymErrors.invalid();
    }

    private static Boolean flag(Object value) {
        if (value == null || value instanceof Boolean) {
            return (Boolean) value;
        }
        throw GymErrors.invalid();
    }

    static UUID uuid(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text) {
            try {
                return UUID.fromString(text);
            } catch (IllegalArgumentException e) {
                throw GymErrors.invalid();
            }
        }
        throw GymErrors.invalid();
    }
}
