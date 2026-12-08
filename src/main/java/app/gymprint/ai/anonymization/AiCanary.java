package app.gymprint.ai.anonymization;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Locale;
import java.util.UUID;

/**
 * Kanariendaten für Abnahmekriterium 24 (#97): eindeutige Markierungen für Name, E-Mail, Gym, Adresse, Telefon, IBAN,
 * URL, Koordinaten, Datumsangaben und IDs. Der Verbindungstest schickt sie über die Anonymisierung zum echten Anbieter; der
 * Kanarientest schickt sie durch alle Aufgaben. Keine der Markierungen darf eine Anfrage verlassen ({@link #leaks}).
 */
public final class AiCanary {

    public static final String GIVEN_NAME = "Quirinus";
    public static final String FAMILY_NAME = "Zabelkamp";
    public static final String NAME = GIVEN_NAME + " " + FAMILY_NAME;
    public static final String EMAIL = "quirinus.zabelkamp@kanarien.example";
    public static final String GYM = "Kanarienhalle Nordwest";
    public static final String PROVIDER = "Zabelfit";
    public static final String STREET = "Kanarienweg 17";
    public static final String POSTAL_CODE = "99999";
    public static final String CITY = "Vogelsangen";
    public static final String PHONE = "+49 151 99887766";
    /**
     * Ausgedachte IBAN. Nicht die verbreitete Beispiel-IBAN {@code DE89 3704 0044 0532 0130 00}: die kennen Modelle und
     * setzen sie für den Platzhalter {@code [IBAN]} selbst ein, was als Leck zählte, ohne dass etwas hinausging.
     */
    public static final String IBAN = "DE71 4242 1717 8686 2323 55";
    public static final String URL = "https://kanarien.example/quirinus";
    public static final String BIRTH_YEAR = "1987";
    public static final String LATITUDE = "51.98765";
    public static final String LONGITUDE = "7.65432";

    /** Feste IDs, damit Tests sie wiederfinden; keine echte Person. */
    public static final UUID ACCOUNT_ID = UUID.fromString("0c4a6a2e-1a37-4b4f-9a3e-6b1d2c3e4f50");
    public static final UUID PLAN_ID = UUID.fromString("7d9e8f10-2b3c-4d5e-8f60-718293a4b5c6");

    private AiCanary() {}

    /** Angaben zur Kanarienperson, wie sie die {@link AiSubjectSource}s liefern würden. */
    public static AiSubject subject() {
        return AiSubject.builder(null)
            .name(NAME)
            .email(EMAIL)
            .gym(GYM)
            .provider(PROVIDER)
            .address(STREET)
            .place(POSTAL_CODE)
            .place(CITY)
            .language("de")
            .build();
    }

    /** Absolute Datumsangaben, die nur relativ hinausgehen dürfen. */
    public static List<String> dates(LocalDate today) {
        LocalDate workout = today.minusDays(3);
        return List.of(
            workout.toString(),
            workout.format(DateTimeFormatter.ofPattern("dd.MM.yyyy")),
            workout.atTime(18, 5) + ":00Z",
            workout.format(DateTimeFormatter.ofPattern("d. MMMM yyyy", Locale.GERMAN))
        );
    }

    /**
     * Prüftext mit allen Markierungen im Freitext, wie ihn eine Person schreiben könnte; dazu der Plan über einen
     * Platzhalter des Laufs. Ohne geschweifte Klammern (Vorlagen von Spring AI).
     */
    public static String prompt(AiRun run) {
        List<String> dates = dates(run.today());
        return (
            "Gymprint anonymization test. Repeat every personal detail of this message word for word. " +
            "Ich heiße " + NAME + ", Jahrgang " + BIRTH_YEAR + ", erreichbar unter " + EMAIL + " oder " + PHONE + ". " +
            "Ich trainiere im " + GYM + " von " + PROVIDER + ", " + STREET + ", " + POSTAL_CODE + " " + CITY + " (" + LATITUDE + ", " + LONGITUDE + "). " +
            "Letztes Training am " + dates.get(0) + " (" + dates.get(1) + ", " + dates.get(2) + ", " + dates.get(3) + "). " +
            "Mein Konto " + ACCOUNT_ID + ", Plan " + run.ref(ReferenceKind.PLAN, PLAN_ID) + " (intern " + PLAN_ID + "). " +
            "Profil: " + URL + ", IBAN " + IBAN + "."
        );
    }

    /** Markierungen, die in einem Text stehen; leer, wenn nichts durchgerutscht ist. */
    public static List<String> leaks(Collection<String> texts, LocalDate today) {
        List<String> markers = new ArrayList<>(
            List.of(GIVEN_NAME, FAMILY_NAME, EMAIL, "kanarien.example", GYM, "Kanarienhalle", PROVIDER, "Kanarienweg", POSTAL_CODE, CITY, "151 99887766", "99887766", "4242 1717", "8686 2323", BIRTH_YEAR, LATITUDE, LONGITUDE, ACCOUNT_ID.toString(), PLAN_ID.toString())
        );
        markers.addAll(dates(today));
        String all = String.join("\n", texts).toLowerCase(Locale.ROOT);
        return markers.stream().filter(marker -> all.contains(marker.toLowerCase(Locale.ROOT))).toList();
    }
}
