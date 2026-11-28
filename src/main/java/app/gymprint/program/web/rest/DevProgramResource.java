package app.gymprint.program.web.rest;

import app.gymprint.account.service.CurrentUserService;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.plan.service.CoachPlanService.NewPlanExercise;
import app.gymprint.plan.service.PlanExerciseData;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.program.service.ProgramProposalService.ChangeDraft;
import app.gymprint.program.service.ProgramProposalService.Completed;
import app.gymprint.program.service.ProgramProposalService.GymRequest;
import app.gymprint.program.service.ProgramProposalService.Trigger;
import app.gymprint.program.service.ProgramService;
import app.gymprint.program.service.ProgramService.DayDraft;
import app.gymprint.program.service.ProgramService.ProgramDraft;
import app.gymprint.web.rest.errors.NotFoundException;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.Size;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;

/**
 * Nur im Profil {@code dev} (#106): legt für die angemeldete Person ein Beispielprogramm „Push Pull Beine“ mit drei
 * Plänen an. Bis Vorschlag und Annahme durch den Trainer (#107/#108) entstehen Programme sonst nicht; Entwicklung und
 * End-to-End-Tests brauchen trotzdem eins. {@code POST /proposal} (#108) legt dazu einen offenen Vorschlag an, ohne
 * Modell: Tag A tauscht die letzte Übung, Tag C erhöht die erste.
 */
@RestController
@Profile("dev")
@RequestMapping("/api/dev/program")
public class DevProgramResource {

    private final CurrentUserService currentUser;
    private final CoachPlanService plans;
    private final ProgramService programs;
    private final ProgramProposalService proposals;
    private final PlanReferences planReferences;
    private final JsonMapper json;

    public DevProgramResource(
        CurrentUserService currentUser,
        CoachPlanService plans,
        ProgramService programs,
        ProgramProposalService proposals,
        PlanReferences planReferences,
        JsonMapper json
    ) {
        this.currentUser = currentUser;
        this.plans = plans;
        this.programs = programs;
        this.proposals = proposals;
        this.planReferences = planReferences;
        this.json = json;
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

    /** Offener Vorschlag zum aktiven Programm: ein Austausch an Tag A, eine Steigerung an Tag C. */
    @PostMapping("/proposal")
    public Map<String, UUID> sampleProposal() {
        UUID owner = currentUser.ownerId();
        ProgramService.ActiveProgram active = programs.active(owner).orElseThrow(NotFoundException::new);
        UUID proposalId = proposals.begin(owner, Trigger.MANUAL, new GymRequest(null, true), null).proposalId();
        UUID replacement = Exercise.libraryId("ex-deficit-push-ups");
        ObjectNode version = json.createObjectNode();
        version.put("name", active.name());
        version.put("split", "push_pull_legs");
        version.put("kind", "rebuild");
        version.putNull("gymId");
        version.put("gymChecked", false);
        ArrayNode days = version.putArray("days");
        List<ChangeDraft> drafts = new ArrayList<>();
        List<ProgramService.DayView> views = active.days();
        for (int d = 0; d < views.size(); d++) {
            ProgramService.DayView view = views.get(d);
            List<PlanExerciseData> exercises = planReferences.content(owner, view.planId()).orElseThrow().exercises();
            ObjectNode day = days.addObject();
            day.put("index", d);
            day.put("programDayId", view.id().toString());
            day.put("planId", view.planId().toString());
            day.put("label", view.label());
            if (view.weekday() == null) {
                day.putNull("weekday");
            } else {
                day.put("weekday", view.weekday());
            }
            ArrayNode items = day.putArray("exercises");
            for (int i = 0; i < exercises.size(); i++) {
                PlanExerciseData exercise = exercises.get(i);
                boolean exchange = d == 0 && i == exercises.size() - 1;
                boolean harder = d == views.size() - 1 && i == 0;
                Integer reps = exercise.sets().isEmpty() ? null : exercise.sets().getFirst().reps();
                ObjectNode item = items.addObject();
                item.put("exerciseId", (exchange ? replacement : exercise.exerciseId()).toString());
                item.put("slotKey", "slot-" + i);
                // leer = Standardart der Übung
                item.putNull("trackingType");
                item.put("sets", harder ? exercise.sets().size() + 1 : exercise.sets().size());
                if (reps == null) {
                    item.putNull("reps");
                } else {
                    item.put("reps", harder ? reps - 2 : reps);
                }
                item.put("restSeconds", 90);
                item.putNull("targetWeightKg");
                item.put("previousExerciseId", exercise.exerciseId().toString());
                if (exchange) {
                    drafts.add(new ChangeDraft("exchange", d, view.label(), "slot-" + i, exercise.exerciseId(), replacement, "variety",
                        "Neuer Reiz für die Brust mit mehr Bewegungsumfang.", List.of("F1")));
                } else if (harder) {
                    drafts.add(new ChangeDraft("intensity", d, view.label(), "slot-" + i, exercise.exerciseId(), exercise.exerciseId(),
                        "stagnation", "Seit drei Einheiten ohne Steigerung: ein Satz mehr mit weniger Wiederholungen.", List.of("F2")));
                }
            }
        }
        proposals.complete(
            owner,
            proposalId,
            new Completed("rebuild", "manual", "Zwei kleine Anpassungen: mehr Abwechslung an Tag A, ein neuer Reiz für die Beine.",
                json.writeValueAsString(version), "{\"facts\":[]}", drafts)
        );
        return Map.of("proposalId", proposalId);
    }
}
