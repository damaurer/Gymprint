package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.EquipmentDtos.GymEquipmentDto;
import app.gymprint.gym.service.GymEquipmentService;
import app.gymprint.gym.service.GymDtos.GymPageDto;
import app.gymprint.gym.service.GymMerge;
import app.gymprint.gym.service.GymMerge.MergeResultDto;
import app.gymprint.gym.service.GymModeration;
import app.gymprint.gym.service.GymModeration.BanDto;
import app.gymprint.gym.service.GymModeration.GymRefDto;
import app.gymprint.gym.service.GymModeration.QueueDto;
import app.gymprint.gym.service.GymModeration.ReportResultDto;
import app.gymprint.gym.service.GymService;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import java.time.Instant;
import java.util.List;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Moderation der Gym-Daten (#90, FA-ADM-08, ADR 0063): Meldungen und Hinweise, Rückgängig und „So lassen“, Gyms
 * suchen, sperren und zusammenführen, Ausschlüsse von der Gym-Pflege. Nur {@code ROLE_ADMIN} ({@code /api/admin/**},
 * sonst 403). Personen nur als Pseudonym.
 */
@RestController
@RequestMapping("/api/admin/gyms")
public class GymModerationResource {

    private final GymModeration moderation;
    private final GymMerge merges;
    private final GymService gyms;
    private final GymEquipmentService equipment;
    private final CurrentUserService currentUser;

    public GymModerationResource(GymModeration moderation, GymMerge merges, GymService gyms, GymEquipmentService equipment, CurrentUserService currentUser) {
        this.moderation = moderation;
        this.equipment = equipment;
        this.merges = merges;
        this.gyms = gyms;
        this.currentUser = currentUser;
    }

    public record RevertRequest(Boolean force) {}

    public record BlockRequest(@NotNull Boolean blocked, UUID reportId) {}

    public record MergeRequest(@NotNull UUID targetId) {}

    public record CloseRequest(Boolean dismissed) {}

    public record BanRequest(@NotBlank String pseudonym, @NotBlank String reason, Instant until) {}

    /** Offene Meldungen und Hinweise auf Auffälligkeiten, älteste zuerst. */
    @GetMapping("/moderation")
    public QueueDto queue() {
        return moderation.queue();
    }

    @PostMapping("/reports/{id}/revert")
    public ReportResultDto revert(@PathVariable UUID id, @RequestBody(required = false) RevertRequest request) {
        return moderation.revert(currentUser.ownerId(), id, request != null && Boolean.TRUE.equals(request.force()));
    }

    @PostMapping("/reports/{id}/keep")
    public ReportResultDto keep(@PathVariable UUID id) {
        return moderation.keep(currentUser.ownerId(), id);
    }

    @PostMapping("/anomalies/{id}/close")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void closeAnomaly(@PathVariable UUID id, @RequestBody(required = false) CloseRequest request) {
        moderation.closeAnomaly(currentUser.ownerId(), id, request != null && Boolean.TRUE.equals(request.dismissed()));
    }

    /** Öffentliche Gyms suchen (wie die Suche der Mitglieder, mit gesperrten). */
    @GetMapping
    public GymPageDto search(@RequestParam(defaultValue = "") String q, @RequestParam(defaultValue = "0") int page, @RequestParam(defaultValue = "20") int size) {
        return gyms.search(currentUser.ownerId(), q, null, null, page, size);
    }

    @PostMapping("/{id}/block")
    public GymRefDto block(@PathVariable UUID id, @Valid @RequestBody BlockRequest request) {
        return moderation.block(currentUser.ownerId(), id, request.blocked(), request.reportId());
    }

    /** Führt dieses Gym in {@code targetId} zusammen. */
    @PostMapping("/{id}/merge")
    public MergeResultDto merge(@PathVariable UUID id, @Valid @RequestBody MergeRequest request) {
        return merges.merge(currentUser.ownerId(), id, request.targetId());
    }

    /** Entfernt ein Gerät aus seinem Gym, sofort und für alle (ADR 0119); im Verlauf „von der Administration“. */
    @PostMapping("/equipment/{id}/remove")
    public GymEquipmentDto removeEquipment(@PathVariable UUID id) {
        return equipment.removeByAdmin(currentUser.ownerId(), id);
    }

    @GetMapping("/bans")
    public List<BanDto> bans() {
        return moderation.bans();
    }

    @PostMapping("/bans")
    @ResponseStatus(HttpStatus.CREATED)
    public BanDto ban(@Valid @RequestBody BanRequest request) {
        return moderation.ban(currentUser.ownerId(), request.pseudonym(), request.reason(), request.until());
    }

    @PostMapping("/bans/{id}/lift")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void lift(@PathVariable UUID id) {
        moderation.lift(currentUser.ownerId(), id);
    }
}
