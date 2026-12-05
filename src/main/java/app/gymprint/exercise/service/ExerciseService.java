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
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Eigene Übungen außerhalb der Synchronisation (#56, ADR 0031): Dublettenprüfung gegen die Übungen für alle und der
 * Vorschlag für alle (FA-EXER-10, FA-EXER-14). Anlegen, Ändern und Löschen laufen über {@link ExerciseSyncHandler}.
 */
@Service
public class ExerciseService {

    /** Höchstens so viele Vorschläge für „Meinst du …?“. */
    public static final int SIMILAR_LIMIT = 5;

    private final ExerciseRepository exercises;
    private final ExerciseLibraryStore store;
    private final SyncChangeRecorder changes;
    private final Clock clock;

    public ExerciseService(ExerciseRepository exercises, ExerciseLibraryStore store, SyncChangeRecorder changes, Clock clock) {
        this.exercises = exercises;
        this.store = store;
        this.changes = changes;
        this.clock = clock;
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

    private List<ExerciseSummaryDto> similarTo(Exercise exercise) {
        List<String> names = new java.util.ArrayList<>();
        names.add(ExerciseSearchText.normalize(exercise.getNameDe()));
        names.add(ExerciseSearchText.normalize(exercise.getNameEn()));
        exercise.getAliases().forEach(alias -> names.add(ExerciseSearchText.normalize(alias)));
        return store.similar(names, exercise.getId(), SIMILAR_LIMIT).stream().map(ExerciseSummaryDto::of).toList();
    }
}
