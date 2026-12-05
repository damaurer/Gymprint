package app.gymprint.ai.tool;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Planerzeugung des KI-Trainers (#100, docs/02 §3.7.4, NFA-03).
 *
 * @param maxCandidates höchstens so viele Übungen gehen in den Prompt; die Stellschraube für die Dauer (Prompt-Länge
 *     bestimmt die Latenz)
 * @param temperature Temperatur des Planaufrufs (niedrig: wenig Streuung)
 */
@ConfigurationProperties(prefix = "gymprint.ai.plan")
public record PlanGenerationProperties(@DefaultValue("40") int maxCandidates, @DefaultValue("0.3") double temperature) {
    public PlanGenerationProperties {
        maxCandidates = Math.max(PlanGenerator.MAX_EXERCISES, Math.min(100, maxCandidates));
    }
}
