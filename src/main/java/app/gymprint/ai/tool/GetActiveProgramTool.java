package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.ReferenceKind;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.plan.service.PlanExerciseData;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.program.service.ProgramService;
import app.gymprint.program.service.ScheduleRules;
import java.time.DayOfWeek;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

/**
 * {@code get_active_program} (#106): aktives Programm mit Name, Version, gekürzter Erklärung, Tagen (Wochentag,
 * Übungen kompakt), Stand der Woche und nächstem fälligem Tag (FR-27). Programmtage als Platzhalter ({@code T1}),
 * Daten nur relativ (Version seit wie vielen Tagen).
 */
@Component
@Order(90)
class GetActiveProgramTool implements CoachTool {

    static final int EXPLANATION_LENGTH = 400;

    private final ProgramService programs;
    private final PlanReferences plans;
    private final ExerciseRefs refs;

    GetActiveProgramTool(ProgramService programs, PlanReferences plans, ExerciseRefs refs) {
        this.programs = programs;
        this.plans = plans;
        this.refs = refs;
    }

    @Override
    public String name() {
        return "get_active_program";
    }

    @Override
    public String description() {
        return (
            "Returns the user's active training program: name, version, a short explanation, the training days with weekday and exercises, " +
            "the state of the current week (done, planned, moved, skipped) and the next due training day. Use it for questions about the program or the week."
        );
    }

    @Override
    public String inputSchema() {
        return ToolSchema.object().toJson();
    }

    @Override
    public ToolResult call(ToolRequest request) {
        Optional<ProgramService.ActiveProgram> active = programs.active(request.ownerId());
        if (active.isEmpty()) {
            Map<String, Object> body = new LinkedHashMap<>();
            body.put("active", false);
            body.put("hint", "The user has no active program. Do not invent one.");
            return ToolResult.ok(body);
        }
        ProgramService.ActiveProgram program = active.get();
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("active", true);
        body.put("programId", request.run().ref(ReferenceKind.PROGRAM, program.programId(), program.name()));
        body.put("name", program.name());
        body.put("version", program.versionNumber());
        body.put("validSince", request.run().relativeDate(program.validFrom()));
        if (program.split() != null) {
            body.put("split", program.split());
        }
        if (program.explanation() != null) {
            String text = program.explanation().strip();
            body.put("explanation", text.length() <= EXPLANATION_LENGTH ? text : text.substring(0, EXPLANATION_LENGTH) + "…");
        }
        List<Map<String, Object>> days = new ArrayList<>();
        Map<String, String> refsById = new LinkedHashMap<>();
        for (ProgramService.DayView day : program.days()) {
            String ref = request.run().ref(ReferenceKind.PROGRAM_DAY, day.id(), day.label());
            refsById.put(day.id().toString(), ref);
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("dayId", ref);
            item.put("label", day.label());
            item.put("weekday", weekday(day.weekday()));
            item.put("estimatedMinutes", Math.round(day.estimatedDurationSeconds() / 60.0));
            List<PlanExerciseData> exercises = plans.content(request.ownerId(), day.planId()).map(PlanReferences.PlanContent::exercises).orElse(List.of());
            Map<java.util.UUID, ExerciseSummaryDto> known = refs.visible(exercises.stream().map(PlanExerciseData::exerciseId).toList(), request.ownerId());
            List<String> compact = new ArrayList<>();
            for (PlanExerciseData exercise : exercises) {
                ExerciseSummaryDto summary = known.get(exercise.exerciseId());
                if (summary != null) {
                    compact.add(ExerciseRefs.name(summary, request.language()) + " " + exercise.sets().size() + "x");
                }
            }
            item.put("exercises", compact);
            days.add(item);
        }
        body.put("days", days);
        programs.week(request.ownerId(), null).ifPresent(week -> {
            Map<String, Object> state = new LinkedHashMap<>();
            state.put("sessions", week.sessionCount());
            state.put("planned", week.plannedCount());
            state.put("fulfilled", week.fulfilled());
            List<Map<String, Object>> cells = new ArrayList<>();
            for (ScheduleRules.Cell cell : week.days()) {
                for (ScheduleRules.Entry entry : cell.entries()) {
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("weekday", cell.date().getDayOfWeek().name().toLowerCase(Locale.ROOT));
                    if (cell.date().equals(week.today())) {
                        item.put("today", true);
                    }
                    item.put("dayId", entry.dayId() == null ? null : refsById.get(entry.dayId()));
                    item.put("state", entry.state().wire());
                    cells.add(item);
                }
            }
            state.put("days", cells);
            body.put("currentWeek", state);
            if (week.dueDayId() != null) {
                body.put("nextDueDayId", refsById.get(week.dueDayId()));
            } else {
                body.put("weekComplete", true);
            }
        });
        return ToolResult.ok(body);
    }

    private static String weekday(Integer value) {
        return value == null ? null : DayOfWeek.of(value).name().toLowerCase(Locale.ROOT);
    }
}
