package app.gymprint.ai.service;

import app.gymprint.exercise.domain.WireValue;
import app.gymprint.profile.domain.AvoidedMovement;
import app.gymprint.profile.domain.BodyArea;
import app.gymprint.profile.domain.ExperienceLevel;
import app.gymprint.profile.domain.FitnessGoal;
import java.text.Normalizer;
import java.time.DayOfWeek;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Schritt 2 des Erstgesprächs (#111, docs/02 §3.7.14): ein Modellaufruf mit JSON-Schema ordnet die Antwort den Feldern
 * zu (je Feld nur gültige Werte, wörtliches Zitat, Sicherheit). {@link #parse} liest die Antwort tolerant und verwirft
 * alles außerhalb der Bereiche; {@link #fallback} erkennt ohne Modell die häufigsten Angaben („dreimal die Woche“, „eine
 * Stunde“, „Muskeln aufbauen“) und Gesundheitsangaben. Gesundheitsstellen findet {@link #healthPassages} deterministisch;
 * ohne Einwilligung gehen sie gar nicht erst an das Modell ({@link #withoutPassages}).
 */
final class OnboardingExtraction {

    static final int MIN_DAYS = 1;
    static final int MAX_DAYS = 7;
    static final int MIN_MINUTES = 15;
    static final int MAX_MINUTES = 180;
    static final int MAX_TRAINING_YEARS = 80;
    static final int MAX_TEXT = 120;
    static final int MAX_ITEMS = 5;
    /** Ab dieser Sicherheit gilt ein Wert als erkannt, darunter als unsicher. */
    static final double SURE = 0.6;
    /** Sicherheit der Erkennung ohne Modell. */
    static final double FALLBACK_CONFIDENCE = 0.75;
    /** Ersetzt Gesundheitsstellen in der Anfrage und, nach Ablehnung, in der gespeicherten Nachricht. */
    static final String REDACTED = "[…]";

    static final List<String> WEEKDAYS = List.of("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday");

    private OnboardingExtraction() {}

    /** Zuordnung eines Felds: gültiger Wert, Zitat (nur wörtlich aus der Antwort) und Sicherheit. */
    record Finding(Object value, String quote, double confidence) {}

    /**
     * Ergebnis der Extraktion.
     *
     * @param weeklyMinutes genannte Gesamtzeit je Woche (nur für die Widerspruchsregel, wird nicht gespeichert)
     * @param answer {@code yes}, {@code no} oder {@code null} als Antwort auf die gestellte Frage
     * @param enough „Reicht so, erstell den Plan“ (FA-ONB-07)
     * @param health die Antwort enthält Beschwerden oder Körperdaten
     * @param healthQuote Zitat des Modells zur Gesundheitsangabe (nur zur Ortung der Stelle)
     * @param goals alle genannten Ziele, in der Reihenfolge der Nennung (Regel „Ziele schließen sich aus“)
     * @param notes planungsrelevante Aussagen ohne passendes Feld (FA-ONB-11)
     */
    record Extraction(
        Map<OnboardingField, Finding> findings,
        Integer weeklyMinutes,
        String answer,
        boolean enough,
        boolean health,
        String healthQuote,
        List<String> goals,
        List<String> notes
    ) {
        static final Extraction NONE = new Extraction(Map.of(), null, null, false, false, null, List.of(), List.of());

        Extraction {
            findings = findings.isEmpty() ? Map.of() : new EnumMap<>(findings);
            goals = List.copyOf(goals);
            notes = List.copyOf(notes);
        }

        /** Modell zuerst; was es nicht erkannt hat, ergänzt die Erkennung ohne Modell. Gesundheit: eines von beiden genügt. */
        Extraction merge(Extraction fallback) {
            Map<OnboardingField, Finding> merged = new EnumMap<>(OnboardingField.class);
            merged.putAll(fallback.findings);
            merged.putAll(findings);
            List<String> allGoals = new ArrayList<>(goals.isEmpty() ? fallback.goals : goals);
            List<String> allNotes = new ArrayList<>(notes);
            return new Extraction(
                merged,
                weeklyMinutes != null ? weeklyMinutes : fallback.weeklyMinutes,
                answer != null ? answer : fallback.answer,
                enough || fallback.enough,
                health || fallback.health,
                healthQuote,
                allGoals,
                allNotes
            );
        }
    }

    // --- Anfrage ----------------------------------------------------------------------------------------------------

    /** Anfrage der Extraktion; {@code topic} beschreibt die gestellte Frage (Feld oder Art), {@code answer} ist maskiert. */
    static String prompt(String topic, String answer, String language) {
        boolean en = "en".equals(language);
        String instructions = en
            ? "Onboarding: extract details. Assign the user's answer to the fields. Only what the answer says explicitly, otherwise value null. quote: verbatim excerpt of the answer. confidence: 0 to 1. weeklyMinutes: total training time per week in minutes, if stated. answer: yes or no if the answer replies yes or no to the question, otherwise none. enough: true if the user wants no more questions and asks for the plan. health: true for complaints, injuries, illnesses or body data. goals: all goals mentioned. notes: statements important for planning without a matching field (e.g. an upcoming race)."
            : "Erstgespräch: Angaben extrahieren. Ordne die Antwort der Person den Feldern zu. Nur was die Antwort ausdrücklich sagt, sonst value null. quote: wörtlicher Ausschnitt der Antwort. confidence: 0 bis 1. weeklyMinutes: genannte Gesamtzeit pro Woche in Minuten. answer: yes oder no, wenn die Antwort die Frage mit Ja oder Nein beantwortet, sonst none. enough: true, wenn die Person keine weiteren Fragen möchte und um den Plan bittet. health: true bei Beschwerden, Verletzungen, Krankheiten oder Körperdaten. goals: alle genannten Ziele. notes: planungsrelevante Aussagen ohne passendes Feld (z. B. ein Wettkampf).";
        return instructions + "\n\n" + (en ? "Question about: " : "Frage zu: ") + topic + "\n" + (en ? "Answer: " : "Antwort: ") + answer;
    }

    static String format(String language) {
        return (
            ("en".equals(language) ? "Answer ONLY with JSON: " : "Antworte NUR mit JSON: ") +
            "{\"goal\": {\"value\": null, \"quote\": null, \"confidence\": null}, \"experience\": {...}, \"days_per_week\": {...}, \"session_minutes\": {...}, \"weeklyMinutes\": null, \"answer\": \"none\", \"enough\": false, \"health\": false, \"goals\": [], \"notes\": []}"
        );
    }

    /** JSON-Schema: je Feld ein Objekt aus {@code value} (typisiert, nullbar), {@code quote} und {@code confidence}. */
    static String schema(JsonMapper json) {
        Map<String, Object> properties = new LinkedHashMap<>();
        properties.put(OnboardingField.GOAL.wire(), field(nullableEnum(wires(FitnessGoal.class))));
        properties.put(OnboardingField.SECONDARY_GOAL.wire(), field(nullableEnum(wires(FitnessGoal.class))));
        properties.put(OnboardingField.EXPERIENCE.wire(), field(nullableEnum(wires(ExperienceLevel.class))));
        properties.put(OnboardingField.TRAINING_YEARS.wire(), field(Map.of("type", List.of("integer", "null"), "minimum", 0, "maximum", MAX_TRAINING_YEARS)));
        properties.put(OnboardingField.DAYS_PER_WEEK.wire(), field(Map.of("type", List.of("integer", "null"), "minimum", MIN_DAYS, "maximum", MAX_DAYS)));
        properties.put(OnboardingField.PREFERRED_DAYS.wire(), field(Map.of("type", List.of("array", "null"), "maxItems", 7, "items", Map.of("type", "string", "enum", WEEKDAYS))));
        properties.put(OnboardingField.SESSION_MINUTES.wire(), field(Map.of("type", List.of("integer", "null"), "minimum", MIN_MINUTES, "maximum", MAX_MINUTES)));
        properties.put(OnboardingField.GYM.wire(), field(Map.of("type", List.of("string", "null"), "maxLength", MAX_TEXT)));
        properties.put(OnboardingField.LOCATION_DETECTION.wire(), field(Map.of("type", List.of("boolean", "null"))));
        Map<String, Object> limitation = new LinkedHashMap<>();
        limitation.put("type", List.of("object", "null"));
        limitation.put("additionalProperties", false);
        limitation.put("required", List.of("bodyAreas", "avoidedMovements"));
        limitation.put(
            "properties",
            Map.of(
                "bodyAreas",
                Map.of("type", "array", "maxItems", MAX_ITEMS, "items", Map.of("type", "string", "enum", wires(BodyArea.class))),
                "avoidedMovements",
                Map.of("type", "array", "maxItems", MAX_ITEMS, "items", Map.of("type", "string", "enum", wires(AvoidedMovement.class)))
            )
        );
        properties.put(OnboardingField.LIMITATIONS.wire(), field(limitation));
        Map<String, Object> names = Map.of("type", "array", "maxItems", MAX_ITEMS, "items", Map.of("type", "string", "maxLength", 60));
        Map<String, Object> preferences = new LinkedHashMap<>();
        preferences.put("type", List.of("object", "null"));
        preferences.put("additionalProperties", false);
        preferences.put("required", List.of("favorites", "disliked"));
        preferences.put("properties", Map.of("favorites", names, "disliked", names));
        properties.put(OnboardingField.PREFERENCES.wire(), field(preferences));
        properties.put(OnboardingField.EXCLUSIONS.wire(), field(Map.of("type", List.of("array", "null"), "maxItems", MAX_ITEMS, "items", Map.of("type", "string", "maxLength", 60))));
        properties.put(OnboardingField.AUTO_UPDATE.wire(), field(Map.of("type", List.of("boolean", "null"))));
        properties.put("weeklyMinutes", Map.of("type", List.of("integer", "null"), "minimum", 0, "maximum", 7 * 24 * 60));
        properties.put("answer", Map.of("type", "string", "enum", List.of("yes", "no", "none")));
        properties.put("enough", Map.of("type", "boolean"));
        properties.put("health", Map.of("type", "boolean"));
        properties.put("healthQuote", Map.of("type", List.of("string", "null"), "maxLength", 300));
        properties.put("goals", Map.of("type", "array", "maxItems", 3, "items", Map.of("type", "string", "enum", wires(FitnessGoal.class))));
        properties.put("notes", Map.of("type", "array", "maxItems", 3, "items", Map.of("type", "string", "maxLength", 300)));
        Map<String, Object> schema = new LinkedHashMap<>();
        schema.put("type", "object");
        schema.put("additionalProperties", false);
        schema.put("required", List.copyOf(properties.keySet()));
        schema.put("properties", properties);
        return json.writeValueAsString(schema);
    }

    private static Map<String, Object> field(Map<String, Object> value) {
        Map<String, Object> field = new LinkedHashMap<>();
        field.put("type", "object");
        field.put("additionalProperties", false);
        field.put("required", List.of("value", "quote", "confidence"));
        field.put(
            "properties",
            Map.of("value", value, "quote", Map.of("type", List.of("string", "null"), "maxLength", 300), "confidence", Map.of("type", List.of("number", "null"), "minimum", 0, "maximum", 1))
        );
        return field;
    }

    private static Map<String, Object> nullableEnum(List<String> values) {
        List<Object> allowed = new ArrayList<>(values);
        allowed.add(null);
        Map<String, Object> schema = new LinkedHashMap<>();
        schema.put("type", List.of("string", "null"));
        schema.put("enum", allowed);
        return schema;
    }

    static <E extends Enum<E> & WireValue> List<String> wires(Class<E> type) {
        List<String> wires = new ArrayList<>();
        for (E constant : type.getEnumConstants()) {
            wires.add(constant.wire());
        }
        return wires;
    }

    // --- Antwort lesen ----------------------------------------------------------------------------------------------

    /**
     * Antwort des Modells, tolerant gelesen (deterministische Prüfung, docs/02 §3.7.14 Schritt 3): Werte außerhalb der
     * Bereiche und unbekannte Werte entfallen; ein Zitat, das nicht wörtlich in {@code original} steht, entfällt.
     */
    static Extraction parse(String output, String original, JsonMapper json) {
        if (output == null || output.isBlank()) {
            return Extraction.NONE;
        }
        String text = output.strip();
        int start = text.indexOf('{');
        int end = text.lastIndexOf('}');
        if (start < 0 || end <= start) {
            return Extraction.NONE;
        }
        JsonNode root;
        try {
            root = json.readTree(text.substring(start, end + 1));
        } catch (RuntimeException e) {
            return Extraction.NONE;
        }
        Map<OnboardingField, Finding> findings = new EnumMap<>(OnboardingField.class);
        for (OnboardingField field : OnboardingField.values()) {
            if (field == OnboardingField.NOTES) {
                continue;
            }
            JsonNode node = root.path(field.wire());
            if (!node.isObject()) {
                continue;
            }
            Object value = value(field, node.path("value"));
            if (value == null || (field == OnboardingField.LIMITATIONS && emptyLimitation(value))) {
                // Ein leeres Objekt statt null (schwache Modelle) ist keine Aussage „keine Einschränkungen“ und darf
                // bestehende Einschränkungen bei der Bestätigung nicht leeren
                continue;
            }
            double confidence = node.path("confidence").isNumber() ? Math.max(0, Math.min(1, node.path("confidence").asDouble())) : SURE;
            findings.put(field, new Finding(value, verbatim(node.path("quote"), original), confidence));
        }
        Integer weekly = root.path("weeklyMinutes").isIntegralNumber() ? root.path("weeklyMinutes").asInt() : null;
        if (weekly != null && (weekly <= 0 || weekly > 7 * 24 * 60)) {
            weekly = null;
        }
        String answer = root.path("answer").isString() ? root.path("answer").asString() : null;
        if (!"yes".equals(answer) && !"no".equals(answer)) {
            answer = null;
        }
        List<String> goals = new ArrayList<>();
        for (JsonNode goal : root.path("goals")) {
            if (goal.isString() && wires(FitnessGoal.class).contains(goal.asString()) && !goals.contains(goal.asString())) {
                goals.add(goal.asString());
            }
        }
        List<String> notes = new ArrayList<>();
        for (JsonNode note : root.path("notes")) {
            if (note.isString() && !note.asString().isBlank() && notes.size() < 3) {
                notes.add(limit(note.asString().strip(), 300));
            }
        }
        String healthQuote = root.path("healthQuote").isString() ? verbatim(root.path("healthQuote"), original) : null;
        return new Extraction(findings, weekly, answer, root.path("enough").asBoolean(false), root.path("health").asBoolean(false), healthQuote, goals, notes);
    }

    /** Gültiger Wert eines Felds oder {@code null}. */
    static Object value(OnboardingField field, JsonNode node) {
        if (node == null || node.isMissingNode() || node.isNull()) {
            return null;
        }
        return switch (field) {
            case GOAL, SECONDARY_GOAL -> enumValue(node, wires(FitnessGoal.class));
            case EXPERIENCE -> enumValue(node, wires(ExperienceLevel.class));
            case TRAINING_YEARS -> integer(node, 0, MAX_TRAINING_YEARS);
            case DAYS_PER_WEEK -> integer(node, MIN_DAYS, MAX_DAYS);
            case SESSION_MINUTES -> integer(node, MIN_MINUTES, MAX_MINUTES);
            case PREFERRED_DAYS -> {
                List<String> days = strings(node, WEEKDAYS, 7);
                yield days.isEmpty() ? null : days;
            }
            case GYM -> node.isString() && !node.asString().isBlank() ? limit(node.asString().strip(), MAX_TEXT) : null;
            case LOCATION_DETECTION, AUTO_UPDATE -> node.isBoolean() ? node.asBoolean() : null;
            case LIMITATIONS -> {
                if (!node.isObject()) {
                    yield null;
                }
                Map<String, Object> limitation = new LinkedHashMap<>();
                limitation.put("bodyAreas", strings(node.path("bodyAreas"), wires(BodyArea.class), MAX_ITEMS));
                limitation.put("avoidedMovements", strings(node.path("avoidedMovements"), wires(AvoidedMovement.class), MAX_ITEMS));
                yield limitation;
            }
            case PREFERENCES -> {
                if (!node.isObject()) {
                    yield null;
                }
                List<String> favorites = names(node.path("favorites"));
                List<String> disliked = names(node.path("disliked"));
                if (favorites.isEmpty() && disliked.isEmpty()) {
                    yield null;
                }
                Map<String, Object> preferences = new LinkedHashMap<>();
                preferences.put("favorites", favorites);
                preferences.put("disliked", disliked);
                yield preferences;
            }
            case EXCLUSIONS -> {
                List<String> names = names(node);
                yield names.isEmpty() ? null : names;
            }
            case NOTES -> null;
        };
    }

    private static boolean emptyLimitation(Object value) {
        return value instanceof Map<?, ?> map && map.get("bodyAreas") instanceof List<?> areas && areas.isEmpty() && map.get("avoidedMovements") instanceof List<?> movements && movements.isEmpty();
    }

    private static String enumValue(JsonNode node, List<String> allowed) {
        return node.isString() && allowed.contains(node.asString()) ? node.asString() : null;
    }

    private static Integer integer(JsonNode node, int min, int max) {
        if (!node.isNumber()) {
            return null;
        }
        double value = node.asDouble();
        if (value != Math.rint(value) || value < min || value > max) {
            return null;
        }
        return (int) value;
    }

    private static List<String> strings(JsonNode node, List<String> allowed, int max) {
        Set<String> values = new LinkedHashSet<>();
        for (JsonNode item : node) {
            if (item.isString() && allowed.contains(item.asString()) && values.size() < max) {
                values.add(item.asString());
            }
        }
        return List.copyOf(values);
    }

    private static List<String> names(JsonNode node) {
        List<String> names = new ArrayList<>();
        for (JsonNode item : node) {
            if (item.isString() && item.asString().strip().length() >= 3 && names.size() < MAX_ITEMS) {
                names.add(limit(item.asString().strip(), 60));
            }
        }
        return names;
    }

    /** Zitat nur, wenn es wörtlich (ohne Groß- und Kleinschreibung) in der Antwort steht. */
    static String verbatim(JsonNode quote, String original) {
        if (quote == null || !quote.isString() || quote.asString().isBlank() || original == null) {
            return null;
        }
        String text = quote.asString().strip();
        return original.toLowerCase(Locale.ROOT).contains(text.toLowerCase(Locale.ROOT)) ? limit(text, 300) : null;
    }

    static String limit(String text, int max) {
        return text.length() <= max ? text : text.substring(0, max - 1) + "…";
    }

    // --- Ohne Modell ------------------------------------------------------------------------------------------------

    private static final Map<String, Integer> NUMBERS = new LinkedHashMap<>();

    static {
        String[][] words = {
            { "ein", "1" },
            { "eins", "1" },
            { "einmal", "1" },
            { "once", "1" },
            { "one", "1" },
            { "zwei", "2" },
            { "zweimal", "2" },
            { "twice", "2" },
            { "two", "2" },
            { "drei", "3" },
            { "dreimal", "3" },
            { "three", "3" },
            { "vier", "4" },
            { "viermal", "4" },
            { "four", "4" },
            { "funf", "5" },
            { "funfmal", "5" },
            { "five", "5" },
            { "sechs", "6" },
            { "sechsmal", "6" },
            { "six", "6" },
            { "sieben", "7" },
            { "siebenmal", "7" },
            { "seven", "7" },
        };
        for (String[] word : words) {
            NUMBERS.put(word[0], Integer.parseInt(word[1]));
        }
    }

    private static final String NUMBER = "(\\d{1,3}|ein|eins|einmal|once|one|zwei|zweimal|twice|two|drei|dreimal|three|vier|viermal|four|funf|funfmal|five|sechs|sechsmal|six|sieben|siebenmal|seven)";

    private static final String WEEK = "(?:pro|in der|die|je|a|per|each|every|the|times a|times per)\\s+woche|(?:pro|in der|die|je|a|per|each|every|the)\\s+week|wochentlich|weekly";

    /** „dreimal die Woche“, „3x pro Woche“, „3 Tage die Woche“, „three times a week“. */
    private static final Pattern DAYS = Pattern.compile(
        "\\b" + NUMBER + "\\s*(?:x|mal|times|tage|days|trainingstage)?\\s*(?:" + WEEK + "|(?:in der |die |pro |a |per )?(?:woche|week))\\b"
    );

    /** „3 Tage“ ohne Woche. */
    private static final Pattern DAYS_ONLY = Pattern.compile("\\b" + NUMBER + "\\s*(?:tage|days|trainingstage)\\b");

    /** Wochenzeit: „zwei Stunden pro Woche“, „120 Minuten in der Woche“. */
    private static final Pattern WEEKLY = Pattern.compile("\\b(\\d{1,3}|zwei|drei|vier|funf|sechs|sieben|acht|zehn|two|three|four|five|six|eight|ten)\\s*(stunden|std|hours|h|minuten|min|minutes)\\s*(?:" + WEEK + ")\\b");

    private static final Pattern MINUTES = Pattern.compile("\\b(\\d{2,3})\\s*(?:min|minuten|minutes|mins)\\b");
    private static final Pattern HOUR_AND_HALF = Pattern.compile("\\b(?:eineinhalb|anderthalb|1[,.]5)\\s*(?:stunden|std|h|hours)\\b|\\b(?:an |one )?hour and a half\\b");
    private static final Pattern HALF_HOUR = Pattern.compile("\\b(?:halbe stunde|half an hour|half hour)\\b");
    private static final Pattern HOUR = Pattern.compile("\\b(?:eine|1|one|an)\\s*(?:stunde|std|hour)\\b");
    private static final Pattern HOURS = Pattern.compile("\\b(zwei|2|two)\\s*(?:stunden|std|hours)\\b");

    private static final Map<Pattern, String> GOALS = new LinkedHashMap<>();
    private static final Map<Pattern, String> EXPERIENCE = new LinkedHashMap<>();

    static {
        GOALS.put(Pattern.compile("muskel\\w*\\s*(?:auf\\s*)?(?:bauen|aufbauen|aufbau|zulegen)|muskelaufbau|masse aufbauen|build(?:ing)? muscle|hypertroph|bigger"), FitnessGoal.HYPERTROPHY.wire());
        GOALS.put(Pattern.compile("abnehmen|abzunehmen|fett\\s*(?:verlieren|abbauen|reduzieren)|gewicht verlieren|lose (?:weight|fat)|fat loss|weight loss"), FitnessGoal.FAT_LOSS.wire());
        GOALS.put(Pattern.compile("\\bkraft\\b|starker werden|kraftaufbau|maximalkraft|get stronger|\\bstrength\\b|\\bstronger\\b"), FitnessGoal.STRENGTH.wire());
        GOALS.put(Pattern.compile("ausdauer|kondition|\\bendurance\\b|\\bstamina\\b"), FitnessGoal.ENDURANCE.wire());
        GOALS.put(Pattern.compile("beweglich|mobilitat|\\bmobility\\b|flexib"), FitnessGoal.MOBILITY.wire());
        GOALS.put(Pattern.compile("\\bfit (?:werden|bleiben)\\b|allgemeine fitness|general fitness|stay fit|get fit"), FitnessGoal.GENERAL_FITNESS.wire());
        EXPERIENCE.put(Pattern.compile("anfanger|einsteiger|neuling|noch nie|fange gerade an|beginner|never trained|just starting"), ExperienceLevel.BEGINNER.wire());
        EXPERIENCE.put(Pattern.compile("fortgeschritten|einige jahre|ein paar jahre|intermediate|a few years"), ExperienceLevel.INTERMEDIATE.wire());
        EXPERIENCE.put(Pattern.compile("sehr erfahren|viele jahre|langjahrig|\\bprofi\\b|advanced|many years"), ExperienceLevel.ADVANCED.wire());
    }

    private static final Pattern YEARS = Pattern.compile("\\bseit\\s+(\\d{1,2})\\s+jahren\\b|\\bfor\\s+(\\d{1,2})\\s+years\\b|\\b(\\d{1,2})\\s+(?:jahre|years)\\s+(?:erfahrung|experience|training)\\b");

    private static final Set<String> YES = Set.of("ja", "jap", "jep", "jo", "gern", "gerne", "klar", "genau", "stimmt", "passt", "richtig", "ok", "okay", "yes", "yeah", "yep", "sure", "correct", "right", "ja bitte", "ja gerne", "ja klar", "yes please");
    private static final Set<String> NO = Set.of("nein", "nee", "ne", "no", "nope", "lieber nicht", "nicht", "keine", "kein", "nein danke", "no thanks", "none", "nichts", "nothing", "not really", "eher nicht");

    private static final Pattern ENOUGH = Pattern.compile("\\breicht (?:so|jetzt|mir)\\b|\\bdas reicht\\b|\\berstell(?:e)? (?:mir )?(?:jetzt )?(?:den|einen|meinen) plan\\b|\\bthat'?s enough\\b|\\benough questions\\b|\\b(?:create|make|build) (?:me )?(?:the|a|my) plan\\b");

    /**
     * Erkennung ohne Modell (Rückfall und Ergänzung): Tage, Dauer, Wochenzeit, Ziele, Erfahrung, Trainingsjahre,
     * Ja/Nein, „Reicht so“ und Gesundheitsangaben. Werte haben {@link #FALLBACK_CONFIDENCE}; Zitat ist die Fundstelle.
     */
    static Extraction fallback(String answer) {
        if (answer == null || answer.isBlank()) {
            return Extraction.NONE;
        }
        String text = normalize(answer);
        Map<OnboardingField, Finding> findings = new EnumMap<>(OnboardingField.class);
        Integer weekly = null;
        Matcher weeklyMatch = WEEKLY.matcher(text);
        String withoutWeekly = text;
        if (weeklyMatch.find()) {
            Integer amount = number(weeklyMatch.group(1));
            if (amount != null) {
                weekly = weeklyMatch.group(2).startsWith("min") ? amount : amount * 60;
            }
            withoutWeekly = text.substring(0, weeklyMatch.start()) + " " + text.substring(weeklyMatch.end());
        }
        Matcher days = DAYS.matcher(withoutWeekly);
        Matcher daysOnly = DAYS_ONLY.matcher(withoutWeekly);
        if (days.find()) {
            Integer value = number(days.group(1));
            if (value != null && value >= MIN_DAYS && value <= MAX_DAYS) {
                findings.put(OnboardingField.DAYS_PER_WEEK, new Finding(value, quote(answer, days.group()), FALLBACK_CONFIDENCE));
            }
        } else if (daysOnly.find()) {
            Integer value = number(daysOnly.group(1));
            if (value != null && value >= MIN_DAYS && value <= MAX_DAYS) {
                findings.put(OnboardingField.DAYS_PER_WEEK, new Finding(value, quote(answer, daysOnly.group()), FALLBACK_CONFIDENCE));
            }
        }
        Integer minutes = null;
        String minutesQuote = null;
        Matcher m;
        if ((m = HOUR_AND_HALF.matcher(withoutWeekly)).find()) {
            minutes = 90;
            minutesQuote = m.group();
        } else if ((m = HALF_HOUR.matcher(withoutWeekly)).find()) {
            minutes = 30;
            minutesQuote = m.group();
        } else if ((m = MINUTES.matcher(withoutWeekly)).find()) {
            minutes = Integer.parseInt(m.group(1));
            minutesQuote = m.group();
        } else if ((m = HOURS.matcher(withoutWeekly)).find()) {
            minutes = 120;
            minutesQuote = m.group();
        } else if ((m = HOUR.matcher(withoutWeekly)).find()) {
            minutes = 60;
            minutesQuote = m.group();
        }
        if (minutes != null && minutes >= MIN_MINUTES && minutes <= MAX_MINUTES) {
            findings.put(OnboardingField.SESSION_MINUTES, new Finding(minutes, quote(answer, minutesQuote), FALLBACK_CONFIDENCE));
        }
        List<String> goals = new ArrayList<>();
        Map<Integer, String> byPosition = new java.util.TreeMap<>();
        for (Map.Entry<Pattern, String> goal : GOALS.entrySet()) {
            Matcher found = goal.getKey().matcher(text);
            if (found.find()) {
                byPosition.putIfAbsent(found.start(), goal.getValue());
            }
        }
        for (String goal : byPosition.values()) {
            if (!goals.contains(goal)) {
                goals.add(goal);
            }
        }
        if (goals.size() == 1) {
            findings.put(OnboardingField.GOAL, new Finding(goals.getFirst(), null, FALLBACK_CONFIDENCE));
        }
        for (Map.Entry<Pattern, String> level : EXPERIENCE.entrySet()) {
            if (level.getKey().matcher(text).find()) {
                findings.put(OnboardingField.EXPERIENCE, new Finding(level.getValue(), null, FALLBACK_CONFIDENCE));
                break;
            }
        }
        Matcher years = YEARS.matcher(text);
        if (years.find()) {
            String group = years.group(1) != null ? years.group(1) : years.group(2) != null ? years.group(2) : years.group(3);
            int value = Integer.parseInt(group);
            if (value <= MAX_TRAINING_YEARS) {
                findings.put(OnboardingField.TRAINING_YEARS, new Finding(value, quote(answer, years.group()), FALLBACK_CONFIDENCE));
            }
        }
        String plain = text.replaceAll("[^\\p{L} ]", " ").replaceAll("\\s+", " ").strip();
        String answerWord = YES.contains(plain) ? "yes" : NO.contains(plain) ? "no" : null;
        boolean enough = ENOUGH.matcher(text).find();
        boolean health = !healthPassages(answer).isEmpty();
        return new Extraction(findings, weekly, answerWord, enough, health, null, goals, List.of());
    }

    /** Die Person bittet um den Plan („Reicht so, erstell den Plan“). */
    static boolean enough(String answer) {
        return answer != null && ENOUGH.matcher(normalize(answer)).find();
    }

    private static Integer number(String word) {
        if (word == null) {
            return null;
        }
        if (word.chars().allMatch(Character::isDigit)) {
            return Integer.parseInt(word);
        }
        Integer value = NUMBERS.get(word);
        if (value != null) {
            return value;
        }
        return switch (word) {
            case "acht", "eight" -> 8;
            case "zehn", "ten" -> 10;
            default -> null;
        };
    }

    /** Fundstelle im Original (gleiche Länge, da {@link #normalize} Zeichen nur ersetzt). */
    private static String quote(String original, String found) {
        if (found == null) {
            return null;
        }
        int at = normalize(original).indexOf(found);
        return at < 0 ? null : original.substring(at, Math.min(original.length(), at + found.length())).strip();
    }

    /**
     * Klein, Umlaute ohne Punkte, sonst Zeichen für Zeichen gleich lang wie das Original (damit Fundstellen auf das
     * Original zeigen): „ü“ → „u“, „ß“ → „s“.
     */
    static String normalize(String text) {
        StringBuilder out = new StringBuilder(text.length());
        for (int i = 0; i < text.length(); i++) {
            char c = Character.toLowerCase(text.charAt(i));
            if (c == 'ß') {
                out.append('s');
                continue;
            }
            String plain = Normalizer.normalize(String.valueOf(c), Normalizer.Form.NFD);
            char base = plain.charAt(0);
            out.append(Character.isLetter(base) ? base : c);
        }
        return out.toString();
    }

    // --- Gesundheitsangaben -----------------------------------------------------------------------------------------

    /** Beschwerde oder Erkrankung (allein genügt): „Probleme mit“, „Schmerzen“, „Bandscheibe“ … */
    private static final Pattern COMPLAINT = Pattern.compile(
        "schmerz|problem|beschwerde|verletz|kaputt|operiert|\\bop\\b|arthrose|tut weh|zwickt|empfindlich|instabil|entzund|bandscheibe|asthma|diabetes|bluthochdruck|herzproblem|herzfehler|schwanger|reha|\\bpain|\\bhurt|injur|\\bsore\\b|surgery|\\bissue|arthritis|pregnan|\\bdiscs?\\b|herniat|high blood pressure"
    );

    /** Körperdaten: „ich wiege 90 kg“, „1,80 m groß“, „bin 45 Jahre alt“. */
    private static final Pattern BODY_DATA = Pattern.compile(
        "\\bwiege\\b|\\b\\d{2,3}\\s?(?:kg|kilo)\\b|\\b\\d[,.]\\d{2}\\s?m\\b|\\b\\d{3}\\s?cm\\b|\\b\\d{2}\\s?jahre alt\\b|\\bweigh\\b|\\b\\d{2,3}\\s?(?:lbs|pounds)\\b|\\b\\d{2} years old\\b|\\bkorperfett|\\bbody fat"
    );

    /** Verneinte Beschwerden („keine Beschwerden“, „kein Problem“) zählen nicht. */
    private static final Pattern NEGATED = Pattern.compile(
        "\\b(?:kein\\w*|ohne|no|without|not any)\\s+(?:\\w+\\s+)?(?:problem\\w*|beschwerden|schmerz\\w*|verletzung\\w*|pain|injur\\w*|issues?)"
    );

    /** Teilsatzgrenzen; Komma und Punkt zwischen Ziffern („1,80 m“, „82.5 kg“) trennen nicht. */
    private static final Pattern CLAUSE_BREAK = Pattern.compile("[!?;\\n]|(?<!\\d)[.,]|[.,](?!\\d)|\\s(?:und|aber|sowie|and|but)\\s");

    /**
     * Teilsätze der Antwort mit Gesundheitsangaben, als Positionen im Original ({@code [start, end)}). Teilsätze trennen
     * Satzzeichen und „und“/„aber“; ein Körperteil allein („breiter Rücken“) zählt nicht, nur mit Beschwerde.
     */
    static List<int[]> healthPassages(String answer) {
        List<int[]> passages = new ArrayList<>();
        if (answer == null || answer.isBlank()) {
            return passages;
        }
        String text = normalize(answer);
        Matcher breaks = CLAUSE_BREAK.matcher(text);
        int from = 0;
        List<int[]> clauses = new ArrayList<>();
        while (breaks.find()) {
            clauses.add(new int[] { from, breaks.start() });
            from = breaks.end();
        }
        clauses.add(new int[] { from, text.length() });
        for (int[] clause : clauses) {
            String part = NEGATED.matcher(text.substring(clause[0], clause[1])).replaceAll(" ");
            if (COMPLAINT.matcher(part).find() || BODY_DATA.matcher(part).find()) {
                int start = clause[0];
                int end = clause[1];
                while (start < end && Character.isWhitespace(answer.charAt(start))) {
                    start++;
                }
                while (end > start && Character.isWhitespace(answer.charAt(end - 1))) {
                    end--;
                }
                if (end > start) {
                    passages.add(new int[] { start, end });
                }
            }
        }
        return passages;
    }

    /** Antwort ohne die Stellen (für die Anfrage ohne Einwilligung und die Schwärzung nach Ablehnung). */
    static String withoutPassages(String answer, List<int[]> passages) {
        if (passages.isEmpty()) {
            return answer;
        }
        List<int[]> sorted = new ArrayList<>(passages);
        sorted.sort((a, b) -> Integer.compare(a[0], b[0]));
        StringBuilder out = new StringBuilder();
        int at = 0;
        for (int[] passage : sorted) {
            int start = Math.max(at, Math.min(passage[0], answer.length()));
            int end = Math.max(start, Math.min(passage[1], answer.length()));
            out.append(answer, at, start).append(REDACTED);
            at = end;
        }
        out.append(answer.substring(at));
        return out.toString();
    }

    private static final Map<Pattern, List<String>> AREAS = new LinkedHashMap<>();

    static {
        AREAS.put(Pattern.compile("(?:linke\\w*|links)\\s+schulter|schulter\\w*\\s+links|left shoulder"), List.of(BodyArea.SHOULDER_LEFT.wire()));
        AREAS.put(Pattern.compile("(?:rechte\\w*|rechts)\\s+schulter|schulter\\w*\\s+rechts|right shoulder"), List.of(BodyArea.SHOULDER_RIGHT.wire()));
        AREAS.put(Pattern.compile("schulter|shoulder"), List.of(BodyArea.SHOULDER_LEFT.wire(), BodyArea.SHOULDER_RIGHT.wire()));
        AREAS.put(Pattern.compile("(?:linke\\w*|links)\\s+knie|knie\\w*\\s+links|left knee"), List.of(BodyArea.KNEE_LEFT.wire()));
        AREAS.put(Pattern.compile("(?:rechte\\w*|rechts)\\s+knie|knie\\w*\\s+rechts|right knee"), List.of(BodyArea.KNEE_RIGHT.wire()));
        AREAS.put(Pattern.compile("knie|knee"), List.of(BodyArea.KNEE_LEFT.wire(), BodyArea.KNEE_RIGHT.wire()));
        AREAS.put(Pattern.compile("nacken|halswirbel|\\bneck"), List.of(BodyArea.NECK.wire()));
        AREAS.put(Pattern.compile("ellbogen|ellenbogen|elbow"), List.of(BodyArea.ELBOW.wire()));
        AREAS.put(Pattern.compile("handgelenk|wrist"), List.of(BodyArea.WRIST.wire()));
        AREAS.put(Pattern.compile("obere[rn] rucken|brustwirbel|upper back"), List.of(BodyArea.UPPER_BACK.wire()));
        AREAS.put(Pattern.compile("(?<!oberer |oberen |upper )(?:rucken|\\bback\\b)|bandscheibe|lendenwirbel|\\bdisc\\b"), List.of(BodyArea.LOWER_BACK.wire()));
        AREAS.put(Pattern.compile("hufte|\\bhip"), List.of(BodyArea.HIP.wire()));
        AREAS.put(Pattern.compile("knochel|sprunggelenk|ankle"), List.of(BodyArea.ANKLE.wire()));
        AREAS.put(Pattern.compile("herz|blutdruck|heart|blood pressure"), List.of(BodyArea.CARDIOVASCULAR.wire()));
    }

    /**
     * Körperbereiche einer Gesundheitsstelle ohne Modell (nach der Einwilligung): Seite, wenn genannt, sonst beide. Die
     * erste passende Regel je Körperteil gewinnt.
     */
    static List<String> bodyAreas(String passage) {
        Set<String> areas = new LinkedHashSet<>();
        if (passage == null) {
            return List.of();
        }
        String text = normalize(passage);
        Set<String> parts = new LinkedHashSet<>();
        for (Map.Entry<Pattern, List<String>> area : AREAS.entrySet()) {
            String part = area.getValue().getFirst().replaceAll("_(left|right)$", "");
            if (parts.contains(part)) {
                continue;
            }
            if (area.getKey().matcher(text).find()) {
                areas.addAll(area.getValue());
                parts.add(part);
            }
        }
        return List.copyOf(areas);
    }

    /** Wochentage als {@link DayOfWeek}. */
    static List<DayOfWeek> weekdays(List<String> days) {
        List<DayOfWeek> result = new ArrayList<>();
        for (String day : days) {
            int index = WEEKDAYS.indexOf(day);
            if (index >= 0) {
                result.add(DayOfWeek.of(index + 1));
            }
        }
        return result;
    }
}
