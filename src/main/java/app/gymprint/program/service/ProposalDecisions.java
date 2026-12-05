package app.gymprint.program.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.plan.service.CoachPlanService;
import app.gymprint.plan.service.PlanExerciseData;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.program.domain.PlanProposal;
import app.gymprint.program.domain.ProgramManualChange;
import app.gymprint.program.domain.ProposalChange;
import app.gymprint.program.repository.PlanProposalRepository;
import app.gymprint.program.repository.ProgramManualChangeRepository;
import app.gymprint.program.repository.ProposalChangeRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Entscheidung der Person über einen Planvorschlag (#108, docs/02 §3.7.9, ADR 0081): ganz annehmen, teilweise annehmen
 * (einzelne Änderungen behalten) oder ablehnen. Ohne Zustimmung ändert sich nichts (FA-PROG-10).
 *
 * <ul>
 *   <li><b>Annahme</b> in einer Transaktion: Pläne der Programmtage fortschreiben bzw. neu anlegen (Herkunft „KI
 *       Programm“, FA-PROG-17), dann {@link ProgramService#activate} (neue Version, die vorige endet). Ein laufendes
 *       Training behält seine Kopie; die neue Version gilt ab dem nächsten Start.</li>
 *   <li><b>Fortschreiben</b> geht vom aktuellen Plan aus, nicht von der Kopie im Vorschlag: Positionen ohne angenommene
 *       Änderung bleiben, wie sie sind, also auch eigene Änderungen nach dem Vorschlag (docs/02 §3.7.9 „Konkurrierende
 *       Änderung“). Gibt es solche, verlangt die Annahme eine Bestätigung (409 mit Anzahl).</li>
 *   <li><b>Teilannahme:</b> behaltene Änderungen bleiben auf dem bisherigen Stand und werden als „abgelehnt“
 *       gespeichert; der nächste reguläre Vorschlag wiederholt den Austausch nicht (FA-PROG-14). Danach wird die
 *       Mischung erneut geprüft (kein leerer Tag, keine Übung doppelt im Tag, Übungen verwendbar und im Gym
 *       ausführbar); sonst nennt der Fehler die Änderung, die dafür nötig ist.</li>
 *   <li><b>Ablehnung</b> mit freiwilligen Gründen und Freitext; die bisherige Version bleibt.</li>
 * </ul>
 *
 * Kennzahlen {@code gymprint.program.proposal.decisions} (Tag {@code outcome}) und
 * {@code gymprint.program.proposal.rejection.reasons} (Tag {@code reason}), nie Inhalte.
 */
@Service
public class ProposalDecisions {

    /** Gründe einer Ablehnung (Chips im Sheet `PlanAblehnen`). */
    public static final List<String> REJECTION_REASONS = List.of("too_many_changes", "exercises_disliked", "too_hard", "too_easy", "schedule", "equipment", "other");

    public static final int MAX_REJECTION_TEXT = 500;

    /** Ergebnis einer Entscheidung; {@code skipped} = angenommene Änderungen, deren Position es nicht mehr gab. */
    public record DecisionResult(UUID proposalId, String status, UUID versionId, int accepted, int kept, int skipped) {}

    private final PlanProposalRepository proposals;
    private final ProposalChangeRepository proposalChanges;
    private final ProgramManualChangeRepository manualChanges;
    private final ProgramService programs;
    private final PlanReferences plans;
    private final CoachPlanService coachPlans;
    private final ExerciseService exercises;
    private final GymExecutability executability;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;
    private final Clock clock;
    private final ObjectProvider<MeterRegistry> meters;

    ProposalDecisions(
        PlanProposalRepository proposals,
        ProposalChangeRepository proposalChanges,
        ProgramManualChangeRepository manualChanges,
        ProgramService programs,
        PlanReferences plans,
        CoachPlanService coachPlans,
        ExerciseService exercises,
        GymExecutability executability,
        SyncChangeRecorder changes,
        JsonMapper json,
        Clock clock,
        ObjectProvider<MeterRegistry> meters
    ) {
        this.proposals = proposals;
        this.proposalChanges = proposalChanges;
        this.manualChanges = manualChanges;
        this.programs = programs;
        this.plans = plans;
        this.coachPlans = coachPlans;
        this.exercises = exercises;
        this.executability = executability;
        this.changes = changes;
        this.json = json;
        this.clock = clock;
        this.meters = meters;
    }

    /** Offener, noch gültiger Vorschlag der Person; sonst 404, 409 „nicht offen“ oder 409 „abgelaufen“. */
    @Transactional(readOnly = true)
    public PlanProposal requireOpen(UUID ownerId, UUID proposalId) {
        PlanProposal proposal = proposals.findByIdAndOwnerId(proposalId, ownerId).orElseThrow(NotFoundException::new);
        if (!PlanProposal.OPEN.equals(proposal.getStatus())) {
            throw ProgramErrors.proposalClosed();
        }
        if (proposal.getValidUntil() != null && !clock.instant().isBefore(proposal.getValidUntil())) {
            throw ProgramErrors.proposalExpired();
        }
        return proposal;
    }

    /** Gym für eine Rückfrage: dasselbe wie im Vorschlag (ohne Gym ausdrücklich keines). */
    @Transactional(readOnly = true)
    public ProgramProposalService.GymRequest followUpGym(UUID ownerId, UUID proposalId) {
        PlanProposal proposal = requireOpen(ownerId, proposalId);
        return proposal.getGymId() == null ? new ProgramProposalService.GymRequest(null, true) : new ProgramProposalService.GymRequest(proposal.getGymId(), false);
    }

    // --- Annahme -----------------------------------------------------------------------------------------------------

    /** Eine Übung der vorgeschlagenen Version. */
    private record ProposedExercise(UUID exerciseId, String slotKey, String trackingType, int sets, Integer reps, Integer restSeconds, BigDecimal targetWeightKg, UUID previousExerciseId) {}

    /** Plan eines Tags, der fortgeschrieben oder neu angelegt wird. */
    private record DayWork(String label, Integer weekday, UUID planId, List<CoachPlanService.PlanItem> items, List<CoachPlanService.NewPlanExercise> created) {}

    /**
     * Nimmt den Vorschlag an; {@code keptChangeIds} sind die Änderungen, bei denen die Person „Behalten“ gewählt hat
     * (leer = ganz annehmen). {@code acknowledgeManualChanges}: die Person hat den Hinweis auf eigene Änderungen nach
     * dem Vorschlag bestätigt.
     */
    @Transactional
    public DecisionResult accept(UUID ownerId, UUID proposalId, Set<UUID> keptChangeIds, boolean acknowledgeManualChanges) {
        PlanProposal proposal = requireOpen(ownerId, proposalId);
        List<ProposalChange> all = proposalChanges.findAllByOwnerIdAndProposalIdOrderByPositionAsc(ownerId, proposalId);
        Set<UUID> kept = keptChangeIds == null ? Set.of() : Set.copyOf(keptChangeIds);
        Set<UUID> ids = new HashSet<>();
        all.forEach(c -> ids.add(c.getId()));
        if (!ids.containsAll(kept) || (!all.isEmpty() && kept.size() == all.size())) {
            // fremde Änderung, oder alles behalten: das ist eine Ablehnung
            throw ProgramErrors.invalid();
        }
        for (ProposalChange change : all) {
            if (kept.contains(change.getId()) && "day".equals(change.getKind())) {
                // Tage eines neuen Programms gibt es nur zusammen
                throw ProgramErrors.proposalMix(change.getId(), "day");
            }
        }
        JsonNode version = json.readTree(proposal.getProposedVersion());
        JsonNode dayNodes = version.path("days");
        if (!dayNodes.isArray() || dayNodes.isEmpty()) {
            throw ProgramErrors.proposalOutdated(null);
        }
        boolean update = false;
        for (JsonNode day : dayNodes) {
            update |= id(day.get("programDayId")) != null;
        }
        Optional<ProgramService.ActiveProgram> active = programs.active(ownerId);
        Map<UUID, ProgramService.DayView> activeDays = new HashMap<>();
        active.ifPresent(program -> program.days().forEach(day -> activeDays.put(day.id(), day)));
        if (update) {
            // Fortschreibung: dasselbe Programm in derselben Fassung, sonst passt der Vergleich nicht mehr
            if (active.isEmpty() || !active.get().programId().equals(proposal.getProgramId())) {
                throw ProgramErrors.proposalOutdated(null);
            }
            for (JsonNode day : dayNodes) {
                UUID dayId = id(day.get("programDayId"));
                if (dayId == null || !activeDays.containsKey(dayId)) {
                    throw ProgramErrors.proposalOutdated(null);
                }
            }
            int manual = 0;
            for (ProgramManualChange change : manualChanges.findAllByOwnerIdOrderByChangedAtAscIdAsc(ownerId)) {
                if (change.getProgramDayId() != null && activeDays.containsKey(change.getProgramDayId()) && change.getChangedAt().isAfter(proposal.getStartedAt())) {
                    manual++;
                }
            }
            if (manual > 0 && !acknowledgeManualChanges) {
                throw ProgramErrors.proposalManualChanges(manual);
            }
        }
        Set<UUID> executable = null;
        UUID gymId = id(version.get("gymId"));
        if (gymId != null && version.path("gymChecked").asBoolean(false)) {
            try {
                executable = new HashSet<>();
                for (GymExecutability.ExecutableDto item : executability.executable(ownerId, gymId).exercises()) {
                    executable.add(item.exerciseId());
                }
            } catch (NotFoundException e) {
                throw ProgramErrors.proposalOutdated(null);
            }
        }

        List<DayWork> work = new ArrayList<>();
        int accepted = 0;
        int skipped = 0;
        for (int d = 0; d < dayNodes.size(); d++) {
            JsonNode day = dayNodes.get(d);
            int index = day.path("index").asInt(d);
            List<ProposedExercise> proposed = new ArrayList<>();
            for (JsonNode item : day.path("exercises")) {
                proposed.add(
                    new ProposedExercise(
                        id(item.get("exerciseId")),
                        text(item.get("slotKey")),
                        text(item.get("trackingType")),
                        Math.max(1, item.path("sets").asInt(3)),
                        integer(item.get("reps")),
                        integer(item.get("restSeconds")),
                        item.hasNonNull("targetWeightKg") ? item.get("targetWeightKg").decimalValue() : null,
                        id(item.get("previousExerciseId"))
                    )
                );
            }
            List<ProposalChange> dayChanges = all.stream().filter(c -> c.getDayIndex() != null && c.getDayIndex() == index).toList();
            UUID programDayId = id(day.get("programDayId"));
            if (programDayId == null) {
                // neuer Tag: Plan entsteht aus dem Vorschlag
                UUID changeId = dayChanges.isEmpty() ? null : dayChanges.getFirst().getId();
                List<CoachPlanService.NewPlanExercise> created = new ArrayList<>();
                Set<UUID> inDay = new HashSet<>();
                for (ProposedExercise exercise : proposed) {
                    UUID usable = usable(ownerId, exercise.exerciseId(), executable, changeId);
                    if (inDay.add(usable)) {
                        created.add(newExercise(usable, exercise));
                    }
                }
                if (created.isEmpty()) {
                    throw ProgramErrors.proposalOutdated(changeId);
                }
                Integer weekday = day.hasNonNull("weekday") ? day.get("weekday").asInt() : null;
                work.add(new DayWork(label(day, d), weekday, null, List.of(), created));
                accepted += dayChanges.size();
                continue;
            }
            ProgramService.DayView current = activeDays.get(programDayId);
            PlanReferences.PlanContent content = plans.content(ownerId, current.planId()).orElseThrow(() -> ProgramErrors.proposalOutdated(null));
            List<CoachPlanService.PlanItem> items = new ArrayList<>();
            List<UUID> resulting = new ArrayList<>();
            Map<UUID, ProposalChange> introducedBy = new HashMap<>();
            Set<UUID> usedChanges = new HashSet<>();
            Set<Integer> usedProposed = new HashSet<>();
            ProposalChange lastRemoval = null;
            for (PlanExerciseData exercise : content.exercises()) {
                ProposalChange change = dayChanges
                    .stream()
                    .filter(c -> !usedChanges.contains(c.getId()) && exercise.exerciseId().equals(c.getOldExerciseId()))
                    .findFirst()
                    .orElse(null);
                if (change == null || kept.contains(change.getId())) {
                    if (change != null) {
                        usedChanges.add(change.getId());
                    }
                    items.add(new CoachPlanService.PlanItem(exercise.id(), null));
                    resulting.add(exercise.exerciseId());
                    continue;
                }
                usedChanges.add(change.getId());
                accepted++;
                if ("remove".equals(change.getKind())) {
                    lastRemoval = change;
                    continue;
                }
                int chosen = chosen(proposed, usedProposed, exercise.exerciseId(), change.getSlotKey());
                if (chosen < 0) {
                    items.add(new CoachPlanService.PlanItem(exercise.id(), null));
                    resulting.add(exercise.exerciseId());
                    continue;
                }
                usedProposed.add(chosen);
                ProposedExercise next = proposed.get(chosen);
                UUID usable = usable(ownerId, next.exerciseId(), "exchange".equals(change.getKind()) ? executable : null, change.getId());
                items.add(new CoachPlanService.PlanItem(exercise.id(), newExercise(usable, next)));
                resulting.add(usable);
                introducedBy.put(usable, change);
            }
            for (ProposalChange change : dayChanges) {
                if (!usedChanges.contains(change.getId()) && !kept.contains(change.getId())) {
                    // Position gibt es nicht mehr (z. B. selbst ausgetauscht): die eigene Änderung bleibt
                    skipped++;
                }
            }
            if (items.isEmpty() && !dayChanges.isEmpty()) {
                // ein Tag ohne Übungen und ohne Änderung (selbst geleert) bleibt, wie er ist
                throw ProgramErrors.proposalMix(lastRemoval == null ? dayChanges.getFirst().getId() : lastRemoval.getId(), "empty_day");
            }
            Set<UUID> seen = new HashSet<>();
            for (UUID exerciseId : resulting) {
                if (!seen.add(exerciseId) && introducedBy.containsKey(exerciseId)) {
                    throw ProgramErrors.proposalMix(introducedBy.get(exerciseId).getId(), "duplicate");
                }
            }
            work.add(new DayWork(current.label(), current.weekday(), current.planId(), items, List.of()));
        }

        // alles geprüft: schreiben
        Instant now = clock.instant();
        List<ProgramService.DayDraft> days = new ArrayList<>();
        for (DayWork day : work) {
            UUID planId;
            if (day.planId() != null) {
                planId = coachPlans.updateProgramPlan(ownerId, day.planId(), day.items()).planId();
            } else {
                planId = coachPlans.createProgramPlan(ownerId, day.label(), null, day.created()).planId();
            }
            days.add(new ProgramService.DayDraft(day.label(), day.weekday(), planId));
        }
        String name = update ? active.get().name() : text(version.get("name"));
        ProgramService.ActiveProgram activated = programs.activate(
            ownerId,
            new ProgramService.ProgramDraft(
                name == null || name.isBlank() ? active.map(ProgramService.ActiveProgram::name).orElse("Programm") : name,
                proposal.getExplanation(),
                text(version.get("split")),
                update ? active.get().durationWeeks() : null,
                "agent",
                proposal.getBasis(),
                List.copyOf(days)
            ).fromProposal(proposal.getId())
        );
        String status = kept.isEmpty() ? PlanProposal.ACCEPTED : PlanProposal.PARTIALLY_ACCEPTED;
        proposal.changeProgramId(activated.programId());
        proposal.decide(status, now);
        PlanProposal saved = proposals.saveAndFlush(proposal);
        changes.record(ownerId, ProgramProposalService.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        for (ProposalChange change : all) {
            change.decide(kept.contains(change.getId()) ? ProposalChange.DECISION_REJECTED : ProposalChange.DECISION_ACCEPTED);
            ProposalChange stored = proposalChanges.saveAndFlush(change);
            changes.record(ownerId, ProgramProposalService.CHANGE_ENTITY, stored.getId(), SyncChangeKind.UPDATED, stored.getVersion());
        }
        count("gymprint.program.proposal.decisions", "outcome", status);
        return new DecisionResult(saved.getId(), status, activated.versionId(), accepted, kept.size(), skipped);
    }

    // --- Ablehnung ---------------------------------------------------------------------------------------------------

    /** Lehnt ab; Gründe aus {@link #REJECTION_REASONS} und Freitext sind freiwillig. Die bisherige Version bleibt. */
    @Transactional
    public DecisionResult reject(UUID ownerId, UUID proposalId, List<String> reasons, String text) {
        PlanProposal proposal = requireOpen(ownerId, proposalId);
        Set<String> chosen = new LinkedHashSet<>();
        if (reasons != null) {
            for (String reason : reasons) {
                if (!REJECTION_REASONS.contains(reason)) {
                    throw ProgramErrors.invalid();
                }
                chosen.add(reason);
            }
        }
        String note = text == null || text.isBlank() ? null : text.strip();
        if (note != null && note.length() > MAX_REJECTION_TEXT) {
            note = note.substring(0, MAX_REJECTION_TEXT);
        }
        if (!chosen.isEmpty() || note != null) {
            Map<String, Object> reason = new LinkedHashMap<>();
            reason.put("reasons", List.copyOf(chosen));
            reason.put("text", note);
            proposal.changeRejectionReason(json.writeValueAsString(reason));
        }
        proposal.decide(PlanProposal.REJECTED, clock.instant());
        PlanProposal saved = proposals.saveAndFlush(proposal);
        changes.record(ownerId, ProgramProposalService.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        List<ProposalChange> all = proposalChanges.findAllByOwnerIdAndProposalIdOrderByPositionAsc(ownerId, proposalId);
        for (ProposalChange change : all) {
            // abgelehnte Austausche kommen nicht wieder (FA-PROG-14)
            change.decide(ProposalChange.DECISION_REJECTED);
            ProposalChange stored = proposalChanges.saveAndFlush(change);
            changes.record(ownerId, ProgramProposalService.CHANGE_ENTITY, stored.getId(), SyncChangeKind.UPDATED, stored.getVersion());
        }
        count("gymprint.program.proposal.decisions", "outcome", PlanProposal.REJECTED);
        chosen.forEach(reason -> count("gymprint.program.proposal.rejection.reasons", "reason", reason));
        return new DecisionResult(saved.getId(), PlanProposal.REJECTED, null, 0, all.size(), 0);
    }

    // --- Hilfen ------------------------------------------------------------------------------------------------------

    /** Übung verwendbar (zusammengeführte folgen dem Ziel) und, wenn das Gym geprüft wurde, dort ausführbar. */
    private UUID usable(UUID ownerId, UUID exerciseId, Set<UUID> executable, UUID changeId) {
        if (exerciseId == null) {
            throw ProgramErrors.proposalOutdated(changeId);
        }
        UUID usable = exercises.referenceable(ownerId, exerciseId).orElseThrow(() -> ProgramErrors.proposalOutdated(changeId));
        if (executable != null && !executable.contains(usable) && !executable.contains(exerciseId)) {
            throw ProgramErrors.proposalOutdated(changeId);
        }
        return usable;
    }

    /** Vorgeschlagene Übung für die bisherige {@code previous}: gleiche Position zuerst, sonst die erste freie. */
    private static int chosen(List<ProposedExercise> proposed, Set<Integer> used, UUID previous, String slotKey) {
        int fallback = -1;
        for (int i = 0; i < proposed.size(); i++) {
            ProposedExercise item = proposed.get(i);
            if (used.contains(i) || !previous.equals(item.previousExerciseId())) {
                continue;
            }
            if (slotKey != null && slotKey.equals(item.slotKey())) {
                return i;
            }
            if (fallback < 0) {
                fallback = i;
            }
        }
        return fallback;
    }

    private static CoachPlanService.NewPlanExercise newExercise(UUID exerciseId, ProposedExercise proposed) {
        // Zielgewicht nur, wo die Erfassungsart Gewicht kennt (FR-17)
        BigDecimal weight = proposed.trackingType() == null || "reps_weight".equals(proposed.trackingType()) ? proposed.targetWeightKg() : null;
        return new CoachPlanService.NewPlanExercise(exerciseId, proposed.sets(), proposed.reps(), proposed.restSeconds(), proposed.trackingType(), weight);
    }

    private static String label(JsonNode day, int index) {
        String label = text(day.get("label"));
        return label == null || label.isBlank() ? "Tag " + (index + 1) : label;
    }

    private static UUID id(JsonNode node) {
        if (node == null || node.isNull() || node.asString().isBlank()) {
            return null;
        }
        try {
            return UUID.fromString(node.asString());
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    private static String text(JsonNode node) {
        return node == null || node.isNull() ? null : node.asString();
    }

    private static Integer integer(JsonNode node) {
        return node == null || node.isNull() || !node.isNumber() ? null : node.asInt();
    }

    private void count(String name, String tag, String value) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Counter.builder(name).description("Entscheidungen über Planvorschläge (#108)").tag(tag, value).register(registry).increment();
        }
    }
}
