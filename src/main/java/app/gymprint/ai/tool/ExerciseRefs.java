package app.gymprint.ai.tool;

import app.gymprint.ai.anonymization.AiRun;
import app.gymprint.ai.anonymization.ReferenceKind;
import app.gymprint.exercise.service.ExerciseLibraryService;
import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import java.util.regex.Pattern;
import org.springframework.stereotype.Component;

/**
 * Übungen gegenüber dem Modell (#99, ADR 0070): Übungen für alle mit lesbarer Slug-ID (z. B. {@code barbell-bench-press}),
 * eigene und alle mit einer UUID in der Slug-ID ({@code ex-<uuid>}) als Platzhalter „U1“. Zurück wird eine
 * Slug-ID über die Bibliothek, ein Platzhalter über den Lauf aufgelöst; beides nur, wenn die Person die Übung
 * verwenden darf.
 */
@Component
public class ExerciseRefs {

    private static final Pattern UUID_IN_TEXT = Pattern.compile("[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}");

    private final ExerciseLibraryService library;
    private final ExerciseService exercises;

    ExerciseRefs(ExerciseLibraryService library, ExerciseService exercises) {
        this.library = library;
        this.exercises = exercises;
    }

    /** Kennung für das Modell. */
    public String id(ExerciseSummaryDto exercise, AiRun run) {
        boolean own = "private".equals(exercise.visibility()) || exercise.slug() == null || UUID_IN_TEXT.matcher(exercise.slug()).find();
        return own ? run.ref(ReferenceKind.EXERCISE, exercise.id(), name(exercise, run.language())) : exercise.slug();
    }

    /** Name in der Sprache des Laufs, sonst der andere. */
    public static String name(ExerciseSummaryDto exercise, String language) {
        String preferred = "en".equals(language) ? exercise.nameEn() : exercise.nameDe();
        String other = "en".equals(language) ? exercise.nameDe() : exercise.nameEn();
        return preferred == null || preferred.isBlank() ? other : preferred;
    }

    /** Übungen, die die Person sieht, nach ID. */
    public Map<UUID, ExerciseSummaryDto> visible(Collection<UUID> ids, UUID ownerId) {
        return ids.isEmpty() ? Map.of() : library.visible(ids, ownerId);
    }

    /**
     * Übung zu einer Kennung des Modells: zurückgeführter Platzhalter (UUID-Text) oder Slug-ID. Eine zusammengeführte
     * Übung liefert ihr Ziel; unbekannt oder fremd: leer.
     */
    public Optional<UUID> resolve(String value, UUID ownerId) {
        if (value == null || value.isBlank()) {
            return Optional.empty();
        }
        String text = value.strip();
        try {
            return exercises.referenceable(ownerId, UUID.fromString(text));
        } catch (IllegalArgumentException e) {
            return library.listedBySlug(text).flatMap(found -> exercises.referenceable(ownerId, found.id()));
        }
    }

    /** Beste Übung zu einem Namen (eigene und für alle, wie die Suche); leer ohne Treffer. */
    public Optional<ExerciseSummaryDto> byName(String name, UUID ownerId, String language) {
        List<ExerciseSummaryDto> hits = library
            .search(new ExerciseLibraryService.SearchQuery(name, List.of(), List.of(), List.of(), List.of(), List.of(), language, 0, 5, ownerId))
            .items();
        String key = name.strip().toLowerCase(java.util.Locale.ROOT);
        return hits
            .stream()
            .filter(hit -> key.equals(lower(hit.nameDe())) || key.equals(lower(hit.nameEn())) || hit.aliases().stream().anyMatch(alias -> key.equals(lower(alias))))
            .findFirst()
            .or(() -> hits.stream().findFirst());
    }

    /** Gleicher Name (ohne Groß- und Kleinschreibung) in einer Sprache oder als Alias. */
    public Optional<ExerciseSummaryDto> exactName(String name, UUID ownerId, String language) {
        String key = name.strip().toLowerCase(java.util.Locale.ROOT);
        return library
            .search(new ExerciseLibraryService.SearchQuery(name, List.of(), List.of(), List.of(), List.of(), List.of(), language, 0, 10, ownerId))
            .items()
            .stream()
            .filter(hit -> key.equals(lower(hit.nameDe())) || key.equals(lower(hit.nameEn())) || hit.aliases().stream().anyMatch(alias -> key.equals(lower(alias))))
            .findFirst();
    }

    /** Kompakte Darstellung einer Übung für das Modell. */
    public Map<String, Object> compact(ExerciseSummaryDto exercise, AiRun run) {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("id", id(exercise, run));
        item.put("name", name(exercise, run.language()));
        item.put("muscleGroups", exercise.muscleGroups());
        item.put("equipment", exercise.equipment());
        item.put("category", exercise.category());
        item.put("trackingType", exercise.defaultTrackingType());
        return item;
    }

    private static String lower(String text) {
        return text == null ? "" : text.strip().toLowerCase(java.util.Locale.ROOT);
    }
}
