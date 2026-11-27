package app.gymprint.ai.tool;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Ergebnis eines Werkzeugs: {@code payload} geht als JSON an das Modell. Fehler haben die Form
 * {@code {"error": "<code>", "message": "…"}} und nennen nie Daten, die das Modell nicht schon kennt.
 */
public record ToolResult(boolean success, Object payload) {
    public static ToolResult ok(Object payload) {
        return new ToolResult(true, payload);
    }

    public static ToolResult error(String code, String message) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("error", code);
        if (message != null) {
            body.put("message", message);
        }
        return new ToolResult(false, body);
    }
}
