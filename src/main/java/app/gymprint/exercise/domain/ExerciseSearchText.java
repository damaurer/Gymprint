package app.gymprint.exercise.domain;

import java.text.Normalizer;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * Suchtext einer Übung und Normalisierung der Suchanfrage (#54, ADR 0029). Beide Seiten laufen durch dieselbe
 * Normalisierung: klein, ohne Akzente, Satzzeichen als Leerzeichen. Umlaute werden gefaltet ({@code ä} → {@code ae},
 * {@code ß} → {@code ss}); der gespeicherte Suchtext enthält zusätzlich die Schreibweise ohne Punkte ({@code ä} →
 * {@code a}). So finden „Bankdrücken“, „bankdruecken“ und „bankdrucken“ dieselbe Übung.
 *
 * <p>Die Normalisierung liegt in Java statt in {@code unaccent()}, weil {@code unaccent} nicht {@code IMMUTABLE} ist
 * und damit nicht in einem Ausdrucksindex stehen darf; der Trigramm-Index liegt direkt auf der Spalte.
 */
public final class ExerciseSearchText {

    private static final Pattern MARKS = Pattern.compile("\\p{M}+");
    private static final Pattern SEPARATORS = Pattern.compile("[^\\p{L}\\p{N}]+");

    private ExerciseSearchText() {}

    /** Suchanfrage oder Name in der Form des Suchtexts; leer, wenn nichts Suchbares übrig bleibt. */
    public static String normalize(String text) {
        return normalize(text, true);
    }

    /** Suchtext aus Namen beider Sprachen und Aliasnamen, jede Schreibweise einmal. */
    public static String of(String nameDe, String nameEn, Collection<String> aliases) {
        Set<String> parts = new LinkedHashSet<>();
        add(parts, nameDe);
        add(parts, nameEn);
        aliases.forEach(alias -> add(parts, alias));
        return String.join(" ", parts);
    }

    private static void add(Set<String> parts, String text) {
        if (text == null) {
            return;
        }
        for (String variant : new String[] { normalize(text, true), normalize(text, false) }) {
            if (!variant.isEmpty()) {
                parts.add(variant);
            }
        }
    }

    private static String normalize(String text, boolean foldUmlauts) {
        // NFC zuerst, damit auch ein zerlegtes „ü“ (u + Trema, z. B. von macOS) gefaltet wird
        String lower = Normalizer.normalize(text, Normalizer.Form.NFC).toLowerCase(Locale.ROOT).replace("ß", "ss");
        if (foldUmlauts) {
            lower = lower.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue");
        }
        String withoutMarks = MARKS.matcher(Normalizer.normalize(lower, Normalizer.Form.NFD)).replaceAll("");
        return SEPARATORS.matcher(withoutMarks).replaceAll(" ").strip();
    }
}
