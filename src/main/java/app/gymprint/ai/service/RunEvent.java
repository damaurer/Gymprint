package app.gymprint.ai.service;

import java.util.Map;

/**
 * Ein Ereignis im Strom eines Agentenlaufs (#98, docs/02 §3.7.1). {@code id} ist je Lauf fortlaufend (SSE {@code id},
 * Wiederaufnahme über {@code Last-Event-ID}).
 *
 * @param type {@code snapshot} (gespeicherter Stand), {@code queued} ({@code position}), {@code started},
 *     {@code token} ({@code text}), {@code tool_started}, {@code tool_finished} (ab #99), {@code debug} (nur für
 *     Administratoren bei erlaubtem Debug), {@code done} ({@code status} {@code done} oder {@code cancelled}),
 *     {@code error} ({@code reason})
 * @param adminOnly nur an Verbindungen von Administratoren
 */
public record RunEvent(long id, String type, Map<String, Object> data, boolean adminOnly) {
    public static final String SNAPSHOT = "snapshot";
    public static final String QUEUED = "queued";
    public static final String STARTED = "started";
    public static final String TOKEN = "token";
    public static final String TOOL_STARTED = "tool_started";
    public static final String TOOL_FINISHED = "tool_finished";
    public static final String DEBUG = "debug";
    public static final String DONE = "done";
    public static final String ERROR = "error";

    public RunEvent {
        data = data == null ? Map.of() : Map.copyOf(data);
    }

    /** Beendet den Strom. */
    public boolean terminal() {
        return DONE.equals(type) || ERROR.equals(type);
    }
}
