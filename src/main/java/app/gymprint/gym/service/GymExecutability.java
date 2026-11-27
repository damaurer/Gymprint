package app.gymprint.gym.service;

import app.gymprint.event.DomainEvents;
import app.gymprint.exercise.service.ExerciseFactsDto;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.gym.event.GymExecutabilityChanged;
import app.gymprint.gym.repository.EquipmentStore;
import app.gymprint.gym.repository.ExecutabilityStore;
import app.gymprint.gym.repository.GymStore;
import app.gymprint.gym.service.ExecutabilityRules.Candidate;
import app.gymprint.gym.service.ExecutabilityRules.EquipmentRef;
import app.gymprint.gym.service.ExecutabilityRules.Executable;
import app.gymprint.gym.service.ExecutabilityRules.ExerciseRef;
import app.gymprint.gym.service.ExecutabilityRules.OverrideRef;
import app.gymprint.web.rest.errors.NotFoundException;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.text.Collator;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeSet;
import java.util.UUID;
import java.util.stream.Collectors;
import net.javacrumbs.shedlock.spring.annotation.SchedulerLock;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

/**
 * Ausführbare Übungen je Gym (#85, FR-11, FA-GYM-05, docs/02 §3.7.10, ADR 0058).
 *
 * <ul>
 *   <li><b>Vormerken:</b> Jede Änderung an Bestand, Status, Zuordnung oder Anpassungen ruft {@link #markDue} in ihrer
 *       Transaktion auf; das Gym wird nach {@code debounce} fällig, mehrere Änderungen ergeben eine Berechnung.
 *   <li><b>Berechnen:</b> {@link #recalculate} sperrt den Stand des Gyms, rechnet mit {@link ExecutabilityRules} und
 *       schreibt nur die Unterschiede. Hat sich etwas geändert und war das Gym schon berechnet, folgt genau ein
 *       {@link GymExecutabilityChanged} über die Outbox.
 *   <li><b>Hintergrundlauf:</b> fällige Gyms, noch nie berechnete und nach einer Änderung der Übungsbibliothek alle
 *       (Bibliotheksversion je Gym) in Stapeln.
 *   <li><b>Lesen:</b> Ist ein Gym fällig, wird es vor dem Lesen berechnet. Für die lesende Person fallen Geräte aus ihren
 *       offenen Meldungen weg (FA-GYM-13).
 * </ul>
 *
 * Protokoll und Metriken nur mit Zahlen, nie mit Gym- oder Übungsinhalten (TNFA-05).
 */
@Service
public class GymExecutability {

    private static final Logger LOG = LoggerFactory.getLogger(GymExecutability.class);

    /** Höchstzahl Übungen einer Planprüfung und Ersatzvorschläge je Übung. */
    public static final int PLAN_CHECK_LIMIT = 100;
    public static final int REPLACEMENTS = 3;

    private final ExecutabilityStore store;
    private final EquipmentStore equipment;
    private final GymStore gyms;
    private final GymAccessPolicy policy;
    private final ExerciseLibraryService library;
    private final DomainEvents events;
    private final ExecutabilityProperties properties;
    private final Clock clock;
    private final TransactionTemplate own;
    private final Timer duration;
    private final Counter changed;

    public GymExecutability(
        ExecutabilityStore store,
        EquipmentStore equipment,
        GymStore gyms,
        GymAccessPolicy policy,
        ExerciseLibraryService library,
        DomainEvents events,
        ExecutabilityProperties properties,
        Clock clock,
        PlatformTransactionManager transactions,
        MeterRegistry meters
    ) {
        this.store = store;
        this.equipment = equipment;
        this.gyms = gyms;
        this.policy = policy;
        this.library = library;
        this.events = events;
        this.properties = properties;
        this.clock = clock;
        this.own = new TransactionTemplate(transactions);
        this.own.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        this.duration = Timer.builder("gymprint.gym.executability.recalculation")
            .description("Dauer einer Neuberechnung der ausführbaren Übungen eines Gyms")
            .register(meters);
        this.changed = Counter.builder("gymprint.gym.executability.changed")
            .description("Neuberechnungen, nach denen sich die ausführbaren Übungen geändert haben")
            .register(meters);
    }

    /** Ausführbare Übung für eine Person; leere Geräteliste mit {@code anywhere} = ohne Gerät. */
    public record ExecutableDto(UUID exerciseId, List<UUID> equipmentIds, boolean anywhere) {}

    public record ExecutableListDto(UUID gymId, Instant computedAt, List<ExecutableDto> exercises) {}

    public record ReplacementDto(UUID exerciseId, List<UUID> equipmentIds) {}

    public record PlanCheckItemDto(UUID exerciseId, boolean executable, List<UUID> equipmentIds, List<ReplacementDto> replacements) {}

    public record PlanCheckDto(UUID gymId, List<PlanCheckItemDto> items) {}

    /** Merkt Gyms zur Neuberechnung vor, in der Transaktion der Änderung (rollt sie zurück, bleibt nichts). */
    @Transactional(propagation = Propagation.MANDATORY)
    public void markDue(Collection<UUID> gymIds) {
        store.markDue(gymIds, clock.instant().plus(properties.debounce()));
    }

    /**
     * Rechnet ein Gym neu, in eigener Transaktion. Ohne {@code force} nur, wenn es fällig, noch nie berechnet oder mit
     * einer älteren Bibliotheksversion berechnet ist. Liefert {@code true}, wenn sich das Ergebnis geändert hat.
     */
    public boolean recalculate(UUID gymId, boolean force) {
        return Boolean.TRUE.equals(own.execute(status -> recalculateInTransaction(gymId, force)));
    }

    private boolean recalculateInTransaction(UUID gymId, boolean force) {
        long revision = library.revision();
        ExecutabilityStore.State state = store.lock(gymId).orElse(null);
        if (state == null) {
            return false;
        }
        if (!force && state.computedAt() != null && state.dueAt() == null && Objects.equals(state.libraryRevision(), revision)) {
            return false;
        }
        long start = System.nanoTime();
        Instant now = clock.instant();
        List<Executable> next = compute(gymId);
        Map<String, Executable> before = store.executable(gymId).stream().collect(Collectors.toMap(Executable::exerciseId, item -> item));
        Map<String, Executable> after = next.stream().collect(Collectors.toMap(Executable::exerciseId, item -> item));
        List<String> removed = before.keySet().stream().filter(id -> !after.containsKey(id)).sorted().toList();
        List<String> added = after.keySet().stream().filter(id -> !before.containsKey(id)).sorted().toList();
        List<Executable> upserts = next.stream().filter(item -> !item.equals(before.get(item.exerciseId()))).toList();
        store.replace(gymId, removed, upserts, now);
        store.finish(gymId, now, revision);
        boolean different = !removed.isEmpty() || !added.isEmpty();
        if (different && state.computedAt() != null) {
            events.publish(new GymExecutabilityChanged(gymId, uuids(added), uuids(removed)));
            changed.increment();
        }
        duration.record(System.nanoTime() - start, java.util.concurrent.TimeUnit.NANOSECONDS);
        return different;
    }

    /** Das Ergebnis nach FR-11 aus dem aktuellen Stand des Gyms. */
    private List<Executable> compute(UUID gymId) {
        List<EquipmentRef> items = equipment(gymId);
        List<ExecutabilityStore.OverrideRow> overrides = store.overrides(List.of(gymId));
        Set<UUID> referenced = new TreeSet<>();
        items.forEach(item -> item.exerciseIds().forEach(id -> referenced.add(UUID.fromString(id))));
        overrides.forEach(item -> referenced.add(item.exerciseId()));
        List<ExerciseRef> exercises = library.listedFacts(referenced, true).stream().map(facts -> new ExerciseRef(facts.id().toString(), facts.equipment())).toList();
        return ExecutabilityRules.compute(
            exercises,
            items,
            overrides.stream().map(row -> new OverrideRef(row.exerciseId().toString(), row.kind(), row.equipmentId() == null ? null : row.equipmentId().toString())).toList()
        );
    }

    private List<EquipmentRef> equipment(UUID gymId) {
        return store.equipment(gymId);
    }

    /**
     * Hintergrundlauf: rechnet fällige Gyms, noch nie berechnete und solche mit älterer Bibliotheksversion in Stapeln.
     * Ein Fehler bei einem Gym hält die anderen nicht auf; es bleibt fällig.
     */
    @Scheduled(cron = "${gymprint.gym.executability.cron}", zone = "UTC")
    @SchedulerLock(name = "gym-executability", lockAtMostFor = "PT10M")
    void recalculateDueJob() {
        recalculateDue();
    }

    /** Wie der Hintergrundlauf, ohne Sperre (Tests); Zahl der berechneten Gyms. */
    public int recalculateDue() {
        int done = 0;
        Set<UUID> failed = new LinkedHashSet<>();
        for (int round = 0; round < 1000; round++) {
            List<UUID> due = store.due(clock.instant(), library.revision(), properties.batchSize()).stream().filter(id -> !failed.contains(id)).toList();
            if (due.isEmpty()) {
                break;
            }
            for (UUID gymId : due) {
                try {
                    recalculate(gymId, false);
                    done++;
                } catch (RuntimeException e) {
                    failed.add(gymId);
                    LOG.warn("Neuberechnung der ausführbaren Übungen gescheitert ({})", e.getClass().getSimpleName());
                }
            }
            if (failed.size() >= due.size() && done == 0) {
                break;
            }
        }
        if (done > 0) {
            LOG.debug("Ausführbare Übungen neu berechnet: {} Gyms", done);
        }
        return done;
    }

    /**
     * Ausführbare Übungen eines lesbaren Gyms für die Person (nicht lesbar: 404). Ein fälliges Gym wird vorher berechnet.
     */
    public ExecutableListDto executable(UUID viewer, UUID gymId) {
        gyms.find(policy.visibleTo(viewer), gymId).orElseThrow(NotFoundException::new);
        fresh(gymId);
        List<Executable> stored = store.executable(gymId);
        Set<UUID> devices = new TreeSet<>();
        stored.forEach(item -> item.equipmentIds().forEach(id -> devices.add(UUID.fromString(id))));
        Map<String, String> own = new HashMap<>();
        equipment.openReports(viewer, devices).forEach((id, status) -> own.put(id.toString(), status));
        List<ExecutableDto> items = ExecutabilityRules.forViewer(stored, own)
            .stream()
            .map(item -> new ExecutableDto(UUID.fromString(item.exerciseId()), uuids(item.equipmentIds()), item.anywhere()))
            .toList();
        Instant computedAt = store.state(gymId).map(ExecutabilityStore.State::computedAt).orElse(null);
        return new ExecutableListDto(gymId, computedAt, items);
    }

    /**
     * Planprüfung (docs/02 §3.4): je Übung ausführbar ja oder nein, für nicht ausführbare bis zu drei ausführbare
     * Ersatzübungen nach FR-16 (ohne Übungen, die schon im Plan stehen). Namen bei Gleichstand in der Sprache der
     * Anfrage.
     */
    public PlanCheckDto planCheck(UUID viewer, UUID gymId, List<UUID> exerciseIds, Locale locale) {
        if (exerciseIds.size() > PLAN_CHECK_LIMIT || exerciseIds.stream().anyMatch(Objects::isNull)) {
            throw GymErrors.invalid();
        }
        ExecutableListDto executable = executable(viewer, gymId);
        Map<UUID, ExecutableDto> byId = new HashMap<>();
        executable.exercises().forEach(item -> byId.put(item.exerciseId(), item));
        List<UUID> requested = new ArrayList<>(new LinkedHashSet<>(exerciseIds));
        Set<UUID> missing = requested.stream().filter(id -> !byId.containsKey(id)).collect(Collectors.toCollection(TreeSet::new));
        List<PlanCheckItemDto> items = new ArrayList<>();
        if (missing.isEmpty()) {
            requested.forEach(id -> items.add(new PlanCheckItemDto(id, true, byId.get(id).equipmentIds(), List.of())));
            return new PlanCheckDto(gymId, items);
        }
        Set<UUID> needed = new TreeSet<>(byId.keySet());
        needed.addAll(missing);
        String language = locale == null ? "de" : locale.getLanguage();
        Map<UUID, ExerciseFactsDto> facts = library.listedFacts(needed, false).stream().collect(Collectors.toMap(ExerciseFactsDto::id, item -> item));
        List<Candidate> candidates = byId.keySet().stream().map(facts::get).filter(Objects::nonNull).map(item -> candidate(item, language)).toList();
        Set<String> executableIds = byId.keySet().stream().map(UUID::toString).collect(Collectors.toSet());
        Set<String> inPlan = requested.stream().map(UUID::toString).collect(Collectors.toSet());
        Collator collator = Collator.getInstance(Locale.forLanguageTag(language));
        for (UUID id : requested) {
            ExecutableDto hit = byId.get(id);
            if (hit != null) {
                items.add(new PlanCheckItemDto(id, true, hit.equipmentIds(), List.of()));
                continue;
            }
            ExerciseFactsDto original = facts.get(id);
            List<ReplacementDto> replacements = original == null
                ? List.of()
                : ExecutabilityRules.replacements(candidate(original, language), candidates, executableIds, inPlan, REPLACEMENTS, collator::compare)
                    .stream()
                    .map(UUID::fromString)
                    .map(replacement -> new ReplacementDto(replacement, byId.get(replacement).equipmentIds()))
                    .toList();
            items.add(new PlanCheckItemDto(id, false, List.of(), replacements));
        }
        return new PlanCheckDto(gymId, items);
    }

    /** Berechnet ein fälliges oder nie berechnetes Gym vor dem Lesen. */
    private void fresh(UUID gymId) {
        ExecutabilityStore.State state = store.state(gymId).orElse(null);
        if (state == null || state.computedAt() == null || state.dueAt() != null || !Objects.equals(state.libraryRevision(), library.revision())) {
            recalculate(gymId, false);
        }
    }

    private static Candidate candidate(ExerciseFactsDto facts, String language) {
        return new Candidate(facts.id().toString(), facts.name(language), facts.movementPattern(), facts.muscleGroups());
    }

    private static List<UUID> uuids(Collection<String> ids) {
        return ids.stream().map(UUID::fromString).toList();
    }
}
