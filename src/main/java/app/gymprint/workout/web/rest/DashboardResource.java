package app.gymprint.workout.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.workout.service.DashboardService;
import app.gymprint.workout.service.DashboardService.DashboardDto;
import jakarta.validation.constraints.Size;
import java.time.DateTimeException;
import java.time.ZoneId;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/** Dashboard (#76, docs/02 §3.4): Kennzahlen, Woche, Streak und nächster fälliger Trainingstag in einem Aufruf. */
@RestController
@Validated
@RequestMapping("/api/dashboard")
public class DashboardResource {

    private final DashboardService dashboard;
    private final CurrentUserService currentUser;

    public DashboardResource(DashboardService dashboard, CurrentUserService currentUser) {
        this.dashboard = dashboard;
        this.currentUser = currentUser;
    }

    /** @param zone IANA-Zeitzone des Geräts, damit Tagesgrenzen wie im Client liegen; ohne Angabe die aus dem Profil */
    @GetMapping
    public DashboardDto get(@RequestParam(required = false) @Size(max = 64) String zone) {
        return dashboard.dashboard(currentUser.ownerId(), parse(zone));
    }

    private static ZoneId parse(String zone) {
        if (zone == null || zone.isBlank()) {
            return null;
        }
        try {
            return ZoneId.of(zone);
        } catch (DateTimeException e) {
            throw new InvalidTimeZoneException();
        }
    }
}
