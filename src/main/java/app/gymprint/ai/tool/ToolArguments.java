package app.gymprint.ai.tool;

import app.gymprint.exercise.domain.WireValue;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.UUID;
import tools.jackson.databind.JsonNode;

/**
 * Argumente eines Werkzeugaufrufs, geprüft gegen das Schema (docs/02 §3.7.8): falscher Typ oder unbekannter Wert ergibt
 * {@link ToolArgumentException}, Zahlen werden in ihren Bereich geklemmt. Unbekannte Parameter werden übergangen.
 * Kleine Modelle schicken Zahlen gern als Text; das wird toleriert.
 */
public final class ToolArguments {

    private final JsonNode node;

    public ToolArguments(JsonNode node) {
        if (node != null && !node.isObject() && !node.isNull() && !node.isMissingNode()) {
            throw new ToolArgumentException("arguments must be an object");
        }
        this.node = node == null || !node.isObject() ? null : node;
    }

    private JsonNode get(String name) {
        if (node == null) {
            return null;
        }
        JsonNode value = node.get(name);
        return value == null || value.isNull() || value.isMissingNode() ? null : value;
    }

    public boolean has(String name) {
        return get(name) != null;
    }

    /** Text ohne Leerraum am Rand; leer gilt als nicht angegeben. Zu lang: Fehler. */
    public Optional<String> text(String name, int maxLength) {
        JsonNode value = get(name);
        if (value == null) {
            return Optional.empty();
        }
        if (!value.isString() && !value.isNumber()) {
            throw new ToolArgumentException(name + " must be a string");
        }
        String text = value.asString().strip();
        if (text.length() > maxLength) {
            throw new ToolArgumentException(name + " is too long");
        }
        return text.isEmpty() ? Optional.empty() : Optional.of(text);
    }

    public String requiredText(String name, int maxLength) {
        return text(name, maxLength).orElseThrow(() -> new ToolArgumentException(name + " is required"));
    }

    /** Ganzzahl in {@code [min, max]} geklemmt; ohne Angabe {@code fallback}. */
    public int integer(String name, int fallback, int min, int max) {
        return optionalInteger(name, min, max).orElse(fallback);
    }

    public Optional<Integer> optionalInteger(String name, int min, int max) {
        return optionalDecimal(name).map(value -> value.setScale(0, RoundingMode.HALF_UP).max(BigDecimal.valueOf(min)).min(BigDecimal.valueOf(max)).intValue());
    }

    /** Zahl in {@code [min, max]} geklemmt. */
    public Optional<BigDecimal> decimal(String name, BigDecimal min, BigDecimal max) {
        return optionalDecimal(name).map(value -> value.max(min).min(max));
    }

    private Optional<BigDecimal> optionalDecimal(String name) {
        JsonNode value = get(name);
        if (value == null) {
            return Optional.empty();
        }
        if (value.isNumber()) {
            return Optional.of(value.decimalValue());
        }
        if (value.isString()) {
            try {
                return Optional.of(new BigDecimal(value.asString().strip().replace(',', '.')));
            } catch (NumberFormatException e) {
                // fällt durch
            }
        }
        throw new ToolArgumentException(name + " must be a number");
    }

    /** Normierter Wert im Wire-Format ({@code chest}, {@code barbell}); Groß- und Bindestrich-Schreibung toleriert. */
    public <E extends Enum<E> & WireValue> Optional<E> wire(String name, Class<E> type) {
        return text(name, 60).map(text -> parseWire(name, type, text));
    }

    /** Liste normierter Werte; ein einzelner Text gilt als Liste mit einem Element. Doppelte entfallen. */
    public <E extends Enum<E> & WireValue> List<E> wireList(String name, Class<E> type, int maxItems) {
        JsonNode value = get(name);
        if (value == null) {
            return List.of();
        }
        List<E> result = new ArrayList<>();
        if (value.isString()) {
            if (!value.asString().isBlank()) {
                result.add(parseWire(name, type, value.asString()));
            }
            return result;
        }
        if (!value.isArray()) {
            throw new ToolArgumentException(name + " must be an array");
        }
        for (JsonNode item : value) {
            if (!item.isString()) {
                throw new ToolArgumentException(name + " must contain strings");
            }
            E parsed = parseWire(name, type, item.asString());
            if (!result.contains(parsed)) {
                result.add(parsed);
            }
        }
        if (result.size() > maxItems) {
            throw new ToolArgumentException(name + " has too many items");
        }
        return result;
    }

    /** Liste von Texten (z. B. Tags). */
    public List<String> textList(String name, int maxItems, int maxLength) {
        JsonNode value = get(name);
        if (value == null) {
            return List.of();
        }
        if (!value.isArray()) {
            throw new ToolArgumentException(name + " must be an array");
        }
        List<String> result = new ArrayList<>();
        for (JsonNode item : value) {
            if (!item.isString()) {
                throw new ToolArgumentException(name + " must contain strings");
            }
            String text = item.asString().strip();
            if (text.length() > maxLength) {
                throw new ToolArgumentException(name + " contains a too long item");
            }
            if (!text.isEmpty()) {
                result.add(text);
            }
        }
        if (result.size() > maxItems) {
            throw new ToolArgumentException(name + " has too many items");
        }
        return result;
    }

    /** Liste von Objekten (z. B. Sätze), höchstens {@code maxItems}. */
    public List<ToolArguments> objects(String name, int maxItems) {
        JsonNode value = get(name);
        if (value == null) {
            return List.of();
        }
        if (!value.isArray()) {
            throw new ToolArgumentException(name + " must be an array");
        }
        if (value.size() > maxItems) {
            throw new ToolArgumentException(name + " has too many items");
        }
        List<ToolArguments> result = new ArrayList<>();
        for (JsonNode item : value) {
            if (!item.isObject()) {
                throw new ToolArgumentException(name + " must contain objects");
            }
            result.add(new ToolArguments(item));
        }
        return result;
    }

    /**
     * Verweis aus einem Platzhalter: {@code AnonymizedToolCallback} hat ihn schon in die echte ID übersetzt; alles
     * andere (erfundene Namen, Platzhalter-Text) ist ein unbekannter Verweis.
     */
    public Optional<UUID> reference(String name) {
        return text(name, 80).map(text -> {
            try {
                return UUID.fromString(text);
            } catch (IllegalArgumentException e) {
                throw new UnknownToolReferenceException();
            }
        });
    }

    static <E extends Enum<E> & WireValue> E parseWire(String name, Class<E> type, String text) {
        String wire = text.strip().toLowerCase(Locale.ROOT).replace('-', '_').replace(' ', '_');
        String compact = wire.replace("_", "");
        return Arrays.stream(type.getEnumConstants())
            .filter(value -> value.wire().equals(wire))
            .findFirst()
            .or(() -> Arrays.stream(type.getEnumConstants()).filter(value -> value.wire().replace("_", "").equals(compact)).findFirst())
            .orElseThrow(() -> new ToolArgumentException(name + " has an unknown value"));
    }

    /** Werte für {@code enum} im Schema. */
    public static <E extends Enum<E> & WireValue> List<String> wireValues(Class<E> type) {
        return Arrays.stream(type.getEnumConstants()).map(WireValue::wire).toList();
    }
}
