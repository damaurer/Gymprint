package app.gymprint.exercise.service;

import app.gymprint.exercise.domain.DescriptionLanguage;
import app.gymprint.exercise.domain.Exercise;
import app.gymprint.exercise.domain.WireValue;
import app.gymprint.exercise.repository.ExerciseLibraryStore;
import java.time.Instant;
import java.util.List;
import java.util.UUID;

/**
 * Übung mit allen Angaben für Detail und Gesamtabzug (#54). Normierte Werte stehen als technische Werte
 * ({@code reps_weight}); die Anzeige übersetzt der Client. {@code licenseAuthor} ist bei CC-BY-SA zu nennen,
 * {@code sourceLinks} nennt die Webseiten einer vom Trainer ergänzten Übung (#102).
 * {@code visibility} ist {@code private} nur bei eigenen Übungen, die allein ihr Eigentümer sieht (#56); wer sie
 * angelegt hat, steht nie in der Antwort. {@code descriptionDeOrigin} bzw. {@code descriptionEnOrigin} nennen beim
 * Grundbestand die Herkunft des Textes ({@code source}, {@code translated}, {@code generated}, {@code edited}),
 * {@code descriptionDeReviewed} bzw. {@code descriptionEnReviewed}, ob die Administration ihn geprüft hat (#104): Ein
 * automatischer, ungeprüfter Text bekommt im Client einen Hinweis.
 */
public record ExerciseDto(
    UUID id,
    String slug,
    String nameDe,
    String nameEn,
    boolean nameDeTranslated,
    String descriptionDe,
    String descriptionEn,
    List<String> aliases,
    String category,
    String movementPattern,
    String equipment,
    List<String> muscleGroups,
    String difficulty,
    String defaultTrackingType,
    List<String> trackingTypes,
    boolean unilateral,
    String imageUrl,
    boolean active,
    String origin,
    String visibility,
    String reviewStatus,
    UUID mergedIntoId,
    String source,
    String sourceRef,
    String license,
    String licenseAuthor,
    Instant updatedAt,
    List<String> sourceLinks,
    String descriptionDeOrigin,
    String descriptionEnOrigin,
    boolean descriptionDeReviewed,
    boolean descriptionEnReviewed
) {
    static ExerciseDto of(ExerciseLibraryStore.Row row) {
        return new ExerciseDto(
            row.id(),
            row.slug(),
            row.nameDe(),
            row.nameEn(),
            row.nameDeTranslated(),
            row.descriptionDe(),
            row.descriptionEn(),
            row.aliases(),
            row.category(),
            row.movementPattern(),
            row.equipment(),
            row.muscleGroups(),
            row.difficulty(),
            row.defaultTrackingType(),
            row.trackingTypes(),
            row.unilateral(),
            row.imageUrl(),
            row.active(),
            row.origin(),
            row.visibility(),
            row.reviewStatus(),
            row.mergedIntoId(),
            row.source(),
            row.sourceRef(),
            row.license(),
            row.licenseAuthor(),
            row.updatedAt(),
            row.sourceLinks(),
            row.descriptionDeOrigin(),
            row.descriptionEnOrigin(),
            row.descriptionDeReviewed(),
            row.descriptionEnReviewed()
        );
    }

    static ExerciseDto of(Exercise exercise) {
        return new ExerciseDto(
            exercise.getId(),
            exercise.getSlug(),
            exercise.getNameDe(),
            exercise.getNameEn(),
            exercise.isNameDeTranslated(),
            exercise.getDescriptionDe(),
            exercise.getDescriptionEn(),
            List.copyOf(exercise.getAliases()),
            exercise.getCategory().wire(),
            exercise.getMovementPattern().wire(),
            exercise.getEquipment().wire(),
            exercise.getMuscleGroups().stream().map(WireValue::wire).toList(),
            exercise.getDifficulty() == null ? null : exercise.getDifficulty().wire(),
            exercise.getDefaultTrackingType().wire(),
            exercise.getTrackingTypes().stream().map(WireValue::wire).toList(),
            exercise.isUnilateral(),
            exercise.getImageUrl(),
            exercise.isActive(),
            exercise.getOrigin().wire(),
            exercise.getVisibility().wire(),
            exercise.getReviewStatus().wire(),
            exercise.getMergedIntoId(),
            exercise.getSource(),
            exercise.getSourceRef(),
            exercise.getLicense(),
            exercise.getLicenseAuthor(),
            exercise.getUpdatedAt(),
            List.copyOf(exercise.getSourceLinks()),
            wire(exercise.getDescriptionOrigin(DescriptionLanguage.DE)),
            wire(exercise.getDescriptionOrigin(DescriptionLanguage.EN)),
            exercise.getDescriptionReviewedAt(DescriptionLanguage.DE) != null,
            exercise.getDescriptionReviewedAt(DescriptionLanguage.EN) != null
        );
    }

    private static String wire(WireValue value) {
        return value == null ? null : value.wire();
    }
}
