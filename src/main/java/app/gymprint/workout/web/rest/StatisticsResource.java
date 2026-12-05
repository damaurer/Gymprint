package app.gymprint.workout.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.workout.service.StatisticsService;
import app.gymprint.workout.service.StatisticsService.CalendarDto;
import app.gymprint.workout.service.StatisticsService.NutritionDto;
import app.gymprint.workout.service.StatisticsService.ProgressDto;
import app.gymprint.workout.service.StatisticsService.RecordDto;
import app.gymprint.workout.service.StatisticsService.SummaryDto;
import jakarta.validation.constraints.Size;
import java.util.List;
import java.util.UUID;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * Statistik als Datenreihen (#77, docs/02 §3.4 Statistik, ADR 0050). Zeitraum {@code period}: {@code 4w}, {@code 3m},
 * {@code 6m}, {@code 1y} oder {@code all} (FA-STAT-01), ohne Angabe {@code 4w}. Wochen und Tage in der Zeitzone der
 * Person.
 */
@RestController
@Validated
@RequestMapping("/api/statistics")
public class StatisticsResource {

    private final StatisticsService statistics;
    private final CurrentUserService currentUser;

    public StatisticsResource(StatisticsService statistics, CurrentUserService currentUser) {
        this.statistics = statistics;
        this.currentUser = currentUser;
    }

    /** Kennzahlen mit Vorperiode, Reihen je Woche, Muskelgruppen und Streak. */
    @GetMapping
    public SummaryDto summary(@RequestParam(required = false) @Size(max = 8) String period) {
        return statistics.summary(currentUser.ownerId(), StatisticsService.period(period));
    }

    /** Tage mit Training im Zeitraum (FA-STAT-08). */
    @GetMapping("/calendar")
    public CalendarDto calendar(@RequestParam(required = false) @Size(max = 8) String period) {
        return statistics.calendar(currentUser.ownerId(), StatisticsService.period(period));
    }

    /** Verlauf einer Übung (FA-STAT-07); fremde und unbekannte Übungen ergeben 404. */
    @GetMapping("/exercises/{exerciseId}")
    public ProgressDto progress(@PathVariable UUID exerciseId, @RequestParam(required = false) @Size(max = 8) String period) {
        return statistics.progress(currentUser.ownerId(), exerciseId, StatisticsService.period(period));
    }

    /** Aktuelle Bestleistungen, optional nur einer Hauptmuskelgruppe (FA-STAT-11). */
    @GetMapping("/records")
    public List<RecordDto> records(@RequestParam(required = false) @Size(max = 40) String muscleGroup) {
        return statistics.records(currentUser.ownerId(), muscleGroup);
    }

    /** Ernährung je Tag gegen das damals gültige Tagesziel (FA-STAT-12, #93). */
    @GetMapping("/nutrition")
    public NutritionDto nutrition(@RequestParam(required = false) @Size(max = 8) String period) {
        return statistics.nutrition(currentUser.ownerId(), StatisticsService.period(period));
    }
}
