package app.gymprint.program.service;

import app.gymprint.program.domain.ProgramVersion;
import app.gymprint.program.domain.TodayWorkout;
import app.gymprint.program.domain.TrainingProgram;
import app.gymprint.program.repository.ProgramVersionRepository;
import app.gymprint.program.repository.TodayWorkoutRepository;
import app.gymprint.program.repository.TrainingProgramRepository;
import app.gymprint.sync.service.ConflictRule;
import app.gymprint.sync.service.SyncErrors;
import app.gymprint.sync.service.SyncHandler;
import app.gymprint.sync.service.SyncOperation;
import app.gymprint.sync.service.SyncOutcome;
import app.gymprint.workout.service.WorkoutCodec;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Spiegel der Daten, die nur der Server schreibt (#106, {@link ConflictRule#SERVER_ONLY}): Programme, Versionen und das
 * kurze Training für heute. Geräte lesen sie offline; jede Operation wird abgewiesen.
 */
final class ProgramReadHandlers {

    private ProgramReadHandlers() {}

    static Map<String, Object> programState(TrainingProgram program) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", program.getId());
        state.put("version", program.getVersion());
        state.put("name", program.getName());
        state.put("status", program.getStatus());
        state.put("activeVersionId", program.getActiveVersionId());
        state.put("endedAt", program.getEndedAt() == null ? null : program.getEndedAt().toString());
        state.put("createdAt", program.getCreatedAt() == null ? null : program.getCreatedAt().toString());
        return state;
    }

    static Map<String, Object> versionState(ProgramVersion version) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", version.getId());
        state.put("version", version.getVersion());
        state.put("programId", version.getProgramId());
        state.put("number", version.getNumber());
        state.put("validFrom", version.getValidFrom().toString());
        state.put("explanation", version.getExplanation());
        state.put("split", version.getSplit());
        state.put("durationWeeks", version.getDurationWeeks());
        state.put("origin", version.getOrigin());
        state.put("endedAt", version.getEndedAt() == null ? null : version.getEndedAt().toString());
        return state;
    }

    static Map<String, Object> todayState(TodayWorkout today, JsonMapper json) {
        Map<String, Object> state = new LinkedHashMap<>();
        state.put("id", today.getId());
        state.put("version", today.getVersion());
        state.put("planId", today.getPlanId());
        state.put("programDayId", today.getProgramDayId());
        state.put("date", today.getForDate().toString());
        state.put("budgetMinutes", today.getBudgetMinutes());
        state.put("estimatedDurationSeconds", today.getEstimatedSeconds());
        state.put("exercises", WorkoutCodec.jsonList(json, today.getExercises()));
        return state;
    }

    @Component
    static class TrainingProgramSyncHandler implements SyncHandler {

        private final TrainingProgramRepository programs;

        TrainingProgramSyncHandler(TrainingProgramRepository programs) {
            this.programs = programs;
        }

        @Override
        public String entity() {
            return ProgramService.PROGRAM_ENTITY;
        }

        @Override
        public ConflictRule conflictRule() {
            return ConflictRule.SERVER_ONLY;
        }

        @Override
        public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
            throw SyncErrors.operationNotAllowed();
        }

        @Override
        public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
            return programs.findByIdAndOwnerId(id, ownerId).map(ProgramReadHandlers::programState);
        }

        @Override
        public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
            programs.findAllByOwnerIdOrderByCreatedAtAscIdAsc(ownerId).forEach(program -> sink.accept(programState(program)));
        }
    }

    @Component
    static class ProgramVersionSyncHandler implements SyncHandler {

        private final ProgramVersionRepository versions;

        ProgramVersionSyncHandler(ProgramVersionRepository versions) {
            this.versions = versions;
        }

        @Override
        public String entity() {
            return ProgramService.VERSION_ENTITY;
        }

        @Override
        public ConflictRule conflictRule() {
            return ConflictRule.SERVER_ONLY;
        }

        @Override
        public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
            throw SyncErrors.operationNotAllowed();
        }

        @Override
        public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
            return versions.findByIdAndOwnerId(id, ownerId).map(ProgramReadHandlers::versionState);
        }

        @Override
        public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
            versions.findAllByOwnerIdOrderByValidFromAscNumberAsc(ownerId).forEach(version -> sink.accept(versionState(version)));
        }
    }

    @Component
    static class TodayWorkoutSyncHandler implements SyncHandler {

        public static final String ENTITY = "today-workout";

        private final TodayWorkoutRepository todays;
        private final JsonMapper json;

        TodayWorkoutSyncHandler(TodayWorkoutRepository todays, JsonMapper json) {
            this.todays = todays;
            this.json = json;
        }

        @Override
        public String entity() {
            return ENTITY;
        }

        @Override
        public ConflictRule conflictRule() {
            return ConflictRule.SERVER_ONLY;
        }

        @Override
        public SyncOutcome apply(UUID ownerId, SyncOperation operation) {
            throw SyncErrors.operationNotAllowed();
        }

        @Override
        public Optional<Map<String, Object>> read(UUID ownerId, UUID id) {
            return todays.findByIdAndOwnerId(id, ownerId).map(today -> todayState(today, json));
        }

        @Override
        public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
            todays.findAllByOwnerIdOrderByForDateAscIdAsc(ownerId).forEach(today -> sink.accept(todayState(today, json)));
        }
    }
}
