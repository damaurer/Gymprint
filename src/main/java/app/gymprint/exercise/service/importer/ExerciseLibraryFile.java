package app.gymprint.exercise.service.importer;

import app.gymprint.exercise.domain.Category;
import app.gymprint.exercise.domain.DescriptionGap;
import app.gymprint.exercise.domain.DescriptionOrigin;
import app.gymprint.exercise.domain.Difficulty;
import app.gymprint.exercise.domain.Equipment;
import app.gymprint.exercise.domain.MovementPattern;
import app.gymprint.exercise.domain.MuscleGroup;
import app.gymprint.exercise.domain.ReviewStatus;
import app.gymprint.exercise.domain.TrackingType;
import app.gymprint.exercise.domain.WireValue;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Datendatei des Grundbestands ({@code docs/daten/uebungen-grundbestand.json}, Aufbau in docs/06 §2), geprüft und in
 * normierte Werte übersetzt. Ein unbekannter Wert, eine doppelte ID oder ein fehlendes Pflichtfeld bricht den Import ab,
 * bevor etwas geschrieben wird: lieber kein Start als eine halb importierte Bibliothek.
 */
public record ExerciseLibraryFile(String version, List<Source> sources, List<Entry> exercises) {

    /** ID-Konvention aus docs/01 §5: englisch, kebab-case, Präfix {@code ex-}. */
    private static final Pattern SLUG = Pattern.compile("ex-[a-z0-9]+(-[a-z0-9]+)*");

    /** Quelle, deren Texte nicht übernommen werden (E-55): Beschreibungen nur vom Trainer oder der Administration. */
    static final String WGER = "wger";

    public record Source(String source, String name, String url, String license) {}

    public record Entry(
        String slug,
        String nameDe,
        String nameEn,
        boolean nameDeTranslated,
        String descriptionDe,
        String descriptionEn,
        DescriptionOrigin descriptionDeOrigin,
        DescriptionOrigin descriptionEnOrigin,
        DescriptionGap descriptionGap,
        List<String> aliases,
        Category category,
        MovementPattern movementPattern,
        Equipment equipment,
        List<MuscleGroup> muscleGroups,
        Difficulty difficulty,
        TrackingType defaultTrackingType,
        List<TrackingType> trackingTypes,
        boolean unilateral,
        String source,
        String sourceRef,
        String license,
        String licenseAuthor,
        ReviewStatus reviewStatus
    ) {}

    public static ExerciseLibraryFile read(InputStream input) throws IOException {
        JsonNode root = JsonMapper.builder().build().readTree(input);
        String version = required(root, "version", "file");

        List<Source> sources = new ArrayList<>();
        Set<String> sourceIds = new HashSet<>();
        for (JsonNode node : root.path("quellen")) {
            String id = required(node, "id", "quellen");
            if (!sourceIds.add(id)) {
                throw new IllegalArgumentException("duplicate source " + id);
            }
            sources.add(new Source(id, required(node, "name", id), optional(node, "url"), required(node, "lizenz", id)));
        }

        List<Entry> exercises = new ArrayList<>();
        Set<String> slugs = new HashSet<>();
        for (JsonNode node : root.path("exercises")) {
            String slug = required(node, "id", "exercises");
            if (!SLUG.matcher(slug).matches()) {
                throw new IllegalArgumentException("invalid id " + slug);
            }
            if (!slugs.add(slug)) {
                throw new IllegalArgumentException("duplicate id " + slug);
            }
            String source = required(node, "source", slug);
            if (!sourceIds.contains(source)) {
                throw new IllegalArgumentException("unknown source " + source + " in " + slug);
            }
            List<MuscleGroup> muscles = values(node, "muscleGroups", MuscleGroup.class, slug);
            List<TrackingType> trackingTypes = values(node, "allowedTrackingTypes", TrackingType.class, slug);
            TrackingType defaultTrackingType = value(node, "trackingType", TrackingType.class, slug);
            if (muscles.isEmpty() || trackingTypes.isEmpty() || !trackingTypes.contains(defaultTrackingType)) {
                throw new IllegalArgumentException("muscle groups or tracking types incomplete in " + slug);
            }
            String difficulty = optional(node, "difficulty");
            String descriptionDe = optional(node, "descriptionDe");
            String descriptionEn = optional(node, "descriptionEn");
            String gap = optional(node, "descriptionGap");
            exercises.add(
                new Entry(
                    slug,
                    required(node, "nameDe", slug),
                    required(node, "nameEn", slug),
                    "uebersetzt".equals(optional(node, "nameDeSource")),
                    descriptionDe,
                    descriptionEn,
                    descriptionOrigin(descriptionDe, optional(node, "descriptionDeSource"), source, slug),
                    descriptionOrigin(descriptionEn, optional(node, "descriptionEnSource"), source, slug),
                    gap == null ? null : DescriptionGap.ofFile(gap),
                    strings(node, "aliases"),
                    value(node, "category", Category.class, slug),
                    value(node, "movementPattern", MovementPattern.class, slug),
                    value(node, "equipment", Equipment.class, slug),
                    muscles,
                    difficulty == null ? null : WireValue.parse(Difficulty.class, difficulty),
                    defaultTrackingType,
                    trackingTypes,
                    node.path("unilateral").asBoolean(false),
                    source,
                    optional(node, "sourceId"),
                    required(node, "license", slug),
                    optional(node, "licenseAuthor"),
                    reviewStatus(required(node, "reviewStatus", slug), slug)
                )
            );
        }
        if (exercises.isEmpty()) {
            throw new IllegalArgumentException("no exercises");
        }
        return new ExerciseLibraryFile(version, List.copyOf(sources), List.copyOf(exercises));
    }

    /**
     * Herkunft eines Textes (#104, ADR 0077): ohne Angabe gilt ein vorhandener Text als aus der Quelle übernommen.
     * Texte aus wger gibt es nicht (E-55); eine Herkunft ohne Text ist ein Fehler der Datei.
     */
    private static DescriptionOrigin descriptionOrigin(String text, String value, String source, String slug) {
        if (text == null) {
            if (value != null) {
                throw new IllegalArgumentException("description source without text in " + slug);
            }
            return null;
        }
        DescriptionOrigin origin = value == null ? DescriptionOrigin.SOURCE : DescriptionOrigin.ofFile(value);
        if (origin == DescriptionOrigin.SOURCE && WGER.equals(source)) {
            throw new IllegalArgumentException("wger description text in " + slug);
        }
        return origin;
    }

    private static ReviewStatus reviewStatus(String value, String slug) {
        return switch (value) {
            case "geprueft" -> ReviewStatus.REVIEWED;
            case "ungeprueft" -> ReviewStatus.UNREVIEWED;
            default -> throw new IllegalArgumentException("unknown reviewStatus " + value + " in " + slug);
        };
    }

    private static String required(JsonNode node, String field, String context) {
        String value = optional(node, field);
        if (value == null) {
            throw new IllegalArgumentException("missing " + field + " in " + context);
        }
        return value;
    }

    private static String optional(JsonNode node, String field) {
        JsonNode value = node.get(field);
        if (value == null || value.isNull()) {
            return null;
        }
        String text = value.asString().strip();
        return text.isEmpty() ? null : text;
    }

    private static <E extends Enum<E> & WireValue> E value(JsonNode node, String field, Class<E> type, String slug) {
        return WireValue.parse(type, required(node, field, slug));
    }

    private static <E extends Enum<E> & WireValue> List<E> values(JsonNode node, String field, Class<E> type, String slug) {
        List<E> values = new ArrayList<>();
        for (String value : strings(node, field)) {
            E parsed = WireValue.parse(type, value);
            if (values.contains(parsed)) {
                throw new IllegalArgumentException("duplicate " + field + " in " + slug);
            }
            values.add(parsed);
        }
        return List.copyOf(values);
    }

    private static List<String> strings(JsonNode node, String field) {
        List<String> values = new ArrayList<>();
        for (JsonNode value : node.path(field)) {
            String text = value.asString().strip();
            if (!text.isEmpty() && !values.contains(text)) {
                values.add(text);
            }
        }
        return List.copyOf(values);
    }
}
