package app.gymprint.program.service;

import app.gymprint.gym.event.GymExecutabilityChanged;
import app.gymprint.gym.service.EquipmentReported;
import app.gymprint.gym.service.GymExecutability;
import app.gymprint.gym.service.GymPreferenceChanged;
import app.gymprint.gym.service.GymReferences;
import app.gymprint.plan.service.PlanExerciseData;
import app.gymprint.plan.service.PlanReferences;
import app.gymprint.plan.service.SetTemplateData;
import app.gymprint.profile.service.ProfileChanged;
import app.gymprint.program.domain.PlanProposal;
import app.gymprint.program.domain.ProgramManualChange;
import app.gymprint.program.domain.ProgramSettings;
import app.gymprint.program.domain.ProposalChange;
import app.gymprint.program.domain.ScheduleOverride;
import app.gymprint.program.repository.PlanProposalRepository;
import app.gymprint.program.repository.ProgramManualChangeRepository;
import app.gymprint.program.repository.ProgramSettingsRepository;
import app.gymprint.program.repository.ProposalChangeRepository;
import app.gymprint.program.repository.ProposalStore;
import app.gymprint.program.repository.ScheduleOverrideRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Zustand der automatischen Programmvorschläge (#109, docs/02 §3.7.9 „Auslöser“, ADR 0082). Das Modul {@code ai}
 * entscheidet und fordert an; hier liegen die Daten dafür:
 *
 * <ul>
 *   <li>vorgemerkte Auslöser aus Ereignissen: wesentliche Profiländerung ({@link ProfileChanged}), Wechsel des festen
 *       Gyms oder Anbieters ({@link GymPreferenceChanged}), weggefallene Übungen im Gym des Programms
 *       ({@link GymExecutabilityChanged}, wirksame Meldungen) und eigene, noch nicht bestätigte Meldungen
 *       ({@link EquipmentReported}, nur für die meldende Person). Nur mit „Automatisch nach Leistung“ und aktivem
 *       Programm;</li>
 *   <li>{@link NightState}: was die nächtliche Auswertung über Programm, Gym, Verschiebungen, Akzeptanz (FR-18) und
 *       offene Vorschläge braucht;</li>
 *   <li>die Entscheidung mit Ausgang, Signalen und Begründung in {@link ProgramSettings} (FR-31) und die Sperre
 *       „ein Lauf je Person und Nacht“, die auch mit mehreren Instanzen hält.</li>
 * </ul>
 */
@Service
public class ProgramAutomationService {

    /** Verschiebungen im Wochenplan zählen über so viele Tage (FA-DAY-07). */
    static final int MOVES_DAYS = 28;

    /** Akzeptanz über die letzten so vielen entschiedenen oder abgelaufenen Vorschläge (FR-18). */
    static final int ACCEPTANCE_PROPOSALS = 3;

    /** Ausgänge der nächtlichen Entscheidung. */
    public static final String PROPOSAL = "proposal";
    public static final String NONE = "none";
    public static final String NO_SIGNAL = "no_signal";

    /** Akzeptanz: angenommene durch vorgeschlagene Änderungen der letzten drei Vorschläge (FR-18). */
    public record Acceptance(int proposed, int accepted) {
        public static final Acceptance NONE = new Acceptance(0, 0);

        /** Quote 0 … 1; leer ohne vorgeschlagene Änderungen. */
        public Optional<Double> rate() {
            return proposed == 0 ? Optional.empty() : Optional.of((double) accepted / proposed);
        }

        /** Unter 50 %: weniger Änderungen und zurückhaltendere Entscheidung (FA-PROG-14). */
        public boolean low() {
            return rate().map(r -> r < 0.5).orElse(false);
        }
    }

    /** Ein Tag des aktiven Programms: Zielwiederholungen je Übung (erste Satzvorlage). */
    public record TargetDay(UUID programDayId, Map<UUID, Integer> targetReps) {}

    /**
     * Was die nächtliche Auswertung über die Person weiß. {@code versionStartedAt}: Beginn der aktiven Version (Zeit
     * seit der letzten angenommenen Änderung); {@code gymId} Gym des Programms, {@code gymReadable} ob die Person es
     * noch sieht (Ende eines mitgenutzten Homegyms); {@code unavailable} Übungen des Programms, die dort für die Person
     * nicht ausführbar sind; {@code rejectionReasons} Gründe der letzten Ablehnungen (feste Liste, ohne Freitext).
     */
    public record NightState(
        UUID ownerId,
        boolean autoUpdate,
        boolean hasProgram,
        boolean generating,
        boolean open,
        ZoneId zone,
        Instant versionStartedAt,
        int plannedPerWeek,
        List<TargetDay> days,
        UUID gymId,
        boolean gymReadable,
        Set<UUID> unavailable,
        int moves,
        Acceptance acceptance,
        List<String> rejectionReasons,
        Instant pendingProfileAt,
        Instant pendingGymAt,
        Instant pendingEquipmentAt,
        Instant lastEventProposalAt
    ) {}

    private final ProgramSettingsRepository settings;
    private final PlanProposalRepository proposals;
    private final ProposalChangeRepository proposalChanges;
    private final ScheduleOverrideRepository overrides;
    private final ProgramManualChangeRepository manualChanges;
    private final ProposalStore store;
    private final ProgramService programs;
    private final PlanReferences plans;
    private final GymReferences gyms;
    private final GymExecutability executability;
    private final SyncChangeRecorder changes;
    private final JsonMapper json;
    private final Clock clock;

    ProgramAutomationService(
        ProgramSettingsRepository settings,
        PlanProposalRepository proposals,
        ProposalChangeRepository proposalChanges,
        ScheduleOverrideRepository overrides,
        ProgramManualChangeRepository manualChanges,
        ProposalStore store,
        ProgramService programs,
        PlanReferences plans,
        GymReferences gyms,
        GymExecutability executability,
        SyncChangeRecorder changes,
        JsonMapper json,
        Clock clock
    ) {
        this.settings = settings;
        this.proposals = proposals;
        this.proposalChanges = proposalChanges;
        this.overrides = overrides;
        this.manualChanges = manualChanges;
        this.store = store;
        this.programs = programs;
        this.plans = plans;
        this.gyms = gyms;
        this.executability = executability;
        this.changes = changes;
        this.json = json;
        this.clock = clock;
    }

    // --- Auswahl der Personen -----------------------------------------------------------------------------------------

    /**
     * Personen für den Nachtlauf (Schalter an, aktives Programm), deren letzter Lauf vor {@code before} war; seitenweise
     * nach ID ab {@code after} (ausschließlich, {@code null} = erste Seite).
     */
    @Transactional(readOnly = true)
    public List<UUID> nightCandidates(LocalDate before, UUID after, int limit) {
        return store.nightCandidates(before, after, limit);
    }

    /** Sperre je Person und Nacht (eigene Transaktion des Aufrufers oder diese). */
    @Transactional
    public boolean claimNight(UUID ownerId, LocalDate night) {
        return store.claimNight(ownerId, night);
    }

    /** Personen mit vorgemerkter Profil- oder Gymänderung, die nach Ruhezeit und Entprellung dran sind. */
    @Transactional(readOnly = true)
    public List<UUID> pendingCandidates(Duration settle, Duration spacing, int limit) {
        Instant now = clock.instant();
        return store.pendingCandidates(now.minus(settle), now.minus(spacing), limit);
    }

    public ZoneId zoneOf(UUID ownerId) {
        return programs.zoneOf(ownerId, null);
    }

    // --- Zustand ------------------------------------------------------------------------------------------------------

    @Transactional(readOnly = true)
    public NightState state(UUID ownerId) {
        ProgramSettings own = settings.findByIdAndOwnerId(ownerId, ownerId).orElse(null);
        ZoneId zone = programs.zoneOf(ownerId, null);
        Optional<ProgramService.ActiveProgram> active = programs.active(ownerId);
        boolean generating = proposals.findFirstByOwnerIdAndStatus(ownerId, PlanProposal.GENERATING).isPresent();
        boolean open = proposals.findFirstByOwnerIdAndStatus(ownerId, PlanProposal.OPEN).filter(p -> p.getValidUntil() == null || p.getValidUntil().isAfter(clock.instant())).isPresent();
        List<TargetDay> days = new ArrayList<>();
        Set<UUID> exercises = new LinkedHashSet<>();
        active.ifPresent(program ->
            program
                .days()
                .forEach(day -> {
                    Map<UUID, Integer> targets = new LinkedHashMap<>();
                    for (PlanExerciseData exercise : plans.content(ownerId, day.planId()).map(PlanReferences.PlanContent::exercises).orElse(List.of())) {
                        SetTemplateData first = exercise.sets().isEmpty() ? null : exercise.sets().getFirst();
                        targets.put(exercise.exerciseId(), first == null ? null : first.reps());
                        exercises.add(exercise.exerciseId());
                    }
                    days.add(new TargetDay(day.id(), java.util.Collections.unmodifiableMap(targets)));
                })
        );
        UUID gymId = own == null ? null : own.getGymId();
        boolean readable = gymId == null || gyms.target(ownerId, gymId).isPresent();
        Set<UUID> unavailable = new LinkedHashSet<>();
        if (gymId != null && readable && !exercises.isEmpty()) {
            try {
                Set<UUID> executable = new HashSet<>();
                executability.executable(ownerId, gymId).exercises().forEach(item -> executable.add(item.exerciseId()));
                exercises.stream().filter(id -> !executable.contains(id)).forEach(unavailable::add);
            } catch (NotFoundException e) {
                readable = false;
            }
        }
        LocalDate today = clock.instant().atZone(zone).toLocalDate();
        int moves = 0;
        if (active.isPresent()) {
            LocalDate from = today.minusDays(MOVES_DAYS);
            Set<UUID> dayIds = new HashSet<>(active.get().days().stream().map(ProgramService.DayView::id).toList());
            for (ScheduleOverride override : overrides.findAllByOwnerIdAndWeekStartGreaterThanEqual(ownerId, from.minusDays(6))) {
                if (!"skipped".equals(override.getKind()) && dayIds.contains(override.getProgramDayId())) {
                    moves++;
                }
            }
            Instant since = from.atStartOfDay(zone).toInstant();
            for (ProgramManualChange change : manualChanges.findAllByOwnerIdOrderByChangedAtAscIdAsc(ownerId)) {
                if (ManualChanges.WEEKDAY.equals(change.getField()) && change.getChangedAt() != null && !change.getChangedAt().isBefore(since) && dayIds.contains(change.getProgramDayId())) {
                    moves++;
                }
            }
        }
        Instant versionStartedAt = active.map(p -> p.validFrom().atStartOfDay(zone).toInstant()).orElse(null);
        List<PlanProposal> decided = proposals.findTop3ByOwnerIdAndStatusNotInOrderByStartedAtDescIdDesc(
            ownerId,
            List.of(PlanProposal.GENERATING, PlanProposal.FAILED, PlanProposal.SUPERSEDED, PlanProposal.OPEN)
        );
        return new NightState(
            ownerId,
            own != null && own.isAutoUpdate(),
            active.isPresent() && !days.isEmpty(),
            generating,
            open,
            zone,
            versionStartedAt,
            days.size(),
            List.copyOf(days),
            gymId,
            readable,
            java.util.Collections.unmodifiableSet(unavailable),
            moves,
            acceptance(ownerId, decided),
            rejectionReasons(decided),
            own == null ? null : own.getPendingProfileAt(),
            own == null ? null : own.getPendingGymAt(),
            own == null ? null : own.getPendingEquipmentAt(),
            own == null ? null : own.getLastEventProposalAt()
        );
    }

    /** FR-18 über die letzten drei Vorschläge mit Entscheidung oder Ablauf; Tage eines neuen Programms zählen mit. */
    private Acceptance acceptance(UUID ownerId, List<PlanProposal> decided) {
        if (decided.isEmpty()) {
            return Acceptance.NONE;
        }
        Set<UUID> ids = new HashSet<>(decided.stream().limit(ACCEPTANCE_PROPOSALS).map(PlanProposal::getId).toList());
        int proposed = 0;
        int accepted = 0;
        for (ProposalChange change : proposalChanges.findAllByOwnerIdAndProposalIdIn(ownerId, ids)) {
            proposed++;
            if (ProposalChange.DECISION_ACCEPTED.equals(change.getDecision())) {
                accepted++;
            }
        }
        return new Acceptance(proposed, accepted);
    }

    /** Gründe der Ablehnungen (feste Liste aus #108), ohne den Freitext der Person. */
    private List<String> rejectionReasons(List<PlanProposal> decided) {
        Set<String> reasons = new LinkedHashSet<>();
        for (PlanProposal proposal : decided) {
            if (!PlanProposal.REJECTED.equals(proposal.getStatus()) || proposal.getRejectionReason() == null) {
                continue;
            }
            try {
                JsonNode node = json.readTree(proposal.getRejectionReason()).path("reasons");
                node.forEach(reason -> reasons.add(reason.asString()));
            } catch (RuntimeException e) {
                // unlesbarer Eintrag: ohne Gründe weiter
            }
        }
        return List.copyOf(reasons);
    }

    // --- Ergebnis -----------------------------------------------------------------------------------------------------

    /** Hält die nächtliche Entscheidung fest (FR-31) und meldet sie an die Geräte („letzter Anlass“). */
    @Transactional
    public void decide(UUID ownerId, String outcome, List<String> signals, String reason) {
        ProgramSettings own = settingsOf(ownerId);
        own.decide(outcome, String.join(",", signals), clip(reason, 500), clock.instant());
        save(ownerId, own);
    }

    /** Ein automatischer Vorschlag ist angestoßen; {@code event} = aus vorgemerkten Auslösern. */
    @Transactional
    public void started(UUID ownerId, boolean event) {
        ProgramSettings own = settingsOf(ownerId);
        own.automaticProposal(clock.instant(), event);
        save(ownerId, own);
    }

    /** Vorgemerkte Auslöser verwerfen (nichts mehr zu tun, z. B. Gerät wieder da). */
    @Transactional
    public void clearPending(UUID ownerId) {
        settings
            .findByIdAndOwnerId(ownerId, ownerId)
            .ifPresent(own -> {
                own.clearPending();
                save(ownerId, own);
            });
    }

    // --- Ereignisse ---------------------------------------------------------------------------------------------------

    @EventListener
    @Transactional
    public void on(ProfileChanged event) {
        mark(event.ownerId(), own -> own.markProfileChanged(clock.instant()));
    }

    @EventListener
    @Transactional
    public void on(GymPreferenceChanged event) {
        mark(event.ownerId(), own -> own.markGymChanged(clock.instant()));
    }

    /** Eigene, noch nicht wirksame Meldung: gilt nur für die meldende Person, also nur für sie vormerken. */
    @EventListener
    @Transactional
    public void on(EquipmentReported event) {
        settings
            .findByIdAndOwnerId(event.reporterId(), event.reporterId())
            .filter(own -> event.gymId().equals(own.getGymId()))
            .ifPresent(own -> mark(event.reporterId(), o -> o.markEquipmentChanged(clock.instant())));
    }

    /** Wirksame Änderung des Bestands: alle mit diesem Gym im Programm vormerken, verarbeitet in deren Nacht. */
    @EventListener
    @Transactional
    public void on(GymExecutabilityChanged event) {
        if (event.removed().isEmpty()) {
            return;
        }
        for (UUID owner : store.ownersWithProgramGym(event.gymId())) {
            mark(owner, own -> own.markEquipmentChanged(clock.instant()));
        }
    }

    /** Nur mit Schalter an und aktivem Programm; sonst passiert nichts (FA-PROG-20). */
    private void mark(UUID ownerId, java.util.function.Consumer<ProgramSettings> change) {
        Optional<ProgramSettings> found = settings.findByIdAndOwnerId(ownerId, ownerId);
        if (found.isEmpty() || !found.get().isAutoUpdate() || programs.active(ownerId).isEmpty()) {
            return;
        }
        ProgramSettings own = found.get();
        change.accept(own);
        save(ownerId, own);
    }

    private ProgramSettings settingsOf(UUID ownerId) {
        return settings.findByIdAndOwnerId(ownerId, ownerId).orElseGet(() -> new ProgramSettings(ownerId));
    }

    private void save(UUID ownerId, ProgramSettings own) {
        boolean created = own.isNew();
        ProgramSettings saved = settings.saveAndFlush(own);
        changes.record(ownerId, ProgramSettingsSyncHandler.ENTITY, saved.getId(), created ? SyncChangeKind.CREATED : SyncChangeKind.UPDATED, saved.getVersion());
    }

    private static String clip(String value, int max) {
        if (value == null || value.isBlank()) {
            return null;
        }
        String stripped = value.strip();
        return stripped.length() > max ? stripped.substring(0, max) : stripped;
    }
}
