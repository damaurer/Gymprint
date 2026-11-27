package app.gymprint.ai.anonymization;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.regex.MatchResult;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/**
 * Muster für personenbezogene Angaben in freiem Text (#97, docs/02 §3.7.16 „Freitext prüfen“): E-Mail, URL, IBAN,
 * Adresse, Telefonnummer und Namen (Liste häufiger Vornamen samt folgendem Nachnamen, Hinweise wie „ich heiße …“). Die
 * Angaben der Person selbst (Anzeigename, Gyms usw.) maskiert {@link AiRun} vorher anhand von {@link AiSubject}. Ein
 * Restrisiko bei frei formulierten Inhalten bleibt und steht in den Datenschutzhinweisen.
 */
final class FreeTextMasker {

    static final Pattern UUID = Pattern.compile("(?i)(?<![0-9a-f-])[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?![0-9a-f-])");

    private static final Pattern EMAIL = Pattern.compile("[\\p{L}\\p{N}._%+-]+@[\\p{L}\\p{N}-]+(?:\\.[\\p{L}\\p{N}-]+)*\\.\\p{L}{2,}");

    private static final Pattern URL = Pattern.compile("(?i)\\b(?:https?://|www\\.)[^\\s<>\"'()\\[\\]{}]+");

    /** Ländercode, Prüfziffern, 11 bis 30 Zeichen, mit oder ohne Leerzeichen in Vierergruppen. */
    private static final Pattern IBAN = Pattern.compile("\\b[A-Z]{2}\\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\\b");

    private static final String STREET_SUFFIX = "(?:straße|strasse|str\\.|weg|allee|platz|gasse|ring|damm|ufer|chaussee|steig|pfad|markt|wall|zeile)";

    /** „Zabelkampweg 17“, „Hauptstr. 5a“, optional mit „, 12345 Ort“. */
    private static final Pattern STREET = Pattern.compile(
        "(?u)\\b\\p{Lu}[\\p{L}.\\-]*" + STREET_SUFFIX + "\\s*\\d{1,4}\\s?[a-zA-Z]?\\b(?:,?\\s*\\d{5}\\s+\\p{Lu}[\\p{L}\\-]+)?"
    );

    /** „Am Markt 3“, „An der Alster 12“. */
    private static final Pattern STREET_PREPOSITION = Pattern.compile("(?u)\\b(?:Am|An der|An den|Auf dem|Im|In der|Zum|Zur)\\s+\\p{Lu}[\\p{L}\\-]+\\s+\\d{1,4}\\s?[a-zA-Z]?\\b");

    private static final Pattern STREET_EN = Pattern.compile(
        "(?u)\\b\\d{1,5}\\s+(?:\\p{Lu}[\\p{L}]+\\s){1,3}(?:Street|St\\.|Road|Rd\\.|Avenue|Ave\\.|Lane|Drive|Boulevard|Way)\\b"
    );

    /** „12345 Kanarienstadt“; Einheiten wie „10000 Schritte“ sind keine Orte. */
    private static final Pattern POSTAL_PLACE = Pattern.compile("(?u)\\b(\\d{5})\\s+(\\p{Lu}[\\p{Ll}ß]+(?:[\\s-]\\p{Lu}[\\p{Ll}ß]+)?)");

    private static final Set<String> NOT_PLACES = Set.of(
        "Schritte",
        "Schritten",
        "Kalorien",
        "Kilokalorien",
        "Kcal",
        "Meter",
        "Metern",
        "Wiederholungen",
        "Punkte",
        "Sekunden",
        "Minuten",
        "Gramm",
        "Kilogramm",
        "Kilo",
        "Liter",
        "Kilometer",
        "Steps",
        "Calories",
        "Meters",
        "Reps",
        "Points",
        "Seconds",
        "Minutes"
    );

    /** Mit „+“ oder „0“ am Anfang, 7 bis 15 Ziffern, Gruppen mit Leerzeichen, „-“ oder „/“. */
    private static final Pattern PHONE = Pattern.compile("(?<![\\p{N}\\p{L}+])(?:\\+\\d{1,3}|0)[ \\-/]?(?:\\(0?\\d{1,5}\\)|\\d{2,5})(?:[ \\-/]?\\d{2,}){1,4}(?![\\p{N}])");

    /** Koordinatenpaar „52.52001, 13.40495“ (mindestens vier Nachkommastellen, sonst wären es eher Mengen). */
    private static final Pattern COORDINATE_PAIR = Pattern.compile("(?<![\\d.])(-?\\d{1,2}\\.\\d{4,})\\s*[,;/ ]\\s*(-?\\d{1,3}\\.\\d{4,})(?![\\d.])");

    /** Benannte Koordinate, z. B. in Werkzeugergebnissen: {@code "latitude": 52.52} oder {@code lon=13.4}. */
    private static final Pattern COORDINATE_FIELD = Pattern.compile("(?i)(\"?\\b(?:lat|latitude|lng|lon|longitude)\\b(\"?)\\s*[:=]\\s*)\"?-?\\d{1,3}(?:\\.\\d+)?\"?");

    /** Großgeschriebenes Wort, optional mit Bindestrich, z. B. als Nachname. */
    private static final String CAPITALIZED = "\\p{Lu}[\\p{Ll}ß]+(?:-\\p{Lu}[\\p{Ll}ß]+)?";

    /** Hinweise, nach denen ein großgeschriebenes Wort ein Name ist („ich heiße Quirinus“). */
    private static final Pattern NAME_CUE = Pattern.compile(
        "(?iu)\\b(?:ich heiße|ich heisse|heißt|heisst|mein name ist|my name is|call me|nennt mich|named|called)\\s+(?-i)(" + CAPITALIZED + "(?:\\s+" + CAPITALIZED + ")?)"
    );

    private final Pattern firstName;

    private FreeTextMasker(Set<String> firstNames) {
        String names = firstNames.stream().sorted((a, b) -> b.length() - a.length()).map(Pattern::quote).collect(Collectors.joining("|"));
        // Vorname, optional Nachname; nicht vor Ziffern („Jan 5“ ist ein Datum)
        this.firstName = Pattern.compile("(?u)(?<![\\p{L}\\p{N}\\[])(?:" + names + ")(?:\\s+" + CAPITALIZED + ")?(?![\\p{L}\\p{N}\\]])(?!\\.?\\s?\\d)");
    }

    /** Lädt die Vornamenliste ({@code ai/anonymization/first-names.txt}). */
    static FreeTextMasker load() {
        try (InputStream in = FreeTextMasker.class.getResourceAsStream("/ai/anonymization/first-names.txt")) {
            if (in == null) {
                throw new IllegalStateException("first-names.txt missing");
            }
            Set<String> names = new String(in.readAllBytes(), StandardCharsets.UTF_8)
                .lines()
                .map(String::strip)
                .filter(line -> !line.isEmpty() && !line.startsWith("#"))
                .collect(Collectors.toUnmodifiableSet());
            return new FreeTextMasker(names);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    /** E-Mail, URL und IBAN; vor den Angaben der Person, weil eine E-Mail deren Namen enthalten kann. */
    String maskContacts(String text, Map<MaskKind, Integer> counts) {
        String result = replace(text, EMAIL, match -> mask(MaskKind.EMAIL, counts));
        result = replace(result, URL, match -> mask(MaskKind.URL, counts));
        return replace(result, IBAN, match -> mask(MaskKind.IBAN, counts));
    }

    /** Adressen, Koordinaten und Telefonnummern. */
    String maskAddresses(String text, Map<MaskKind, Integer> counts) {
        String result = replace(text, COORDINATE_FIELD, match -> match.group(1) + (match.group(2).isEmpty() ? "" : "\"") + mask(MaskKind.PLACE, counts) + (match.group(2).isEmpty() ? "" : "\""));
        result = replace(result, COORDINATE_PAIR, match ->
            Math.abs(Double.parseDouble(match.group(1))) <= 90 && Math.abs(Double.parseDouble(match.group(2))) <= 180 ? mask(MaskKind.PLACE, counts) : match.group()
        );
        result = replace(result, STREET, match -> mask(MaskKind.ADDRESS, counts));
        result = replace(result, STREET_PREPOSITION, match -> mask(MaskKind.ADDRESS, counts));
        result = replace(result, STREET_EN, match -> mask(MaskKind.ADDRESS, counts));
        result = replace(result, POSTAL_PLACE, match -> NOT_PLACES.contains(match.group(2).split("[\\s-]")[0]) ? match.group() : mask(MaskKind.ADDRESS, counts));
        return replace(result, PHONE, match -> digits(match.group()) >= 7 && digits(match.group()) <= 15 ? mask(MaskKind.PHONE, counts) : match.group());
    }

    /** Namen nach Hinweisen und aus der Vornamenliste. */
    String maskNames(String text, Map<MaskKind, Integer> counts) {
        String result = replace(text, NAME_CUE, match -> match.group().substring(0, match.start(1) - match.start()) + mask(MaskKind.NAME, counts));
        return replace(result, firstName, match -> mask(MaskKind.NAME, counts));
    }

    static String mask(MaskKind kind, Map<MaskKind, Integer> counts) {
        counts.merge(kind, 1, Integer::sum);
        return kind.mask();
    }

    static String replace(String text, Pattern pattern, Function<MatchResult, String> replacement) {
        Matcher matcher = pattern.matcher(text);
        if (!matcher.find()) {
            return text;
        }
        StringBuilder out = new StringBuilder(text.length());
        do {
            matcher.appendReplacement(out, Matcher.quoteReplacement(replacement.apply(matcher.toMatchResult())));
        } while (matcher.find());
        matcher.appendTail(out);
        return out.toString();
    }

    private static int digits(String text) {
        return (int) text.chars().filter(Character::isDigit).count();
    }
}
