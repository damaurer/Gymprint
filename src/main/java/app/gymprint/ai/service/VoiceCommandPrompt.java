package app.gymprint.ai.service;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Prompt, Schema und tolerantes Lesen der Befehlsauswertung (#113, docs/02 §4.3a Stufe 3, ADR 0086): genau eine
 * Absicht aus einer festen Liste mit Werten und Sicherheit. Die Namen der Absichten und Felder sind die des Clients
 * ({@code VoiceIntent} in {@code voice-command.ts}), damit der Client das Ergebnis über dieselbe Ausführung laufen
 * lässt wie die Grundbefehle. Alles, was nicht in die Liste passt, wird zu {@code none}.
 */
final class VoiceCommandPrompt {

    /** Feste Liste der Absichten (docs/02 §4.3a), Namen wie im Client; {@code coach} = Frage an den Trainer. */
    static final List<String> INTENTS = List.of(
        "complete",
        "set",
        "delta",
        "correct",
        "lastTime",
        "skipRest",
        "extendRest",
        "next",
        "previous",
        "skip",
        "replace",
        "addSet",
        "undo",
        "ask",
        "start",
        "stop",
        "round",
        "side",
        "equipment",
        "end",
        "yes",
        "no",
        "coach",
        "none"
    );
    static final List<String> KINDS = List.of("weight", "reps", "time", "distance", "level", "rounds");
    static final List<String> UNITS = List.of("kg", "lbs", "s", "min", "m", "km");
    static final List<String> REASONS = List.of("equipment_busy", "equipment_broken", "equipment_missing", "pain", "no_time", "no_motivation", "other");
    static final List<String> QUESTIONS = List.of("remaining", "next", "lastTime");
    static final List<String> SIDES = List.of("left", "right");
    /** Felder eines Satzes, wie der Client sie führt; andere Schlüssel im Zusammenhang entfallen. */
    static final Set<String> VALUE_FIELDS = Set.of(
        "weightKg",
        "reps",
        "durationSeconds",
        "distanceMeters",
        "rounds",
        "intensityValue",
        "inclinePercent",
        "calories",
        "heartRate"
    );

    static final int MAX_VALUES = 4;
    static final int MAX_NAME = 40;
    static final int MAX_SETTING = 20;
    static final double MIN_VALUE = -1_000;
    static final double MAX_VALUE = 100_000;
    static final int MAX_EXTEND_SECONDS = 3_600;
    /** Absichten, die ohne Werte nichts bedeuten. */
    private static final Set<String> NEED_VALUES = Set.of("set", "delta", "correct", "side");

    private VoiceCommandPrompt() {}

    /** Systemanweisung, gleich für beide Sprachen (die Absichten sind sprachunabhängig). */
    static String system() {
        return String.join(
            "\n",
            "You interpret one spoken command during a strength workout. The user may speak German or English. Answer with exactly one intent from the list and the values it needs. You cannot save anything; the app checks and executes.",
            "Intents:",
            "- complete: finish the current set; values only if spoken (\"acht mal achtzig\" = reps 8 and weight 80); planned=true for \"as planned\" / \"wie geplant\".",
            "- set: change values of the current set without finishing it (\"zehn Wiederholungen\", \"82,5\").",
            "- delta: change values by an amount (\"plus 2,5\" = weight 2.5, \"two reps less\" = reps -2). During rest, a time value extends the rest.",
            "- correct: change the last logged set (\"das waren nur sieben, nicht acht\" = reps 7, \"last set was 75 kilos\").",
            "- lastTime: take the values of the last workout and finish the set.",
            "- skipRest, extendRest (seconds), next, previous (exercise), replace (exercise), addSet (one more set), undo, end (finish workout).",
            "- skip: skip the exercise with reason " + String.join(", ", REASONS) + ".",
            "- ask: question about the workout; question = remaining (sets left), next (what comes next), lastTime (values last time).",
            "- start, stop (timer), round (round or minute done).",
            "- side: values for one side of a unilateral set (side left or right).",
            "- equipment: machine setting; name = setting name (e.g. Sitz, seat), setting = value as said (e.g. \"5\").",
            "- yes, no: answer to an open confirmation question.",
            "- coach: any other question or request for the coach (technique, plan, nutrition, motivation).",
            "- none: not a command (chatter, unclear).",
            "Values: value as a number, kind = " + String.join("|", KINDS) + ", unit = " + String.join("|", UNITS) + " or null. Without a unit, decide the kind from the context (tracking type, shown values).",
            "confidence: 0 to 1, how sure you are that this is what the user meant. Use below 0.6 if the text is ambiguous or a value looks misheard."
        );
    }

    /** Anweisung zur Form der Antwort (für Anbieter ohne native strukturierte Ausgabe). */
    static String format() {
        return "Answer ONLY with JSON: {\"intent\": \"none\", \"values\": [{\"value\": 8, \"kind\": \"reps\", \"unit\": null}], \"seconds\": null, \"reason\": null, \"question\": null, \"side\": null, \"name\": null, \"setting\": null, \"planned\": false, \"confidence\": 0.9}";
    }

    /** JSON-Schema der Antwort; alle Felder Pflicht, offene als {@code null}. */
    static String schema(JsonMapper json) {
        Map<String, Object> value = new LinkedHashMap<>();
        value.put("type", "object");
        value.put("additionalProperties", false);
        value.put("required", List.of("value", "kind", "unit"));
        value.put(
            "properties",
            Map.of("value", Map.of("type", "number"), "kind", nullableEnum(KINDS), "unit", nullableEnum(UNITS))
        );
        Map<String, Object> properties = new LinkedHashMap<>();
        properties.put("intent", Map.of("type", "string", "enum", INTENTS));
        properties.put("values", Map.of("type", "array", "maxItems", MAX_VALUES, "items", value));
        properties.put("seconds", Map.of("type", List.of("integer", "null"), "minimum", 1, "maximum", MAX_EXTEND_SECONDS));
        properties.put("reason", nullableEnum(REASONS));
        properties.put("question", nullableEnum(QUESTIONS));
        properties.put("side", nullableEnum(SIDES));
        properties.put("name", Map.of("type", List.of("string", "null"), "maxLength", MAX_NAME));
        properties.put("setting", Map.of("type", List.of("string", "null"), "maxLength", MAX_SETTING));
        properties.put("planned", Map.of("type", "boolean"));
        properties.put("confidence", Map.of("type", "number", "minimum", 0, "maximum", 1));
        Map<String, Object> schema = new LinkedHashMap<>();
        schema.put("type", "object");
        schema.put("additionalProperties", false);
        schema.put("required", List.copyOf(properties.keySet()));
        schema.put("properties", properties);
        return json.writeValueAsString(schema);
    }

    private static Map<String, Object> nullableEnum(List<String> values) {
        List<Object> options = new ArrayList<>(values);
        options.add(null);
        return Map.of("type", List.of("string", "null"), "enum", options);
    }

    /**
     * Zusammenhang und gesagter Text als Nachricht der Person; {@code exercise} ist schon die Kennung für das Modell
     * (Name und Slug-ID bzw. Platzhalter), {@code said} schon anonymisiert.
     */
    static String user(VoiceInterpretService.Request request, String exercise, String said) {
        StringBuilder text = new StringBuilder();
        line(text, "Language", request.language());
        line(text, "Exercise", exercise);
        line(text, "Tracking type", request.trackingType());
        if (request.setNumber() != null) {
            line(text, "Set", request.setNumber() + (request.setCount() == null ? "" : " of " + request.setCount()));
        }
        line(text, "Side", request.side());
        line(text, "Target", values(request.target()));
        line(text, "Shown", values(request.shown()));
        line(text, "Last set", values(request.last()));
        line(text, "Weight unit", request.unit());
        if (request.equipmentNames() != null && !request.equipmentNames().isEmpty()) {
            line(text, "Machine settings", String.join(", ", request.equipmentNames()));
        }
        if (Boolean.TRUE.equals(request.resting())) {
            line(text, "Rest running", request.restSeconds() == null ? "yes" : request.restSeconds() + " s left");
        }
        if (Boolean.TRUE.equals(request.expectsAnswer())) {
            line(text, "Open question", "the app asked to confirm a value (yes/no)");
        }
        text.append("Said: \"").append(said).append('"');
        return text.toString();
    }

    private static void line(StringBuilder text, String label, String value) {
        if (value != null && !value.isBlank()) {
            text.append(label).append(": ").append(value).append('\n');
        }
    }

    /** Nur bekannte Felder mit endlichen Werten, sortiert für einen stabilen Prompt. */
    static String values(Map<String, Double> values) {
        if (values == null || values.isEmpty()) {
            return null;
        }
        List<String> parts = values
            .entrySet()
            .stream()
            .filter(entry -> VALUE_FIELDS.contains(entry.getKey()) && entry.getValue() != null && Double.isFinite(entry.getValue()))
            .sorted(Map.Entry.comparingByKey())
            .map(entry -> entry.getKey() + "=" + number(entry.getValue()))
            .toList();
        return parts.isEmpty() ? null : String.join(", ", parts);
    }

    private static String number(double value) {
        return value == Math.rint(value) ? Long.toString((long) value) : Double.toString(value);
    }

    /**
     * Antwort tolerant gelesen (deterministische Prüfung): unbekannte Absicht, fehlende Pflichtangaben oder kaputtes
     * JSON ergeben {@code none} mit Sicherheit 0; Werte außerhalb der Bereiche und unbekannte Arten entfallen.
     */
    static VoiceInterpretation parse(String output, JsonMapper json) {
        if (output == null || output.isBlank()) {
            return VoiceInterpretation.NONE;
        }
        String text = output.strip();
        int start = text.indexOf('{');
        int end = text.lastIndexOf('}');
        if (start < 0 || end <= start) {
            return VoiceInterpretation.NONE;
        }
        JsonNode root;
        try {
            root = json.readTree(text.substring(start, end + 1));
        } catch (RuntimeException e) {
            return VoiceInterpretation.NONE;
        }
        String intent = root.path("intent").asString("");
        if (!INTENTS.contains(intent)) {
            return VoiceInterpretation.NONE;
        }
        double confidence = root.path("confidence").isNumber() ? root.path("confidence").asDouble() : 0.5;
        confidence = Double.isFinite(confidence) ? Math.max(0, Math.min(1, confidence)) : 0.5;
        List<VoiceInterpretation.Value> values = new ArrayList<>();
        for (JsonNode node : root.path("values")) {
            if (values.size() >= MAX_VALUES) {
                break;
            }
            JsonNode number = node.path("value");
            if (!number.isNumber()) {
                continue;
            }
            double value = number.asDouble();
            if (!Double.isFinite(value) || value < MIN_VALUE || value > MAX_VALUE) {
                continue;
            }
            String kind = known(node.path("kind"), KINDS);
            String unit = known(node.path("unit"), UNITS);
            values.add(new VoiceInterpretation.Value(value, kind, unit));
        }
        Integer seconds = root.path("seconds").isNumber() ? root.path("seconds").asInt() : null;
        if (seconds != null && (seconds < 1 || seconds > MAX_EXTEND_SECONDS)) {
            seconds = null;
        }
        String reason = known(root.path("reason"), REASONS);
        String question = known(root.path("question"), QUESTIONS);
        String side = known(root.path("side"), SIDES);
        String name = text(root.path("name"), MAX_NAME);
        String setting = text(root.path("setting"), MAX_SETTING);
        boolean planned = root.path("planned").asBoolean(false);
        // Pflichtangaben je Absicht; ohne sie ist es kein ausführbarer Befehl
        boolean incomplete = switch (intent) {
            case "extendRest" -> seconds == null;
            case "ask" -> question == null;
            case "side" -> side == null || values.isEmpty();
            case "equipment" -> name == null || setting == null;
            default -> NEED_VALUES.contains(intent) && values.isEmpty();
        };
        if (incomplete) {
            return VoiceInterpretation.NONE;
        }
        if ("skip".equals(intent) && reason == null) {
            reason = "other";
        }
        return new VoiceInterpretation(
            intent,
            List.copyOf(values),
            "extendRest".equals(intent) ? seconds : null,
            "skip".equals(intent) ? reason : null,
            "ask".equals(intent) ? question : null,
            "side".equals(intent) ? side : null,
            "equipment".equals(intent) ? name : null,
            "equipment".equals(intent) ? setting : null,
            "complete".equals(intent) && planned,
            confidence
        );
    }

    private static String known(JsonNode node, List<String> allowed) {
        if (!node.isString()) {
            return null;
        }
        String value = node.asString();
        if (allowed.contains(value)) {
            return value;
        }
        String lower = value.toLowerCase(Locale.ROOT);
        return allowed.contains(lower) ? lower : null;
    }

    private static String text(JsonNode node, int max) {
        if (!node.isString()) {
            return null;
        }
        String value = node.asString().strip();
        if (value.isEmpty()) {
            return null;
        }
        return value.length() > max ? value.substring(0, max).strip() : value;
    }
}
