package app.gymprint.program.service;

import app.gymprint.repository.RestoreEventStore;
import app.gymprint.gym.service.GymReferences;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.program.domain.PlanProposal;
import app.gymprint.program.domain.ProgramManualChange;
import app.gymprint.program.domain.ProgramSettings;
import app.gymprint.program.domain.ProposalChange;
import app.gymprint.program.repository.PlanProposalRepository;
import app.gymprint.program.repository.ProgramManualChangeRepository;
import app.gymprint.program.repository.ProgramSettingsRepository;
import app.gymprint.program.repository.ProposalChangeRepository;
import app.gymprint.program.repository.ProposalStore;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.workout.service.ProgramSessions;
import app.gymprint.workout.service.WeeklyPlanSource;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/**
 * Planvorschläge (#107, docs/02 §3.3, §3.7.9, ADR 0080): Ablage und Zustand. Den Vorschlag selbst erstellt das Modul
 * {@code ai} im Hintergrund; es beginnt hier ({@link #begin}), liest die Grundlage ({@link #context}) und legt das
 * Ergebnis ab ({@link #complete}) oder meldet einen Fehlschlag ({@link #fail}).
 *
 * <ul>
 *   <li>Je Person höchstens ein Vorschlag in Erstellung (Teilindex): eine zweite Anforderung bekommt den laufenden.</li>
 *   <li>FR-12: höchstens ein offener; ein neuer setzt einen offenen älteren auf „ersetzt“.</li>
 *   <li>FR-23: Gym des Programms aus der Anforderung, sonst aus {@link ProgramSettings}, sonst festes Gym bzw. der
 *       meistgenutzte Standort des Anbieters; gespeichert in {@link ProgramSettings}.</li>
 *   <li>FR-32: höchstens {@link ProgramRules#manualLimit()} Anforderungen je Tag (Standard {@link #MANUAL_LIMIT}), serverseitig gezählt.</li>
 * </ul>
 */
@Service
public class ProgramProposalService {

    private static final Logger LOG = LoggerFactory.getLogger(ProgramProposalService.class);

    public static final String ENTITY = "plan-proposal";
    public static final String CHANGE_ENTITY = "proposal-change";

    /** Gültigkeit eines offenen Vorschlags (docs/02 §3.7.9 Schritt 7); Standard, gepflegt in {@link ProgramRules} (#110). */
    public static final Duration VALIDITY = Duration.ofDays(14);

    /** Anforderungen durch die Person je Tag (FR-32); Standard, gepflegt in {@link ProgramRules} (#110). */
    public static final int MANUAL_LIMIT = 10;

    /** Ab diesem Alter gilt ein Vorschlag in Erstellung nach einem Neustart als abgebrochen (TNFA-11: 2 Minuten). */
    static final Duration INTERRUPTED_AFTER = Duration.ofMinutes(5);

    /** Gültigkeit offener Vorschläge vor dem Ablauf, ab der einmal erinnert wird (FA-PROG-15). */
    public static final Duration REMINDER_BEFORE = Duration.ofDays(2);

    /**
     * Auslöser (docs/02 §3.7.9). {@link #INITIAL}, {@link #MANUAL} und {@link #FOLLOW_UP} fordert die Person an;
     * {@link #PERFORMANCE} (nächtliche Entscheidung), {@link #PROFILE_CHANGE} und {@link #GYM_CHANGE} (auch Geräte und
     * Ende eines mitgenutzten Homegyms) entstehen automatisch (#109).
     */
    public enum Trigger {
        INITIAL("initial"),
        PERFORMANCE("performance"),
        MANUAL("manual"),
        PROFILE_CHANGE("profile_change"),
        GYM_CHANGE("gym_change"),
        FOLLOW_UP("follow_up");

        private final String wire;

        Trigger(String wire) {
            this.wire = wire;
        }

        public String wire() {
            return wire;
        }

        /** Von der Person ausgelöst: zählt zur Grenze je Tag. */
        boolean onDemand() {
            return this == INITIAL || this == MANUAL || this == FOLLOW_UP;
        }

        static Optional<Trigger> of(String wire) {
            for (Trigger trigger : values()) {
                if (trigger.wire.equals(wire)) {
                    return Optional.of(trigger);
                }
            }
            return Optional.empty();
        }
    }

    /** Gym zur Auswahl; {@code source} {@code fixed}, {@code provider} oder {@code home}. */
    public record GymOption(UUID gymId, String name, String city, String source) {}

    /** Auswahl für das Gym des Programms und die Vorbelegung; {@code defaultGymId} leer = ohne Gym. */
    public record GymOptions(List<GymOption> options, UUID defaultGymId) {}

    /** Gym-Wahl einer Anforderung: ein bestimmtes, ausdrücklich keines oder die Vorbelegung. */
    public record GymRequest(UUID gymId, boolean none) {
        public static final GymRequest DEFAULT = new GymRequest(null, false);
    }

    public record Started(UUID proposalId, String status, String trigger, boolean created) {}

    /** Ein Tag des aktiven Programms mit dem Inhalt seines Plans. */
    public record ContextDay(UUID dayId, String label, Integer weekday, int position, UUID planId, Optional<PlanReferences.PlanContent> plan) {}

    /** Eigene Änderung der Person an einem Programmtag (FA-PROG-19). */
    public record ManualChangeView(UUID programDayId, UUID exerciseId, String field, String before, String after, Instant changedAt) {}

    /**
     * Änderung eines früheren Vorschlags mit Entscheidung; {@code goal} Hauptziel aus dessen Grundlage (ein abgelehnter
     * Austausch gilt nach einer Zieländerung nicht mehr, FA-PROG-14).
     */
    public record PreviousChange(UUID proposalId, String status, String kind, Integer dayIndex, UUID oldExerciseId, UUID newExerciseId, String reason, String decision, String goal) {}

    /**
     * Alles, was der Vorschlagslauf vom Programm braucht (Momentaufnahme, NFA-11). {@code active} leer ohne Programm;
     * {@code versionStart} Beginn der aktiven Version (Auswertung seit Versionsbeginn); {@code revertedToNumber} und
     * {@code revertedOn}, wenn die aktive Version eine Rückkehr der Person ist (#110, FA-PROG-18).
     */
    public record ProposalContext(
        UUID proposalId,
        String trigger,
        UUID gymId,
        String feedback,
        UUID programId,
        String programName,
        Integer activeVersionNumber,
        String activeSplit,
        LocalDate versionStart,
        Instant versionStartedAt,
        Integer plannedPerWeek,
        List<ContextDay> days,
        List<ManualChangeView> manualChanges,
        List<PreviousChange> previousChanges,
        String triggerRule,
        String requestedKind,
        Integer revertedToNumber,
        LocalDate revertedOn
    ) {
        public boolean hasProgram() {
            return programId != null && !days.isEmpty();
        }
    }

    /** Eine Änderung für die Ablage (siehe {@link ProposalChange}). */
    public record ChangeDraft(
        String kind,
        Integer dayIndex,
        String dayLabel,
        String slotKey,
        UUID oldExerciseId,
        UUID newExerciseId,
        String reason,
        String explanation,
        List<String> facts
    ) {}

    /** Fertiger Vorschlag. {@code kind} {@code new}, {@code intensity} oder {@code rebuild} (FA-PROG-05a). */
    public record Completed(String kind, String triggerRule, String explanation, String proposedVersion, String basis, List<ChangeDraft> changes) {}

    /** Zustand für Client und Werkzeug. */
    public record ProposalView(UUID id, String status, String trigger, String kind, UUID gymId, Instant validUntil, String explanation, String failureReason, Instant startedAt, Instant finishedAt) {}

    private final PlanProposalRepository proposals;
    private final ProposalChangeRepository proposalChanges;
    private final ProposalStore store;
    private final ProgramSettingsRepository settings;
    private final ProgramManualChangeRepository manualChanges;
    private final ProgramService programs;
    private final PlanReferences plans;
    private final GymReferences gyms;
    private final ProgramSessions sessions;
    private final WeeklyPlanSource weekly;
    private final SyncChangeRecorder changes;
    private final ProgramRulesService rules;
    private final JsonMapper json;
    private final Clock clock;
    private final RestoreEventStore restores;

    ProgramProposalService(
        PlanProposalRepository proposals,
        ProposalChangeRepository proposalChanges,
        ProposalStore store,
        ProgramSettingsRepository settings,
        ProgramManualChangeRepository manualChanges,
        ProgramService programs,
        PlanReferences plans,
        GymReferences gyms,
        ProgramSessions sessions,
        SyncChangeRecorder changes,
        ProgramRulesService rules,
        JsonMapper json,
        Clock clock,
        RestoreEventStore restores
    ) {
        this.restores = restores;
        this.rules = rules;
        this.proposals = proposals;
        this.proposalChanges = proposalChanges;
        this.store = store;
        this.settings = settings;
        this.manualChanges = manualChanges;
        this.programs = programs;
        this.plans = plans;
        this.gyms = gyms;
        this.sessions = sessions;
        this.weekly = programs;
        this.changes = changes;
        this.json = json;
        this.clock = clock;
    }

    // --- Gym des Programms (FR-23) ---

    @Transactional(readOnly = true)
    /** Vorschläge, die seit vor {@code before} in Erstellung hängen (Überwachung, #124). */
    public long countStuck(Instant before) {
        return store.countGeneratingSince(before);
    }

    public GymOptions gymOptions(UUID ownerId) {
        GymReferences.ProgramChoices choices = gyms.programChoices(ownerId);
        List<GymOption> options = choices.choices().stream().map(c -> new GymOption(c.gymId(), c.name(), c.city(), c.source())).toList();
        UUID stored = settings.findByIdAndOwnerId(ownerId, ownerId).map(ProgramSettings::getGymId).flatMap(id -> gyms.target(ownerId, id)).orElse(null);
        UUID fallback = defaultGym(ownerId, choices);
        UUID chosen = stored != null && options.stream().anyMatch(o -> o.gymId().equals(stored)) ? stored : fallback;
        return new GymOptions(options, chosen);
    }

    /** Festes Gym; sonst beim Anbieter der meistgenutzte Standort (zuletzt genutzter, dann erster); sonst keines. */
    private UUID defaultGym(UUID ownerId, GymReferences.ProgramChoices choices) {
        if (choices.fixedGymId() != null) {
            return choices.fixedGymId();
        }
        if (choices.providerId() == null) {
            return null;
        }
        List<GymReferences.GymChoice> locations = choices.choices().stream().filter(c -> "provider".equals(c.source())).toList();
        if (locations.isEmpty()) {
            return null;
        }
        Map<UUID, Long> usage = sessions.sessionsPerGym(ownerId);
        return locations
            .stream()
            .max(
                Comparator.<GymReferences.GymChoice>comparingLong(c -> usage.getOrDefault(c.gymId(), 0L))
                    .thenComparing(c -> c.gymId().equals(choices.lastUsedOfProvider()))
                    .thenComparing(c -> c.gymId(), Comparator.reverseOrder())
            )
            .map(GymReferences.GymChoice::gymId)
            .orElse(null);
    }

    // --- Ablauf ---

    /**
     * Beginnt einen Vorschlag (Status „in Erstellung“). Läuft schon einer, kommt dieser zurück ({@code created} false).
     * Ein unbekanntes oder nicht lesbares Gym ergibt 404, die Grenze je Tag 429.
     */
    @Transactional
    public Started begin(UUID ownerId, Trigger trigger, GymRequest gym, String feedback) {
        return begin(ownerId, trigger, gym, feedback, null, null);
    }

    /**
     * Wie {@link #begin(UUID, Trigger, GymRequest, String)}, mit auslösender Regel (z. B. {@code stagnation}, als Fakt
     * für die Erklärung) und gewünschter Art aus der nächtlichen Entscheidung (#109). „Jetzt aktualisieren“ während einer
     * Erstellung ergibt 409 {@code program-proposal-running} (FA-PROG-07a).
     */
    @Transactional
    public Started begin(UUID ownerId, Trigger trigger, GymRequest gym, String feedback, String triggerRule, String requestedKind) {
        Optional<PlanProposal> running = proposals.findFirstByOwnerIdAndStatus(ownerId, PlanProposal.GENERATING);
        if (running.isPresent() && running.get().getStartedAt().isBefore(clock.instant().minus(INTERRUPTED_AFTER))) {
            // hängt (z. B. Neustart während der Erstellung): gilt als abgebrochen, eine neue Anforderung darf starten
            PlanProposal stale = running.get();
            stale.changeStatus(PlanProposal.FAILED);
            stale.changeFailureReason("interrupted");
            stale.finish(clock.instant());
            stale = proposals.saveAndFlush(stale);
            changes.record(ownerId, ENTITY, stale.getId(), SyncChangeKind.UPDATED, stale.getVersion());
            running = Optional.empty();
        }
        if (running.isPresent() && trigger == Trigger.MANUAL) {
            throw ProgramErrors.proposalRunning();
        }
        if (running.isPresent()) {
            return new Started(running.get().getId(), running.get().getStatus(), running.get().getTrigger(), false);
        }
        UUID gymId;
        if (gym.none()) {
            gymId = null;
        } else if (gym.gymId() != null) {
            gymId = gyms.target(ownerId, gym.gymId()).orElseThrow(NotFoundException::new);
        } else if (trigger == Trigger.GYM_CHANGE) {
            // neues festes Gym bzw. Anbieter: die bisherige Wahl gilt nicht mehr (FR-23)
            gymId = defaultGym(ownerId, gyms.programChoices(ownerId));
        } else {
            gymId = gymOptions(ownerId).defaultGymId();
        }
        Instant now = clock.instant();
        ProgramSettings own = settings.findByIdAndOwnerId(ownerId, ownerId).orElse(null);
        boolean createdSettings = own == null;
        if (own == null) {
            own = new ProgramSettings(ownerId);
        }
        if (trigger.onDemand()) {
            LocalDate today = now.atZone(programs.zoneOf(ownerId, null)).toLocalDate();
            if (!own.countManualTrigger(today, rules.current().manualLimit())) {
                throw ProgramErrors.proposalLimit();
            }
        }
        own.changeGymId(gymId);
        // der neue Vorschlag beruht auf dem aktuellen Profil und Gym: vorgemerkte Auslöser sind damit erledigt (#109)
        own.clearPending();
        own = settings.saveAndFlush(own);
        changes.record(ownerId, ProgramSettingsSyncHandler.ENTITY, own.getId(), createdSettings ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, own.getVersion());

        Optional<ProgramService.ActiveProgram> active = programs.active(ownerId);
        PlanProposal proposal = new PlanProposal(UUID.randomUUID(), ownerId, trigger.wire(), active.isPresent() ? "rebuild" : "new", now);
        proposal.changeProgramId(active.map(ProgramService.ActiveProgram::programId).orElse(null));
        proposal.changeGymId(gymId);
        proposal.changePreviousProposalId(proposals.findFirstByOwnerIdAndStatus(ownerId, PlanProposal.OPEN).map(PlanProposal::getId).orElse(null));
        proposal.changeTriggerRule(clip(triggerRule, 200));
        proposal.changeRequestedKind("intensity".equals(requestedKind) || "rebuild".equals(requestedKind) ? requestedKind : null);
        if (feedback != null && !feedback.isBlank()) {
            String text = feedback.strip();
            proposal.changeFeedback(text.length() > PlanProposal.MAX_FEEDBACK ? text.substring(0, PlanProposal.MAX_FEEDBACK) : text);
        }
        proposal = proposals.saveAndFlush(proposal);
        changes.record(ownerId, ENTITY, proposal.getId(), SyncChangeKind.CREATED, proposal.getVersion());
        return new Started(proposal.getId(), proposal.getStatus(), proposal.getTrigger(), true);
    }

    /** Grundlage aus dem Programm für den Vorschlag {@code proposalId}; leer, wenn er nicht mehr erstellt wird. */
    @Transactional(readOnly = true)
    public Optional<ProposalContext> context(UUID ownerId, UUID proposalId) {
        Optional<PlanProposal> found = proposals.findByIdAndOwnerId(proposalId, ownerId).filter(p -> PlanProposal.GENERATING.equals(p.getStatus()));
        if (found.isEmpty()) {
            return Optional.empty();
        }
        PlanProposal proposal = found.get();
        Optional<ProgramService.ActiveProgram> active = programs.active(ownerId);
        List<ContextDay> days = new ArrayList<>();
        active.ifPresent(program ->
            program.days().forEach(day -> days.add(new ContextDay(day.id(), day.label(), day.weekday(), day.position(), day.planId(), plans.content(ownerId, day.planId()))))
        );
        LocalDate versionStart = active.map(ProgramService.ActiveProgram::validFrom).orElse(null);
        Instant versionStartedAt = versionStart == null ? null : versionStart.atStartOfDay(programs.zoneOf(ownerId, null)).toInstant();
        List<ManualChangeView> manual = new ArrayList<>();
        if (active.isPresent()) {
            java.util.Set<UUID> dayIds = new java.util.HashSet<>(days.stream().map(ContextDay::dayId).toList());
            for (ProgramManualChange change : manualChanges.findAllByOwnerIdOrderByChangedAtAscIdAsc(ownerId)) {
                if (change.getProgramDayId() != null && dayIds.contains(change.getProgramDayId())) {
                    manual.add(
                        new ManualChangeView(change.getProgramDayId(), change.getExerciseId(), change.getField(), change.getBeforeValue(), change.getAfterValue(), change.getChangedAt())
                    );
                }
            }
        }
        List<PreviousChange> previous = new ArrayList<>();
        List<PlanProposal> decided = proposals.findTop3ByOwnerIdAndStatusNotInOrderByStartedAtDescIdDesc(
            ownerId,
            List.of(PlanProposal.GENERATING, PlanProposal.FAILED, PlanProposal.SUPERSEDED, PlanProposal.OPEN)
        );
        if (!decided.isEmpty()) {
            Map<UUID, String> statuses = new java.util.HashMap<>();
            Map<UUID, String> goals = new java.util.HashMap<>();
            decided.forEach(p -> {
                statuses.put(p.getId(), p.getStatus());
                goals.put(p.getId(), goalOf(p.getBasis()));
            });
            for (ProposalChange change : proposalChanges.findAllByOwnerIdAndProposalIdIn(ownerId, statuses.keySet())) {
                previous.add(
                    new PreviousChange(
                        change.getProposalId(),
                        statuses.get(change.getProposalId()),
                        change.getKind(),
                        change.getDayIndex(),
                        change.getOldExerciseId(),
                        change.getNewExerciseId(),
                        change.getReason(),
                        change.getDecision(),
                        goals.get(change.getProposalId())
                    )
                );
            }
        }
        Integer planned = active.isPresent() ? days.size() : null;
        return Optional.of(
            new ProposalContext(
                proposal.getId(),
                proposal.getTrigger(),
                proposal.getGymId(),
                proposal.getFeedback(),
                active.map(ProgramService.ActiveProgram::programId).orElse(null),
                active.map(ProgramService.ActiveProgram::name).orElse(null),
                active.map(ProgramService.ActiveProgram::versionNumber).orElse(null),
                active.map(ProgramService.ActiveProgram::split).orElse(null),
                versionStart,
                versionStartedAt,
                planned,
                List.copyOf(days),
                List.copyOf(manual),
                List.copyOf(previous),
                proposal.getTriggerRule(),
                proposal.getRequestedKind(),
                active.map(ProgramService.ActiveProgram::revertedToNumber).orElse(null),
                active.filter(program -> program.revertedToNumber() != null).map(ProgramService.ActiveProgram::validFrom).orElse(null)
            )
        );
    }

    /**
     * Legt den fertigen Vorschlag ab: ein offener älterer wird „ersetzt“, dieser „offen“ für {@link ProgramRules#validityDays()} mit seinen
     * Änderungen. {@code false}, wenn er nicht mehr erstellt wird (z. B. nach einem Neustart abgebrochen).
     */
    @Transactional
    public boolean complete(UUID ownerId, UUID proposalId, Completed result) {
        Optional<PlanProposal> found = proposals.findByIdAndOwnerId(proposalId, ownerId).filter(p -> PlanProposal.GENERATING.equals(p.getStatus()));
        if (found.isEmpty()) {
            return false;
        }
        Instant now = clock.instant();
        Optional<PlanProposal> open = proposals.findFirstByOwnerIdAndStatus(ownerId, PlanProposal.OPEN);
        if (open.isPresent()) {
            PlanProposal older = open.get();
            older.changeStatus(PlanProposal.SUPERSEDED);
            older = proposals.saveAndFlush(older);
            changes.record(ownerId, ENTITY, older.getId(), SyncChangeKind.UPDATED, older.getVersion());
        }
        PlanProposal proposal = found.get();
        proposal.changeStatus(PlanProposal.OPEN);
        proposal.changeKind(result.kind());
        proposal.changeTriggerRule(result.triggerRule());
        proposal.changeExplanation(clip(result.explanation(), PlanProposal.MAX_EXPLANATION));
        proposal.changeProposedVersion(result.proposedVersion());
        proposal.changeBasis(result.basis());
        proposal.changeValidUntil(now.plus(Duration.ofDays(rules.current().validityDays())));
        proposal.changePreviousProposalId(open.map(PlanProposal::getId).orElse(proposal.getPreviousProposalId()));
        proposal.finish(now);
        proposal = proposals.saveAndFlush(proposal);
        changes.record(ownerId, ENTITY, proposal.getId(), SyncChangeKind.UPDATED, proposal.getVersion());
        int position = 0;
        for (ChangeDraft draft : result.changes()) {
            ProposalChange change = new ProposalChange(UUID.randomUUID(), ownerId, proposal.getId(), position++);
            change.changeKind(draft.kind());
            change.changeDay(draft.dayIndex(), clip(draft.dayLabel(), 60));
            change.changeSlotKey(clip(draft.slotKey(), 60));
            change.changeExercises(draft.oldExerciseId(), draft.newExerciseId());
            change.changeReason(draft.reason());
            change.changeExplanation(clip(draft.explanation(), 1000));
            change.changeFacts(json.writeValueAsString(draft.facts()));
            change = proposalChanges.saveAndFlush(change);
            changes.record(ownerId, CHANGE_ENTITY, change.getId(), SyncChangeKind.CREATED, change.getVersion());
        }
        return true;
    }

    /** Fehlschlag (Prüfregeln nach dem zweiten Versuch, Anbieter, Abbruch) mit festem Grund; Grundlage bleibt für die Betreuung. */
    @Transactional
    public void fail(UUID ownerId, UUID proposalId, String reason, String basis) {
        proposals
            .findByIdAndOwnerId(proposalId, ownerId)
            .filter(p -> PlanProposal.GENERATING.equals(p.getStatus()))
            .ifPresent(proposal -> {
                proposal.changeStatus(PlanProposal.FAILED);
                proposal.changeFailureReason(clip(reason, 60));
                if (basis != null) {
                    proposal.changeBasis(basis);
                }
                proposal.finish(clock.instant());
                PlanProposal saved = proposals.saveAndFlush(proposal);
                changes.record(ownerId, ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
                refund(ownerId, saved);
            });
    }

    /** FR-32: Ein fehlgeschlagener Vorschlag, den die Person angefordert hat, zählt nicht zur Grenze je Tag. */
    private void refund(UUID ownerId, PlanProposal proposal) {
        if (Trigger.of(proposal.getTrigger()).filter(Trigger::onDemand).isEmpty()) {
            return;
        }
        settings
            .findByIdAndOwnerId(ownerId, ownerId)
            .ifPresent(own -> {
                int before = own.getManualTriggers();
                own.refundManualTrigger(proposal.getStartedAt().atZone(programs.zoneOf(ownerId, null)).toLocalDate());
                if (own.getManualTriggers() != before) {
                    ProgramSettings saved = settings.saveAndFlush(own);
                    changes.record(ownerId, ProgramSettingsSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
                }
            });
    }

    // --- Ablauf und Erinnerung (FA-PROG-15, #109) ---

    /** Setzt abgelaufene offene Vorschläge auf „abgelaufen“ und meldet sie an die Änderungsfolge; liefert ihre Zahl. */
    @Transactional
    public int expireDue() {
        List<ProposalStore.Interrupted> expired = store.expire(clock.instant());
        expired.forEach(item -> changes.record(item.ownerId(), ENTITY, item.id(), SyncChangeKind.UPDATED, item.version()));
        return expired.size();
    }

    /**
     * Offene Vorschläge, die in höchstens {@link #REMINDER_BEFORE} ablaufen: genau einmal je Vorschlag (markiert in
     * derselben Transaktion). Liefert die Personen für die Erinnerung.
     *
     * <p>Nach einer Wiederherstellung (#125, TNFA-15) gilt ein Vorschlag, dessen Erinnerung schon vor dem Zeitpunkt der
     * Wiederherstellung fällig war, als erinnert: Ob sie hinausging, weiß die zurückgespielte Datenbank nicht.
     */
    @Transactional
    public List<UUID> claimReminders() {
        Instant now = clock.instant();
        restores.notificationCutoff().ifPresent(cutoff -> store.skipRemindersDueBefore(cutoff.plus(REMINDER_BEFORE), now));
        return store.claimReminders(now, now.plus(REMINDER_BEFORE)).stream().map(ProposalStore.Interrupted::ownerId).toList();
    }

    /** Laufender, sonst offener, sonst zuletzt begonnener Vorschlag. */
    @Transactional(readOnly = true)
    public Optional<ProposalView> current(UUID ownerId) {
        return proposals
            .findFirstByOwnerIdAndStatus(ownerId, PlanProposal.GENERATING)
            .or(() -> proposals.findFirstByOwnerIdAndStatus(ownerId, PlanProposal.OPEN))
            .or(() -> proposals.findFirstByOwnerIdOrderByStartedAtDescIdDesc(ownerId))
            .map(ProgramProposalService::view);
    }

    @Transactional(readOnly = true)
    public Optional<ProposalView> find(UUID ownerId, UUID proposalId) {
        return proposals.findByIdAndOwnerId(proposalId, ownerId).map(ProgramProposalService::view);
    }

    /** Änderungen eines Vorschlags (Tests, #108). */
    @Transactional(readOnly = true)
    public List<ChangeDraft> changes(UUID ownerId, UUID proposalId) {
        List<ChangeDraft> result = new ArrayList<>();
        for (ProposalChange change : proposalChanges.findAllByOwnerIdAndProposalIdOrderByPositionAsc(ownerId, proposalId)) {
            result.add(
                new ChangeDraft(
                    change.getKind(),
                    change.getDayIndex(),
                    change.getDayLabel(),
                    change.getSlotKey(),
                    change.getOldExerciseId(),
                    change.getNewExerciseId(),
                    change.getReason(),
                    change.getExplanation(),
                    List.of(json.readValue(change.getFacts(), String[].class))
                )
            );
        }
        return List.copyOf(result);
    }

    /** Vorgeschlagene Version und Momentaufnahme als JSON (Tests, #108). */
    @Transactional(readOnly = true)
    public Optional<String[]> documents(UUID ownerId, UUID proposalId) {
        return proposals.findByIdAndOwnerId(proposalId, ownerId).map(p -> new String[] { p.getProposedVersion(), p.getBasis() });
    }

    static ProposalView view(PlanProposal p) {
        return new ProposalView(p.getId(), p.getStatus(), p.getTrigger(), p.getKind(), p.getGymId(), p.getValidUntil(), p.getExplanation(), p.getFailureReason(), p.getStartedAt(), p.getFinishedAt());
    }

    /**
     * Nach dem Start: Vorschläge, die beim Herunterfahren noch erstellt wurden, laufen nirgends mehr (Warteschlange im
     * Speicher) und gelten als fehlgeschlagen; sonst sperrten sie neue Anforderungen.
     */
    @EventListener(ApplicationReadyEvent.class)
    @Transactional
    public void failInterrupted() {
        Instant now = clock.instant();
        List<ProposalStore.Interrupted> interrupted = store.failInterrupted(now.minus(INTERRUPTED_AFTER), now);
        interrupted.forEach(item -> changes.record(item.ownerId(), ENTITY, item.id(), SyncChangeKind.UPDATED, item.version()));
        if (!interrupted.isEmpty()) {
            LOG.warn("{} Planvorschläge nach Neustart als fehlgeschlagen markiert", interrupted.size());
        }
    }

    /** Hauptziel aus der Grundlage eines Vorschlags ({@code profile.goal}); leer, wenn es fehlt. */
    private String goalOf(String basis) {
        try {
            tools.jackson.databind.JsonNode goal = json.readTree(basis).at("/profile/goal");
            return goal.isMissingNode() || goal.isNull() ? null : goal.asString();
        } catch (RuntimeException e) {
            return null;
        }
    }

    private static String clip(String value, int max) {
        if (value == null || value.isBlank()) {
            return null;
        }
        String stripped = value.strip();
        return stripped.length() > max ? stripped.substring(0, max) : stripped;
    }
}
