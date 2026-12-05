package app.gymprint.ai.service;

import app.gymprint.exercise.domain.DescriptionLanguage;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Automatische Prüfungen eines erzeugten Beschreibungstextes (#104, ADR 0077): Sprache, Länge, keine Links, kein HTML,
 * keine Zahlen, die den normierten Angaben widersprechen (Wiederholungen, Sätze, Gewicht; Dauer nur bei
 * Erfassungsarten auf Zeit). Das Ergebnis nennt nur die Namen fehlgeschlagener Prüfungen, nie den Text.
 */
public final class DescriptionChecks {

    public static final int MIN_LENGTH = 80;

    /** Zielgröße plus Spielraum; längere Texte bekommen einen zweiten Versuch. */
    public static final int MAX_LENGTH = ExerciseDescriptionPrompt.TARGET_LENGTH + 150;

    private static final Set<String> GERMAN = Set.of(
        "der", "die", "das", "und", "du", "dich", "dir", "deine", "deinen", "deiner", "den", "dem", "mit", "auf", "ist", "nicht",
        "zu", "ein", "eine", "einen", "im", "bei", "nach", "halte", "achte", "darauf", "sich", "wieder", "beim", "zur", "zum", "oben", "unten"
    );

    private static final Set<String> ENGLISH = Set.of(
        "the", "and", "your", "you", "with", "to", "of", "a", "on", "keep", "is", "not", "at", "for", "back", "up", "down", "while",
        "avoid", "this", "into", "from", "it", "them", "slowly"
    );

    private static final Pattern WORD = Pattern.compile("[\\p{L}]+");
    private static final Pattern LINK = Pattern.compile("(?i)(https?://|www\\.|\\b[a-z0-9-]+\\.(com|de|org|net|io)\\b)");
    private static final Pattern HTML = Pattern.compile("<\\s*/?\\s*[a-zA-Z][^>]*>|&[a-zA-Z]+;|&#\\d+;");
    private static final Pattern MARKDOWN = Pattern.compile("(?m)^\\s*(#+|[-*]|\\d+\\.)\\s+|\\*\\*|__|`");
    private static final Pattern PRESCRIPTION = Pattern.compile(
        "(?iu)\\b\\d+([.,]\\d+)?\\s*(-|bis|to)?\\s*(\\d+\\s*)?(wiederholungen|wiederholung|wdh|sätze|satz|reps?|repetitions?|sets?|kg|kilo|lbs?|pfund|pounds?)\\b"
    );
    private static final Pattern DURATION = Pattern.compile("(?iu)\\b\\d+([.,]\\d+)?\\s*(-|bis|to)?\\s*(\\d+\\s*)?(sekunden|sekunde|sek|minuten|minute|min|seconds?|secs?|minutes?)\\b");

    /** Erfassungsarten, bei denen eine Dauer zur Übung passt. */
    private static final Set<String> TIMED = Set.of("hold_time", "interval", "endurance");

    private DescriptionChecks() {}

    /** Fehlgeschlagene Prüfungen ({@code language}, {@code length}, {@code link}, {@code html}, {@code numbers}); leer = bestanden. */
    public static List<String> failures(String text, DescriptionLanguage language, String trackingType) {
        List<String> failed = new ArrayList<>();
        if (text == null || text.isBlank()) {
            return List.of("empty");
        }
        if (text.length() < MIN_LENGTH || text.length() > MAX_LENGTH) {
            failed.add("length");
        }
        if (detect(text) != language) {
            failed.add("language");
        }
        if (LINK.matcher(text).find()) {
            failed.add("link");
        }
        if (HTML.matcher(text).find() || MARKDOWN.matcher(text).find()) {
            failed.add("html");
        }
        if (PRESCRIPTION.matcher(text).find() || (!TIMED.contains(trackingType) && DURATION.matcher(text).find())) {
            failed.add("numbers");
        }
        return failed;
    }

    /** Sprache nach häufigen Wörtern; {@code null}, wenn nicht eindeutig. */
    static DescriptionLanguage detect(String text) {
        int german = 0;
        int english = 0;
        Matcher words = WORD.matcher(text.toLowerCase(Locale.ROOT));
        while (words.find()) {
            String word = words.group();
            if (GERMAN.contains(word)) {
                german++;
            }
            if (ENGLISH.contains(word)) {
                english++;
            }
        }
        if (german >= 3 && german > english * 2) {
            return DescriptionLanguage.DE;
        }
        if (english >= 3 && english > german * 2) {
            return DescriptionLanguage.EN;
        }
        return null;
    }
}
