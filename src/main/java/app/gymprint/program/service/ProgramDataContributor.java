package app.gymprint.program.service;

import app.gymprint.account.data.ImportMode;
import app.gymprint.account.data.ImportResult;
import app.gymprint.account.data.UserDataContributor;
import app.gymprint.account.data.UserDataOrder;
import app.gymprint.account.data.UserDataReader;
import app.gymprint.account.data.UserDataWriter;
import app.gymprint.program.domain.ProgramDay;
import app.gymprint.program.domain.ProgramManualChange;
import app.gymprint.program.domain.ProgramSettings;
import app.gymprint.program.domain.ProgramVersion;
import app.gymprint.program.domain.ScheduleOverride;
import app.gymprint.program.domain.TodayWorkout;
import app.gymprint.program.domain.TrainingProgram;
import app.gymprint.program.repository.ProgramDayRepository;
import app.gymprint.program.repository.ProgramManualChangeRepository;
import app.gymprint.program.repository.ProgramSettingsRepository;
import app.gymprint.program.repository.ProgramVersionRepository;
import app.gymprint.program.repository.ScheduleOverrideRepository;
import app.gymprint.program.repository.TodayWorkoutRepository;
import app.gymprint.program.repository.TrainingProgramRepository;
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.stereotype.Component;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.json.JsonMapper;

/**
 * Datenvertrag des Trainingsprogramms (#106, ADR 0079): Export aller Programme mit Versionen, Tagen, Änderungen nur
 * einer Woche, Einstellungen, Protokoll eigener Änderungen und Varianten für heute. Kein Import: Ein Programm entsteht
 * aus einem angenommenen Vorschlag des Trainers (#107/#108) und hängt an dessen Begründung; eine Sicherung bringt die
 * Pläne der Tage mit (Abschnitt {@code plans}). Gelöscht wird von den Blättern zur Wurzel, vor den Plänen.
 */
@Component
class ProgramDataContributor implements UserDataContributor {

    static final String SECTION = "program";

    private static final TypeReference<List<Map<String, Object>>> LIST = new TypeReference<>() {};
    private static final TypeReference<Map<String, Object>> MAP = new TypeReference<>() {};

    private final TrainingProgramRepository programs;
    private final ProgramVersionRepository versions;
    private final ProgramDayRepository days;
    private final ScheduleOverrideRepository overrides;
    private final ProgramSettingsRepository settings;
    private final ProgramManualChangeRepository manualChanges;
    private final TodayWorkoutRepository todays;
    private final JsonMapper json;

    ProgramDataContributor(
        TrainingProgramRepository programs,
        ProgramVersionRepository versions,
        ProgramDayRepository days,
        ScheduleOverrideRepository overrides,
        ProgramSettingsRepository settings,
        ProgramManualChangeRepository manualChanges,
        TodayWorkoutRepository todays,
        JsonMapper json
    ) {
        this.programs = programs;
        this.versions = versions;
        this.days = days;
        this.overrides = overrides;
        this.settings = settings;
        this.manualChanges = manualChanges;
        this.todays = todays;
        this.json = json;
    }

    record ProgramRecord(UUID id, String name, String status, UUID activeVersionId, Instant createdAt, Instant endedAt) {}

    record VersionRecord(
        UUID id,
        UUID programId,
        int number,
        LocalDate validFrom,
        Instant endedAt,
        String explanation,
        String split,
        Integer durationWeeks,
        String origin,
        Map<String, Object> basis
    ) {}

    record DayRecord(UUID id, UUID versionId, UUID planId, String label, Integer weekday, int position) {}

    record OverrideRecord(UUID id, UUID programDayId, LocalDate weekStart, String kind, LocalDate newDate) {}

    record SettingsRecord(boolean autoUpdate, String lastDecision, Instant lastDecisionAt, Instant lastAutoProposalAt, UUID gymId) {}

    record ManualChangeRecord(UUID id, UUID programDayId, UUID exerciseId, String field, String before, String after, Instant changedAt) {}

    record TodayWorkoutRecord(UUID id, UUID planId, UUID programDayId, LocalDate date, int budgetMinutes, int estimatedDurationSeconds, List<Map<String, Object>> exercises) {}

    @Override
    public int getOrder() {
        return UserDataOrder.PROGRAM;
    }

    @Override
    public String section() {
        return SECTION;
    }

    @Override
    public Set<Class<?>> entities() {
        return Set.of(
            TrainingProgram.class,
            ProgramVersion.class,
            ProgramDay.class,
            ScheduleOverride.class,
            ProgramSettings.class,
            ProgramManualChange.class,
            TodayWorkout.class
        );
    }

    @Override
    public void export(UUID ownerId, UserDataWriter writer) {
        for (TrainingProgram program : programs.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId)) {
            writer.write(
                "program",
                new ProgramRecord(program.getId(), program.getName(), program.getStatus(), program.getActiveVersionId(), program.getCreatedAt(), program.getEndedAt())
            );
        }
        for (ProgramVersion version : versions.findAllByOwnerIdOrderByValidFromAscNumberAsc(ownerId)) {
            writer.write(
                "version",
                new VersionRecord(
                    version.getId(),
                    version.getProgramId(),
                    version.getNumber(),
                    version.getValidFrom(),
                    version.getEndedAt(),
                    version.getExplanation(),
                    version.getSplit(),
                    version.getDurationWeeks(),
                    version.getOrigin(),
                    json.readValue(version.getBasis(), MAP)
                )
            );
        }
        for (ProgramDay day : days.findAllByOwnerIdOrderByVersionIdAscPositionAsc(ownerId)) {
            writer.write("day", new DayRecord(day.getId(), day.getVersionId(), day.getPlanId(), day.getLabel(), day.getWeekday(), day.getPosition()));
        }
        for (ScheduleOverride override : overrides.findAllByOwnerIdOrderByWeekStartAscIdAsc(ownerId)) {
            writer.write(
                "scheduleOverride",
                new OverrideRecord(override.getId(), override.getProgramDayId(), override.getWeekStart(), override.getKind(), override.getNewDate())
            );
        }
        settings
            .findByIdAndOwnerId(ownerId, ownerId)
            .ifPresent(own ->
                writer.write(
                    "settings",
                    new SettingsRecord(own.isAutoUpdate(), own.getLastDecision(), own.getLastDecisionAt(), own.getLastAutoProposalAt(), own.getGymId())
                )
            );
        for (ProgramManualChange change : manualChanges.findAllByOwnerIdOrderByChangedAtAscIdAsc(ownerId)) {
            writer.write(
                "manualChange",
                new ManualChangeRecord(
                    change.getId(),
                    change.getProgramDayId(),
                    change.getExerciseId(),
                    change.getField(),
                    change.getBeforeValue(),
                    change.getAfterValue(),
                    change.getChangedAt()
                )
            );
        }
        for (TodayWorkout today : todays.findAllByOwnerIdOrderByForDateAscIdAsc(ownerId)) {
            writer.write(
                "todayWorkout",
                new TodayWorkoutRecord(
                    today.getId(),
                    today.getPlanId(),
                    today.getProgramDayId(),
                    today.getForDate(),
                    today.getBudgetMinutes(),
                    today.getEstimatedSeconds(),
                    json.readValue(today.getExercises(), LIST)
                )
            );
        }
    }

    @Override
    public ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode) {
        return ImportResult.empty(SECTION);
    }

    @Override
    public void deleteAll(UUID ownerId) {
        todays.deleteAllByOwnerId(ownerId);
        manualChanges.deleteAllByOwnerId(ownerId);
        overrides.deleteAllByOwnerId(ownerId);
        days.deleteAllByOwnerId(ownerId);
        settings.deleteAllByOwnerId(ownerId);
        // Erst den Verweis auf die aktive Version lösen, dann Versionen und Programme
        for (TrainingProgram program : programs.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId)) {
            program.changeActiveVersionId(null);
            programs.saveAndFlush(program);
        }
        versions.deleteAllByOwnerId(ownerId);
        programs.deleteAllByOwnerId(ownerId);
    }

    @Override
    public long count(UUID ownerId) {
        return (
            programs.countByOwnerId(ownerId) +
            versions.countByOwnerId(ownerId) +
            days.countByOwnerId(ownerId) +
            overrides.countByOwnerId(ownerId) +
            settings.countByOwnerId(ownerId) +
            manualChanges.countByOwnerId(ownerId) +
            todays.countByOwnerId(ownerId)
        );
    }
}
