package app.gymprint.program.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.plan.service.CoachPlanService.NewPlanExercise;
import app.gymprint.program.service.ProgramService;
import app.gymprint.program.service.ProgramService.DayDraft;
import app.gymprint.program.service.ProgramService.ProgramDraft;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Size;
import java.util.ArrayList;
import java.util.List;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Nur im Profil {@code dev} (#106): legt für die angemeldete Person ein Beispielprogramm „Push Pull Beine“ mit drei
 * Plänen an. Bis Vorschlag und Annahme durch den Trainer (#107/#108) entstehen Programme sonst nicht; Entwicklung und
 * End-to-End-Tests brauchen trotzdem eins.
 */
@RestController
@Profile("dev")
@RequestMapping("/api/dev/program")
public class DevProgramResource {

    private final CurrentUserService currentUser;
    private final CoachPlanService plans;
    private final ProgramService programs;

    public DevProgramResource(CurrentUserService currentUser, CoachPlanService plans, ProgramService programs) {
        this.currentUser = currentUser;
        this.plans = plans;
        this.programs = programs;
    }

    /** Wochentage der drei Tage (1 = Montag); leer = aus dem Fitnessprofil bzw. Mo/Mi/Fr. */
    public record SampleRequest(@Size(max = 3) List<@Min(1) @Max(7) Integer> weekdays) {}

    @PostMapping
    public ProgramService.ActiveProgram sample(@Valid @RequestBody(required = false) SampleRequest request) {
        var owner = currentUser.ownerId();
        List<Integer> weekdays = request == null || request.weekdays() == null ? List.of() : request.weekdays();
        String[][] days = {
            { "Push", "ex-bench-press", "ex-overhead-press", "ex-dips" },
            { "Pull", "ex-row", "ex-wide-grip-pull-up", "ex-alternating-bicep-curls" },
            { "Beine", "ex-squat", "ex-lunge", "ex-legcurl" },
        };
        List<DayDraft> drafts = new ArrayList<>();
        for (int i = 0; i < days.length; i++) {
            List<NewPlanExercise> exercises = new ArrayList<>();
            for (int j = 1; j < days[i].length; j++) {
                exercises.add(new NewPlanExercise(Exercise.libraryId(days[i][j]), 3, 10, 90));
            }
            var plan = plans.createProgramPlan(owner, "Tag " + (char) ('A' + i) + " · " + days[i][0], null, exercises);
            drafts.add(new DayDraft("Tag " + (char) ('A' + i) + " · " + days[i][0], i < weekdays.size() ? weekdays.get(i) : null, plan.planId()));
        }
        return programs.activate(
            owner,
            new ProgramDraft(
                "Push Pull Beine",
                "Drei Tage pro Woche, jeder Muskel einmal. Grundübungen zuerst, danach Ergänzungen mit mittleren Wiederholungen.",
                "push_pull_legs",
                8,
                "agent",
                null,
                drafts
            )
        );
    }
}
