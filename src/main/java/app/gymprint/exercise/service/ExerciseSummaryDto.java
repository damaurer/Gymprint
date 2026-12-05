package app.gymprint.exercise.service;

import app.gymprint.exercise.repository.ExerciseLibraryStore;
import java.util.List;
import java.util.UUID;

/** Suchtreffer ohne Beschreibungen, damit eine Seite klein bleibt; die Beschreibung liefert das Detail. */
public record ExerciseSummaryDto(
    UUID id,
    String slug,
    String nameDe,
    String nameEn,
    List<String> aliases,
    String category,
    String movementPattern,
    String equipment,
    List<String> muscleGroups,
    String difficulty,
    String defaultTrackingType,
    List<String> trackingTypes,
    boolean unilateral,
    String origin,
    String visibility,
    String reviewStatus
) {
    static ExerciseSummaryDto of(ExerciseLibraryStore.Row row) {
        return new ExerciseSummaryDto(
            row.id(),
            row.slug(),
            row.nameDe(),
            row.nameEn(),
            row.aliases(),
            row.category(),
            row.movementPattern(),
            row.equipment(),
            row.muscleGroups(),
            row.difficulty(),
            row.defaultTrackingType(),
            row.trackingTypes(),
            row.unilateral(),
            row.origin(),
            row.visibility(),
            row.reviewStatus()
        );
    }
}
