package app.gymprint.ai.service;

import java.util.List;

/**
 * Ergebnis der Befehlsauswertung (#113, ADR 0086): genau eine Absicht mit Werten und Sicherheit, Namen wie
 * {@code VoiceIntent} im Client. Gespeichert wird nichts; der Client prüft und führt aus wie beim Tippen.
 *
 * @param intent Absicht aus {@link VoiceCommandPrompt#INTENTS}
 * @param values gesagte Werte ({@code complete}, {@code set}, {@code delta}, {@code correct}, {@code side})
 * @param seconds Verlängerung der Pause ({@code extendRest})
 * @param reason Grund beim Überspringen ({@code skip})
 * @param question Abfrage ({@code ask})
 * @param side Seite ({@code side})
 * @param name Name der Geräteeinstellung ({@code equipment})
 * @param setting Wert der Geräteeinstellung ({@code equipment})
 * @param planned „wie geplant“ ({@code complete})
 * @param confidence Sicherheit 0 bis 1; darunter fragt der Client nach
 */
public record VoiceInterpretation(
    String intent,
    List<Value> values,
    Integer seconds,
    String reason,
    String question,
    String side,
    String name,
    String setting,
    boolean planned,
    double confidence
) {
    /** Kein Befehl bzw. nicht lesbare Antwort. */
    public static final VoiceInterpretation NONE = new VoiceInterpretation("none", List.of(), null, null, null, null, null, null, false, 0);

    /** Ein gesagter Wert; {@code kind} und {@code unit} offen, wenn nicht gesagt. */
    public record Value(double value, String kind, String unit) {}
}
