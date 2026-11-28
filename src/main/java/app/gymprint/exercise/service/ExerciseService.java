package app.gymprint.exercise.service;

import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.ExerciseVisibility;
import app.gymprint.exercise.domain.ExerciseSearchText;
import app.gymprint.exercise.repository.ExerciseLibraryStore;
import app.gymprint.exercise.repository.ExerciseRepository;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import app.gymprint.exercise.domain.ReviewStatus;
import java.time.Clock;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Eigene Übungen außerhalb der Synchronisation (#56, ADR 0031): Dublettenprüfung gegen die Übungen für alle und der
 * Vorschlag für alle (FA-EXER-10, FA-EXER-14), dazu Definitionen und Übernahme für geteilte Pläne (#62). Anlegen, Ändern und Löschen laufen über {@link ExerciseSyncHandler}.
 */
@Service
public class ExerciseService {

    /** Höchstens so viele Vorschläge für „Meinst du …?“. */
    public static final int SIMILAR_LIMIT = 5;

    private final ExerciseRepository exercises;
    private final ExerciseLibraryStore store;
    private final SyncChangeRecorder changes;
    private final Clock clock;
    private final ExerciseSyncHandler handler;

    public ExerciseService(
        ExerciseRepository exercises,
        ExerciseLibraryStore store,
        SyncChangeRecorder changes,
        Clock clock,
        ExerciseSyncHandler handler
    ) {
        this.exercises = exercises;
        this.store = store;
        this.changes = changes;
        this.clock = clock;
        this.handler = handler;
    }

    /**
     * Definition einer eigenen, nicht vorgeschlagenen Übung der Person für die Momentaufnahme eines geteilten Plans
     * (#62, FA-PLAN-08): nur die Felder, die die Person selbst setzt. Leer bei Übungen für alle (die übernehmende
     * Person kann sie ohnehin verwenden) und bei fremden oder unbekannten IDs.
     */
    @Transactional(readOnly = true)
    public Optional<Map<String, Object>> sharedDefinition(UUID ownerId, UUID exerciseId) {
        return exercises.findByIdAndOwnerId(exerciseId, ownerId).filter(Exercise::isPrivate).map(ExerciseSyncHandler::definitionOf);
    }

    /** Name einer Übung in beiden Sprachen und ihre Standard-Erfassungsart, für die Vorschau eines geteilten Plans (#62). */
    public record ExerciseNames(String nameDe, String nameEn, String defaultTrackingType) {}

    /** Namen der Übungen für alle unter {@code ids}; fehlende und eigene Übungen fehlen im Ergebnis. */
    @Transactional(readOnly = true)
    public Map<UUID, ExerciseNames> publicNames(Collection<UUID> ids) {
        Map<UUID, ExerciseNames> names = new java.util.LinkedHashMap<>();
        for (UUID id : ids) {
            exercises
                .findByIdAndVisibility(id, ExerciseVisibility.PUBLIC)
                .ifPresent(exercise -> names.put(id, new ExerciseNames(exercise.getNameDe(), exercise.getNameEn(), exercise.getDefaultTrackingType() == null ? null : exercise.getDefaultTrackingType().wire())));
        }
        return names;
    }

    /**
     * Übernimmt eine Übung aus einem geteilten Plan (#62) und liefert die ID, auf die der kopierte Plan verweist:
     *
     * <ol>
     *   <li>Ist die ursprüngliche Übung für die Person verwendbar (inzwischen für alle oder die eigene), diese.
     *   <li>Sonst eine vorhandene gleiche Übung: eine eigene oder eine für alle mit gleichem deutschen oder englischen
     *       Namen (normalisiert wie die Suche, Dublettenprüfung aus #56).
     *   <li>Sonst eine neue eigene Übung mit der Definition aus der Momentaufnahme.
     * </ol>
     *
     * Ohne Definition (Übung für alle, die es nicht mehr gibt) ist die Übung nicht verfügbar.
     */
    @Transactional
    public Optional<UUID> adoptShared(UUID ownerId, UUID originalId, Map<String, Object> definition) {
        Optional<UUID> direct = referenceable(ownerId, originalId);
        if (direct.isPresent() || definition == null) {
            return direct;
        }
        return Optional.of(existingOrCreate(ownerId, definition).id());
    }

    /** Ergebnis von {@link #createForCoach}: vorhandene gleiche oder neue eigene Übung. */
    public record CoachExercise(UUID id, boolean created) {}

    /**
     * Eigene Übung, die der KI-Trainer im Namen der Person anlegt (#99, Werkzeuge {@code create_exercise} und
     * {@code add_exercise_to_plan}): Gibt es eine gleiche (eigene oder für alle, gleicher Name wie in der
     * Dublettenprüfung), wird sie verwendet; sonst entsteht eine neue eigene Übung mit der Definition (Felder wie im
     * Sync-Protokoll, ungültige Werte ergeben {@code error.validation}). Sie erreicht die Geräte über die Änderungsfolge.
     */
    @Transactional
    public CoachExercise createForCoach(UUID ownerId, Map<String, Object> definition) {
        return existingOrCreate(ownerId, definition);
    }

    private CoachExercise existingOrCreate(UUID ownerId, Map<String, Object> definition) {
        Optional<CoachExercise> same = same(ownerId, definition);
        if (same.isPresent()) {
            return same.get();
        }
        Exercise created = handler.createOwn(ownerId, UUID.randomUUID(), definition);
        changes.record(ownerId, ExerciseSyncHandler.ENTITY, created.getId(), SyncChangeKind.CREATED, created.getVersion());
        return new CoachExercise(created.getId(), true);
    }

    /** Eine eigene oder für alle sichtbare Übung mit gleichem deutschen oder englischen Namen. */
    private Optional<CoachExercise> same(UUID ownerId, Map<String, Object> definition) {
        Set<String> names = new LinkedHashSet<>();
        for (String field : List.of("nameDe", "nameEn")) {
            if (definition.get(field) instanceof String name && !nameKey(name).isEmpty()) {
                names.add(nameKey(name));
            }
        }
        if (names.isEmpty()) {
            throw ExerciseErrors.invalid();
        }
        for (Exercise own : exercises.findAllByOwnerIdOrderByIdAsc(ownerId)) {
            if (names.contains(nameKey(own.getNameDe())) || names.contains(nameKey(own.getNameEn()))) {
                return Optional.of(new CoachExercise(own.getMergedIntoId() != null ? own.getMergedIntoId() : own.getId(), false));
            }
        }
        for (ExerciseLibraryStore.Row row : store.similar(List.copyOf(names), null, SIMILAR_LIMIT)) {
            if (names.contains(nameKey(row.nameDe())) || names.contains(nameKey(row.nameEn()))) {
                return Optional.of(new CoachExercise(row.mergedIntoId() != null ? row.mergedIntoId() : row.id(), false));
            }
        }
        return Optional.empty();
    }

    /**
     * Treffer der Dublettenprüfung (#102): {@code same} mit gleichem Namen oder Aliasnamen (die vorhandene Übung statt
     * einer neuen), {@code similar} nur ähnlich ({@code strict_word_similarity}, „Meinst du …?“ wie in #56).
     */
    public record Matches(List<ExerciseSummaryDto> same, List<ExerciseSummaryDto> similar) {}

    /**
     * Dublettenprüfung für eine Übung, die der Trainer im Web gefunden hat (#102, FA-EXER-14, Dienst aus #56): eigene
     * Übungen der Person und Übungen für alle mit gleichem Namen in einer der Sprachen oder als Aliasname, dazu ähnliche
     * Übungen für alle. Zusammengeführte zeigen auf ihr Ziel. Je höchstens {@link #SIMILAR_LIMIT}, beste zuerst.
     */
    @Transactional(readOnly = true)
    public Matches existing(UUID ownerId, Collection<String> names) {
        Set<String> keys = new LinkedHashSet<>();
        for (String name : names) {
            if (name != null && !nameKey(name).isEmpty()) {
                keys.add(nameKey(name));
            }
        }
        if (keys.isEmpty()) {
            return new Matches(List.of(), List.of());
        }
        Set<UUID> same = new LinkedHashSet<>();
        Set<UUID> similar = new LinkedHashSet<>();
        for (Exercise own : exercises.findAllByOwnerIdOrderByIdAsc(ownerId)) {
            if (keys.contains(nameKey(own.getNameDe())) || keys.contains(nameKey(own.getNameEn())) || own.getAliases().stream().anyMatch(alias -> keys.contains(nameKey(alias)))) {
                same.add(own.getMergedIntoId() != null ? own.getMergedIntoId() : own.getId());
            }
        }
        for (ExerciseLibraryStore.Row row : store.similar(List.copyOf(keys), null, SIMILAR_LIMIT)) {
            UUID id = row.mergedIntoId() != null ? row.mergedIntoId() : row.id();
            boolean exact = keys.contains(nameKey(row.nameDe())) || keys.contains(nameKey(row.nameEn())) || row.aliases().stream().anyMatch(alias -> keys.contains(nameKey(alias)));
            (exact ? same : similar).add(id);
        }
        similar.removeAll(same);
        Set<UUID> all = new LinkedHashSet<>(same);
        all.addAll(similar);
        if (all.isEmpty()) {
            return new Matches(List.of(), List.of());
        }
        Map<UUID, ExerciseSummaryDto> visible = new java.util.LinkedHashMap<>();
        store.visible(all, ownerId).forEach(row -> visible.put(row.id(), ExerciseSummaryDto.of(row)));
        return new Matches(
            same.stream().map(visible::get).filter(java.util.Objects::nonNull).limit(SIMILAR_LIMIT).toList(),
            similar.stream().map(visible::get).filter(java.util.Objects::nonNull).limit(SIMILAR_LIMIT).toList()
        );
    }

    /**
     * Legt eine Übung aus der Vorschau des Trainers an (#102, „Übernehmen“, FA-EXER-12): eigene Übung der Person mit
     * Herkunft Agent und den Quellenlinks, sofort für alle vorgeschlagen und ungeprüft (wie FA-EXER-10); sie steht
     * damit in der Prüfliste der Administration (#57). Gibt es inzwischen eine gleiche (Name wie {@link #createForCoach}),
     * wird sie verwendet. Die Person bekommt die Übung über die Änderungsfolge, alle anderen über die Bibliothek.
     */
    @Transactional
    public CoachExercise createFromCoachProposal(UUID ownerId, Map<String, Object> definition, List<String> sourceLinks) {
        Optional<CoachExercise> same = same(ownerId, definition);
        if (same.isPresent()) {
            return same.get();
        }
        Exercise created = handler.createOwn(ownerId, UUID.randomUUID(), definition);
        created.proposeFromCoach(sourceLinks, clock.instant());
        Exercise saved = exercises.saveAndFlush(created);
        changes.record(ownerId, ExerciseSyncHandler.ENTITY, saved.getId(), SyncChangeKind.CREATED, saved.getVersion());
        return new CoachExercise(saved.getId(), true);
    }

    /** Zuordnung zur Bibliothek für den LOCALlift-Umzug (#95); liest alle Übungen für alle einmal. */
    @Transactional(readOnly = true)
    public LibraryMatcher libraryMatcher() {
        return new LibraryMatcher(store.allPublic());
    }

    /**
     * Darf die Person in einem Plan (oder später einem Training) auf die Übung verweisen? Erlaubt sind Übungen für
     * alle, auch deaktivierte (bestehende Verweise bleiben gültig), und eigene Übungen. Eine zusammengeführte Übung
     * liefert ihr Ziel (FA-EXER-09); Ketten zieht die Administration flach. Leer bei fremden und unbekannten IDs.
     */
    @Transactional(readOnly = true)
    public Optional<UUID> referenceable(UUID ownerId, UUID exerciseId) {
        return exercises
            .findVisible(exerciseId, ownerId, ExerciseVisibility.PUBLIC)
            .map(exercise -> exercise.getMergedIntoId() != null ? exercise.getMergedIntoId() : exercise.getId());
    }

    /** Hauptmuskelgruppe je Übung (Wire-Format) für die Statistik (#77); fremde eigene Übungen fehlen. */
    @Transactional(readOnly = true)
    public Map<UUID, String> mainMuscleGroups(UUID ownerId, Collection<UUID> exerciseIds) {
        return store.mainMuscleGroups(ownerId, exerciseIds);
    }

    /** Ähnliche Übungen für alle zu einer eigenen Übung der Person (Namen beider Sprachen und Aliasnamen). */
    @Transactional(readOnly = true)
    public List<ExerciseSummaryDto> similar(UUID ownerId, UUID id) {
        return similarTo(exercises.findByIdAndOwnerId(id, ownerId).orElseThrow(NotFoundException::new));
    }

    /**
     * Schlägt eine eigene Übung für alle vor: Sie ist danach sofort für alle auffindbar, ungeprüft und für die Person
     * nicht mehr änderbar; die Bibliotheksversion steigt über den Trigger. Ohne {@code ignoreSimilar} lehnt der
     * Server ab, solange es ähnliche Übungen gibt (409, der Client zeigt sie über {@link #similar}). Ein zweiter
     * Vorschlag derselben Übung ändert nichts; ein abgelehnter ergibt 409 {@code error.exercise.rejected}.
     */
    @Transactional
    public ExerciseDto propose(UUID ownerId, UUID id, boolean ignoreSimilar) {
        Exercise exercise = exercises.findByIdAndOwnerId(id, ownerId).orElseThrow(NotFoundException::new);
        if (!exercise.isPrivate()) {
            return ExerciseDto.of(exercise);
        }
        if (exercise.getReviewStatus() == ReviewStatus.REJECTED) {
            // Die Administration hat den Vorschlag abgelehnt (#57); als eigene Übung bleibt sie nutzbar
            throw ExerciseErrors.rejected();
        }
        if (!ignoreSimilar && !similarTo(exercise).isEmpty()) {
            throw ExerciseErrors.similarExists();
        }
        exercise.propose(clock.instant());
        Exercise saved = exercises.saveAndFlush(exercise);
        changes.record(ownerId, ExerciseSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        return ExerciseDto.of(saved);
    }

    /** Ergebnis von {@link #shareForEquipment}: Übung, auf die verwiesen wird, und ob sie dabei vorgeschlagen wurde. */
    public record SharedUse(UUID exerciseId, boolean proposed, boolean rejected) {}

    /**
     * Übung für einen gemeinsamen Gerätedatensatz (#83, FA-EXER-10, FA-GYM-31): Übungen für alle bleiben, wie sie sind
     * (zusammengeführte liefern ihr Ziel); eine eigene Übung der Person wird dabei automatisch für alle vorgeschlagen,
     * ohne Rückfrage nach ähnlichen Übungen: Sie ist danach für alle auffindbar, „von Mitgliedern, ungeprüft“ und steht
     * in der Prüfliste (#57). Eine abgelehnte eigene Übung bleibt privat ({@code rejected}). Leer bei fremden und
     * unbekannten IDs.
     */
    @Transactional
    public Optional<SharedUse> shareForEquipment(UUID ownerId, UUID exerciseId) {
        Optional<Exercise> found = exercises.findVisible(exerciseId, ownerId, ExerciseVisibility.PUBLIC);
        if (found.isEmpty()) {
            return Optional.empty();
        }
        Exercise exercise = found.get();
        if (exercise.getMergedIntoId() != null) {
            return Optional.of(new SharedUse(exercise.getMergedIntoId(), false, false));
        }
        if (!exercise.isPrivate()) {
            return Optional.of(new SharedUse(exercise.getId(), false, false));
        }
        if (exercise.getReviewStatus() == ReviewStatus.REJECTED) {
            return Optional.of(new SharedUse(exercise.getId(), false, true));
        }
        exercise.propose(clock.instant());
        Exercise saved = exercises.saveAndFlush(exercise);
        changes.record(ownerId, ExerciseSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        return Optional.of(new SharedUse(saved.getId(), true, false));
    }

    private static String nameKey(String name) {
        return name == null ? "" : ExerciseSearchText.normalize(name);
    }

    private List<ExerciseSummaryDto> similarTo(Exercise exercise) {
        List<String> names = new java.util.ArrayList<>();
        names.add(ExerciseSearchText.normalize(exercise.getNameDe()));
        names.add(ExerciseSearchText.normalize(exercise.getNameEn()));
        exercise.getAliases().forEach(alias -> names.add(ExerciseSearchText.normalize(alias)));
        return store.similar(names, exercise.getId(), SIMILAR_LIMIT).stream().map(ExerciseSummaryDto::of).toList();
    }
}
