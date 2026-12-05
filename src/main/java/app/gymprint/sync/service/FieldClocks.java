package app.gymprint.sync.service;

import java.time.Instant;
import java.util.Collections;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

/**
 * Änderungszeitpunkt je Feld für „neuester gewinnt“ (docs/02 §3.6). Entitäten mit dieser Regel speichern sie in einer
 * Textspalte {@code field_clock}, z. B. über {@link #parse(String)} und {@link #format()}.
 *
 * <p>Gespeichert als {@code feld=ISO-Zeitpunkt} je Zeile, sortiert; das hält die Spalte lesbar und ohne JSON-Abbildung.
 */
public final class FieldClocks {

    private final TreeMap<String, Instant> clocks;

    private FieldClocks(Map<String, Instant> clocks) {
        this.clocks = new TreeMap<>(clocks);
    }

    public static FieldClocks empty() {
        return new FieldClocks(Map.of());
    }

    public static FieldClocks parse(String stored) {
        if (stored == null || stored.isBlank()) {
            return empty();
        }
        return new FieldClocks(
            stored
                .lines()
                .filter(line -> line.contains("="))
                .collect(Collectors.toMap(line -> line.substring(0, line.indexOf('=')), line -> Instant.parse(line.substring(line.indexOf('=') + 1))))
        );
    }

    public String format() {
        return clocks.entrySet().stream().map(entry -> entry.getKey() + "=" + entry.getValue()).collect(Collectors.joining("\n"));
    }

    public Instant get(String field) {
        return clocks.get(field);
    }

    public FieldClocks with(String field, Instant clock) {
        FieldClocks copy = new FieldClocks(clocks);
        copy.clocks.put(field, clock);
        return copy;
    }

    public Map<String, Instant> asMap() {
        return Collections.unmodifiableMap(clocks);
    }
}
