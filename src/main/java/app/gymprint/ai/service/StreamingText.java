package app.gymprint.ai.service;

import java.util.function.UnaryOperator;

/**
 * Setzt Platzhalter in einer gestreamten Antwort zurück (#98, ADR 0070 {@code restoreText}): Ein Platzhalter wie
 * „P1“ kann über zwei Teile verteilt ankommen. Deshalb gibt {@link #push} Text nur bis zur letzten Wortgrenze weiter
 * und hält ein angefangenes Wort zurück; {@link #flush} gibt am Ende den Rest aus.
 */
final class StreamingText {

    private final UnaryOperator<String> restore;
    private final StringBuilder pending = new StringBuilder();

    StreamingText(UnaryOperator<String> restore) {
        this.restore = restore;
    }

    /** Neuer Teil; liefert den Text, der jetzt sicher angezeigt werden kann (auch leer). */
    String push(String part) {
        if (part == null || part.isEmpty()) {
            return "";
        }
        pending.append(part);
        int cut = pending.length();
        while (cut > 0 && Character.isLetterOrDigit(pending.charAt(cut - 1))) {
            cut--;
        }
        if (cut == 0) {
            return "";
        }
        String ready = pending.substring(0, cut);
        pending.delete(0, cut);
        return restore.apply(ready);
    }

    /** Rest am Ende des Stroms. */
    String flush() {
        if (pending.isEmpty()) {
            return "";
        }
        String rest = pending.toString();
        pending.setLength(0);
        return restore.apply(rest);
    }
}
