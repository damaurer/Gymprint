package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.AiRun;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import org.springframework.ai.tool.ToolCallback;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

/**
 * Alle Werkzeuge des Trainers in fester Reihenfolge ({@code @Order} der Beans, #99). Weitere Werkzeuge der folgenden
 * Aufgaben ({@code search_exercise_web}/{@code propose_exercise} #102,
 * {@code get_fitness_profile} #105 ({@link GetFitnessProfileTool}), {@code get_active_program} und {@code adapt_today_workout} #106, {@code request_program_proposal} #107) kommen als
 * eine weitere Bean dazu.
 */
@Component
public class ToolRegistry {

    /** Name des Werkzeugs, dessen Ergebnisse beim Widerruf der Einwilligung geschwärzt werden (#105). */
    public static final String FITNESS_PROFILE_TOOL = "get_fitness_profile";

    private final List<CoachTool> tools;
    private final JsonMapper json;

    ToolRegistry(List<CoachTool> tools, JsonMapper json) {
        Set<String> names = new HashSet<>();
        for (CoachTool tool : tools) {
            if (!names.add(tool.name())) {
                throw new IllegalStateException("Duplicate coach tool " + tool.name());
            }
        }
        this.tools = List.copyOf(tools);
        this.json = json;
    }

    public List<CoachTool> tools() {
        return tools;
    }

    public Optional<CoachTool> find(String name) {
        return tools.stream().filter(tool -> tool.name().equals(name)).findFirst();
    }

    /** Werkzeuge als Spring-AI-Callbacks für einen Lauf; danach noch durch {@code AiGateway.Client.tools} wickeln. */
    public ToolCallback[] callbacks(UUID ownerId, AiRun run) {
        return callbacks(ownerId, run, ToolSession.NONE);
    }

    /** Wie {@link #callbacks(UUID, AiRun)}, mit Originalnachricht und Modell des Laufs (#100). */
    public ToolCallback[] callbacks(UUID ownerId, AiRun run, ToolSession session) {
        return tools.stream().map(tool -> new CoachToolCallback(tool, ownerId, run, session, json)).toArray(ToolCallback[]::new);
    }
}
