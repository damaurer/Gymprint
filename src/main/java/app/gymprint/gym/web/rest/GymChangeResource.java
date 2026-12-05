package app.gymprint.gym.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.gym.service.GymAbuseReports;
import app.gymprint.gym.service.GymAbuseReports.AbuseReportDto;
import app.gymprint.gym.service.GymChangeReverts;
import app.gymprint.gym.service.GymChangeService;
import app.gymprint.gym.service.GymChangeService.GymChangeDto;
import app.gymprint.gym.service.GymChangeService.GymChangePageDto;
import app.gymprint.gym.service.GymDtos.GymDto;
import app.gymprint.gym.service.GymErrors;
import app.gymprint.gym.service.GymService;
import app.gymprint.web.ratelimit.RateLimitKey;
import app.gymprint.web.ratelimit.RateLimited;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Size;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Verlauf, Rückgängig, Stammdaten und Missbrauchsmeldungen der Gyms (#88, FA-GYM-14, FA-GYM-15, docs/02 §3.4
 * „Gym-Pflege“, ADR 0061). Nirgends eine Person, nur „von einem Mitglied“. Offline laufen Rückgängig
 * ({@code op: community} auf {@code gym-change}, {@code action: revert}) und Stammdaten ({@code action: update} auf
 * {@code gym}) über die Warteschlange; Melden geht nur online.
 */
@RestController
public class GymChangeResource {

    private final GymChangeService history;
    private final GymChangeReverts reverts;
    private final GymAbuseReports reports;
    private final GymService gyms;
    private final CurrentUserService currentUser;

    public GymChangeResource(GymChangeService history, GymChangeReverts reverts, GymAbuseReports reports, GymService gyms, CurrentUserService currentUser) {
        this.history = history;
        this.reverts = reverts;
        this.reports = reports;
        this.gyms = gyms;
        this.currentUser = currentUser;
    }

    /** Verlauf eines Gyms, neueste zuerst, optional nur ein Gerät; {@code before} = {@code next} der vorigen Seite. */
    @GetMapping("/api/gyms/{gymId}/changes")
    public GymChangePageDto changes(
        @PathVariable UUID gymId,
        @RequestParam(required = false) UUID equipmentId,
        @RequestParam(required = false) String before,
        @RequestParam(defaultValue = "50") int size
    ) {
        return history.page(currentUser.ownerId(), gymId, equipmentId, before, size);
    }

    /**
     * Rückgängig (FA-GYM-14): 200 mit dem zurückgenommenen Eintrag; hat sich der Wert inzwischen geändert, 409
     * {@code gym-change-conflict} mit {@code change} und {@code later}, außer {@code {"force": true}}.
     */
    @PostMapping("/api/gym-changes/{changeId}/revert")
    public GymChangeDto revert(@PathVariable UUID changeId, @RequestBody(required = false) RevertRequest request) {
        GymChangeReverts.Outcome outcome = reverts.revert(currentUser.ownerId(), changeId, request != null && Boolean.TRUE.equals(request.force()));
        if (outcome.conflict()) {
            throw GymErrors.changeConflict(outcome.change(), outcome.later());
        }
        return outcome.change();
    }

    public record RevertRequest(Boolean force) {}

    /** Stammdaten ändern: Felder aus Name, Anbieter, Adresse, Postleitzahl und Ort; fehlende bleiben. */
    @PatchMapping("/api/gyms/{gymId}")
    public GymDto update(@PathVariable UUID gymId, @RequestBody Map<String, Object> fields) {
        return gyms.update(currentUser.ownerId(), gymId, fields, null);
    }

    /** Missbrauch melden (FA-GYM-15) für das Gym oder mit {@code changeId} für eine Änderung darin. */
    @PostMapping("/api/gyms/{gymId}/abuse-reports")
    @ResponseStatus(HttpStatus.CREATED)
    @RateLimited(name = "gym-abuse-reports", key = RateLimitKey.USER)
    public AbuseReportDto report(@PathVariable UUID gymId, @Valid @RequestBody AbuseReportRequest request) {
        return reports.report(currentUser.ownerId(), gymId, request.changeId(), request.reason(), request.text());
    }

    public record AbuseReportRequest(UUID changeId, @Size(max = 40) String reason, @Size(max = 2000) String text) {}
}
