package app.gymprint.nutrition.service;

import app.gymprint.nutrition.domain.FoodEntry;
import app.gymprint.nutrition.domain.GoalValues;
import app.gymprint.nutrition.domain.NutritionDay;
import app.gymprint.nutrition.repository.FoodEntryRepository;
import app.gymprint.nutrition.repository.NutritionDayRepository;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Tageswerte der Ernährung für die Statistik (#93, FA-STAT-12): Kalorien, Makronährstoffe und Wasser je Tag gegen das
 * damals gültige Ziel (Momentaufnahme am Tag, sonst das aktuelle). Nur Tage mit Einträgen oder Wasser.
 */
@Service
public class NutritionStatistics {

    private final NutritionDayRepository days;
    private final FoodEntryRepository entries;
    private final NutritionDays nutritionDays;

    NutritionStatistics(NutritionDayRepository days, FoodEntryRepository entries, NutritionDays nutritionDays) {
        this.days = days;
        this.entries = entries;
        this.nutritionDays = nutritionDays;
    }

    /** Ziele als Antwort (kcal, g, ml). */
    public record Goals(int kcal, int proteinG, int carbsG, int fatG, int waterMl) {
        static Goals of(GoalValues values) {
            return new Goals(values.kcal(), values.proteinG(), values.carbsG(), values.fatG(), values.waterMl());
        }
    }

    /** Ein Tag: Summen der Einträge (Gramm auf eine Nachkommastelle) und Wasser gegen das Ziel des Tages. */
    public record Day(LocalDate date, int kcal, double proteinG, double carbsG, double fatG, int waterMl, int entries, Goals goals) {}

    /** Aktuelle Ziele (ohne gespeicherte die Startwerte). */
    @Transactional(readOnly = true)
    public Goals currentGoals(UUID ownerId) {
        return Goals.of(nutritionDays.currentGoals(ownerId));
    }

    @Transactional(readOnly = true)
    public List<Day> days(UUID ownerId, LocalDate from, LocalDate to) {
        GoalValues current = nutritionDays.currentGoals(ownerId);
        Map<LocalDate, NutritionDay> byDate = new TreeMap<>();
        days.findAllByOwnerIdAndDateBetweenOrderByDateAsc(ownerId, from, to).forEach(day -> byDate.put(day.getDate(), day));
        Map<LocalDate, List<FoodEntry>> food = new TreeMap<>();
        entries.findAllByOwnerIdAndDateBetweenOrderByDateAscIdAsc(ownerId, from, to).forEach(entry -> food.computeIfAbsent(entry.getDate(), date -> new ArrayList<>()).add(entry));
        List<Day> result = new ArrayList<>();
        for (Map.Entry<LocalDate, NutritionDay> item : byDate.entrySet()) {
            List<FoodEntry> eaten = food.getOrDefault(item.getKey(), List.of());
            NutritionDay day = item.getValue();
            if (eaten.isEmpty() && day.getWaterMl() == 0) {
                continue;
            }
            GoalValues goals = day.goals() == null ? current : day.goals();
            result.add(
                new Day(
                    item.getKey(),
                    eaten.stream().mapToInt(FoodEntry::getKcal).sum(),
                    sum(eaten, FoodEntry::getProteinG),
                    sum(eaten, FoodEntry::getCarbsG),
                    sum(eaten, FoodEntry::getFatG),
                    day.getWaterMl(),
                    eaten.size(),
                    Goals.of(goals)
                )
            );
        }
        return result;
    }

    private static double sum(List<FoodEntry> eaten, java.util.function.Function<FoodEntry, BigDecimal> grams) {
        return eaten.stream().map(grams).filter(java.util.Objects::nonNull).reduce(BigDecimal.ZERO, BigDecimal::add).doubleValue();
    }
}
