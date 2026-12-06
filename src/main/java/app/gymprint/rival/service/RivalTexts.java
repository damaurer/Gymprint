package app.gymprint.rival.service;

import app.gymprint.exercise.service.ExerciseService;
import app.gymprint.exercise.service.ExerciseService.ExerciseNames;
import app.gymprint.notification.service.PushMessage;
import app.gymprint.rival.repository.RivalEventStore.EventRow;
import app.gymprint.rival.repository.RivalEventStore.RecordRow;
import app.gymprint.rival.repository.RivalReactionStore;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.NumberFormat;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;
import org.springframework.context.MessageSource;
import org.springframework.stereotype.Component;
import tools.jackson.databind.JsonNode;
import tools.jackson.databind.json.JsonMapper;

/**
 * Texte der Mitteilungen (#118, docs/04 §5.25 {@code Benachrichtigung}, FA-RIVAL-08, -09): auf dem Server in Sprache und
 * Gewichtseinheit des Empfängers erzeugt ({@code i18n/rival*.properties}). Titel ist der Name des Kontrahenten, bei
 * „Details verbergen“ nur „Gymprint“ und „Neues von einem Kontrahenten“ (NFA-14). Übungen für alle in der Sprache des
 * Empfängers, eigene Übungen mit dem Namen aus dem Training.
 */
@Component
public class RivalTexts {

    /** Ziel beim Antippen: bis zur Übersicht (#120) die Liste unter {@code /rivals}. */
    static final String TARGET = "/rivals";

    /** So viele Bestleistungen nennt eine Mitteilung, weitere als „und n weitere“. */
    static final int LISTED_RECORDS = 3;

    private static final BigDecimal KG_PER_LB = new BigDecimal("0.45359237");

    private final MessageSource messages;
    private final ExerciseService exercises;
    private final JsonMapper json;

    public RivalTexts(MessageSource messages, ExerciseService exercises, JsonMapper json) {
        this.messages = messages;
        this.exercises = exercises;
        this.json = json;
    }

    /** Was der Empfänger braucht, um Texte zu erzeugen. */
    /** Zeitzone, solange kein Gerät eine gemeldet hat (UTC wie bei Programm, Ernährung und Kontingent). */
    public static final ZoneId DEFAULT_ZONE = ZoneOffset.UTC;

    public record Recipient(boolean hideDetails, String weightUnit, ZoneId zone) {
        public Recipient {
            zone = zone == null ? DEFAULT_ZONE : zone;
        }
    }

    /** Namen der Übungen für alle in beiden Sprachen, einmal je Mitteilung geladen. */
    public Map<UUID, ExerciseNames> names(Collection<RecordRow> records) {
        return exercises.publicNames(records.stream().map(RecordRow::exerciseId).distinct().toList());
    }

    /** Präfix der Aktion „reagieren“ in der Benachrichtigung: {@code rival-react:<Mitteilung>:<Vorlage>} (sw.ts). */
    public static final String REACT_ACTION = "rival-react";

    /** Aktion „Mehr …“: öffnet das Reaktionsblatt. */
    public static final String MORE_ACTION = "rival-more";

    /** Benachrichtigung in der Sprache {@code locale}, ohne Aktionen. */
    public PushMessage push(EventRow event, List<RecordRow> records, Map<UUID, ExerciseNames> names, String senderName, Recipient recipient, Locale locale) {
        return push(event, records, names, senderName, recipient, List.of(), locale);
    }

    /**
     * Benachrichtigung in der Sprache {@code locale} mit bis zu zwei Reaktionen und „Mehr …“ (#119, docs/04 §5.25). Die
     * Beschriftung einer Reaktion ist genau ihr Text beim Absender der Mitteilung (FR-35). Bei „Details verbergen“ keine
     * Aktionen. Antippen öffnet das Reaktionsblatt ({@code /rivals?event=<id>}).
     */
    public PushMessage push(
        EventRow event,
        List<RecordRow> records,
        Map<UUID, ExerciseNames> names,
        String senderName,
        Recipient recipient,
        List<RivalReactionOptions.OptionDto> reactions,
        Locale locale
    ) {
        String url = TARGET + "?event=" + event.id();
        String tag = "gp-rival-" + event.ownerId();
        if (recipient.hideDetails()) {
            return new PushMessage(text("push.hidden.title", locale), text("push.hidden.body", locale), url, tag, List.of());
        }
        List<PushMessage.Action> actions = new ArrayList<>();
        for (RivalReactionOptions.OptionDto option : reactions) {
            actions.add(new PushMessage.Action(REACT_ACTION + ":" + event.id() + ":" + option.templateId(), label(option.emoji(), option.text()), null));
        }
        if (!actions.isEmpty()) {
            actions.add(new PushMessage.Action(MORE_ACTION, text("push.action.more", locale), url));
        }
        return new PushMessage(sender(senderName, locale), body(event, records, names, recipient, locale), url, tag, actions);
    }

    /**
     * Push einer Reaktion an den Absender der Mitteilung („Sam“ / „reagiert: 👏 Respekt!“), ohne Aktionen (FA-RIVAL-13),
     * vollständig in der Sprache {@code language}, in der die reagierende Person den Text gesehen hat (FR-35). Derselbe
     * Tag wie die Mitteilungen dieser Person: Eine geänderte Reaktion ersetzt die Benachrichtigung.
     */
    public PushMessage reactionPush(RivalReactionStore.ReactionRow reaction, String senderName, boolean hideDetails, String language) {
        Locale locale = Locale.forLanguageTag(language);
        String url = TARGET + "?reaction=" + reaction.id();
        String tag = "gp-rival-" + reaction.ownerId();
        if (hideDetails) {
            return new PushMessage(text("push.hidden.title", locale), text("push.hidden.body", locale), url, tag, List.of());
        }
        return new PushMessage(sender(senderName, locale), format("reaction.push", locale, label(reaction.emoji(), reaction.text(language))), url, tag, List.of());
    }

    static String label(String emoji, String text) {
        return emoji == null || emoji.isBlank() ? text : emoji + " " + text;
    }

    /** Name des Absenders; ohne Namen „Kontrahent“. */
    public String sender(String senderName, Locale locale) {
        return senderName == null || senderName.isBlank() ? text("event.sender.unknown", locale) : senderName;
    }

    /** Text ohne Namen, z. B. „hat ein Training gestartet: Tag B Pull · 6 Übungen“. */
    public String body(EventRow event, List<RecordRow> records, Map<UUID, ExerciseNames> names, Recipient recipient, Locale locale) {
        return body(event, records, names, recipient, locale, "");
    }

    /** Eigene Mitteilung im eigenen Verlauf als ganzer Satz, z. B. „Du hast ein Training gestartet: Tag B Pull · 6 Übungen“. */
    public String ownBody(EventRow event, List<RecordRow> records, Map<UUID, ExerciseNames> names, Recipient recipient, Locale locale) {
        return body(event, records, names, recipient, locale, "own.");
    }

    private String body(EventRow event, List<RecordRow> records, Map<UUID, ExerciseNames> names, Recipient recipient, Locale locale, String prefix) {
        if ("started".equals(event.kind())) {
            return started(event, recipient, locale, prefix);
        }
        List<String> items = new ArrayList<>();
        for (RecordRow record : records) {
            items.add(item(record, names, recipient, locale));
        }
        if (items.size() == 1) {
            return format(prefix + "event.record", locale, items.getFirst());
        }
        String listed = String.join(" · ", items.subList(0, Math.min(LISTED_RECORDS, items.size())));
        if (items.size() > LISTED_RECORDS) {
            listed = listed + " " + format("event.records.more", locale, items.size() - LISTED_RECORDS);
        }
        return format(prefix + "event.records", locale, items.size(), listed);
    }

    /** Bezeichnung eines Starts (Trainingstag bzw. Plan) aus {@code data}; leer ohne. */
    public String planName(String data) {
        if (data == null) {
            return null;
        }
        JsonNode node = json.readTree(data);
        String plan = node.path("planName").isString() ? node.path("planName").asString() : null;
        return plan == null || plan.isBlank() ? null : plan;
    }

    private String started(EventRow event, Recipient recipient, Locale locale, String prefix) {
        if (event.late()) {
            String time = DateTimeFormatter.ofPattern("HH:mm", locale).format(event.occurredAt().atZone(recipient.zone()));
            return format(prefix + "event.started.late", locale, time);
        }
        JsonNode data = json.readTree(event.data());
        String plan = data.path("planName").isString() ? data.path("planName").asString() : null;
        int count = data.path("exerciseCount").asInt(0);
        if (plan != null && !plan.isBlank()) {
            return format(prefix + "event.started.plan", locale, plan, count);
        }
        return count > 0 ? format(prefix + "event.started.count", locale, count) : text(prefix + "event.started", locale);
    }

    private String item(RecordRow record, Map<UUID, ExerciseNames> names, Recipient recipient, Locale locale) {
        ExerciseNames name = names.get(record.exerciseId());
        String exercise = name != null ? ("en".equals(locale.getLanguage()) ? name.nameEn() : name.nameDe()) : record.exerciseName();
        if (exercise == null || exercise.isBlank()) {
            exercise = text("record.exercise.unknown", locale);
        }
        String value = record.value() == null ? text("record.kind." + record.kind(), locale) : value(record, recipient, locale);
        return format("record.item", locale, exercise, value);
    }

    /** Wert in der Einheit des Empfängers, z. B. „85 kg × 5“, „1:30 gehalten“, „5,2 km“, „Tempo 4:50 /km“. */
    String value(RecordRow record, Recipient recipient, Locale locale) {
        BigDecimal value = record.value();
        return switch (record.kind()) {
            case "heaviest_weight" -> format("record.value.heaviest_weight", locale, weight(value, recipient.weightUnit(), locale), record.reps() == null ? 1 : record.reps());
            case "estimated_max" -> format("record.value.estimated_max", locale, weight(value, recipient.weightUnit(), locale));
            case "longest_hold" -> format("record.value.longest_hold", locale, duration(value.intValue()));
            case "longest_distance" -> format("record.value.longest_distance", locale, distance(value, locale));
            case "fastest_pace" -> format("record.value.fastest_pace", locale, minutes(value.intValue()));
            default -> format("record.value." + record.kind(), locale, value.intValue());
        };
    }

    static String weight(BigDecimal kg, String unit, Locale locale) {
        BigDecimal shown = "lb".equals(unit) ? kg.divide(KG_PER_LB, 1, RoundingMode.HALF_UP) : kg.setScale(1, RoundingMode.HALF_UP);
        return number(shown, locale) + " " + ("lb".equals(unit) ? "lb" : "kg");
    }

    static String distance(BigDecimal meters, Locale locale) {
        if (meters.compareTo(BigDecimal.valueOf(1000)) >= 0) {
            return number(meters.divide(BigDecimal.valueOf(1000), 1, RoundingMode.HALF_UP), locale) + " km";
        }
        return number(meters.setScale(0, RoundingMode.HALF_UP), locale) + " m";
    }

    /** Sekunden als „45 s“ bzw. „1:30 min“. */
    static String duration(int seconds) {
        return seconds < 60 ? seconds + " s" : minutes(seconds) + " min";
    }

    /** Sekunden als „m:ss“. */
    static String minutes(int seconds) {
        return (seconds / 60) + ":" + String.format(Locale.ROOT, "%02d", seconds % 60);
    }

    private static String number(BigDecimal value, Locale locale) {
        NumberFormat format = NumberFormat.getNumberInstance(locale);
        format.setMaximumFractionDigits(1);
        format.setGroupingUsed(false);
        return format.format(value.stripTrailingZeros());
    }

    private String text(String key, Locale locale) {
        return messages.getMessage(key, null, locale);
    }

    private String format(String key, Locale locale, Object... args) {
        return messages.getMessage(key, args, locale);
    }
}
