package app.gymprint.exercise.service;

import app.gymprint.admin.service.AdminAuditService;
import app.gymprint.exercise.domain.DescriptionLanguage;
import app.gymprint.exercise.domain.DescriptionOrigin;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.ExerciseSearchText;
import app.gymprint.exercise.domain.ExerciseVisibility;
import app.gymprint.exercise.repository.ExerciseLibraryStore;
import app.gymprint.exercise.repository.ExerciseRepository;
import app.gymprint.sync.service.FieldClocks;
import app.gymprint.sync.service.SyncChangeKind;
import app.gymprint.sync.service.SyncChangeRecorder;
import app.gymprint.web.rest.errors.NotFoundException;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.data.domain.Limit;
import org.springframework.orm.ObjectOptimisticLockingFailureException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Übungsbibliothek in der Administration (#57, FA-EXER-09, FA-ADM-01, ADR 0032): Prüfliste der Vorschläge, freigeben,
 * korrigieren, zusammenführen, ablehnen, Übungen für alle anlegen, ändern, deaktivieren und wieder aktivieren.
 *
 * <p>Jede Aktion prüft den Stand ({@code version}, sonst 409 {@code error.conflict}), steht im Protokoll
 * ({@link AdminAuditService}) und erhöht über die Trigger die Bibliotheksversion. Gehört die Übung noch einer Person
 * (Vorschlag eines Mitglieds), bekommt deren Gerät die Änderung über {@link SyncChangeRecorder}. Geändert werden nur
 * Übungen für alle; private Übungen sind für die Administration nicht erreichbar (404).
 */
@Service
public class ExerciseAdminService {

    /** Höchstens so viele Einträge in der Prüfliste. */
    public static final int MAX_REVIEW_ITEMS = 500;

    /** Ähnliche Übungen je Eintrag der Prüfliste (Hinweis „ähnelt …“). */
    static final int REVIEW_SIMILAR = 3;

    static final String TARGET = "exercise";

    private final ExerciseRepository exercises;
    private final ExerciseLibraryStore store;
    private final ExerciseSyncHandler fields;
    private final ObjectProvider<ExerciseUsage> usages;
    private final ObjectProvider<ExerciseMergeParticipant> participants;
    private final SyncChangeRecorder changes;
    private final AdminAuditService audit;
    private final Clock clock;

    public ExerciseAdminService(
        ExerciseRepository exercises,
        ExerciseLibraryStore store,
        ExerciseSyncHandler fields,
        ObjectProvider<ExerciseUsage> usages,
        ObjectProvider<ExerciseMergeParticipant> participants,
        SyncChangeRecorder changes,
        AdminAuditService audit,
        Clock clock
    ) {
        this.exercises = exercises;
        this.store = store;
        this.fields = fields;
        this.usages = usages;
        this.participants = participants;
        this.changes = changes;
        this.audit = audit;
        this.clock = clock;
    }

    /** Übung mit Stand und Angaben für die Administration; wer sie vorgeschlagen hat, steht nie darin. */
    public record AdminExerciseDto(ExerciseDto exercise, long version, boolean curated, Instant proposedAt, boolean memberOwned, long uses) {}

    /** Eintrag der Prüfliste: Art (hier immer {@code exercise}), Übung, Nutzung und ähnliche Übungen für alle. */
    public record ReviewItemDto(String kind, AdminExerciseDto item, List<ExerciseSummaryDto> similar) {}

    /**
     * Eintrag der Prüfliste „Beschreibungen“ (#104, ADR 0077): Übung mit beiden Texten und deren Herkunft, Stand,
     * Nutzung über alle Personen, Sprachen mit automatischem ungeprüftem Text ({@code unreviewed}) bzw. ohne Text
     * ({@code missing}) und der vermerkte Grund einer Lücke ({@code ambiguous}, {@code checks_failed}, sonst leer).
     */
    public record DescriptionReviewItemDto(ExerciseDto exercise, long version, long uses, String gap, List<String> unreviewed, List<String> missing) {}

    /** Prüfliste „Beschreibungen“: höchstens {@link #MAX_REVIEW_ITEMS} Einträge, {@code total} nennt alle. */
    public record DescriptionReviewDto(int total, List<DescriptionReviewItemDto> items) {}

    /** Ergebnis einer Zusammenführung: umgehängte Verweise nur als Zahl. */
    public record MergeResultDto(AdminExerciseDto merged, AdminExerciseDto target, long reassigned) {}

    /** Offene Punkte der Prüfliste. */
    @Transactional(readOnly = true)
    public long openReviewItems() {
        return exercises.countAwaitingReview();
    }

    /** Prüfliste, häufig verwendete zuerst, sonst neueste zuerst (Benutzerhandbuch 12.1). */
    @Transactional(readOnly = true)
    public List<ReviewItemDto> reviewList() {
        List<ReviewItemDto> items = new ArrayList<>();
        for (Exercise exercise : exercises.findAwaitingReview(Limit.of(MAX_REVIEW_ITEMS))) {
            items.add(new ReviewItemDto(TARGET, dto(exercise), similarTo(exercise)));
        }
        // stabil: bei gleicher Nutzung bleibt die Reihenfolge der Abfrage (neueste zuerst)
        items.sort(Comparator.comparingLong((ReviewItemDto item) -> item.item().uses()).reversed());
        return items;
    }

    /**
     * Prüfliste „Beschreibungen“ (#104, E-56): automatische, ungeprüfte Texte und fehlende Sprachen des Grundbestands,
     * häufig verwendete zuerst (Pläne, Einheiten, Geräte über {@link ExerciseUsage}), sonst nach Slug-ID.
     */
    @Transactional(readOnly = true)
    public DescriptionReviewDto descriptionReview() {
        Map<UUID, Long> uses = new java.util.HashMap<>();
        usages.orderedStream().forEach(usage -> usage.countAllUses().forEach((id, count) -> uses.merge(id, count, Long::sum)));
        List<DescriptionReviewItemDto> items = new ArrayList<>();
        for (ExerciseLibraryStore.DescriptionReviewRow row : store.descriptionReview()) {
            ExerciseDto exercise = ExerciseDto.of(row.row());
            List<String> unreviewed = new ArrayList<>();
            List<String> missing = new ArrayList<>();
            sortOpen(exercise.descriptionDe(), exercise.descriptionDeOrigin(), exercise.descriptionDeReviewed(), DescriptionLanguage.DE, unreviewed, missing);
            sortOpen(exercise.descriptionEn(), exercise.descriptionEnOrigin(), exercise.descriptionEnReviewed(), DescriptionLanguage.EN, unreviewed, missing);
            items.add(new DescriptionReviewItemDto(exercise, row.version(), uses.getOrDefault(exercise.id(), 0L), row.gap(), unreviewed, missing));
        }
        // stabil: bei gleicher Nutzung bleibt die Reihenfolge der Abfrage (Slug-ID)
        items.sort(Comparator.comparingLong(DescriptionReviewItemDto::uses).reversed());
        return new DescriptionReviewDto(items.size(), List.copyOf(items.subList(0, Math.min(items.size(), MAX_REVIEW_ITEMS))));
    }

    private static void sortOpen(String text, String origin, boolean reviewed, DescriptionLanguage language, List<String> unreviewed, List<String> missing) {
        if (reviewed) {
            return;
        }
        if (text == null) {
            missing.add(language.wire());
        } else if (origin != null && DescriptionOrigin.valueOf(origin.toUpperCase(java.util.Locale.ROOT)).automatic()) {
            unreviewed.add(language.wire());
        }
    }

    /** Beschreibung freigeben (#104): gilt als geprüft und übersteht spätere Importe. */
    @Transactional
    public AdminExerciseDto approveDescription(UUID actorId, UUID id, DescriptionLanguage language, long version) {
        Exercise exercise = require(id, version);
        try {
            exercise.approveDescription(language, clock.instant());
        } catch (IllegalStateException e) {
            throw ExerciseErrors.notReviewable();
        }
        return saved(actorId, exercise, "exercise.descriptionApprove", "language=" + language.wire());
    }

    /** Beschreibung bearbeiten (#104): neuer Text der Administration, geprüft, nur beim Grundbestand. */
    @Transactional
    public AdminExerciseDto editDescription(UUID actorId, UUID id, DescriptionLanguage language, long version, String text) {
        if (text == null || text.isBlank() || text.strip().length() > Exercise.MAX_DESCRIPTION) {
            throw ExerciseErrors.invalid();
        }
        Exercise exercise = require(id, version);
        try {
            exercise.editDescription(language, text, clock.instant());
        } catch (IllegalStateException e) {
            throw ExerciseErrors.notReviewable();
        }
        return saved(actorId, exercise, "exercise.descriptionEdit", "language=" + language.wire());
    }

    /** Beschreibung verwerfen (#104): Es gilt wieder der Text der anderen Sprache bzw. keiner. */
    @Transactional
    public AdminExerciseDto discardDescription(UUID actorId, UUID id, DescriptionLanguage language, long version) {
        Exercise exercise = require(id, version);
        try {
            exercise.discardDescription(language, clock.instant());
        } catch (IllegalStateException e) {
            throw ExerciseErrors.notReviewable();
        }
        return saved(actorId, exercise, "exercise.descriptionDiscard", "language=" + language.wire());
    }

    @Transactional(readOnly = true)
    public AdminExerciseDto get(UUID id) {
        return dto(require(id));
    }

    /** Freigeben: Prüfstatus „geprüft“. */
    @Transactional
    public AdminExerciseDto approve(UUID actorId, UUID id, long version) {
        Exercise exercise = require(id, version);
        try {
            exercise.approve();
        } catch (IllegalStateException e) {
            throw ExerciseErrors.notReviewable();
        }
        return saved(actorId, exercise, "exercise.approve", null);
    }

    /**
     * Korrigieren bzw. ändern: Felder wie im Sync-Protokoll (dieselbe Prüfung wie bei eigenen Übungen), optional danach
     * freigeben. Bei Übungen des Grundbestands merkt sich der Server die Korrektur, damit ein späterer Import der
     * Übungsdatei sie nicht überschreibt.
     */
    @Transactional
    public AdminExerciseDto change(UUID actorId, UUID id, long version, Map<String, Object> values, boolean approve) {
        Exercise exercise = require(id, version);
        if (exercise.getReviewStatus() == app.gymprint.exercise.domain.ReviewStatus.MERGED) {
            throw ExerciseErrors.notReviewable();
        }
        String descriptionDe = exercise.getDescriptionDe();
        String descriptionEn = exercise.getDescriptionEn();
        apply(exercise, values);
        exercise.markCurated(clock.instant());
        // Ein im Formular geänderter Text gilt als bearbeitet (#104)
        if (!Objects.equals(descriptionDe, exercise.getDescriptionDe())) {
            exercise.markDescriptionEdited(DescriptionLanguage.DE, clock.instant());
        }
        if (!Objects.equals(descriptionEn, exercise.getDescriptionEn())) {
            exercise.markDescriptionEdited(DescriptionLanguage.EN, clock.instant());
        }
        if (approve) {
            try {
                exercise.approve();
            } catch (IllegalStateException e) {
                throw ExerciseErrors.notReviewable();
            }
        }
        return saved(actorId, exercise, approve ? "exercise.correctAndApprove" : "exercise.change", "fields=" + String.join(",", values.keySet().stream().sorted().toList()));
    }

    /** Neue Übung für alle, geprüft (Benutzerhandbuch 12.6). */
    @Transactional
    public AdminExerciseDto create(UUID actorId, Map<String, Object> values) {
        Exercise exercise = Exercise.curated(UUID.randomUUID(), clock.instant());
        apply(exercise, values);
        return saved(actorId, exercise, "exercise.create", null);
    }

    /**
     * Ablehnen: bleibt für den Ersteller als eigene Übung (privat, wieder änderbar, nicht erneut vorschlagbar), für
     * andere unsichtbar. Ohne Ersteller bleibt sie deaktiviert für alle lesbar.
     */
    @Transactional
    public AdminExerciseDto reject(UUID actorId, UUID id, long version) {
        Exercise exercise = require(id, version);
        try {
            exercise.reject();
        } catch (IllegalStateException e) {
            throw ExerciseErrors.notReviewable();
        }
        return saved(actorId, exercise, "exercise.reject", null);
    }

    /**
     * Zusammenführen mit einer vorhandenen Übung: alle Verweise aller Personen über {@link ExerciseMergeParticipant}
     * in dieser Transaktion umhängen, die Übung bekommt den Status „zusammengeführt in“. Scheitert ein Teilnehmer,
     * bleibt alles beim Alten.
     */
    @Transactional
    public MergeResultDto merge(UUID actorId, UUID id, long version, UUID targetId) {
        if (Objects.equals(id, targetId)) {
            throw ExerciseErrors.mergeTarget();
        }
        // Zuerst ältere Zusammenführungen umbiegen: die Abfrage leert den Persistenzkontext
        int repointed = exercises.repointMerged(id, targetId);
        Exercise exercise = require(id, version);
        Exercise target = exercises.findByIdAndVisibility(targetId, ExerciseVisibility.PUBLIC).orElseThrow(ExerciseErrors::mergeTarget);
        if (!target.isListedForEveryone()) {
            throw ExerciseErrors.mergeTarget();
        }
        try {
            exercise.mergeInto(targetId);
        } catch (IllegalStateException e) {
            throw ExerciseErrors.notReviewable();
        }
        long reassigned = participants.orderedStream().mapToLong(participant -> participant.reassign(id, targetId)).sum();
        AdminExerciseDto merged = saved(actorId, exercise, "exercise.merge", "into=" + targetId + ";reassigned=" + reassigned + ";repointed=" + repointed);
        return new MergeResultDto(merged, dto(target), reassigned);
    }

    /** Deaktivieren bzw. wieder aktivieren; deaktivierte sind nicht mehr auswählbar, bleiben aber lesbar. */
    @Transactional
    public AdminExerciseDto changeActive(UUID actorId, UUID id, long version, boolean active) {
        Exercise exercise = require(id, version);
        if (exercise.isActive() == active) {
            return dto(exercise);
        }
        exercise.changeActive(active);
        exercise.markCurated(clock.instant());
        return saved(actorId, exercise, active ? "exercise.activate" : "exercise.deactivate", null);
    }

    private void apply(Exercise exercise, Map<String, Object> values) {
        if (values == null || values.isEmpty() || !ExerciseSyncHandler.FIELDS.containsAll(values.keySet())) {
            throw ExerciseErrors.invalid();
        }
        Instant now = clock.instant();
        FieldClocks clocks = FieldClocks.parse(exercise.getFieldClock());
        for (Map.Entry<String, Object> entry : values.entrySet()) {
            fields.set(exercise, entry.getKey(), entry.getValue());
            clocks = clocks.with(entry.getKey(), now);
        }
        if (exercise.getOwnerId() != null) {
            // Eigentümer kann die Übung nach einer Ablehnung wieder ändern: Korrekturen sind die neueren Werte
            exercise.changeFieldClock(clocks.format());
        }
        if (!exercise.missingRequiredFields().isEmpty()) {
            throw ExerciseErrors.invalid();
        }
    }

    private AdminExerciseDto saved(UUID actorId, Exercise exercise, String action, String detail) {
        Exercise saved = exercises.saveAndFlush(exercise);
        if (saved.getOwnerId() != null) {
            changes.record(saved.getOwnerId(), ExerciseSyncHandler.ENTITY, saved.getId(), SyncChangeKind.UPDATED, saved.getVersion());
        }
        audit.record(actorId, action, TARGET, saved.getId(), detail);
        return dto(saved);
    }

    private Exercise require(UUID id) {
        return exercises.findByIdAndVisibility(id, ExerciseVisibility.PUBLIC).orElseThrow(NotFoundException::new);
    }

    private Exercise require(UUID id, long version) {
        Exercise exercise = require(id);
        if (exercise.getVersion() != version) {
            throw new ObjectOptimisticLockingFailureException(Exercise.class, id);
        }
        return exercise;
    }

    private AdminExerciseDto dto(Exercise exercise) {
        long uses = usages.orderedStream().mapToLong(usage -> usage.countUses(exercise.getId())).sum();
        return new AdminExerciseDto(ExerciseDto.of(exercise), exercise.getVersion(), exercise.getCuratedAt() != null, exercise.getProposedAt(), exercise.getOwnerId() != null, uses);
    }

    private List<ExerciseSummaryDto> similarTo(Exercise exercise) {
        List<String> names = new ArrayList<>();
        names.add(ExerciseSearchText.normalize(exercise.getNameDe()));
        names.add(ExerciseSearchText.normalize(exercise.getNameEn()));
        exercise.getAliases().forEach(alias -> names.add(ExerciseSearchText.normalize(alias)));
        return store.similar(names, exercise.getId(), REVIEW_SIMILAR).stream().map(ExerciseSummaryDto::of).toList();
    }
}
