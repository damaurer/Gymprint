package app.gymprint.notification.service;

import java.util.List;
import java.util.regex.Pattern;

/**
 * Nutzlast einer Benachrichtigung (#91): klein (unter 4 KB), Texte schon in der Sprache der Person. Der Service Worker
 * zeigt sie immer an ({@code userVisibleOnly}); ein Tippen öffnet {@code url}, nur interne Routen der App.
 *
 * @param title Titel
 * @param body Text, darf leer sein
 * @param url Ziel-Route der App, z. B. {@code /settings/devices}
 * @param tag Kennung für das Ersetzen auf dem Gerät; {@code null} = Art der Nachricht
 * @param actions Schaltflächen, wo die Plattform sie kann (Android, Desktop)
 */
public record PushMessage(String title, String body, String url, String tag, List<Action> actions) {

    /** Interne Route: beginnt mit genau einem Schrägstrich, ohne Schema, Host oder Rückwärtsschrägstrich. */
    private static final Pattern ROUTE = Pattern.compile("^/(?![/\\\\])[A-Za-z0-9/_\\-?=&.%]*$");

    public PushMessage {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title");
        }
        if (url == null || !ROUTE.matcher(url).matches()) {
            throw new IllegalArgumentException("url");
        }
        body = body == null ? "" : body;
        actions = actions == null ? List.of() : List.copyOf(actions);
    }

    public PushMessage(String title, String body, String url) {
        this(title, body, url, null, List.of());
    }

    /**
     * Aktion einer Benachrichtigung.
     *
     * @param action Kennung, die der Service Worker bei {@code notificationclick} erhält
     * @param title Beschriftung
     * @param url Ziel dieser Aktion; {@code null} = Ziel der Nachricht
     */
    public record Action(String action, String title, String url) {}
}
