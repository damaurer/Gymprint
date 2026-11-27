package app.gymprint.workout.domain;

import app.gymprint.domain.OwnedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.UUID;

/**
 * Vorberechnete Wochenwerte einer Person (WeeklyStats, docs/02 §3.3 und §3.7.15, #77, ADR 0050): je Woche Anzahl,
 * Trainingszeit nach Art, aktive Zeit, Sätze, Volumen gesamt und je Hauptmuskelgruppe, Distanz, neue Bestleistungen und
 * Planerfüllung. Abgeleitet aus den Einheiten und in derselben Transaktion wie Abschluss, Korrektur und Löschen
 * fortgeschrieben; gespiegelt in den Client (nur lesend). Eine Woche ohne Einheiten hat keinen Eintrag.
 *
 * <p>{@code zone}, {@code weekStartDay} und {@code rulesVersion} halten fest, mit welcher Grundlage gerechnet wurde;
 * weicht eine davon ab, baut {@code WeeklyStatsService} alle Wochen der Person neu auf.
 */
@Entity
@Table(name = "weekly_stat")
public class WeeklyStat extends OwnedEntity {

    @Column(name = "week_start", nullable = false, updatable = false)
    private LocalDate weekStart;

    @Column(name = "zone", nullable = false)
    private String zone;

    @Column(name = "week_start_day", nullable = false)
    private int weekStartDay;

    @Column(name = "rules_version", nullable = false)
    private int rulesVersion;

    @Column(name = "session_count", nullable = false)
    private int sessionCount;

    @Column(name = "planned_count")
    private Integer plannedCount;

    @Column(name = "duration_seconds", nullable = false)
    private int durationSeconds;

    @Column(name = "strength_seconds", nullable = false)
    private int strengthSeconds;

    @Column(name = "interval_seconds", nullable = false)
    private int intervalSeconds;

    @Column(name = "endurance_seconds", nullable = false)
    private int enduranceSeconds;

    @Column(name = "active_seconds", nullable = false)
    private int activeSeconds;

    @Column(name = "set_count", nullable = false)
    private int setCount;

    @Column(name = "volume_kg", nullable = false, precision = 14, scale = 1)
    private BigDecimal volumeKg;

    @Column(name = "distance_meters", nullable = false, precision = 14, scale = 1)
    private BigDecimal distanceMeters;

    @Column(name = "personal_record_count", nullable = false)
    private int personalRecordCount;

    @Column(name = "plan_fulfillment_sum", nullable = false)
    private int planFulfillmentSum;

    @Column(name = "plan_fulfillment_count", nullable = false)
    private int planFulfillmentCount;

    /** JSON-Liste je Hauptmuskelgruppe: {@code group}, {@code sets}, {@code volumeKg}. */
    @Column(name = "muscle_groups", nullable = false)
    private String muscleGroups = "[]";

    /** Nur für JPA. */
    protected WeeklyStat() {}

    public WeeklyStat(UUID id, UUID ownerId, LocalDate weekStart) {
        super(id, ownerId);
        this.weekStart = weekStart;
    }

    /** Abgeleitete ID: dieselbe Woche einer Person hat immer dieselbe ID (UUID Version 3 aus Person und Datum). */
    public static UUID idOf(UUID ownerId, LocalDate weekStart) {
        return UUID.nameUUIDFromBytes(("gymprint/weekly-stat/" + ownerId + "/" + weekStart).getBytes(java.nio.charset.StandardCharsets.UTF_8));
    }

    /** Setzt alle Werte; liefert {@code true}, wenn sich etwas geändert hat. */
    public boolean change(
        String zone,
        int weekStartDay,
        int rulesVersion,
        int sessionCount,
        Integer plannedCount,
        int durationSeconds,
        int strengthSeconds,
        int intervalSeconds,
        int enduranceSeconds,
        int activeSeconds,
        int setCount,
        BigDecimal volumeKg,
        BigDecimal distanceMeters,
        int personalRecordCount,
        int planFulfillmentSum,
        int planFulfillmentCount,
        String muscleGroups
    ) {
        boolean changed =
            !zone.equals(this.zone) ||
            weekStartDay != this.weekStartDay ||
            rulesVersion != this.rulesVersion ||
            sessionCount != this.sessionCount ||
            !java.util.Objects.equals(plannedCount, this.plannedCount) ||
            durationSeconds != this.durationSeconds ||
            strengthSeconds != this.strengthSeconds ||
            intervalSeconds != this.intervalSeconds ||
            enduranceSeconds != this.enduranceSeconds ||
            activeSeconds != this.activeSeconds ||
            setCount != this.setCount ||
            this.volumeKg == null ||
            volumeKg.compareTo(this.volumeKg) != 0 ||
            this.distanceMeters == null ||
            distanceMeters.compareTo(this.distanceMeters) != 0 ||
            personalRecordCount != this.personalRecordCount ||
            planFulfillmentSum != this.planFulfillmentSum ||
            planFulfillmentCount != this.planFulfillmentCount ||
            !muscleGroups.equals(this.muscleGroups);
        this.zone = zone;
        this.weekStartDay = weekStartDay;
        this.rulesVersion = rulesVersion;
        this.sessionCount = sessionCount;
        this.plannedCount = plannedCount;
        this.durationSeconds = durationSeconds;
        this.strengthSeconds = strengthSeconds;
        this.intervalSeconds = intervalSeconds;
        this.enduranceSeconds = enduranceSeconds;
        this.activeSeconds = activeSeconds;
        this.setCount = setCount;
        this.volumeKg = volumeKg;
        this.distanceMeters = distanceMeters;
        this.personalRecordCount = personalRecordCount;
        this.planFulfillmentSum = planFulfillmentSum;
        this.planFulfillmentCount = planFulfillmentCount;
        this.muscleGroups = muscleGroups;
        return changed;
    }

    public LocalDate getWeekStart() {
        return weekStart;
    }

    public String getZone() {
        return zone;
    }

    public int getWeekStartDay() {
        return weekStartDay;
    }

    public int getRulesVersion() {
        return rulesVersion;
    }

    public int getSessionCount() {
        return sessionCount;
    }

    public Integer getPlannedCount() {
        return plannedCount;
    }

    public int getDurationSeconds() {
        return durationSeconds;
    }

    public int getStrengthSeconds() {
        return strengthSeconds;
    }

    public int getIntervalSeconds() {
        return intervalSeconds;
    }

    public int getEnduranceSeconds() {
        return enduranceSeconds;
    }

    public int getActiveSeconds() {
        return activeSeconds;
    }

    public int getSetCount() {
        return setCount;
    }

    public BigDecimal getVolumeKg() {
        return volumeKg;
    }

    public BigDecimal getDistanceMeters() {
        return distanceMeters;
    }

    public int getPersonalRecordCount() {
        return personalRecordCount;
    }

    public int getPlanFulfillmentSum() {
        return planFulfillmentSum;
    }

    public int getPlanFulfillmentCount() {
        return planFulfillmentCount;
    }

    public String getMuscleGroups() {
        return muscleGroups;
    }
}
