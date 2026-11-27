package app.gymprint.nutrition.service;

import app.gymprint.account.service.UserProfileService;
import app.gymprint.nutrition.domain.GoalValues;
import app.gymprint.nutrition.domain.NutritionDay;
import app.gymprint.nutrition.domain.NutritionGoals;
import app.gymprint.nutrition.repository.NutritionDayRepository;
import app.gymprint.nutrition.repository.NutritionGoalsRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Tage und ihre Momentaufnahme der Ziele (#93, ADR 0066). Ein Tag entsteht mit dem ersten Wasser oder Eintrag und
 * bekommt dabei die dann gültigen Ziele; ändern sich die Ziele, folgen heute und spätere Tage (in der Zeitzone der
 * Person), vergangene Tage behalten ihre. Jede Änderung geht an die Änderungsfolge.
 */
@Component
public class NutritionDays {

    private final NutritionDayRepository days;
    private final NutritionGoalsRepository goals;
    private final UserProfileService profiles;
    private final SyncChangeRecorder changes;
    private final Clock clock;

    NutritionDays(NutritionDayRepository days, NutritionGoalsRepository goals, UserProfileService profiles, SyncChangeRecorder changes, Clock clock) {
        this.days = days;
        this.goals = goals;
        this.profiles = profiles;
        this.changes = changes;
        this.clock = clock;
    }

    /** Aktuelle Ziele; ohne gespeicherte die Startwerte. */
    public GoalValues currentGoals(UUID ownerId) {
        return goals.findByIdAndOwnerId(ownerId, ownerId).map(NutritionGoals::values).orElse(GoalValues.DEFAULTS);
    }

    /** Heute in der Zeitzone der Person (ohne gemeldete Zone UTC). */
    public LocalDate today(UUID ownerId) {
        ZoneId zone = profiles.timeZone(ownerId);
        return clock.instant().atZone(zone == null ? ZoneOffset.UTC : zone).toLocalDate();
    }

    /** Der Tag der Person; legt ihn mit den aktuellen Zielen an, wenn es ihn noch nicht gibt. */
    NutritionDay ensure(UUID ownerId, LocalDate date) {
        return days
            .findByOwnerIdAndDate(ownerId, date)
            .orElseGet(() -> {
                NutritionDay day = new NutritionDay(NutritionIds.day(ownerId, date), ownerId);
                day.changeDate(date);
                day.snapshotGoals(currentGoals(ownerId));
                NutritionDay saved = days.saveAndFlush(day);
                changes.record(ownerId, NutritionDaySyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
                return saved;
            });
    }

    /** Neue Ziele gelten ab heute: Die Tage ab heute bekommen sie als Momentaufnahme. */
    void followGoals(UUID ownerId, GoalValues values) {
        LocalDate today = today(ownerId);
        for (NutritionDay day : days.findAllByOwnerIdAndDateBetweenOrderByDateAsc(ownerId, today, LocalDate.of(2100, 12, 31))) {
            if (day.snapshotGoals(values)) {
                NutritionDay saved = days.saveAndFlush(day);
                changes.record(ownerId, NutritionDaySyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
            }
        }
    }
}
