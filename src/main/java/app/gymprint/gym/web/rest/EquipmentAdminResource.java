package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.EquipmentAdmin;
import app.gymprint.gym.service.EquipmentAdmin.AdminModelDto;
import app.gymprint.gym.service.EquipmentAdmin.EquipmentReviewItemDto;
import app.gymprint.gym.service.EquipmentAdmin.ModelMergeResultDto;
import app.gymprint.gym.service.EquipmentAdmin.ModelPageDto;
import app.gymprint.gym.service.EquipmentDtos.EquipmentTypeDto;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * Geräteprüfung und Gerätekatalog (#90, FA-ADM-07, ADR 0063): Prüfliste neuer Gerätedatensätze, Freigeben,
 * Korrigieren, Zusammenführen, Verwerfen; Arten und Datensätze pflegen. Nur {@code ROLE_ADMIN}. Jede Änderung nennt
 * den Stand ({@code version}), ein veralteter ergibt 409.
 */
@RestController
@RequestMapping("/api/admin")
public class EquipmentAdminResource {

    private final EquipmentAdmin admin;
    private final CurrentUserService currentUser;

    public EquipmentAdminResource(EquipmentAdmin admin, CurrentUserService currentUser) {
        this.admin = admin;
        this.currentUser = currentUser;
    }

    public record VersionRequest(@NotNull Long version) {}

    public record ChangeRequest(@NotNull Long version, Map<String, Object> fields, List<UUID> removeExerciseIds, Boolean approve) {}

    public record MergeRequest(@NotNull Long version, @NotNull UUID targetId) {}

    public record TypeRequest(
        @NotNull Long version,
        @NotNull List<String> libraryEquipment,
        String weightKind,
        BigDecimal weightMin,
        BigDecimal weightMax,
        BigDecimal weightStep
    ) {}

    @GetMapping("/equipment-models/review")
    public List<EquipmentReviewItemDto> review() {
        return admin.reviewList();
    }

    @GetMapping("/equipment-models")
    public ModelPageDto search(
        @RequestParam(defaultValue = "") String q,
        @RequestParam(required = false) String typeId,
        @RequestParam(required = false) String reviewStatus,
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size
    ) {
        return admin.search(q, typeId, reviewStatus, page, size);
    }

    @GetMapping("/equipment-models/{id}")
    public AdminModelDto get(@PathVariable UUID id) {
        return admin.get(id);
    }

    @PutMapping("/equipment-models/{id}")
    public AdminModelDto change(@PathVariable UUID id, @Valid @RequestBody ChangeRequest request) {
        return admin.correct(currentUser.ownerId(), id, request.version(), request.fields(), request.removeExerciseIds(), Boolean.TRUE.equals(request.approve()));
    }

    @PostMapping("/equipment-models/{id}/approve")
    public AdminModelDto approve(@PathVariable UUID id, @Valid @RequestBody VersionRequest request) {
        return admin.approve(currentUser.ownerId(), id, request.version());
    }

    @PostMapping("/equipment-models/{id}/merge")
    public ModelMergeResultDto merge(@PathVariable UUID id, @Valid @RequestBody MergeRequest request) {
        return admin.merge(currentUser.ownerId(), id, request.version(), request.targetId());
    }

    @PostMapping("/equipment-models/{id}/discard")
    public AdminModelDto discard(@PathVariable UUID id, @Valid @RequestBody VersionRequest request) {
        return admin.discard(currentUser.ownerId(), id, request.version());
    }

    @GetMapping("/equipment-types")
    public List<EquipmentTypeDto> types() {
        return admin.types();
    }

    @PutMapping("/equipment-types/{id}")
    public EquipmentTypeDto changeType(@PathVariable String id, @Valid @RequestBody TypeRequest request) {
        return admin.changeType(
            currentUser.ownerId(),
            id,
            request.version(),
            request.libraryEquipment(),
            request.weightKind(),
            request.weightMin(),
            request.weightMax(),
            request.weightStep()
        );
    }
}
