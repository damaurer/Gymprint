package app.gymprint.ai.service;

import app.gymprint.ai.tool.ProgramSignals;
import app.gymprint.program.service.ProgramAutomationService;
import app.gymprint.program.service.ProgramProposalService;
import app.gymprint.program.service.ProgramRules;
import app.gymprint.program.service.ProgramRulesService;
import app.gymprint.web.rest.errors.GymprintException;
import app.gymprint.workout.service.WorkoutHistoryService;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

/**
 * Automatische Programmvorschläge (#109, docs/02 §3.7.9 „Auslöser“, FR-31, ADR 0082). Alles nur mit „Automatisch nach
 * Leistung“ und aktivem Programm; aus heißt keine automatischen Vorschläge jeder Art (FA-PROG-20).
 *
 * <ol>
 *   <li><b>Nacht</b> ({@link #night}): je Person einmal je Nacht in ihrem Zeitfenster, über das Fenster verteilt (Platz
 *       aus der ID), gesperrt über {@code night_run_on} (auch mit mehreren Instanzen höchstens ein Lauf). Erst die
 *       deterministischen Pflichten: Gym des Programms nicht mehr lesbar (Ende eines mitgenutzten Homegyms) oder Übungen
 *       dort nicht mehr ausführbar (wirksame Meldungen, eigene noch nicht bestätigte Meldung) ergeben ohne Modell einen
 *       Vorschlag „Gymänderung“ mit Ersatz. Sonst die Signale ({@link ProgramSignals}); ohne Signal kein Modellaufruf,
 *       Ausgang {@code no_signal}. Mit Signal entscheidet {@link ProgramDecider}; die Entscheidung steht mit Begründung
 *       in den Einstellungen, bei „ja“ startet ein Vorschlag „Leistungsdaten“ mit den Signalen als Regel.</li>
 *   <li><b>Vorgemerkte Ereignisse</b> ({@link #pending}): Profil- und Gymänderungen nach einer Ruhezeit und höchstens
 *       einmal je {@code eventSpacing} (Entprellung, ein Vorschlag für mehrere Änderungen).</li>
 * </ol>
 *
 * Schutzregeln: Leistungsdaten nie, solange ein Vorschlag offen oder in Erstellung ist; Ereignisse warten, solange einer
 * erstellt wird, und ersetzen einen offenen (FR-12, seine Grundlage stimmt nicht mehr). Kennzahlen
 * {@code gymprint.program.nightly.decisions} ({@code outcome}), {@code gymprint.program.nightly.model.calls} und
 * {@code gymprint.program.nightly.margin} (Minuten bis 7 Uhr Ortszeit), ohne Personen.
 */
@Service
public class ProgramAutomation {

    private static final Logger LOG = LoggerFactory.getLogger(ProgramAutomation.class);

    /** Abstand der letzten Plätze vom Ende des Zeitfensters; deckt einen Takt bis 15 Minuten ab (Standard 10). */
    static final Duration SLOT_MARGIN = Duration.ofMinutes(15);

    /** Bis dahin soll die Nacht entschieden sein (TNFA-11). */
    static final LocalTime MORNING = LocalTime.of(7, 0);

    /** Startet einen automatischen Vorschlag; Standard über {@link ProgramProposals#request} (Warteschlange). */
    public interface Starter {
        ProgramProposalService.Started start(
            UUID ownerId,
            ProgramProposalService.Trigger trigger,
            ProgramProposalService.GymRequest gym,
            String triggerRule,
            String requestedKind
        );

        @Component
        class Queued implements Starter {

            private final ProgramProposals proposals;

            Queued(ProgramProposals proposals) {
                this.proposals = proposals;
            }

            @Override
            public ProgramProposalService.Started start(
                UUID ownerId,
                ProgramProposalService.Trigger trigger,
                ProgramProposalService.GymRequest gym,
                String triggerRule,
                String requestedKind
            ) {
                return proposals.request(ownerId, trigger, gym, null, triggerRule, requestedKind);
            }
        }
    }

    /** Ergebnis eines Laufs für eine Person (Tests, Kennzahlen). */
    public enum Result {
        /** nicht dran, schon gelaufen, Schalter aus oder ohne Programm */
        SKIPPED,
        /** Vorschlag offen oder in Erstellung: nichts entschieden */
        BLOCKED,
        NO_SIGNAL,
        NO_PROPOSAL,
        PROPOSAL,
        /** Trainer nicht verfügbar o. ä.: in dieser Nacht keine Entscheidung */
        UNDECIDED,
    }

    private final ProgramAutomationService automation;
    private final WorkoutHistoryService history;
    private final ProgramDecider decider;
    private final Starter starter;
    private final ProgramAutomationProperties properties;
    private final ProgramRulesService rules;
    private final ObjectProvider<MeterRegistry> meters;
    private final Clock clock;

    ProgramAutomation(
        ProgramAutomationService automation,
        WorkoutHistoryService history,
        ProgramDecider decider,
        Starter starter,
        ProgramAutomationProperties properties,
        ProgramRulesService rules,
        ObjectProvider<MeterRegistry> meters,
        Clock clock
    ) {
        this.rules = rules;
        this.automation = automation;
        this.history = history;
        this.decider = decider;
        this.starter = starter;
        this.properties = properties;
        this.meters = meters;
        this.clock = clock;
        // Überwachung (#124, docs/03 B6 „Nächtliche Programmprüfung“): Zeitpunkt des letzten vollständigen Takts
        lastTick.set(clock.instant().getEpochSecond());
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            io.micrometer.core.instrument.Gauge.builder("gymprint.program.automation.last-tick", lastTick, java.util.concurrent.atomic.AtomicLong::get)
                .description("Ende des letzten vollständigen Takts der Programm-Aktualisierung (Unix-Zeit)")
                .baseUnit("seconds")
                .register(registry);
        }
    }

    private final java.util.concurrent.atomic.AtomicLong lastTick = new java.util.concurrent.atomic.AtomicLong();

    /** Ein Takt: vorgemerkte Ereignisse, dann alle Personen, deren Platz in der Nacht erreicht ist. */
    public void tick() {
        int events = 0;
        for (UUID owner : automation.pendingCandidates(properties.settle(), properties.eventSpacing(), properties.batchSize())) {
            if (safely(() -> pending(owner)) == Result.PROPOSAL) {
                events++;
            }
        }
        Instant now = clock.instant();
        // Datum in UTC plus ein Tag: in keiner Zeitzone ist die Nacht schon weiter
        LocalDate before = now.atZone(java.time.ZoneOffset.UTC).toLocalDate().plusDays(1);
        Map<Result, Integer> counts = new LinkedHashMap<>();
        // Regeln einmal je Takt (#110): Änderungen der Administration wirken ab dem nächsten Takt
        ProgramRules current = rules.current();
        // alle Kandidaten seitenweise: wessen Platz noch nicht erreicht ist, darf andere nicht verdrängen
        UUID after = null;
        List<UUID> page;
        do {
            page = automation.nightCandidates(before, after, properties.batchSize());
            for (UUID owner : page) {
                Result result = safely(() -> nightIfDue(owner, current));
                counts.merge(result, 1, Integer::sum);
            }
            after = page.isEmpty() ? after : page.getLast();
        } while (page.size() == properties.batchSize());
        counts.remove(Result.SKIPPED);
        if (events > 0 || !counts.isEmpty()) {
            LOG.info("Programm-Aktualisierung: {} aus Ereignissen, Nacht {}", events, counts);
        }
        lastTick.set(clock.instant().getEpochSecond());
    }

    private Result safely(java.util.function.Supplier<Result> step) {
        try {
            return step.get();
        } catch (RuntimeException e) {
            LOG.warn("Programm-Aktualisierung für eine Person fehlgeschlagen ({})", e.getClass().getSimpleName());
            return Result.UNDECIDED;
        }
    }

    /** Nachtlauf, wenn der Platz der Person im Zeitfenster erreicht ist und sie in dieser Nacht noch nicht dran war. */
    Result nightIfDue(UUID ownerId, ProgramRules current) {
        ZoneId zone = automation.zoneOf(ownerId);
        ZonedDateTime local = clock.instant().atZone(zone);
        if (!due(ownerId, local.toLocalTime(), current)) {
            return Result.SKIPPED;
        }
        return night(ownerId, local.toLocalDate());
    }

    /**
     * Platz im Zeitfenster aus der ID, damit die Läufe über die Nacht verteilt sind. Die Plätze enden
     * {@link #SLOT_MARGIN} vor dem Ende des Fensters (höchstens die Hälfte davon): Ein Platz kurz vor dem Ende läge sonst
     * zwischen zwei Takten und käme in dieser Nacht nie dran.
     */
    static boolean due(UUID ownerId, LocalTime time, ProgramRules current) {
        LocalTime start = current.nightStart();
        LocalTime end = current.nightEnd();
        if (!end.isAfter(start)) {
            return false;
        }
        long minutes = Duration.between(start, end).toMinutes();
        long slots = minutes - Math.min(SLOT_MARGIN.toMinutes(), minutes / 2);
        long offset = Math.floorMod(ownerId.hashCode(), Math.max(1, slots));
        LocalTime slot = start.plusMinutes(offset);
        return !time.isBefore(slot) && time.isBefore(end);
    }

    /** Der Nachtlauf einer Person für die Nacht {@code night} (Ortsdatum); höchstens einmal je Nacht. */
    public Result night(UUID ownerId, LocalDate night) {
        ProgramAutomationService.NightState state = automation.state(ownerId);
        if (!state.autoUpdate() || !state.hasProgram()) {
            return Result.SKIPPED;
        }
        if (!automation.claimNight(ownerId, night)) {
            return Result.SKIPPED;
        }
        if (state.generating()) {
            return count(Result.BLOCKED);
        }
        // Pflichten ohne Modell: Gym weg oder Übungen nicht mehr ausführbar (FA-GYM-16, Abnahmekriterium 9)
        boolean spaced = state.lastEventProposalAt() == null || !state.lastEventProposalAt().isAfter(clock.instant().minus(properties.eventSpacing()));
        boolean mandatory = !state.gymReadable() || !state.unavailable().isEmpty();
        // Geräte nur mit neuer Meldung: Hat die Person den Ersatz schon abgelehnt oder ablaufen lassen, kommt er nicht
        // jede Nacht wieder (FA-PROG-14). Ein offener Vorschlag deckt die Pflicht ab, außer es ist seitdem etwas
        // Neues gemeldet worden; ein nicht mehr lesbares Gym ersetzt der Vorschlag durch das feste Gym (FR-23).
        boolean due = !state.gymReadable() || state.pendingEquipmentAt() != null;
        if (mandatory && spaced && due) {
            boolean gone = !state.gymReadable();
            String rule = gone ? "homegym_ended" : "equipment_unavailable";
            // Ersatz für ausgefallene Geräte im selben Gym; nur wenn das Gym weg ist, gilt das feste Gym
            ProgramProposalService.GymRequest gym = gone || state.gymId() == null ? ProgramProposalService.GymRequest.DEFAULT : new ProgramProposalService.GymRequest(state.gymId(), false);
            if (start(ownerId, ProgramProposalService.Trigger.GYM_CHANGE, gym, rule, "rebuild", true)) {
                automation.decide(ownerId, ProgramAutomationService.PROPOSAL, List.of(rule), null);
                return count(Result.PROPOSAL);
            }
            return count(Result.UNDECIDED);
        }
        if (state.pendingEquipmentAt() != null && !mandatory) {
            // gemeldet, aber im Programm ist alles ausführbar: nichts zu tun
            automation.clearPending(ownerId);
        }
        if (state.open()) {
            return count(Result.BLOCKED);
        }
        Instant now = clock.instant();
        List<WorkoutHistoryService.ProgramHistorySession> sessions = state.versionStartedAt() == null ? List.of() : history.since(ownerId, state.versionStartedAt());
        Map<UUID, Integer> targets = new LinkedHashMap<>();
        state.days().forEach(day -> day.targetReps().forEach(targets::putIfAbsent));
        // Schwellen und Schalter aus der Administration (#110): wirksam ab diesem Lauf
        List<ProgramSignals.Signal> signals = ProgramSignals.compute(
            new ProgramSignals.Input(targets, state.plannedPerWeek(), state.versionStartedAt(), state.moves(), state.acceptance().rate(), state.rejectionReasons(), sessions),
            now,
            ProgramSignals.Thresholds.of(rules.current())
        );
        List<String> keys = ProgramSignals.keys(signals);
        if (!ProgramSignals.anyTrigger(signals)) {
            automation.decide(ownerId, ProgramAutomationService.NO_SIGNAL, keys, null);
            margin(state.zone());
            return count(Result.NO_SIGNAL);
        }
        modelCall();
        Optional<ProgramSignals.Decision> decision = decider.decide(ownerId, signals, state.rejectionReasons());
        if (decision.isEmpty()) {
            return count(Result.UNDECIDED);
        }
        ProgramSignals.Decision d = decision.get();
        margin(state.zone());
        if (!d.propose()) {
            automation.decide(ownerId, ProgramAutomationService.NONE, keys, d.reason());
            return count(Result.NO_PROPOSAL);
        }
        List<String> rule = new ArrayList<>(keys);
        rule.remove(ProgramSignals.LOW_ACCEPTANCE);
        if (!start(ownerId, ProgramProposalService.Trigger.PERFORMANCE, ProgramProposalService.GymRequest.DEFAULT, String.join(",", rule), d.kind(), false)) {
            return count(Result.UNDECIDED);
        }
        automation.decide(ownerId, ProgramAutomationService.PROPOSAL, keys, d.reason());
        return count(Result.PROPOSAL);
    }

    /** Vorgemerkte Profil- oder Gymänderung; Gym hat Vorrang (neues Gym nach FR-23). */
    public Result pending(UUID ownerId) {
        ProgramAutomationService.NightState state = automation.state(ownerId);
        if (!state.autoUpdate() || !state.hasProgram()) {
            automation.clearPending(ownerId);
            return Result.SKIPPED;
        }
        if (state.generating()) {
            return Result.BLOCKED;
        }
        Instant settled = clock.instant().minus(properties.settle());
        boolean gym = state.pendingGymAt() != null && !state.pendingGymAt().isAfter(settled);
        boolean profile = state.pendingProfileAt() != null && !state.pendingProfileAt().isAfter(settled);
        if (!gym && !profile) {
            return Result.SKIPPED;
        }
        if (state.lastEventProposalAt() != null && state.lastEventProposalAt().isAfter(clock.instant().minus(properties.eventSpacing()))) {
            return Result.SKIPPED;
        }
        ProgramProposalService.Trigger trigger = gym ? ProgramProposalService.Trigger.GYM_CHANGE : ProgramProposalService.Trigger.PROFILE_CHANGE;
        String rule = gym ? "gym_changed" : "profile_changed";
        return start(ownerId, trigger, ProgramProposalService.GymRequest.DEFAULT, rule, null, true) ? Result.PROPOSAL : Result.UNDECIDED;
    }

    private boolean start(UUID ownerId, ProgramProposalService.Trigger trigger, ProgramProposalService.GymRequest gym, String rule, String kind, boolean event) {
        try {
            ProgramProposalService.Started started = starter.start(ownerId, trigger, gym, rule, kind);
            if (!started.created()) {
                return false;
            }
        } catch (AiUnavailableException e) {
            return false;
        } catch (GymprintException e) {
            LOG.info("Automatischer Programmvorschlag nicht begonnen ({})", e.getErrorKey());
            return false;
        }
        automation.started(ownerId, event);
        return true;
    }

    private Result count(Result result) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Counter.builder("gymprint.program.nightly.decisions").description("Nächtliche Entscheidungen zur Programm-Aktualisierung").tag("outcome", result.name().toLowerCase(java.util.Locale.ROOT)).register(registry).increment();
        }
        return result;
    }

    private void modelCall() {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry != null) {
            Counter.builder("gymprint.program.nightly.model.calls").description("Modellaufrufe der nächtlichen Entscheidung").register(registry).increment();
        }
    }

    /** Minuten bis 7 Uhr Ortszeit beim Ende der Entscheidung (negativ = zu spät, TNFA-11). */
    private void margin(ZoneId zone) {
        MeterRegistry registry = meters.getIfAvailable();
        if (registry == null) {
            return;
        }
        ZonedDateTime local = clock.instant().atZone(zone);
        long minutes = Duration.between(local.toLocalTime(), MORNING).toMinutes();
        DistributionSummary.builder("gymprint.program.nightly.margin").description("Minuten bis 7 Uhr Ortszeit nach der Entscheidung").baseUnit("minutes").register(registry).record(minutes);
        if (minutes < 0 && local.toLocalTime().isBefore(LocalTime.NOON)) {
            // Nach 7 Uhr entschieden (TNFA-11, Alarm „unerledigte Läufe nach 7 Uhr“, #124)
            Counter.builder("gymprint.program.nightly.late").description("Nächtliche Entscheidungen nach 7 Uhr Ortszeit").register(registry).increment();
        }
    }
}
