package app.gymprint.plan.service;

import java.util.List;
import java.util.UUID;

/**
 * Planübung in kanonischer Form (#58). {@code params} und {@code groupParams} sind JSON-Text mit sortierten Schlüsseln,
 * damit gleiche Inhalte gleich vergleichen.
 */
public record PlanExerciseData(
    UUID id,
    UUID exerciseId,
    String trackingType,
    String params,
    UUID groupId,
    String groupType,
    String groupParams,
    List<SetTemplateData> sets
) {
    public PlanExerciseData {
        sets = List.copyOf(sets);
    }

    PlanExerciseData withExerciseId(UUID exerciseId) {
        return new PlanExerciseData(id, exerciseId, trackingType, params, groupId, groupType, groupParams, sets);
    }
}
