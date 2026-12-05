package app.gymprint.ai.service;

import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Textprotokoll für Werkzeugaufrufe (#99, Port von LOCALlift {@code src/ai/tool-parsing.ts} und den Markierungen aus
 * {@code agent.ts}): Liefert ein Modell keine nativen Aufrufe, schreibt es sie als Text. Erkannt werden ein
 * {@code <tool_call>}-Block (auch ohne schließendes Tag), ein Markdown-Codeblock und nacktes JSON; Text nach einer
 * Ende-Markierung ({@code <|im_end|>}) ist nicht für die Person.
 */
final class ToolCallText {

    static final String TOOL_OPEN = "<tool_call>";
    static final String TOOL_CLOSE = "</tool_call>";
    static final String RESULT_OPEN = "<tool_result>";
    static final String RESULT_CLOSE = "</tool_result>";
    static final String FENCE = "```";
    static final String IM_END = "<|im_end|>";

    private static final Pattern TAGGED = Pattern.compile("<tool_call>([\\s\\S]*?)</tool_call>");
    private static final Pattern FENCED = Pattern.compile("```(?:json)?\\s*([\\s\\S]*?)```");

    private ToolCallText() {}

    /** Ein erkannter Aufruf; {@code arguments} als JSON-Objekt-Text. */
    record Call(String name, String arguments) {}

    /**
     * Das erste vollständige JSON-Objekt {@code {…}} im Text oder leer, wenn keines vollständig ist (abgeschnitten).
     * Klammern in Zeichenketten (auch mit maskierten Anführungszeichen) zählen nicht.
     */
    static Optional<String> firstJsonObject(String text) {
        int start = text.indexOf('{');
        if (start < 0) {
            return Optional.empty();
        }
        int depth = 0;
        boolean inString = false;
        boolean escaped = false;
        for (int i = start; i < text.length(); i++) {
            char c = text.charAt(i);
            if (inString) {
                if (escaped) {
                    escaped = false;
                } else if (c == '\\') {
                    escaped = true;
                } else if (c == '"') {
                    inString = false;
                }
            } else if (c == '"') {
                inString = true;
            } else if (c == '{') {
                depth++;
            } else if (c == '}') {
                depth--;
                if (depth == 0) {
                    return Optional.of(text.substring(start, i + 1));
                }
            }
        }
        return Optional.empty();
    }

    /**
     * Aufruf aus Modelltext in der Reihenfolge von LOCALlift: Tag-Block, offenes Tag, Codeblock, nacktes JSON. Gültig
     * nur mit einem Text {@code name}; fehlen die Argumente, gelten sie als leer.
     */
    static Optional<Call> extract(String text, JsonMapper json) {
        if (text == null || text.isEmpty()) {
            return Optional.empty();
        }
        Matcher tagged = TAGGED.matcher(text);
        if (tagged.find()) {
            Optional<Call> call = parse(tagged.group(1), json);
            if (call.isPresent()) {
                return call;
            }
        }
        int open = text.indexOf(TOOL_OPEN);
        if (open >= 0) {
            Optional<Call> call = parse(text.substring(open + TOOL_OPEN.length()), json);
            if (call.isPresent()) {
                return call;
            }
        }
        Matcher fenced = FENCED.matcher(text);
        if (fenced.find()) {
            Optional<Call> call = parse(fenced.group(1), json);
            if (call.isPresent()) {
                return call;
            }
        }
        return parse(text, json);
    }

    private static Optional<Call> parse(String chunk, JsonMapper json) {
        Optional<String> object = firstJsonObject(chunk);
        if (object.isEmpty()) {
            return Optional.empty();
        }
        try {
            JsonNode node = json.readTree(object.get());
            JsonNode name = node.get("name");
            if (name == null || !name.isString()) {
                return Optional.empty();
            }
            JsonNode arguments = node.get("arguments");
            if (arguments != null && arguments.isString()) {
                // Manche Modelle schicken die Argumente als JSON-Text
                arguments = json.readTree(arguments.asString());
            }
            String args = arguments == null || arguments.isNull() ? "{}" : json.writeValueAsString(arguments);
            return Optional.of(new Call(name.asString(), args));
        } catch (JacksonException e) {
            return Optional.empty();
        }
    }

    /**
     * Beginn eines Aufrufs im Text oder {@code -1}: Tag, Codeblock oder ein Text, der mit {@code {} beginnt (das
     * lokale Modell in LOCALlift hielt sich nicht verlässlich an das Tag).
     */
    static int toolStart(String text) {
        int best = -1;
        for (int index : new int[] { text.indexOf(TOOL_OPEN), text.indexOf(FENCE), text.stripLeading().startsWith("{") ? text.indexOf('{') : -1 }) {
            if (index >= 0 && (best < 0 || index < best)) {
                best = index;
            }
        }
        return best;
    }

    /** Ist der Aufruf ab {@code start} vollständig (schließendes Tag, Ende-Markierung oder ganzes JSON-Objekt)? */
    static boolean complete(String text, int start) {
        String call = text.substring(start);
        return call.contains(TOOL_CLOSE) || call.contains(IM_END) || firstJsonObject(call).isPresent();
    }

    /** Text bis zur Ende-Markierung. */
    static String beforeEndOfTurn(String text) {
        int end = text.indexOf(IM_END);
        return end < 0 ? text : text.substring(0, end);
    }

    /**
     * Länge des längsten Endes von {@code text}, das der Anfang einer Markierung sein könnte; so viel wird beim Streamen
     * zurückgehalten, bis klar ist, ob ein Aufruf beginnt.
     */
    static int pendingMarker(String text) {
        int longest = 0;
        for (String marker : new String[] { TOOL_OPEN, IM_END, FENCE }) {
            int max = Math.min(text.length(), marker.length() - 1);
            for (int n = max; n > longest; n--) {
                if (text.endsWith(marker.substring(0, n))) {
                    longest = n;
                    break;
                }
            }
        }
        return longest;
    }
}
