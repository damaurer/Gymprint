package app.gymprint.exercise.service;

import app.gymprint.exercise.domain.ExerciseSearchText;
import app.gymprint.exercise.repository.ExerciseLibraryStore;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

/**
 * Zuordnung fremder Übungsverweise zur Bibliothek für den LOCALlift-Umzug (#95, MIG-02), mit derselben Logik wie der
 * Plan-Import im Client (#63, {@code resolveImport} in {@code core/plans/plan-file.ts}): zuerst die Slug-ID bzw. die
 * LOCALlift-ID ({@code source = 'locallift'}, {@code source_ref}), sonst der Name (Deutsch, Englisch) und danach ein
 * Aliasname einer sichtbaren Übung für alle. Zusammengeführte Übungen zeigen auf ihr Ziel. Gilt für einen Importlauf.
 */
public final class LibraryMatcher {

    /** Zugeordnete Übung mit den Angaben, die ein Plan oder eine Einheit braucht. */
    public record Match(UUID id, String nameDe, String nameEn, String defaultTrackingType, List<String> trackingTypes) {}

    private static final List<String> LISTED_STATUS = List.of("reviewed", "unreviewed");

    private final Map<UUID, ExerciseLibraryStore.Row> byId = new HashMap<>();
    private final Map<String, ExerciseLibraryStore.Row> bySlug = new HashMap<>();
    private final Map<String, ExerciseLibraryStore.Row> byLocalift = new HashMap<>();
    private final Map<String, ExerciseLibraryStore.Row> byName = new HashMap<>();

    LibraryMatcher(List<ExerciseLibraryStore.Row> rows) {
        for (ExerciseLibraryStore.Row row : rows) {
            byId.put(row.id(), row);
            bySlug.put(row.slug(), row);
            if ("locallift".equals(row.source()) && row.sourceRef() != null) {
                byLocalift.putIfAbsent(row.sourceRef(), row);
            }
        }
        List<ExerciseLibraryStore.Row> listed = rows.stream().filter(row -> row.active() && LISTED_STATUS.contains(row.reviewStatus())).toList();
        for (ExerciseLibraryStore.Row row : listed) {
            putName(row.nameDe(), row);
            putName(row.nameEn(), row);
        }
        for (ExerciseLibraryStore.Row row : listed) {
            row.aliases().forEach(alias -> putName(alias, row));
        }
    }

    private void putName(String name, ExerciseLibraryStore.Row row) {
        String key = key(name);
        if (!key.isEmpty()) {
            byName.putIfAbsent(key, row);
        }
    }

    /** Übung mit dieser Slug-ID oder LOCALlift-ID. */
    public Optional<Match> byId(String localiftId) {
        if (localiftId == null) {
            return Optional.empty();
        }
        return Optional.ofNullable(bySlug.get(localiftId)).or(() -> Optional.ofNullable(byLocalift.get(localiftId))).map(this::target);
    }

    /** Erste sichtbare Übung, deren Name oder Aliasname einem der Namen entspricht (normalisiert wie die Suche). */
    public Optional<Match> byNames(List<String> names) {
        for (String name : names) {
            ExerciseLibraryStore.Row row = byName.get(key(name));
            if (row != null) {
                return Optional.of(target(row));
            }
        }
        return Optional.empty();
    }

    /** Ähnlichste Übung zu einem freien Namen mit Sicherheit 0 bis 1 (Regel, kein Sprachmodell). */
    public record Similar(Match match, double score) {}

    /**
     * Ähnlichste sichtbare Übung nach Name oder Aliasname: Dice-Koeffizient über Zeichen-Trigramme der normalisierten
     * Namen. Leer, wenn kein Name mindestens {@code minimum} erreicht. Für Vorschläge in der Prüfliste (#134).
     */
    public Optional<Similar> mostSimilar(String name, double minimum) {
        String key = key(name);
        if (key.isEmpty()) {
            return Optional.empty();
        }
        java.util.Set<String> grams = trigrams(key);
        ExerciseLibraryStore.Row best = null;
        String bestKey = null;
        double bestScore = 0;
        for (Map.Entry<String, ExerciseLibraryStore.Row> entry : byName.entrySet()) {
            java.util.Set<String> other = trigrams(entry.getKey());
            int common = 0;
            for (String gram : grams) {
                if (other.contains(gram)) {
                    common++;
                }
            }
            double score = 2.0 * common / (grams.size() + other.size());
            if (score > bestScore || (score == bestScore && bestKey != null && entry.getKey().compareTo(bestKey) < 0)) {
                bestScore = score;
                bestKey = entry.getKey();
                best = entry.getValue();
            }
        }
        return best == null || bestScore < minimum ? Optional.empty() : Optional.of(new Similar(target(best), bestScore));
    }

    private static java.util.Set<String> trigrams(String key) {
        String padded = "  " + key + " ";
        java.util.Set<String> grams = new java.util.HashSet<>();
        for (int i = 0; i + 3 <= padded.length(); i++) {
            grams.add(padded.substring(i, i + 3));
        }
        return grams;
    }

    private Match target(ExerciseLibraryStore.Row row) {
        ExerciseLibraryStore.Row target = row;
        // Ketten zieht die Administration flach; die Grenze schützt nur vor Schleifen in fehlerhaften Daten
        for (int i = 0; i < 10 && target.mergedIntoId() != null && byId.containsKey(target.mergedIntoId()); i++) {
            target = byId.get(target.mergedIntoId());
        }
        return new Match(target.id(), target.nameDe(), target.nameEn(), target.defaultTrackingType(), target.trackingTypes());
    }

    private static String key(String name) {
        return name == null ? "" : ExerciseSearchText.normalize(name);
    }
}
