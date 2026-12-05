package app.gymprint.gym.domain;

import java.text.Normalizer;
import java.util.Locale;
import java.util.regex.Pattern;

/**
 * Normalisierung für Suche und Dublettenprüfung der Gyms und Anbieter (#80, ADR 0053), wie {@code ExerciseSearchText}:
 * klein, ohne Akzente, Umlaute gefaltet ({@code ö} → {@code oe}, {@code ß} → {@code ss}), Satzzeichen als
 * Leerzeichen. Zusätzlich fallen Rechtsformen wie „GmbH“ oder „e. V.“ weg, damit „Fitness Park GmbH“ und
 * „Fitnesspark“ als ähnlich gelten. Gespeicherte Spalten und Suchanfragen laufen durch dieselbe Funktion; die
 * Normalisierung liegt in Java, weil {@code unaccent()} nicht in einem Index stehen darf.
 */
public final class GymSearchText {

    private static final Pattern MARKS = Pattern.compile("\\p{M}+");
    private static final Pattern SEPARATORS = Pattern.compile("[^\\p{L}\\p{N}]+");
    /** Rechtsformen als ganze Wörter, nach dem Entfernen der Satzzeichen („e. V.“ → „e v“). */
    private static final Pattern LEGAL_FORMS = Pattern.compile(
        "(?<=^| )(gmbh(?: co kg)?|mbh|ug(?: haftungsbeschraenkt)?|haftungsbeschraenkt|ag|kg|ohg|gbr|e ?v|e ?k|ltd|llc|inc|sarl|s a r l|sas|srl|bv|b v|nv|plc|co kg)(?= |$)"
    );
    private static final Pattern SPACES = Pattern.compile(" {2,}");

    private GymSearchText() {}

    /** Name, Ort oder Suchanfrage in der gespeicherten Form; leer, wenn nichts Suchbares übrig bleibt. */
    public static String normalize(String text) {
        if (text == null) {
            return "";
        }
        String lower = Normalizer.normalize(text, Normalizer.Form.NFC)
            .toLowerCase(Locale.ROOT)
            .replace("ß", "ss")
            .replace("ä", "ae")
            .replace("ö", "oe")
            .replace("ü", "ue");
        String plain = MARKS.matcher(Normalizer.normalize(lower, Normalizer.Form.NFD)).replaceAll("");
        String words = SEPARATORS.matcher(plain).replaceAll(" ").strip();
        String withoutForms = LEGAL_FORMS.matcher(words).replaceAll("");
        String result = SPACES.matcher(withoutForms).replaceAll(" ").strip();
        // Ein Name, der nur aus einer Rechtsform besteht, bleibt erhalten
        return result.isEmpty() ? words : result;
    }

    /** Suchtext aus Name, Anbieter und Ort für die Freitextsuche. */
    public static String of(String name, String providerName, String city) {
        StringBuilder text = new StringBuilder(normalize(name));
        for (String part : new String[] { providerName, city }) {
            String normalized = normalize(part);
            if (!normalized.isEmpty()) {
                text.append(' ').append(normalized);
            }
        }
        return text.toString().strip();
    }
}
