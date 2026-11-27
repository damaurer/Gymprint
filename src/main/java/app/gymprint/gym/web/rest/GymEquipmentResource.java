package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.EquipmentDtos.BatchResultDto;
import app.gymprint.gym.service.EquipmentDtos.CopyResultDto;
import app.gymprint.gym.service.EquipmentDtos.GymEquipmentDto;
import app.gymprint.gym.service.EquipmentDtos.GymEquipmentListDto;
import app.gymprint.gym.service.EquipmentInput;
import app.gymprint.gym.service.EquipmentInput.Action;
import app.gymprint.gym.service.GymEquipmentBatch;
import app.gymprint.gym.service.GymEquipmentService;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Gerätebestand der Gyms (#83, docs/02 §3.4 „Gym-Pflege“, ADR 0056): Bestand nach Bereichen, Übernehmen, Ändern,
 * Bestätigen, Status melden, Sammelpflege und Kopie eines Gyms. Offline laufen dieselben Änderungen als
 * {@code op: community} auf {@code gym-equipment} (Feld {@code action} wie in der Sammelpflege).
 */
@RestController
public class GymEquipmentResource {

    private final GymEquipmentService service;
    private final GymEquipmentBatch batch;
    private final CurrentUserService currentUser;

    public GymEquipmentResource(GymEquipmentService service, GymEquipmentBatch batch, CurrentUserService currentUser) {
        this.service = service;
        this.batch = batch;
        this.currentUser = currentUser;
    }

    /** Bestand nach Bereichen mit Status, Herkunft, Stand der Daten und „zuletzt bestätigt“ (FA-GYM-03, FA-HERST-07). */
    @GetMapping("/api/gyms/{gymId}/equipment")
    public GymEquipmentListDto list(@PathVariable UUID gymId, @RequestParam(defaultValue = "false") boolean includeRemoved) {
        return service.list(currentUser.ownerId(), gymId, includeRemoved);
    }

    /** Übernimmt einen Gerätedatensatz ({@code modelId}) mit Anzahl, Bereich und optional eigenen Gewichtswerten. */
    @PostMapping("/api/gyms/{gymId}/equipment")
    @ResponseStatus(HttpStatus.CREATED)
    public GymEquipmentDto adopt(@PathVariable UUID gymId, @RequestBody Map<String, Object> body) {
        return service.apply(currentUser.ownerId(), gymId, EquipmentInput.equipment(body, null, Action.ADOPT));
    }

    /** Sammelpflege: {@code {"items": [{"action": "adopt|update|confirm|remove|report", …}]}}, höchstens 100. */
    @PostMapping("/api/gyms/{gymId}/equipment/batch")
    public BatchResultDto batch(@PathVariable UUID gymId, @RequestBody BatchRequest request) {
        return batch.apply(currentUser.ownerId(), gymId, request.items());
    }

    public record BatchRequest(List<Map<String, Object>> items) {}

    /** Kopie eines Gyms (FA-GYM-07) in ein Gym ohne Geräte; alle übernommenen Geräte sind „ungeprüft“. */
    @PostMapping("/api/gyms/{gymId}/copy-from/{sourceId}")
    public CopyResultDto copy(@PathVariable UUID gymId, @PathVariable UUID sourceId) {
        return service.copy(currentUser.ownerId(), gymId, sourceId);
    }

    /**
     * Nächste offene Bestätigungsfrage nach einem Training (FA-GYM-11, #87): {@code {"exerciseIds": […],
     * "excludedIds": […]}}. 200 mit dem Gerät oder 204, wenn nichts zu fragen ist. Die Übungen stehen im Body, damit sie
     * in keinem Anfrageprotokoll landen.
     */
    @PostMapping("/api/gyms/{gymId}/confirmation-question")
    public ResponseEntity<GymEquipmentDto> question(@PathVariable UUID gymId, @RequestBody QuestionRequest request) {
        return service
            .question(currentUser.ownerId(), gymId, request.exerciseIds() == null ? List.of() : request.exerciseIds(), request.excludedIds() == null ? List.of() : request.excludedIds())
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.noContent().build());
    }

    public record QuestionRequest(List<UUID> exerciseIds, List<UUID> excludedIds) {}

    /** Anzahl, Bereich und Gewichtswerte; ein Gewichtswert {@code null} gilt wieder wie der Datensatz. */
    @PatchMapping("/api/gym-equipment/{id}")
    public GymEquipmentDto update(@PathVariable UUID id, @RequestBody Map<String, Object> body) {
        return service.apply(currentUser.ownerId(), null, EquipmentInput.equipment(body, id, Action.UPDATE).forPath(id, Action.UPDATE));
    }

    /** „Stimmt“ (FR-20). */
    @PostMapping("/api/gym-equipment/{id}/confirm")
    public GymEquipmentDto confirm(@PathVariable UUID id) {
        return service.apply(currentUser.ownerId(), null, EquipmentInput.equipment(Map.of(), id, Action.CONFIRM));
    }

    /** Status melden: {@code {"status": "defective|removed|available"}}. */
    @PostMapping("/api/gym-equipment/{id}/status")
    public GymEquipmentDto status(@PathVariable UUID id, @RequestBody Map<String, Object> body) {
        Object status = body.get("status");
        return service.apply(currentUser.ownerId(), null, EquipmentInput.equipment(status == null ? Map.of() : Map.of("status", status), id, Action.REPORT));
    }

    /** Aus dem Gym nehmen: ungeprüfte Geräte sofort, bestätigte als Meldung „nicht mehr da“. */
    @PostMapping("/api/gym-equipment/{id}/remove")
    public GymEquipmentDto remove(@PathVariable UUID id) {
        return service.apply(currentUser.ownerId(), null, EquipmentInput.equipment(Map.of(), id, Action.REMOVE));
    }
}
