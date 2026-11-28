package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.anonymization.HealthRestriction;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.gym.service.EquipmentDtos;
import app.gymprint.gym.service.GymEquipmentService;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.plan.service.PlanExerciseData;
import app.gymprint.plan.service.SetTemplateData;
import app.gymprint.profile.service.ProfileService;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.program.service.ProgramRules;
import app.gymprint.program.service.ProgramRulesService;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.workout.service.WorkoutHistoryService;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.DayOfWeek;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.regex.Pattern;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Ablauf eines Programmvorschlags (#107, docs/02 §3.7.9, ADR 0080) ohne eigenen Modellzugang: Momentaufnahme mit
 * Fakten-IDs (NFA-11), Auswertung und Rahmen ({@link ProgramDesign}), Auswahl über ein Modell mit JSON-Schema, Prüfung
 * mit einem zweiten Versuch, Zielgewichte aus der Historie (FR-17), kurze Erklärung (FA-PROG-05) und Ablage über
 * {@link ProgramProposalService}. Die Modelle reicht {@code ProgramProposals} (Modul {@code ai.service}) herein: beide
 * laufen im selben {@link AiRun}, also durch die Anonymisierung.
 */
@Component
public class ProgramProposalJob {

    private static final Logger LOG = LoggerFactory.getLogger(ProgramProposalJob.class);

    /** Auswertung ohne Programm: so weit zurück, für Zielgewichte. */
    static final Duration HISTORY_WITHOUT_PROGRAM = Duration.ofDays(84);

    static final int MAX_LIBRARY = 1_000;

    /**
     * Begriffe, die ohne Einwilligung nicht in einer Erklärung stehen dürfen (Abnahmekriterium 11). Nur Begriffe zu
     * Gesundheit und Einschränkungen, keine Körperteile: „Kniebeuge“, „Schulterdrücken“ oder „Schultern“ als
     * trainierte Muskeln sind Trainingssprache und kein Hinweis auf Gesundheitsangaben.
     */
    static final Pattern HEALTH_TERMS = Pattern.compile(
        "verletz|schmerz|beschwerde|einschränkung|eingeschränkt|gesundheit|krank|arthrose|bandscheibe|herzerkrank|herzproblem|injur|\\bpain|limitation|restricted|health|medical|heart condition|heart disease",
        Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE
    );

    /** Freier Textaufruf (Erklärung). Leer ohne Modell; Fehler des Anbieters als Ausnahme. */
    @FunctionalInterface
    public interface TextModel {
        Optional<String> complete(String prompt, int maxTokens);
    }

    /** Ausgang: {@code open} (abgelegt), {@code failed} mit Grund oder {@code gone} (nicht mehr in Erstellung). */
    public record Outcome(String status, String reason, int attempts) {}

    private final ProgramProposalService proposals;
    private final ProfileService profiles;
    private final GymExecutability executability;
    private final GymEquipmentService equipment;
    private final ExerciseLibraryService library;
    private final ExerciseRefs refs;
    private final WorkoutHistoryService history;
    private final PlanGenerationProperties properties;
    private final ProgramRulesService rules;
    private final JsonMapper json;
    private final Clock clock;

    ProgramProposalJob(
        ProgramProposalService proposals,
        ProfileService profiles,
        GymExecutability executability,
        GymEquipmentService equipment,
        ExerciseLibraryService library,
        ExerciseRefs refs,
        WorkoutHistoryService history,
        PlanGenerationProperties properties,
        ProgramRulesService rules,
        JsonMapper json,
        Clock clock
    ) {
        this.rules = rules;
        this.proposals = proposals;
        this.profiles = profiles;
        this.executability = executability;
        this.equipment = equipment;
        this.library = library;
        this.refs = refs;
        this.history = history;
        this.properties = properties;
        this.json = json;
        this.clock = clock;
    }

    /** Erstellt den Vorschlag {@code proposalId}; jeder Fehlschlag endet mit Status „fehlgeschlagen“ und Grund. */
    public Outcome run(UUID ownerId, UUID proposalId, AiRun run, ToolModel selection, TextModel text) {
        Optional<ProgramProposalService.ProposalContext> found = proposals.context(ownerId, proposalId);
        if (found.isEmpty()) {
            return new Outcome("gone", null, 0);
        }
        ProgramProposalService.ProposalContext context = found.get();
        String language = run.language();
        // Rückfrage (#108, FA-PROG-13): Wunsch als Bedingungen für Rahmen und Auswahl
        ProgramWish.Constraints wish = ProgramWish.Constraints.NONE;
        if (context.feedback() != null && !context.feedback().isBlank()) {
            wish = wish(context.feedback(), run, selection, language);
        }
        Snapshot snapshot;
        try {
            snapshot = snapshot(ownerId, context, run, language, wish);
        } catch (NotFoundException e) {
            proposals.fail(ownerId, proposalId, "gym_unavailable", null);
            return new Outcome("failed", "gym_unavailable", 0);
        }
        if (snapshot.frame().days().stream().anyMatch(d -> d.positions().size() < (snapshot.frame().update() ? 1 : PlanGenerator.MIN_EXERCISES))) {
            proposals.fail(ownerId, proposalId, "too_few_exercises", basis(snapshot, List.of(), 0));
            return new Outcome("failed", "too_few_exercises", 0);
        }

        // 4./5. Auswahl und Prüfung, ein zweiter Versuch mit den Fehlern (docs/02 §3.7.9)
        List<String> problems = List.of();
        ProgramDesign.Result result = null;
        int attempts = 0;
        for (int attempt = 0; attempt < 2 && result == null; attempt++) {
            attempts++;
            Optional<String> answer = selection.complete(
                new ToolModel.Structured(
                    ProgramDesign.prompt(snapshot.frame(), snapshot.facts(), language, problems),
                    ProgramDesign.schema(snapshot.frame(), snapshot.facts(), json),
                    ProgramDesign.format(snapshot.frame(), language),
                    400 + snapshot.frame().positionCount() * 90,
                    properties.temperature()
                )
            );
            if (answer.isEmpty()) {
                problems = List.of("no answer");
                break;
            }
            ProgramDesign.Check check = ProgramDesign.check(answer.get(), snapshot.frame(), snapshot.facts(), json);
            result = check.result().orElse(null);
            problems = check.problems();
        }
        if (result == null) {
            // Fehler nur als Anzahl im Protokoll, Inhalte stehen in der Grundlage für die Betreuung
            LOG.info("Programmvorschlag nach {} Versuchen ungültig ({} Fehler)", attempts, problems.size());
            proposals.fail(ownerId, proposalId, "invalid_output", basis(snapshot, problems, attempts));
            return new Outcome("failed", "invalid_output", attempts);
        }

        // 6. Erklärung (FA-PROG-05) mit fehlenden Profilangaben (FA-FIT-01), ohne Einwilligung nichts zur Gesundheit
        String explanation = explanation(snapshot, result, run, text, language);
        ProgramProposalService.Completed completed = new ProgramProposalService.Completed(
            snapshot.frame().kind(),
            snapshot.triggerRule(),
            explanation,
            json.writeValueAsString(version(snapshot, result, language, explanation)),
            basis(snapshot, List.of(), attempts),
            drafts(snapshot, result)
        );
        if (!proposals.complete(ownerId, proposalId, completed)) {
            return new Outcome("gone", null, attempts);
        }
        return new Outcome("open", null, attempts);
    }

    // --- 1. Momentaufnahme -------------------------------------------------------------------------------------------

    /** Momentaufnahme: Profil, Gym, Auswertung, Rahmen und Fakten (Fakten-IDs F1 …). */
    record Snapshot(
        ProgramProposalService.ProposalContext context,
        ProgramDesign.Profile profile,
        boolean healthConsent,
        List<String> missingProfile,
        List<DayOfWeek> preferredWeekdays,
        UUID gymId,
        Map<UUID, ProgramDesign.DeviceRange> devices,
        Map<UUID, ProgramDesign.ExerciseStats> stats,
        Adherence adherence,
        ProgramDesign.Frame frame,
        List<ProgramDesign.Fact> facts,
        String triggerRule,
        Set<UUID> unavailable
    ) {}

    /** Trainingstreue seit Versionsbeginn: Einheiten und erwartete Einheiten. */
    record Adherence(int sessions, int expected) {}

    /** Bedingungen aus dem Wunsch: Schema-Aufruf, ergänzt um die Erkennung ohne Modell; Fehler des Modells zählen nicht. */
    ProgramWish.Constraints wish(String feedback, AiRun run, ToolModel selection, String language) {
        ProgramWish.Constraints result = ProgramWish.Constraints.NONE;
        try {
            Optional<String> answer = selection.complete(
                new ToolModel.Structured(ProgramWish.prompt(run.text(feedback), language), ProgramWish.schema(json), ProgramWish.format(language), 200, 0.0)
            );
            if (answer.isPresent()) {
                result = ProgramWish.parse(run.restoreText(answer.get()), json);
            }
        } catch (RuntimeException e) {
            LOG.info("Wunsch zum Programmvorschlag ohne Modell gelesen ({})", e.getClass().getSimpleName());
        }
        return result.merge(ProgramWish.fallback(feedback));
    }

    Snapshot snapshot(UUID ownerId, ProgramProposalService.ProposalContext context, AiRun run, String language) {
        return snapshot(ownerId, context, run, language, ProgramWish.Constraints.NONE);
    }

    Snapshot snapshot(UUID ownerId, ProgramProposalService.ProposalContext context, AiRun run, String language, ProgramWish.Constraints wishConstraints) {
        ProfileService.CoachProfile coach = profiles.coachProfile(ownerId);
        boolean consent = coach.health().isPresent();
        List<String> areas = coach.health().map(ProfileService.HealthData::bodyAreas).orElse(List.of());
        List<String> movements = coach.health().map(ProfileService.HealthData::avoidedMovements).orElse(List.of());
        ProgramDesign.Profile base = new ProgramDesign.Profile(
            coach.mainGoal(),
            coach.experience(),
            coach.daysPerWeek(),
            coach.sessionMinutes(),
            ProgramDesign.avoidedPatterns(areas, movements),
            ProgramDesign.avoidedMuscles(areas),
            Set.copyOf(coach.excludedExercises()),
            Set.copyOf(coach.favoriteExercises()),
            Set.copyOf(coach.dislikedExercises())
        );
        List<String> missing = new ArrayList<>();
        if (coach.mainGoal() == null) {
            missing.add("goal");
        }
        if (coach.experience() == null) {
            missing.add("experience");
        }
        if (coach.daysPerWeek() == null) {
            missing.add("daysPerWeek");
        }
        if (coach.sessionMinutes() == null) {
            missing.add("sessionMinutes");
        }

        // Gym: ausführbare Übungen (FR-23), ohne Gym verbreitete Geräte mit Hinweis (E-24)
        UUID gymId = context.gymId();
        Map<UUID, ProgramDesign.DeviceRange> devices = new HashMap<>();
        Map<UUID, ExerciseSummaryDto> visible;
        Set<String> deviceTypes = new LinkedHashSet<>();
        if (gymId != null) {
            List<GymExecutability.ExecutableDto> executable = executability.executable(ownerId, gymId).exercises();
            Map<UUID, EquipmentDtos.GymEquipmentDto> byId = new HashMap<>();
            equipment
                .list(ownerId, gymId, false)
                .areas()
                .forEach(area -> area.items().forEach(item -> byId.put(item.id(), item)));
            byId.values().forEach(item -> deviceTypes.add(deviceText(item)));
            for (GymExecutability.ExecutableDto item : executable) {
                for (UUID equipmentId : item.equipmentIds()) {
                    EquipmentDtos.GymEquipmentDto device = byId.get(equipmentId);
                    if (device != null && (device.weightStep() != null || device.weightMax() != null)) {
                        devices.putIfAbsent(item.exerciseId(), new ProgramDesign.DeviceRange(device.weightStep(), device.weightMin(), device.weightMax()));
                    }
                }
            }
            visible = refs.visible(executable.stream().map(GymExecutability.ExecutableDto::exerciseId).toList(), ownerId);
        } else {
            visible = common(ownerId, language);
        }
        // Wunsch: passende Übungen gelten als ausgeschlossen (auch bisherige des Programms, dann austauschpflichtig)
        Map<UUID, ExerciseSummaryDto> currentVisible = Map.of();
        if (context.hasProgram()) {
            Set<UUID> currentIds = new LinkedHashSet<>();
            context.days().forEach(d -> d.plan().ifPresent(p -> p.exercises().forEach(e -> currentIds.add(e.exerciseId()))));
            currentVisible = refs.visible(currentIds, ownerId);
        }
        Set<UUID> wished = new LinkedHashSet<>();
        if (!wishConstraints.isEmpty()) {
            visible.values().stream().filter(e -> ProgramWish.excludes(wishConstraints, e)).forEach(e -> wished.add(e.id()));
            currentVisible.values().stream().filter(e -> ProgramWish.excludes(wishConstraints, e)).forEach(e -> wished.add(e.id()));
        }
        ProgramDesign.Profile profile = wished.isEmpty()
            ? base
            : new ProgramDesign.Profile(
                base.goal(),
                base.experience(),
                base.daysPerWeek(),
                base.sessionMinutes(),
                base.avoidedPatterns(),
                base.avoidedMuscles(),
                union(base.excluded(), wished),
                base.favorites(),
                base.disliked()
            );
        List<ProgramDesign.Option> pool = new ArrayList<>();
        visible
            .values()
            .stream()
            .sorted(java.util.Comparator.comparing(ExerciseSummaryDto::id))
            .forEach(exercise -> {
                if (ProgramDesign.allowed(exercise, profile)) {
                    pool.add(new ProgramDesign.Option(refs.id(exercise, run), exercise));
                }
            });

        // 2. Auswertung seit Versionsbeginn (FA-PROG-09)
        Instant now = clock.instant();
        Instant from = context.versionStartedAt() != null ? context.versionStartedAt() : now.minus(HISTORY_WITHOUT_PROGRAM);
        List<WorkoutHistoryService.ProgramHistorySession> sessions = history.since(ownerId, from);
        Map<UUID, List<ProgramDesign.Occurrence>> occurrences = new LinkedHashMap<>();
        for (WorkoutHistoryService.ProgramHistorySession session : sessions) {
            for (WorkoutHistoryService.HistoryExercise exercise : session.exercises()) {
                if (exercise.exerciseId() != null) {
                    occurrences
                        .computeIfAbsent(exercise.exerciseId(), id -> new ArrayList<>())
                        .add(new ProgramDesign.Occurrence(session.endedAt(), exercise.bestWeightKg(), exercise.bestReps(), exercise.status()));
                }
            }
        }
        Map<UUID, ProgramDesign.ExerciseStats> stats = new LinkedHashMap<>();
        occurrences.forEach((id, list) -> stats.put(id, ProgramDesign.stats(id, list)));
        Adherence adherence = null;
        if (context.hasProgram() && context.versionStartedAt() != null) {
            long weeks = Math.max(1, Duration.between(context.versionStartedAt(), now).toDays() / 7);
            int programSessions = (int) sessions.stream().filter(s -> s.programDayId() != null).count();
            adherence = new Adherence(programSessions, (int) (weeks * (context.plannedPerWeek() == null ? profile.days() : context.plannedPerWeek())));
        }

        // 3. Rahmen
        ProgramDesign.Frame frame;
        // Anlass aus der nächtlichen Entscheidung oder dem Ereignis (#109) bleibt; sonst bestimmt ihn der Rahmen
        String givenRule = context.triggerRule();
        String triggerRule = givenRule != null ? givenRule : context.trigger();
        boolean wish = context.feedback() != null && !context.feedback().isBlank();
        // FR-18: Akzeptanz der letzten drei Vorschläge; unter der Schwelle (Standard 50 %, #110) höchstens halb so viele
        // Austausche (FA-PROG-14). Nach einer Rückkehr zu einer früheren Version ebenso: die Person hat sich bewusst
        // gegen die Änderungen entschieden (FA-PROG-18).
        ProgramRules current = rules.current();
        long proposedChanges = context.previousChanges().size();
        long acceptedChanges = context.previousChanges().stream().filter(c -> "accepted".equals(c.decision())).count();
        boolean lowAcceptance = proposedChanges > 0 && current.lowAcceptance((double) acceptedChanges / proposedChanges);
        boolean cautious = lowAcceptance || context.revertedToNumber() != null;
        Set<UUID> unavailable = new LinkedHashSet<>();
        if (context.hasProgram() && context.days().size() == profile.days()) {
            Set<UUID> executableIds = visible.keySet();
            // FA-PROG-14: abgelehnte Austausche nicht wieder, solange die Grundlage gleich ist (gleiches Ziel; eine Übung,
            // die ersetzt werden muss, darf wieder alles bekommen, siehe ProgramDesign.updateFrame)
            Map<UUID, Set<UUID>> rejected = new HashMap<>();
            context
                .previousChanges()
                .stream()
                .filter(c -> "rejected".equals(c.decision()) && c.oldExerciseId() != null && c.newExerciseId() != null)
                .filter(c -> c.goal() == null || java.util.Objects.equals(c.goal(), coach.mainGoal()))
                .forEach(c -> rejected.computeIfAbsent(c.oldExerciseId(), k -> new HashSet<>()).add(c.newExerciseId()));
            // Nur Änderungen an Übungen fixieren eine Position; eine Verschiebung des Wochentags (ohne Übung) nicht
            Set<UUID> manual = new HashSet<>();
            Map<UUID, Set<UUID>> removedByUser = new HashMap<>();
            context
                .manualChanges()
                .stream()
                .filter(c -> c.exerciseId() != null)
                .forEach(c -> {
                    manual.add(key(c.programDayId(), c.exerciseId()));
                    if (app.gymprint.program.service.ManualChanges.EXERCISE_REMOVED.equals(c.field())) {
                        removedByUser.computeIfAbsent(c.programDayId(), k -> new HashSet<>()).add(c.exerciseId());
                    }
                });
            List<ProgramDesign.CurrentDay> currentDays = new ArrayList<>();
            boolean mustReplace = false;
            for (ProgramProposalService.ContextDay day : context.days()) {
                List<ProgramDesign.CurrentExercise> items = new ArrayList<>();
                for (PlanExerciseData exercise : day.plan().map(p -> p.exercises()).orElse(List.of())) {
                    ExerciseSummaryDto summary = currentVisible.get(exercise.exerciseId());
                    ProgramDesign.Option option = summary == null ? null : new ProgramDesign.Option(refs.id(summary, run), summary);
                    boolean executable = gymId == null || executableIds.contains(exercise.exerciseId());
                    if (!executable) {
                        unavailable.add(exercise.exerciseId());
                    }
                    boolean fixed = manual.contains(key(day.dayId(), exercise.exerciseId()));
                    if (summary == null || !executable || !ProgramDesign.allowed(summary, profile)) {
                        mustReplace = true;
                    }
                    SetTemplateData first = exercise.sets().isEmpty() ? null : exercise.sets().getFirst();
                    items.add(
                        new ProgramDesign.CurrentExercise(
                            exercise.exerciseId(),
                            option,
                            Math.max(1, exercise.sets().size()),
                            first == null ? null : first.reps(),
                            first == null ? null : first.restSeconds(),
                            executable,
                            fixed
                        )
                    );
                }
                Set<UUID> removed = new HashSet<>(removedByUser.getOrDefault(day.dayId(), Set.of()));
                items.forEach(item -> removed.remove(item.exerciseId()));
                currentDays.add(new ProgramDesign.CurrentDay(day.dayId(), day.label(), List.copyOf(items), removed));
            }
            String kind = ProgramDesign.updateKind(mustReplace, stats.values(), wish);
            // Art aus der nächtlichen Entscheidung (FR-31), solange nichts ersetzt werden muss und kein Wunsch vorliegt
            if (context.requestedKind() != null && !mustReplace && !wish) {
                kind = context.requestedKind();
            }
            frame = ProgramDesign.updateFrame(kind, currentDays, pool, profile, language, gymId != null, rejected, cautious, current.maxExchangePercent());
            if (!wished.isEmpty()) {
                triggerRule = "user_request";
            } else if (mustReplace && !unavailable.isEmpty()) {
                triggerRule = "exercise_unavailable";
            } else if (givenRule != null) {
                triggerRule = givenRule;
            } else if (mustReplace) {
                triggerRule = "exercise_unavailable";
            } else if (stats.values().stream().anyMatch(ProgramDesign.ExerciseStats::stagnated)) {
                triggerRule = "stagnation";
            }
        } else {
            frame = ProgramDesign.newFrame(context.hasProgram() ? "rebuild" : "new", pool, profile, language, gymId != null, properties.maxCandidates());
            if (context.hasProgram()) {
                triggerRule = "days_changed";
            }
        }

        // Fakten (NFA-11): jede Änderung muss sich auf mindestens einen stützen (TNFA-12)
        List<ProgramDesign.Fact> facts = new ArrayList<>();
        boolean en = "en".equals(language);
        fact(facts, "profile", (en ? "Goal: " : "Ziel: ") + value(coach.mainGoal()) + (coach.secondaryGoal() == null ? "" : (en ? ", secondary goal: " : ", Nebenziel: ") + coach.secondaryGoal()));
        fact(facts, "profile", (en ? "Experience: " : "Erfahrung: ") + value(coach.experience()) + (coach.trainingYears() == null ? "" : (en ? ", years of training: " : ", Trainingsjahre: ") + coach.trainingYears()));
        fact(facts, "profile", (en ? "Training days per week: " : "Trainingstage pro Woche: ") + (coach.daysPerWeek() == null ? value(null) + " (" + profile.days() + ")" : coach.daysPerWeek()));
        fact(facts, "profile", (en ? "Minutes per session: " : "Minuten pro Einheit: ") + (coach.sessionMinutes() == null ? value(null) + " (" + profile.minutes() + ")" : coach.sessionMinutes()));
        if (!coach.preferredWeekdays().isEmpty()) {
            fact(facts, "profile", (en ? "Preferred weekdays: " : "Bevorzugte Wochentage: ") + coach.preferredWeekdays().stream().map(d -> d.name().toLowerCase(Locale.ROOT)).toList());
        }
        if (!coach.favoriteExercises().isEmpty() || !coach.dislikedExercises().isEmpty() || !coach.excludedExercises().isEmpty()) {
            fact(
                facts,
                "profile",
                (en ? "Preferences: " : "Vorlieben: ") + names(coach.favoriteExercises(), ownerId, run, language) + (en ? " favourite; " : " Favorit; ") + names(coach.dislikedExercises(), ownerId, run, language) + (en ? " disliked; " : " ungern; ") + coach.excludedExercises().size() + (en ? " excluded" : " ausgeschlossen")
            );
        }
        if (consent) {
            Set<HealthRestriction> restrictions = new LinkedHashSet<>();
            areas.forEach(area -> Optional.ofNullable(GetFitnessProfileTool.AREAS.get(area)).ifPresent(restrictions::add));
            for (String restriction : run.health(restrictions)) {
                fact(facts, "health", restriction);
            }
            for (String movement : movements) {
                fact(facts, "health", (en ? "Avoids movement: " : "Meidet Bewegung: ") + movement);
            }
        }
        if (gymId != null) {
            fact(facts, "gym", (en ? "Gym set: " : "Gym festgelegt: ") + visible.size() + (en ? " exercises can be done there" : " Übungen dort ausführbar"));
            if (!deviceTypes.isEmpty()) {
                fact(facts, "gym", (en ? "Equipment in the gym: " : "Geräte im Gym: ") + String.join(", ", deviceTypes.stream().limit(30).toList()));
            }
        } else {
            fact(facts, "gym", en ? "No gym set: commonly available equipment, not checked against a gym" : "Kein Gym festgelegt: verbreitete Geräte, nicht gegen ein Gym geprüft");
        }
        if (context.hasProgram()) {
            fact(
                facts,
                "program",
                (en ? "Current program: " : "Aktuelles Programm: ") + context.days().size() + (en ? " days, split " : " Tage, Split ") + value(context.activeSplit()) + (en ? ", version " : ", Version ") + context.activeVersionNumber()
            );
        }
        if (adherence != null) {
            fact(facts, "history", (en ? "Sessions of the program since the version started: " : "Einheiten des Programms seit Versionsbeginn: ") + adherence.sessions() + (en ? " of " : " von ") + adherence.expected() + (en ? " planned" : " geplant"));
        } else if (!sessions.isEmpty()) {
            fact(facts, "history", (en ? "Sessions in the last 12 weeks: " : "Einheiten der letzten 12 Wochen: ") + sessions.size());
        } else {
            fact(facts, "history", en ? "No completed sessions yet" : "Noch keine abgeschlossenen Einheiten");
        }
        Map<UUID, String> optionIds = new HashMap<>();
        frame.days().forEach(d -> d.positions().forEach(p -> p.candidates().forEach(c -> optionIds.put(c.exercise().id(), c.id()))));
        for (ProgramDesign.ExerciseStats item : stats.values()) {
            String id = optionIds.get(item.exerciseId());
            if (id == null) {
                continue;
            }
            if (item.stagnated()) {
                fact(facts, "history", id + (en ? ": no progress in the best set over the last 3 sessions (stagnation)" : ": beim besten Satz seit 3 Einheiten keine Steigerung (Stagnation)"));
            } else if (item.progressed()) {
                fact(facts, "history", id + (en ? ": best set improved since the version started" : ": bester Satz seit Versionsbeginn gesteigert"));
            }
            if (item.oftenSkipped()) {
                fact(facts, "history", id + (en ? ": skipped " : ": übersprungen ") + item.skipped() + (en ? " of " : " von ") + item.sessions() + (en ? " times" : " Mal"));
            }
            if (item.added() >= 2) {
                fact(facts, "history", id + (en ? ": added spontaneously " : ": spontan ergänzt ") + item.added() + (en ? " times" : " Mal"));
            }
        }
        for (ProgramDesign.DayPlan day : frame.days()) {
            for (ProgramDesign.Position position : day.positions()) {
                if (position.mustReplace() && position.current() != null) {
                    fact(facts, "gym", position.current().id() + (en ? ": no longer possible or excluded" : ": nicht mehr ausführbar oder ausgeschlossen"));
                } else if (position.fixed()) {
                    fact(facts, "program", position.current().id() + (en ? ": changed by the user, stays" : ": von der Person selbst geändert, bleibt"));
                }
            }
            for (ProgramDesign.Option removed : day.removed()) {
                fact(facts, "gym", removed.id() + (en ? ": no longer possible, no replacement" : ": nicht mehr ausführbar, kein Ersatz"));
            }
        }
        context
            .previousChanges()
            .stream()
            .filter(c -> "rejected".equals(c.decision()))
            .limit(5)
            .forEach(c -> fact(facts, "decision", (en ? "Rejected earlier: " : "Früher abgelehnt: ") + value(c.reason()) + " " + Optional.ofNullable(optionIds.get(c.newExerciseId())).orElse("")));
        if (proposedChanges > 0) {
            long percent = Math.round(acceptedChanges * 100.0 / proposedChanges);
            fact(
                facts,
                "decision",
                (en ? "Acceptance of the last proposals: " : "Akzeptanz der letzten Vorschläge: ") + percent + " %" + (lowAcceptance ? (en ? " (low: fewer, more careful changes)" : " (niedrig: weniger und vorsichtigere Änderungen)") : "")
            );
        }
        if (context.revertedToNumber() != null) {
            // FA-PROG-18: die Rückkehr ist eine bewusste Entscheidung der Person
            fact(
                facts,
                "decision",
                (en ? "The user returned to the earlier version " : "Die Person ist zur früheren Version ") + context.revertedToNumber() + (en ? " " : " ") + run.relativeDate(context.revertedOn()) + (en ? ": respect it, change only with clear reasons" : " zurückgekehrt: respektieren, nur mit klarem Grund ändern")
            );
        }
        if (givenRule != null && !"follow_up".equals(context.trigger())) {
            fact(facts, "request", (en ? "Reason for this proposal: " : "Anlass dieses Vorschlags: ") + givenRule);
        }
        if (wish) {
            fact(facts, "request", (en ? "Wish of the user: " : "Wunsch der Person: ") + run.text(context.feedback()));
            if (!wished.isEmpty()) {
                Map<UUID, ExerciseSummaryDto> named = new LinkedHashMap<>(visible);
                named.putAll(currentVisible);
                fact(
                    facts,
                    "request",
                    (en ? "Excluded on request: " : "Auf Wunsch ausgeschlossen: ") + String.join(", ", wished.stream().limit(10).map(named::get).filter(java.util.Objects::nonNull).map(e -> refs.id(e, run)).toList())
                );
            }
            if (!wishConstraints.avoidEquipment().isEmpty()) {
                fact(facts, "request", (en ? "Avoid equipment: " : "Geräte meiden: ") + String.join(", ", wishConstraints.avoidEquipment()));
            }
            if (!wishConstraints.preferEquipment().isEmpty()) {
                fact(facts, "request", (en ? "Prefer equipment: " : "Geräte bevorzugen: ") + String.join(", ", wishConstraints.preferEquipment()));
            }
        }
        return new Snapshot(context, profile, consent, List.copyOf(missing), coach.preferredWeekdays(), gymId, devices, stats, adherence, frame, List.copyOf(facts), triggerRule, Set.copyOf(unavailable));
    }

    private static Set<UUID> union(Set<UUID> a, Set<UUID> b) {
        Set<UUID> result = new LinkedHashSet<>(a);
        result.addAll(b);
        return result;
    }

    private static UUID key(UUID dayId, UUID exerciseId) {
        return UUID.nameUUIDFromBytes(((dayId == null ? "" : dayId.toString()) + "|" + (exerciseId == null ? "" : exerciseId.toString())).getBytes(java.nio.charset.StandardCharsets.UTF_8));
    }

    private static void fact(List<ProgramDesign.Fact> facts, String section, String text) {
        facts.add(new ProgramDesign.Fact("F" + (facts.size() + 1), section, text));
    }

    private static String value(String value) {
        return value == null ? "-" : value;
    }

    private String names(List<UUID> ids, UUID ownerId, AiRun run, String language) {
        if (ids.isEmpty()) {
            return "-";
        }
        Map<UUID, ExerciseSummaryDto> visible = refs.visible(ids.stream().limit(10).toList(), ownerId);
        return String.join(", ", visible.values().stream().map(e -> refs.id(e, run)).toList());
    }

    private static String deviceText(EquipmentDtos.GymEquipmentDto device) {
        String type = device.typeId() == null ? "device" : device.typeId();
        if (device.weightMax() != null) {
            return type + " (≤ " + device.weightMax().stripTrailingZeros().toPlainString() + " kg)";
        }
        return type;
    }

    /** Ohne Gym: verbreitete Geräte und Eigengewicht aus der Bibliothek der Person (E-24). */
    private Map<UUID, ExerciseSummaryDto> common(UUID ownerId, String language) {
        Set<String> fine = new LinkedHashSet<>();
        for (TargetMuscle muscle : TargetMuscle.values()) {
            fine.addAll(muscle.fine());
        }
        Map<UUID, ExerciseSummaryDto> result = new LinkedHashMap<>();
        int size = ExerciseLibraryService.MAX_PAGE_SIZE;
        for (int page = 0; page * size < MAX_LIBRARY; page++) {
            ExerciseLibraryService.ExercisePageDto found = library.search(
                new ExerciseLibraryService.SearchQuery("", List.copyOf(fine), List.copyOf(PlanGenerator.COMMON_EQUIPMENT), List.of(), List.of(), List.of(), language, page, size, ownerId)
            );
            found.items().forEach(item -> result.put(item.id(), item));
            if ((long) (page + 1) * size >= found.total()) {
                break;
            }
        }
        return result;
    }

    // --- 6. Erklärung ------------------------------------------------------------------------------------------------

    String explanation(Snapshot snapshot, ProgramDesign.Result result, AiRun run, TextModel text, String language) {
        boolean en = "en".equals(language);
        String fallback = fallbackExplanation(snapshot, result, language);
        StringBuilder prompt = new StringBuilder();
        prompt.append(
            en
                ? "Write 2 to 4 short sentences in English for the user that explain this training program proposal (why this split, volume and the changes). Plain text, no lists, no markdown, address the user directly. Only use the facts below."
                : "Schreibe 2 bis 4 kurze Sätze auf Deutsch für die Person, die diesen Programmvorschlag erklären (warum dieser Split, dieser Umfang und diese Änderungen). Nur Text, keine Listen, kein Markdown, sprich die Person mit „du“ an. Nutze nur die Fakten unten."
        );
        if (!snapshot.healthConsent()) {
            prompt.append(en ? " Do not mention health, injuries or pain." : " Erwähne nichts zu Gesundheit, Verletzungen oder Schmerzen.");
        }
        // Hinweise auf fehlendes Gym (FR-23, E-24) und fehlende Profilangaben (FA-FIT-01) hängt die Fachlogik an
        prompt.append(en ? " Do not mention the gym or missing profile data; a note is added." : " Erwähne weder das Gym noch fehlende Profilangaben; ein Hinweis wird angefügt.");
        prompt.append("\n\n").append(en ? "Program: " : "Programm: ").append(snapshot.frame().split().key()).append(", ").append(snapshot.frame().kind());
        for (ProgramDesign.ChosenDay day : result.days()) {
            prompt.append('\n').append(day.day().frame().label()).append(": ");
            prompt.append(String.join(", ", day.exercises().stream().map(c -> c.exercise().candidate().name(language) + " " + c.sets() + "x" + c.reps()).toList()));
        }
        prompt.append("\n\n").append(en ? "Changes:" : "Änderungen:");
        result.changes().forEach(c -> prompt.append("\n- ").append(c.reason()).append(": ").append(c.explanation()));
        prompt.append("\n\n").append(en ? "Facts:" : "Fakten:");
        snapshot.facts().forEach(f -> prompt.append('\n').append(f.id()).append(": ").append(f.text()));
        for (int attempt = 0; attempt < 2; attempt++) {
            Optional<String> answer;
            try {
                answer = text.complete(prompt.toString(), 400);
            } catch (RuntimeException e) {
                LOG.info("Erklärung des Programmvorschlags ohne Modell ({})", e.getClass().getSimpleName());
                return fallback;
            }
            if (answer.isEmpty()) {
                return fallback;
            }
            String cleaned = clean(run.restoreText(answer.get()));
            if (!cleaned.isEmpty() && (snapshot.healthConsent() || !HEALTH_TERMS.matcher(cleaned).find())) {
                return cleaned + notes(snapshot, language);
            }
        }
        return fallback;
    }

    static String clean(String text) {
        String plain = text == null ? "" : text.replaceAll("(?m)^\\s*(#+|[-*]|\\d+\\.)\\s+", "").replaceAll("\\*\\*|__|`", "").replaceAll("\\s+", " ").strip();
        return plain.length() <= 1200 ? plain : plain.substring(0, 1200).strip();
    }

    /** Erklärung ohne Modell: Split, Tage, Umfang und fehlende Profilangaben. */
    static String fallbackExplanation(Snapshot snapshot, ProgramDesign.Result result, String language) {
        boolean en = "en".equals(language);
        int days = result.days().size();
        int exercises = result.days().stream().mapToInt(d -> d.exercises().size()).max().orElse(0);
        String split = switch (snapshot.frame().split().key()) {
            case "upper_lower" -> en ? "an upper/lower split" : "ein Oberkörper-Unterkörper-Split";
            case "push_pull_legs" -> en ? "push, pull and legs" : "Push, Pull und Beine";
            default -> en ? "full-body sessions" : "Ganzkörpereinheiten";
        };
        StringBuilder text = new StringBuilder();
        if ("new".equals(snapshot.frame().kind()) || "rebuild".equals(snapshot.frame().kind()) && !snapshot.frame().update()) {
            text.append(en ? "With " + days + " training days per week, " + split + " fit best, each with up to " + exercises + " exercises for your session time." : "Bei " + days + " Trainingstagen pro Woche passen " + split + " am besten, je bis zu " + exercises + " Übungen für deine Trainingszeit.");
        } else {
            long exchanged = result.days().stream().flatMap(d -> d.exercises().stream()).filter(ProgramDesign.Chosen::exchanged).count();
            text.append(en ? "Your program stays largely the same; " + exchanged + " exercises are replaced and the volume is adjusted to your progress." : "Dein Programm bleibt weitgehend gleich; " + exchanged + " Übungen werden ersetzt und der Umfang an deinen Fortschritt angepasst.");
        }
        return text.append(notes(snapshot, language)).toString();
    }

    /**
     * Feste Hinweise am Ende jeder Erklärung: ohne Gym, dass die Ausführbarkeit nicht geprüft ist (FR-23, E-24), und
     * fehlende Profilangaben, die helfen würden (FA-FIT-01). Nicht dem Modell überlassen, damit sie nie fehlen.
     */
    static String notes(Snapshot snapshot, String language) {
        boolean en = "en".equals(language);
        StringBuilder text = new StringBuilder();
        if (snapshot.gymId() == null) {
            text.append(
                en
                    ? " No gym is set, so the program uses commonly available equipment; whether you can do every exercise has not been checked."
                    : " Es ist kein Gym festgelegt, deshalb nutzt das Programm verbreitete Geräte; ob du jede Übung ausführen kannst, ist nicht geprüft."
            );
        }
        if (!snapshot.missingProfile().isEmpty()) {
            text.append(en ? " Complete your profile (" : " Ergänze dein Profil (").append(missingText(snapshot.missingProfile(), en)).append(en ? ") so the next proposal fits better." : "), damit der nächste Vorschlag besser passt.");
        }
        return text.toString();
    }

    private static String missingText(List<String> missing, boolean en) {
        return String.join(
            ", ",
            missing
                .stream()
                .map(field ->
                    switch (field) {
                        case "goal" -> en ? "goal" : "Ziel";
                        case "experience" -> en ? "experience" : "Erfahrung";
                        case "daysPerWeek" -> en ? "training days" : "Trainingstage";
                        default -> en ? "time per session" : "Zeit pro Einheit";
                    }
                )
                .toList()
        );
    }

    // --- 7. Ablage ---------------------------------------------------------------------------------------------------

    /** Vorgeschlagene Version (JSON) für Ansicht und Übernahme (#108). */
    Map<String, Object> version(Snapshot snapshot, ProgramDesign.Result result, String language, String explanation) {
        Map<String, Object> version = new LinkedHashMap<>();
        String name = result.name().isBlank() ? defaultName(snapshot, language) : result.name();
        version.put("name", name);
        version.put("split", snapshot.frame().split().key());
        version.put("kind", snapshot.frame().kind());
        version.put("gymId", snapshot.gymId());
        version.put("gymChecked", snapshot.gymId() != null);
        version.put("explanation", explanation);
        List<Integer> weekdays = weekdays(snapshot, result.days().size());
        List<Map<String, Object>> days = new ArrayList<>();
        for (int d = 0; d < result.days().size(); d++) {
            ProgramDesign.ChosenDay day = result.days().get(d);
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("index", d);
            item.put("programDayId", day.day().programDayId());
            Optional<ProgramProposalService.ContextDay> current = snapshot
                .context()
                .days()
                .stream()
                .filter(c -> c.dayId().equals(day.day().programDayId()))
                .findFirst();
            item.put("planId", current.map(ProgramProposalService.ContextDay::planId).orElse(null));
            item.put("label", day.day().frame().label());
            item.put("weekday", current.map(ProgramProposalService.ContextDay::weekday).orElse(weekdays.get(d)));
            List<Map<String, Object>> exercises = new ArrayList<>();
            for (ProgramDesign.Chosen chosen : day.exercises()) {
                Map<String, Object> exercise = new LinkedHashMap<>();
                exercise.put("exerciseId", chosen.exercise().exercise().id());
                exercise.put("slotKey", chosen.position().key());
                exercise.put("trackingType", chosen.exercise().exercise().defaultTrackingType());
                exercise.put("sets", chosen.sets());
                exercise.put("reps", chosen.reps());
                exercise.put("restSeconds", chosen.restSeconds());
                BigDecimal target = ProgramDesign.targetWeight(
                    snapshot.stats().get(chosen.exercise().exercise().id()),
                    chosen.reps(),
                    snapshot.devices().getOrDefault(chosen.exercise().exercise().id(), ProgramDesign.DeviceRange.NONE)
                );
                exercise.put("targetWeightKg", target);
                if (chosen.position().current() != null) {
                    exercise.put("previousExerciseId", chosen.position().current().exercise().id());
                }
                exercises.add(exercise);
            }
            item.put("exercises", exercises);
            days.add(item);
        }
        version.put("days", days);
        return version;
    }

    private static String defaultName(Snapshot snapshot, String language) {
        boolean en = "en".equals(language);
        return switch (snapshot.frame().split().key()) {
            case "upper_lower" -> en ? "Upper/lower" : "Oberkörper/Unterkörper";
            case "push_pull_legs" -> en ? "Push/pull/legs" : "Push/Pull/Beine";
            default -> en ? "Full body" : "Ganzkörper";
        };
    }

    /** Wochentage 1 (Montag) bis 7: bevorzugte, wenn sie reichen, sonst gleichmäßig verteilt. */
    static List<Integer> weekdays(Snapshot snapshot, int count) {
        List<DayOfWeek> preferred = snapshot.preferredWeekdays();
        if (preferred.size() >= count) {
            return preferred.stream().map(DayOfWeek::getValue).sorted().limit(count).toList();
        }
        return switch (count) {
            case 1 -> List.of(1);
            case 2 -> List.of(1, 4);
            case 3 -> List.of(1, 3, 5);
            case 4 -> List.of(1, 2, 4, 5);
            case 5 -> List.of(1, 2, 3, 4, 5);
            default -> List.of(1, 2, 3, 4, 5, 6);
        };
    }

    /** Änderungen für die Ablage: Tage eines neuen Programms, sonst Austausch und Intensität je Position. */
    static List<ProgramProposalService.ChangeDraft> drafts(Snapshot snapshot, ProgramDesign.Result result) {
        List<ProgramProposalService.ChangeDraft> drafts = new ArrayList<>();
        for (int d = 0; d < result.days().size(); d++) {
            ProgramDesign.ChosenDay day = result.days().get(d);
            String key = day.day().frame().key();
            if (!snapshot.frame().update()) {
                for (ProgramDesign.ChangeOut change : result.changes()) {
                    if (change.day().equals(key) && ProgramDesign.NO_POSITION.equals(change.position())) {
                        drafts.add(new ProgramProposalService.ChangeDraft("day", d, day.day().frame().label(), null, null, null, change.reason(), change.explanation(), change.facts()));
                        break;
                    }
                }
                continue;
            }
            for (ProgramDesign.Chosen chosen : day.exercises()) {
                if (!chosen.exchanged() && !chosen.intensityChanged()) {
                    continue;
                }
                Optional<ProgramDesign.ChangeOut> change = result
                    .changes()
                    .stream()
                    .filter(c -> c.day().equals(key) && c.position().equals(chosen.position().key()))
                    .findFirst();
                if (change.isEmpty()) {
                    continue;
                }
                // im Gym nicht mehr ausführbar: Grund steht fest (Abnahmekriterium 9, „Gerät nicht verfügbar“)
                boolean unavailable = chosen.exchanged() && chosen.position().mustReplace() && snapshot.unavailable().contains(chosen.position().current().exercise().id());
                drafts.add(
                    new ProgramProposalService.ChangeDraft(
                        chosen.exchanged() ? "exchange" : "intensity",
                        d,
                        day.day().frame().label(),
                        chosen.position().key(),
                        chosen.position().current().exercise().id(),
                        chosen.exercise().exercise().id(),
                        unavailable ? "equipment_unavailable" : change.get().reason(),
                        change.get().explanation(),
                        change.get().facts()
                    )
                );
            }
            for (ProgramDesign.Option removed : day.day().removed()) {
                drafts.add(new ProgramProposalService.ChangeDraft("remove", d, day.day().frame().label(), null, removed.exercise().id(), null, "equipment_unavailable", "", List.of()));
            }
        }
        return List.copyOf(drafts);
    }

    /**
     * Grundlage (Momentaufnahme) als JSON: Fakten mit Bereich, Profil ohne Gesundheit, Gesundheit getrennt unter
     * {@code health} (schwärzt {@code ProgramHealthRedaction}), Gym, Auswertung, Rahmen und bei Fehlschlag die Fehler.
     */
    String basis(Snapshot snapshot, List<String> problems, int attempts) {
        Map<String, Object> basis = new LinkedHashMap<>();
        basis.put("snapshotVersion", 1);
        basis.put("trigger", snapshot.context().trigger());
        basis.put("triggerRule", snapshot.triggerRule());
        basis.put("kind", snapshot.frame().kind());
        List<Map<String, Object>> facts = new ArrayList<>();
        for (ProgramDesign.Fact fact : snapshot.facts()) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("id", fact.id());
            item.put("section", fact.section());
            item.put("text", fact.text());
            facts.add(item);
        }
        basis.put("facts", facts);
        Map<String, Object> profile = new LinkedHashMap<>();
        profile.put("goal", snapshot.profile().goal());
        profile.put("experience", snapshot.profile().experience());
        profile.put("days", snapshot.profile().days());
        profile.put("minutes", snapshot.profile().minutes());
        profile.put("missing", snapshot.missingProfile());
        profile.put("excluded", snapshot.profile().excluded().size());
        basis.put("profile", profile);
        if (snapshot.healthConsent()) {
            Map<String, Object> health = new LinkedHashMap<>();
            health.put("avoidedPatterns", List.copyOf(snapshot.profile().avoidedPatterns()));
            health.put("avoidedMuscles", List.copyOf(snapshot.profile().avoidedMuscles()));
            basis.put("health", health);
        }
        Map<String, Object> gym = new LinkedHashMap<>();
        gym.put("gymId", snapshot.gymId());
        gym.put("checked", snapshot.gymId() != null);
        basis.put("gym", gym);
        Map<String, Object> evaluation = new LinkedHashMap<>();
        if (snapshot.adherence() != null) {
            evaluation.put("sessions", snapshot.adherence().sessions());
            evaluation.put("expected", snapshot.adherence().expected());
        }
        List<Map<String, Object>> exercises = new ArrayList<>();
        for (ProgramDesign.ExerciseStats item : snapshot.stats().values()) {
            Map<String, Object> entry = new LinkedHashMap<>();
            entry.put("exerciseId", item.exerciseId());
            entry.put("sessions", item.sessions());
            entry.put("skipped", item.skipped());
            entry.put("added", item.added());
            entry.put("stagnated", item.stagnated());
            entry.put("progressed", item.progressed());
            exercises.add(entry);
        }
        evaluation.put("exercises", exercises);
        basis.put("evaluation", evaluation);
        Map<String, Object> frame = new LinkedHashMap<>();
        frame.put("split", snapshot.frame().split().key());
        frame.put("maxExchanges", snapshot.frame().maxExchanges());
        List<Map<String, Object>> days = new ArrayList<>();
        for (ProgramDesign.DayPlan day : snapshot.frame().days()) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("key", day.frame().key());
            item.put("label", day.frame().label());
            List<Map<String, Object>> positions = new ArrayList<>();
            for (ProgramDesign.Position position : day.positions()) {
                Map<String, Object> p = new LinkedHashMap<>();
                p.put("key", position.key());
                p.put("candidates", position.candidates().stream().map(c -> c.exercise().id()).toList());
                p.put("fixed", position.fixed());
                p.put("mustReplace", position.mustReplace());
                positions.add(p);
            }
            item.put("positions", positions);
            days.add(item);
        }
        frame.put("days", days);
        basis.put("frame", frame);
        basis.put("attempts", attempts);
        if (!problems.isEmpty()) {
            basis.put("problems", problems);
        }
        return json.writeValueAsString(basis);
    }
}
