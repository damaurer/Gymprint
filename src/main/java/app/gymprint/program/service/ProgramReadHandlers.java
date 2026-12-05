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
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.function.Consumer;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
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

    static Map<String, Object> versionState(ProgramVersion version, JsonMapper json) {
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
        // Verlauf (#110): Vorschlag für die Änderungskarten, Zielversion und Bericht einer Rückkehr, Tage zum Beginn
        state.put("proposalId", version.getProposalId());
        state.put("revertedFromId", version.getRevertedFromId());
        state.put("revertReport", version.getRevertReport() == null ? null : json.readTree(version.getRevertReport()));
        state.put("restorable", version.getContent() != null && !version.getContent().isBlank());
        state.put("days", contentSummary(version.getContent(), json));
        return state;
    }

    /** Tage der Version zum Beginn mit Übung und Satzzahl je Position (ohne Satzwerte); leer vor #110. */
    static List<Map<String, Object>> contentSummary(String content, JsonMapper json) {
        if (content == null || content.isBlank()) {
            return List.of();
        }
        List<Map<String, Object>> days = new ArrayList<>();
        for (JsonNode day : json.readTree(content)) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("label", day.path("label").asString(null));
            item.put("weekday", day.hasNonNull("weekday") ? day.get("weekday").asInt() : null);
            List<Map<String, Object>> exercises = new ArrayList<>();
            for (JsonNode exercise : day.path("exercises")) {
                Map<String, Object> entry = new LinkedHashMap<>();
                entry.put("exerciseId", exercise.path("exerciseId").asString(null));
                entry.put("sets", exercise.path("sets").size());
                exercises.add(entry);
            }
            item.put("exercises", exercises);
            days.add(item);
        }
        return days;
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
        private final JsonMapper json;

        ProgramVersionSyncHandler(ProgramVersionRepository versions, JsonMapper json) {
            this.versions = versions;
            this.json = json;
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
            return versions.findByIdAndOwnerId(id, ownerId).map(version -> versionState(version, json));
        }

        @Override
        public void snapshot(UUID ownerId, Consumer<Map<String, Object>> sink) {
            versions.findAllByOwnerIdOrderByValidFromAscNumberAsc(ownerId).forEach(version -> sink.accept(versionState(version, json)));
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
