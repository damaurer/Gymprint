package app.gymprint.exercise.service;

import java.util.List;
import java.util.UUID;

/**
 * Eckdaten einer gelisteten Übung für andere Module (#85: Ausführbarkeit je Gym und Ersatz nach FR-16). Normierte Werte
 * als {@code wire}-Strings, Muskelgruppen in Reihenfolge (erste = primär).
 */
public record ExerciseFactsDto(UUID id, String nameDe, String nameEn, String equipment, String movementPattern, List<String> muscleGroups) {
    public ExerciseFactsDto {
        muscleGroups = List.copyOf(muscleGroups);
    }

    /** Name in der Sprache ({@code de} oder sonst Englisch), ohne englischen Namen der deutsche. */
    public String name(String language) {
        return "de".equals(language) || nameEn == null || nameEn.isBlank() ? nameDe : nameEn;
    }
}
