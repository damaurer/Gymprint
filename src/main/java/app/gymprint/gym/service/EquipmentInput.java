package app.gymprint.gym.service;

import app.gymprint.gym.domain.EquipmentEnums;
import app.gymprint.gym.domain.EquipmentEnums.EquipmentStatus;
import app.gymprint.gym.domain.EquipmentEnums.WeightKind;
import app.gymprint.gym.domain.EquipmentModel.Adjustment;
import app.gymprint.gym.domain.EquipmentType;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;

/**
 * Angaben zu Gerätedatensätzen und Gym-Geräten (#83), aus JSON-Objekten gelesen. REST und Warteschlange nutzen denselben
 * Leser, damit „Feld fehlt“ (nicht ändern) und „Feld ist {@code null}“ (leeren bzw. beim Gym-Gerät: wieder wie der
 * Datensatz) überall dasselbe bedeuten. Ungültige Angaben ergeben 400 {@code error.validation}.
 */
public final class EquipmentInput {

    public static final int MAX_TEXT = 200;
    public static final int MAX_AREA = 100;
    public static final int MAX_ADJUSTMENTS = 20;
    public static final int MAX_EXERCISES = 50;
    public static final int MAX_QUANTITY = 999;
    /** Größtes Gewicht in kg (auch für Gewichtsschritte). */
    public static final BigDecimal MAX_WEIGHT = new BigDecimal("1000");

    private EquipmentInput() {}

    /** Felder eines Gerätedatensatzes; {@code Optional.empty()} = nicht angegeben, {@code Optional.of(null)} gibt es nicht, darum {@link Value}. */
    public record ModelFields(
        Value<String> name,
        Value<EquipmentType> type,
        Value<String> manufacturerText,
        Value<String> modelText,
        Value<WeightKind> weightKind,
        Value<BigDecimal> weightMin,
        Value<BigDecimal> weightMax,
        Value<BigDecimal> weightStep,
        Value<List<Adjustment>> adjustments,
        List<UUID> exerciseIds
    ) {
        static final Set<String> FIELDS = Set.of(
            "name",
            "typeId",
            "manufacturerText",
            "modelText",
            "weightKind",
            "weightMin",
            "weightMax",
            "weightStep",
            "adjustments",
            "exerciseIds"
        );
    }

    /** Ein angegebener Wert (auch leer) oder „nicht angegeben“. */
    public record Value<T>(boolean present, T value) {
        static <T> Value<T> absent() {
            return new Value<>(false, null);
        }

        static <T> Value<T> of(T value) {
            return new Value<>(true, value);
        }

        public Optional<T> ifPresent() {
            return present ? Optional.ofNullable(value) : Optional.empty();
        }
    }

    /** Liest die Felder eines Gerätedatensatzes; unbekannte Felder sind ungültig. */
    public static ModelFields model(Map<String, Object> body) {
        for (String field : body.keySet()) {
            if (!ModelFields.FIELDS.contains(field)) {
                throw GymErrors.invalid();
            }
        }
        return new ModelFields(
            text(body, "name", MAX_TEXT),
            body.containsKey("typeId") ? Value.of(type(body.get("typeId"))) : Value.absent(),
            text(body, "manufacturerText", MAX_TEXT),
            text(body, "modelText", MAX_TEXT),
            body.containsKey("weightKind") ? Value.of(weightKind(body.get("weightKind"))) : Value.absent(),
            weight(body, "weightMin", false),
            weight(body, "weightMax", false),
            weight(body, "weightStep", true),
            body.containsKey("adjustments") ? Value.of(adjustments(body.get("adjustments"))) : Value.absent(),
            body.containsKey("exerciseIds") ? exerciseIds(body.get("exerciseIds")) : List.of()
        );
    }

    /** Aktionen der Sammelpflege und der Warteschlange (docs/02 §3.7.11). */
    public enum Action {
        /** Gerätedatensatz ins Gym übernehmen (mit Anzahl, Bereich, Werten). */
        ADOPT,
        /** Anzahl, Bereich, Gewichtswerte ändern. */
        UPDATE,
        /** „Stimmt“. */
        CONFIRM,
        /** Aus dem Gym nehmen. */
        REMOVE,
        /** Status melden: defekt, nicht mehr da, wieder verfügbar. */
        REPORT,
    }

    /** Woher eine Änderung kommt; nur für Zähler ohne Personenbezug (#87). */
    public enum Via {
        /** Geräteliste, Bearbeiten, Sammelpflege. */
        LIST,
        /** Grund beim Überspringen im Training (FA-GYM-10). */
        SKIP,
        /** Karte „Stimmt das noch?“ nach dem Training (FA-GYM-11). */
        QUESTION,
    }

    /** Eine Änderung an einem Gym-Gerät. */
    public record EquipmentChange(
        Action action,
        UUID id,
        UUID gymId,
        UUID modelId,
        Value<Integer> quantity,
        Value<String> area,
        Value<BigDecimal> weightMin,
        Value<BigDecimal> weightMax,
        Value<BigDecimal> weightStep,
        EquipmentStatus status,
        Via via,
        Instant reportedAt
    ) {
        static final Set<String> FIELDS = Set.of("action", "id", "gymId", "modelId", "quantity", "area", "weightMin", "weightMax", "weightStep", "status", "via");

        /** Dieselbe Änderung für das Gerät aus dem Pfad; Aktion und ID im Body zählen dann nicht. */
        public EquipmentChange forPath(UUID pathId, Action pathAction) {
            return new EquipmentChange(pathAction, pathId, gymId, modelId, quantity, area, weightMin, weightMax, weightStep, status, via, reportedAt);
        }

        /**
         * Meldezeitpunkt aus dem Client (Warteschlange, #87): offline gemeldete Geräte zählen ab dem Melden, nicht ab dem
         * Abgleich. Begrenzt wie die Feldzeitpunkte der Synchronisation (#48): höchstens {@code maxSkew} in der Zukunft,
         * nie vor {@code earliest}.
         */
        public EquipmentChange reportedAt(Instant claimed, Instant now, java.time.Duration maxSkew, Instant earliest) {
            Instant at = claimed == null ? null : claimed.isAfter(now.plus(maxSkew)) ? now : claimed.isBefore(earliest) ? earliest : claimed;
            return new EquipmentChange(action, id, gymId, modelId, quantity, area, weightMin, weightMax, weightStep, status, via, at);
        }

        boolean changesValues() {
            return quantity.present() || area.present() || weightMin.present() || weightMax.present() || weightStep.present();
        }
    }

    /**
     * Liest eine Änderung an einem Gym-Gerät. {@code id} ist die ID des Geräts (beim Übernehmen vom Gerät vergeben oder
     * leer); {@code fallbackId} gilt, wenn sie fehlt (Pfad, Warteschlange).
     */
    public static EquipmentChange equipment(Map<String, Object> body, UUID fallbackId, Action fallbackAction) {
        for (String field : body.keySet()) {
            if (!EquipmentChange.FIELDS.contains(field)) {
                throw GymErrors.invalid();
            }
        }
        Action action = fallbackAction;
        if (body.get("action") != null) {
            action = parseAction(body.get("action"));
        }
        if (action == null) {
            throw GymErrors.invalid();
        }
        UUID id = body.containsKey("id") ? GymSyncHandler.uuid(body.get("id")) : fallbackId;
        Value<Integer> quantity = Value.absent();
        if (body.containsKey("quantity")) {
            if (!(body.get("quantity") instanceof Number number) || number.doubleValue() != Math.rint(number.doubleValue())) {
                throw GymErrors.invalid();
            }
            int value = number.intValue();
            if (value < 1 || value > MAX_QUANTITY) {
                throw GymErrors.invalid();
            }
            quantity = Value.of(value);
        }
        EquipmentStatus status = null;
        if (body.get("status") != null) {
            if (!(body.get("status") instanceof String text)) {
                throw GymErrors.invalid();
            }
            try {
                status = EquipmentEnums.parse(EquipmentStatus.class, text);
            } catch (IllegalArgumentException e) {
                throw GymErrors.invalid();
            }
        }
        if (action == Action.REPORT && status == null) {
            throw GymErrors.invalid();
        }
        Via via = Via.LIST;
        if (body.get("via") != null) {
            if (!(body.get("via") instanceof String text)) {
                throw GymErrors.invalid();
            }
            via = java.util.Arrays.stream(Via.values()).filter(value -> value.name().equalsIgnoreCase(text)).findFirst().orElseThrow(GymErrors::invalid);
        }
        return new EquipmentChange(
            action,
            id,
            GymSyncHandler.uuid(body.get("gymId")),
            GymSyncHandler.uuid(body.get("modelId")),
            quantity,
            text(body, "area", MAX_AREA),
            weight(body, "weightMin", false),
            weight(body, "weightMax", false),
            weight(body, "weightStep", true),
            status,
            via,
            null
        );
    }

    private static Action parseAction(Object value) {
        if (value instanceof String text) {
            for (Action action : Action.values()) {
                if (action.name().equalsIgnoreCase(text)) {
                    return action;
                }
            }
        }
        throw GymErrors.invalid();
    }

    /** Text bereinigt; leer wird {@code null}. */
    private static Value<String> text(Map<String, Object> body, String field, int max) {
        if (!body.containsKey(field)) {
            return Value.absent();
        }
        Object value = body.get(field);
        if (value == null) {
            return Value.of(null);
        }
        if (!(value instanceof String text)) {
            throw GymErrors.invalid();
        }
        String stripped = text.strip().replaceAll("\\s+", " ");
        if (stripped.length() > max) {
            throw GymErrors.invalid();
        }
        return Value.of(stripped.isEmpty() ? null : stripped);
    }

    private static EquipmentType type(Object value) {
        if (value instanceof String text) {
            return EquipmentType.of(text).orElseThrow(GymErrors::invalid);
        }
        throw GymErrors.invalid();
    }

    private static WeightKind weightKind(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof String text) {
            try {
                return EquipmentEnums.parse(WeightKind.class, text);
            } catch (IllegalArgumentException e) {
                throw GymErrors.invalid();
            }
        }
        throw GymErrors.invalid();
    }

    /** Gewicht in kg, höchstens zwei Nachkommastellen (z. B. 1,25-kg-Scheiben), 0 bis 1000; Schrittweite größer 0. */
    private static Value<BigDecimal> weight(Map<String, Object> body, String field, boolean positive) {
        if (!body.containsKey(field)) {
            return Value.absent();
        }
        Object value = body.get(field);
        if (value == null) {
            return Value.of(null);
        }
        if (!(value instanceof Number number)) {
            throw GymErrors.invalid();
        }
        BigDecimal weight = new BigDecimal(number.toString()).setScale(2, RoundingMode.HALF_UP).stripTrailingZeros();
        if (weight.signum() < 0 || (positive && weight.signum() == 0) || weight.compareTo(MAX_WEIGHT) > 0) {
            throw GymErrors.invalid();
        }
        return Value.of(weight.scale() < 0 ? weight.setScale(0) : weight);
    }

    private static List<Adjustment> adjustments(Object value) {
        if (value == null) {
            return List.of();
        }
        if (!(value instanceof List<?> items) || items.size() > MAX_ADJUSTMENTS) {
            throw GymErrors.invalid();
        }
        List<Adjustment> adjustments = new ArrayList<>();
        for (Object item : items) {
            if (!(item instanceof Map<?, ?> raw)) {
                throw GymErrors.invalid();
            }
            @SuppressWarnings("unchecked")
            Map<String, Object> map = (Map<String, Object>) raw;
            for (Object key : map.keySet()) {
                if (!"name".equals(key) && !"steps".equals(key)) {
                    throw GymErrors.invalid();
                }
            }
            String name = text(map, "name", MAX_AREA).value();
            if (name == null) {
                throw GymErrors.invalid();
            }
            adjustments.add(new Adjustment(name, text(map, "steps", MAX_AREA).value()));
        }
        return List.copyOf(adjustments);
    }

    private static List<UUID> exerciseIds(Object value) {
        if (value == null) {
            return List.of();
        }
        if (!(value instanceof List<?> items) || items.size() > MAX_EXERCISES) {
            throw GymErrors.invalid();
        }
        Set<UUID> ids = new LinkedHashSet<>();
        for (Object item : items) {
            UUID id = item instanceof UUID uuid ? uuid : GymSyncHandler.uuid(item);
            if (id == null) {
                throw GymErrors.invalid();
            }
            ids.add(id);
        }
        return List.copyOf(ids);
    }
}
