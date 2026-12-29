package app.gymprint.ai.anonymization;

import app.gymprint.ai.domain.AiTask;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.DateTimeException;
import java.time.DayOfWeek;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.time.temporal.TemporalAdjusters;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.IdentityHashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.regex.MatchResult;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import org.springframework.ai.content.Media;
import org.springframework.util.MimeTypeUtils;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;
import tools.jackson.databind.node.ArrayNode;
import tools.jackson.databind.node.ObjectNode;

/**
 * Ein Lauf mit dem Sprachmodell und seine Anonymisierung (#97, docs/02 §3.7.16). Lebt nur im Speicher des Servers,
 * solange der Lauf dauert (ein Chat-Schritt, eine Planerzeugung, ein Sprachbefehl), und wird danach verworfen
 * ({@link #close()}). Jeder Modellaufruf braucht einen Lauf im Kontext ({@link #CONTEXT_KEY}); ohne ihn lehnt
 * {@link AnonymizationAdvisor} ab.
 *
 * <p>Bausteine für Aufrufer, die einen Prompt zusammenstellen:
 *
 * <ul>
 *   <li><b>Ersetzen:</b> {@link #ref} vergibt Platzhalter wie „P1“ oder „U3“ für interne IDs; {@link #resolve},
 *       {@link #restore} und {@link AnonymizedToolCallback} führen sie zurück. Unbekannte Platzhalter ergeben
 *       {@link UnknownReferenceException}, nie einen Zugriff.
 *   <li><b>Vergröbern:</b> {@link #relativeDate}, {@link #week}, {@link #ageGroup}, {@link #bodyWeightKg},
 *       {@link #health} (nur mit Einwilligung).
 *   <li><b>Freitext:</b> {@link #text} maskiert, was eine Person schreibt.
 *   <li><b>Bilder:</b> {@link #image} meldet ein Bild an, das der Server selbst neu kodiert hat (nur
 *       {@link AiTask#EQUIPMENT_PHOTO}, #253, {@link AiTask#EQUIPMENT_SURVEY}, ADR 0125, und {@link AiTask#PLAN_PHOTO}, ADR 0122); nur angemeldete Bilder lässt {@link AnonymizationAdvisor} hinaus.
 * </ul>
 *
 * Unabhängig davon geht jede Nachricht beim Senden noch einmal durch {@link #scrub}: Angaben zur Person, Kontaktdaten,
 * Adressen, Namen, unbekannte IDs und absolute Datumsangaben verlassen den Server nicht, auch wenn ein Aufrufer sie
 * vergisst.
 */
public final class AiRun implements AutoCloseable {

    /** Schlüssel im Kontext der {@code ChatClientRequest}. */
    public static final String CONTEXT_KEY = "gymprint.ai.run";

    /** Höchstens so viele Bilder je Lauf (#253: ein Foto je Erkennung). */
    static final int MAX_IMAGES = 1;

    /** Höchstens so viele Bilder je Lauf beim Erfassen eines ganzen Studios ({@link AiTask#EQUIPMENT_SURVEY}, ADR 0125). */
    public static final int MAX_SURVEY_IMAGES = 20;

    /**
     * Aufgaben, die Bilder senden dürfen: Geräteerkennung (#253), Studio erfassen (ADR 0125), Trainingsplan vom Foto
     * (ADR 0122) und Essen per Foto (ADR 0128).
     */
    static final java.util.Set<AiTask> IMAGE_TASKS = java.util.EnumSet.of(AiTask.EQUIPMENT_PHOTO, AiTask.EQUIPMENT_SURVEY, AiTask.PLAN_PHOTO, AiTask.FOOD_PHOTO);

    /** So viele gesendete Fassungen behält ein Lauf für die Debug-Ansicht (#103). */
    static final int MAX_SENT = 50;

    private static final Pattern PLACEHOLDER = Pattern.compile("([A-Z])([1-9]\\d{0,5})");
    private static final Pattern PLACEHOLDER_IN_TEXT = Pattern.compile("(?<![\\p{L}\\p{N}])([A-Z])([1-9]\\d{0,5})(?![\\p{L}\\p{N}])");

    private static final Pattern ISO_DATE = Pattern.compile(
        "(?<!\\d)(\\d{4})-(\\d{2})-(\\d{2})(?:[T ](\\d{2}):(\\d{2})(?::\\d{2}(?:\\.\\d{1,9})?)?(Z|[+-]\\d{2}:?\\d{2})?)?(?![\\d:])"
    );
    private static final Pattern GERMAN_DATE = Pattern.compile("(?<![\\d.])(\\d{1,2})\\.(\\d{1,2})\\.(\\d{4}|\\d{2})?(?![\\d.])");
    private static final String MONTHS =
        "Januar|Jänner|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember|January|February|March|May|June|July|October|December";
    private static final Pattern DAY_MONTH_YEAR = Pattern.compile("(?iu)(?<!\\d)(\\d{1,2})\\.?\\s+(" + MONTHS + ")(?:\\s+(\\d{4}))?(?!\\d)");
    private static final Pattern MONTH_DAY_YEAR = Pattern.compile("(?iu)\\b(" + MONTHS + ")\\s+(\\d{1,2})(?:st|nd|rd|th)?,?\\s+(\\d{4})(?!\\d)");
    private static final Pattern BIRTH_YEAR = Pattern.compile("(?iu)\\b(jahrgang|geboren|born|baujahr)(\\s+(?:in|am|im|on)?\\s*)((?:19|20)\\d{2})(?!\\d)");

    private final AiTask task;
    private final AiSubject subject;
    private final LocalDate today;
    private final FreeTextMasker masker;
    private final JsonMapper json;
    private final Pattern identity;
    private final Map<String, MaskKind> identityKinds;

    private final Map<UUID, String> placeholders = new HashMap<>();
    private final Map<String, UUID> references = new HashMap<>();
    private final Map<String, String> labels = new HashMap<>();
    private final Map<ReferenceKind, Integer> counters = new EnumMap<>(ReferenceKind.class);
    private final Map<String, String> scrubbed = new HashMap<>();
    private final Map<MaskKind, Integer> masked = new EnumMap<>(MaskKind.class);
    private final List<List<String>> sent = new ArrayList<>();
    /** Bilddaten, die dieser Lauf senden darf, nach Identität (nicht nach Inhalt). */
    private final Set<Object> images = Collections.newSetFromMap(new IdentityHashMap<>());
    private long sentCount;
    private boolean closed;

    AiRun(AiTask task, AiSubject subject, LocalDate today, FreeTextMasker masker, JsonMapper json) {
        this.task = task;
        this.subject = subject;
        this.today = today;
        this.masker = masker;
        this.json = json;
        Map<String, MaskKind> kinds = new LinkedHashMap<>();
        subject.identity().forEach((term, kind) -> kinds.put(term.toLowerCase(Locale.ROOT), kind));
        this.identityKinds = kinds;
        this.identity = kinds.isEmpty()
            ? null
            : Pattern.compile(
                "(?iu)(?<![\\p{L}\\p{N}])(?:" +
                    kinds.keySet().stream().sorted(Comparator.comparingInt(String::length).reversed()).map(AiRun::identityTerm).collect(Collectors.joining("|")) +
                    ")(?![\\p{L}\\p{N}])"
            );
    }

    /** Ab vier Zeichen auch im Genitiv („Zabelkamps“); kürzere nicht, sonst würde aus „Da“ auch „das“. */
    private static String identityTerm(String term) {
        return Pattern.quote(term) + (term.length() >= 4 ? "(?:['’]?s)?" : "");
    }

    /** Lauf aus dem Kontext einer Anfrage. */
    public static Optional<AiRun> from(Map<String, Object> context) {
        return context != null && context.get(CONTEXT_KEY) instanceof AiRun run ? Optional.of(run) : Optional.empty();
    }

    public AiTask task() {
        return task;
    }

    /** Heute in der Zeitzone der Person: Bezugspunkt aller relativen Angaben. */
    public LocalDate today() {
        return today;
    }

    public String language() {
        return subject.language();
    }

    // --- Bilder ----------------------------------------------------------------------------------------------------

    /**
     * Bild für diesen Lauf (#253, docs/02 §3.7.16 „Bilder“): nur für {@link #IMAGE_TASKS}, nur JPEG und nur
     * Bytes, die der Aufrufer selbst ohne Metadaten neu kodiert hat. Höchstens {@link #MAX_IMAGES} je Lauf, beim
     * Erfassen eines Studios {@link #MAX_SURVEY_IMAGES}.
     */
    public synchronized Media image(byte[] jpeg) {
        open();
        if (!IMAGE_TASKS.contains(task)) {
            throw new IllegalStateException("task may not send images: " + task.wire());
        }
        if (jpeg == null || jpeg.length == 0 || images.size() >= (task == AiTask.EQUIPMENT_SURVEY ? MAX_SURVEY_IMAGES : MAX_IMAGES)) {
            throw new IllegalStateException("image not allowed");
        }
        images.add(jpeg);
        return Media.builder().mimeType(MimeTypeUtils.IMAGE_JPEG).data(jpeg).build();
    }

    /** Darf dieses Bild hinaus: angemeldet über {@link #image}, JPEG und dieselben Bytes (Identität). */
    synchronized boolean allowsImage(Media media) {
        return !closed && IMAGE_TASKS.contains(task) && MimeTypeUtils.IMAGE_JPEG.equalsTypeAndSubtype(media.getMimeType()) && images.contains(media.getData());
    }

    // --- Ersetzen ---------------------------------------------------------------------------------------------------

    /** Platzhalter für eine interne ID, z. B. „P1“; dieselbe ID bekommt im Lauf immer denselben. */
    public synchronized String ref(ReferenceKind kind, UUID id) {
        return ref(kind, id, null);
    }

    /**
     * Wie {@link #ref(ReferenceKind, UUID)}, dazu eine Bezeichnung für die Anzeige der Antwort ({@link #restoreText});
     * die Bezeichnung selbst geht nicht an das Modell.
     */
    public synchronized String ref(ReferenceKind kind, UUID id, String label) {
        open();
        String placeholder = placeholders.get(id);
        if (placeholder == null) {
            placeholder = String.valueOf(kind.prefix()) + counters.merge(kind, 1, Integer::sum);
            placeholders.put(id, placeholder);
            references.put(placeholder, id);
        } else if (placeholder.charAt(0) != kind.prefix()) {
            throw new IllegalArgumentException("Reference registered with another kind");
        }
        if (label != null) {
            labels.put(placeholder, label);
        }
        return placeholder;
    }

    /** Echte ID zu einem Platzhalter dieser Art; leer bei unbekannten oder fremden Platzhaltern. */
    public synchronized Optional<UUID> resolve(ReferenceKind kind, String placeholder) {
        if (placeholder == null || placeholder.isEmpty() || placeholder.charAt(0) != kind.prefix()) {
            return Optional.empty();
        }
        return Optional.ofNullable(references.get(placeholder.strip()));
    }

    /**
     * Strukturierte Ausgabe des Modells mit echten IDs: Jeder Text, der wie ein Platzhalter aussieht, wird zur ID
     * dieses Laufs; unbekannte Platzhalter und vom Modell erfundene UUIDs ergeben {@link UnknownReferenceException}.
     *
     * @param output Ausgabe mit Platzhaltern (z. B. ein Record mit Feldern vom Typ {@code String})
     * @param type Zieltyp mit echten IDs (Felder vom Typ {@code UUID} oder {@code String})
     */
    public <T> T restore(Object output, Class<T> type) {
        return json.treeToValue(restore(json.valueToTree(output)), type);
    }

    /** Wie {@link #restore(Object, Class)} für einen JSON-Baum, z. B. Werkzeugargumente. */
    public synchronized JsonNode restore(JsonNode node) {
        if (node == null) {
            return null;
        }
        if (node.isString()) {
            String value = node.asString();
            if (PLACEHOLDER.matcher(value.strip()).matches() && ReferenceKind.ofPrefix(value.strip().charAt(0)).isPresent()) {
                UUID id = references.get(value.strip());
                if (id == null) {
                    throw new UnknownReferenceException(value.strip());
                }
                return json.getNodeFactory().stringNode(id.toString());
            }
            if (FreeTextMasker.UUID.matcher(value).find()) {
                // Das Modell kennt keine echten IDs: eine UUID hat es erfunden oder aus Text übernommen
                throw new UnknownReferenceException("[ID]");
            }
            return node;
        }
        if (node.isObject()) {
            ObjectNode copy = json.createObjectNode();
            for (Map.Entry<String, JsonNode> field : node.properties()) {
                copy.set(field.getKey(), restore(field.getValue()));
            }
            return copy;
        }
        if (node.isArray()) {
            ArrayNode copy = json.createArrayNode();
            for (JsonNode item : node) {
                copy.add(restore(item));
            }
            return copy;
        }
        return node;
    }

    /** Antworttext für die Anzeige: Platzhalter mit Bezeichnung werden zur Bezeichnung, alles andere bleibt. */
    public synchronized String restoreText(String text) {
        if (text == null || labels.isEmpty()) {
            return text;
        }
        return FreeTextMasker.replace(text, PLACEHOLDER_IN_TEXT, match -> labels.getOrDefault(match.group(), match.group()));
    }

    // --- Vergröbern -------------------------------------------------------------------------------------------------

    /** „heute“, „gestern“, „vor 3 Tagen“, „vor etwa 4 Monaten“ (bzw. englisch). */
    public String relativeDate(LocalDate date) {
        long days = ChronoUnit.DAYS.between(date, today);
        boolean de = "de".equals(language());
        long abs = Math.abs(days);
        if (days == 0) {
            return de ? "heute" : "today";
        }
        if (days == 1) {
            return de ? "gestern" : "yesterday";
        }
        if (days == -1) {
            return de ? "morgen" : "tomorrow";
        }
        String amount;
        if (abs < 60) {
            amount = de ? abs + " Tagen" : abs + " days";
        } else if (abs < 730) {
            long months = Math.round(abs / 30.4);
            amount = de ? "etwa " + months + " Monaten" : "about " + months + " months";
        } else {
            long years = Math.round(abs / 365.25);
            amount = de ? "etwa " + years + " Jahren" : "about " + years + " years";
        }
        if (days > 0) {
            return de ? "vor " + amount : amount + " ago";
        }
        return "in " + amount;
    }

    /** Kalenderwoche relativ zu heute: „diese Woche“, „Woche −2“, „Woche +1“. */
    public String week(LocalDate date) {
        LocalDate monday = date.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY));
        long weeks = ChronoUnit.WEEKS.between(today.with(TemporalAdjusters.previousOrSame(DayOfWeek.MONDAY)), monday);
        boolean de = "de".equals(language());
        if (weeks == 0) {
            return de ? "diese Woche" : "this week";
        }
        return (de ? "Woche " : "week ") + (weeks < 0 ? "−" + -weeks : "+" + weeks);
    }

    /** Altersgruppe statt Geburtsjahr, z. B. „35–44“. */
    public String ageGroup(int birthYear) {
        int age = today.getYear() - birthYear;
        boolean de = "de".equals(language());
        if (age < 18) {
            return de ? "unter 18" : "under 18";
        }
        if (age >= 65) {
            return "65+";
        }
        int[] bounds = { 18, 25, 35, 45, 55, 65 };
        for (int i = 0; i < bounds.length - 1; i++) {
            if (age < bounds[i + 1]) {
                return bounds[i] + "–" + (bounds[i + 1] - 1);
            }
        }
        return "65+";
    }

    /** Körpergewicht auf ganze Kilogramm. */
    public long bodyWeightKg(BigDecimal kilograms) {
        return kilograms.setScale(0, RoundingMode.HALF_UP).longValueExact();
    }

    /**
     * Gesundheitsangaben als normierte Kategorien („Schulter eingeschränkt“), nur mit Einwilligung; ohne sie immer leer,
     * sodass sie in keiner Anfrage vorkommen.
     */
    public List<String> health(Collection<HealthRestriction> restrictions) {
        if (!subject.healthConsent() || restrictions == null) {
            return List.of();
        }
        return restrictions.stream().distinct().sorted().map(restriction -> restriction.label(language())).toList();
    }

    public boolean healthConsent() {
        return subject.healthConsent();
    }

    // --- Freitext und Senden ----------------------------------------------------------------------------------------

    /** Freitext der Person (Chat, Erstgespräch, Notiz, Übungsbeschreibung) maskiert. */
    public String text(String freeText) {
        return scrub(freeText);
    }

    /**
     * Alles, was an den Anbieter geht: sperrt Texte aus dem Kontrahenten-Modus ({@link ExcludedContentException}),
     * ersetzt bekannte IDs durch ihre Platzhalter und unbekannte durch „[ID]“, maskiert Kontaktdaten, Angaben zur
     * Person, Adressen, Telefonnummern und Namen und macht absolute Datumsangaben relativ. Wiederholte Texte (Verlauf
     * in der Werkzeugschleife) werden nur einmal gezählt.
     */
    public synchronized String scrub(String text) {
        open();
        if (text == null || text.isEmpty()) {
            return text;
        }
        String done = scrubbed.get(text);
        if (done != null) {
            return done;
        }
        String lower = text.toLowerCase(Locale.ROOT);
        for (String excluded : subject.excludedTexts()) {
            if (lower.contains(excluded)) {
                throw new ExcludedContentException();
            }
        }
        Map<MaskKind, Integer> counts = new EnumMap<>(MaskKind.class);
        String result = FreeTextMasker.replace(text, FreeTextMasker.UUID, match -> uuid(match.group(), counts));
        result = masker.maskContacts(result, counts);
        if (identity != null) {
            result = FreeTextMasker.replace(result, identity, match -> FreeTextMasker.mask(identityKind(match.group()), counts));
        }
        result = masker.maskAddresses(result, counts);
        result = dates(result, counts);
        result = masker.maskNames(result, counts);
        scrubbed.put(text, result);
        counts.forEach((kind, n) -> masked.merge(kind, n, Integer::sum));
        return result;
    }

    /** Art einer gefundenen Angabe; Genitiv („Zabelkamps“) und abweichende Groß-/Kleinschreibung gehören dazu. */
    private MaskKind identityKind(String found) {
        String lower = found.toLowerCase(Locale.ROOT);
        MaskKind kind = identityKinds.get(lower);
        if (kind == null) {
            kind = identityKinds.get(lower.replaceFirst("['’]?s$", ""));
        }
        return kind == null ? MaskKind.NAME : kind;
    }

    private String uuid(String value, Map<MaskKind, Integer> counts) {
        try {
            String placeholder = placeholders.get(UUID.fromString(value));
            if (placeholder != null) {
                return placeholder;
            }
        } catch (IllegalArgumentException e) {
            // keine gültige UUID: trotzdem entfernen
        }
        return FreeTextMasker.mask(MaskKind.ID, counts);
    }

    private String dates(String text, Map<MaskKind, Integer> counts) {
        String result = FreeTextMasker.replace(text, BIRTH_YEAR, match -> match.group(1) + match.group(2) + count(counts, ageGroup(Integer.parseInt(match.group(3)))));
        result = FreeTextMasker.replace(result, ISO_DATE, match -> isoDate(match, counts));
        result = FreeTextMasker.replace(result, GERMAN_DATE, match -> {
            int year = match.group(3) == null ? today.getYear() : fullYear(match.group(3));
            return date(year, Integer.parseInt(match.group(2)), Integer.parseInt(match.group(1)), match.group(), counts);
        });
        result = FreeTextMasker.replace(result, DAY_MONTH_YEAR, match ->
            date(match.group(3) == null ? today.getYear() : Integer.parseInt(match.group(3)), month(match.group(2)), Integer.parseInt(match.group(1)), match.group(), counts)
        );
        return FreeTextMasker.replace(result, MONTH_DAY_YEAR, match -> date(Integer.parseInt(match.group(3)), month(match.group(1)), Integer.parseInt(match.group(2)), match.group(), counts));
    }

    private String isoDate(MatchResult match, Map<MaskKind, Integer> counts) {
        try {
            if (match.group(6) != null) {
                OffsetDateTime time = OffsetDateTime.parse(match.group().replace(' ', 'T'), DateTimeFormatter.ISO_OFFSET_DATE_TIME);
                return count(counts, relativeDate(time.atZoneSameInstant(subject.zone()).toLocalDate()));
            }
        } catch (DateTimeException e) {
            return FreeTextMasker.mask(MaskKind.DATE, counts);
        }
        return date(Integer.parseInt(match.group(1)), Integer.parseInt(match.group(2)), Integer.parseInt(match.group(3)), match.group(), counts);
    }

    /** Ungültige Kombinationen (z. B. Versionsnummern „2.0.3“) bleiben unverändert. */
    private String date(int year, int month, int day, String original, Map<MaskKind, Integer> counts) {
        try {
            return count(counts, relativeDate(LocalDate.of(year, month, day)));
        } catch (DateTimeException e) {
            return original;
        }
    }

    /** Zweistellige Jahre: bis zum laufenden Jahr dieses Jahrhundert, sonst das vorige („12.05.95“ ist 1995). */
    private int fullYear(String year) {
        int value = Integer.parseInt(year);
        if (year.length() != 2) {
            return value;
        }
        int century = today.getYear() / 100 * 100;
        return century + value > today.getYear() ? century - 100 + value : century + value;
    }

    private static int month(String name) {
        String lower = name.toLowerCase(Locale.ROOT);
        return switch (lower) {
            case "januar", "jänner", "january" -> 1;
            case "februar", "february" -> 2;
            case "märz", "march" -> 3;
            case "april" -> 4;
            case "mai", "may" -> 5;
            case "juni", "june" -> 6;
            case "juli", "july" -> 7;
            case "august" -> 8;
            case "september" -> 9;
            case "oktober", "october" -> 10;
            case "november" -> 11;
            default -> 12;
        };
    }

    private static String count(Map<MaskKind, Integer> counts, String replacement) {
        counts.merge(MaskKind.DATE, 1, Integer::sum);
        return replacement;
    }

    /** Hält die gesendete Fassung fest (nur im Speicher, für die Debug-Ansicht #103 und den Verbindungstest). */
    synchronized void recordSent(List<String> messages) {
        sentCount++;
        if (sent.size() >= MAX_SENT) {
            sent.removeFirst();
        }
        sent.add(List.copyOf(messages));
    }

    /** Anzahl aller gesendeten Anfragen dieses Laufs, auch über {@link #MAX_SENT} hinaus (#103). */
    public synchronized long sentCount() {
        return sentCount;
    }

    /** Die anonymisierten Fassungen der Anfragen dieses Laufs, älteste zuerst; nie die Originale. */
    public synchronized List<List<String>> sent() {
        return List.copyOf(sent);
    }

    /** Maskierte Stellen seit dem letzten Aufruf, je Art (für die Kennzahlen). */
    synchronized Map<MaskKind, Integer> drainMasked() {
        if (masked.isEmpty()) {
            return Map.of();
        }
        Map<MaskKind, Integer> copy = Collections.unmodifiableMap(new EnumMap<>(masked));
        masked.clear();
        return copy;
    }

    /** Die Person des Laufs, {@code null} ohne Person; nur für die Kosten je Person (#254), nie im Prompt. */
    public UUID ownerId() {
        return subject.ownerId();
    }

    /** Zeitzone der Person (Tagesgrenzen für {@link #relativeDate}). */
    public ZoneId zone() {
        return subject.zone();
    }

    private void open() {
        if (closed) {
            throw new IllegalStateException("AI run already closed");
        }
    }

    /** Verwirft die Zuordnung der Platzhalter und alle gesendeten Fassungen. */
    @Override
    public synchronized void close() {
        closed = true;
        placeholders.clear();
        references.clear();
        labels.clear();
        scrubbed.clear();
        sent.clear();
        images.clear();
    }

    /** Für Debug-Ausgaben ohne Inhalt. */
    @Override
    public String toString() {
        return "AiRun[" + task.wire() + "]";
    }
}
