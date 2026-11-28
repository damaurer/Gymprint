package app.gymprint.ai.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.ExerciseSummaryDto;
import app.gymprint.gym.domain.GymSearchText;
import app.gymprint.gym.service.GymDtos;
import app.gymprint.gym.service.GymService;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Component;

/**
 * Löst Freitext aus dem Erstgespräch deterministisch auf (#111, docs/02 §3.7.14 Schritt 3): Gym-Angaben über die
 * Gym-Suche aus #80 (ein Treffer: festes Gym; genau benannter Anbieter: Anbieter; mehrere Treffer: Auswahlfrage; keiner:
 * nicht gefunden) und Übungsnamen über die Bibliothek ({@link ExerciseService#existing}). Das Modell wählt nichts aus.
 */
@Component
class OnboardingResolver {

    /** Höchstens so viele Gyms in der Auswahlfrage. */
    static final int MAX_CANDIDATES = 4;

    private final GymService gyms;
    private final ExerciseService exercises;

    OnboardingResolver(GymService gyms, ExerciseService exercises) {
        this.gyms = gyms;
        this.exercises = exercises;
    }

    /** Gym-Angabe als Wert {@code {kind: gym|provider|choice|unknown, id, name, candidates}}. */
    Map<String, Object> gym(UUID ownerId, String text) {
        String query = GymSearchText.normalize(text);
        Map<String, Object> value = new LinkedHashMap<>();
        if (query == null || query.isBlank()) {
            value.put("kind", "unknown");
            return value;
        }
        List<GymDtos.ProviderDto> providers = gyms.providers(text, 3);
        for (GymDtos.ProviderDto provider : providers) {
            if (query.equals(GymSearchText.normalize(provider.name()))) {
                value.put("kind", "provider");
                value.put("id", provider.id().toString());
                value.put("name", provider.name());
                return value;
            }
        }
        List<GymDtos.GymDto> found = gyms.search(ownerId, text, null, null, 0, MAX_CANDIDATES + 1).items();
        if (found.size() == 1) {
            return chosen("gym", found.getFirst().id(), label(found.getFirst()));
        }
        if (found.isEmpty()) {
            if (providers.size() == 1) {
                return chosen("provider", providers.getFirst().id(), providers.getFirst().name());
            }
            value.put("kind", "unknown");
            return value;
        }
        List<Map<String, Object>> candidates = new ArrayList<>();
        for (GymDtos.GymDto gym : found.subList(0, Math.min(MAX_CANDIDATES, found.size()))) {
            Map<String, Object> candidate = new LinkedHashMap<>();
            candidate.put("kind", "gym");
            candidate.put("id", gym.id().toString());
            candidate.put("name", label(gym));
            candidates.add(candidate);
        }
        value.put("kind", "choice");
        value.put("candidates", candidates);
        return value;
    }

    /** Gewähltes Gym prüfen (Korrektur durch Antippen): nur lesbare Gyms bzw. bekannte Anbieter. */
    Optional<Map<String, Object>> gymById(UUID ownerId, String kind, UUID id) {
        if ("gym".equals(kind)) {
            return gyms.readable(ownerId, id).map(gym -> chosen("gym", gym.id(), label(gym)));
        }
        if ("provider".equals(kind)) {
            return gyms.activeProvider(id).map(provider -> chosen("provider", provider.id(), provider.name()));
        }
        return Optional.empty();
    }

    private static Map<String, Object> chosen(String kind, UUID id, String name) {
        Map<String, Object> value = new LinkedHashMap<>();
        value.put("kind", kind);
        value.put("id", id.toString());
        value.put("name", name);
        return value;
    }

    private static String label(GymDtos.GymDto gym) {
        return gym.city() == null || gym.city().isBlank() ? gym.name() : gym.name() + " (" + gym.city() + ")";
    }

    /** Übungsnamen: gefunden als {@code {id, name}}, sonst unter {@code unresolved}. */
    Resolved exercises(UUID ownerId, List<?> names, String language) {
        List<Map<String, Object>> found = new ArrayList<>();
        List<String> unresolved = new ArrayList<>();
        for (Object item : names) {
            String name = String.valueOf(item);
            ExerciseService.Matches matches = exercises.existing(ownerId, List.of(name));
            ExerciseSummaryDto match = !matches.same().isEmpty() ? matches.same().getFirst() : !matches.similar().isEmpty() ? matches.similar().getFirst() : null;
            if (match == null) {
                unresolved.add(name);
                continue;
            }
            if (found.stream().noneMatch(entry -> match.id().toString().equals(entry.get("id")))) {
                Map<String, Object> entry = new LinkedHashMap<>();
                entry.put("id", match.id().toString());
                entry.put("name", "en".equals(language) && match.nameEn() != null ? match.nameEn() : match.nameDe());
                found.add(entry);
            }
        }
        return new Resolved(found, unresolved);
    }

    record Resolved(List<Map<String, Object>> found, List<String> unresolved) {}
}
