package app.gymprint.account.data;

import java.io.OutputStream;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.EnumMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.function.Predicate;
import org.springframework.core.OrderComparator;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.core.JsonGenerator;
import tools.jackson.databind.json.JsonMapper;

/**
 * Sammelt alle {@link UserDataContributor} und führt sie in fester Reihenfolge aus (#43). Benutzt von der Zählung
 * (#51), der Datenauskunft und Kontolöschung (#52) und dem Import (#94).
 */
@Component
public class UserDataRegistry {

    private final List<UserDataContributor> contributors;
    private final JsonMapper json;

    public UserDataRegistry(List<UserDataContributor> contributors, JsonMapper json) {
        List<UserDataContributor> sorted = new ArrayList<>(contributors);
        sorted.sort(OrderComparator.INSTANCE);
        this.contributors = List.copyOf(sorted);
        this.json = json;
        requireUnique();
    }

    /** In Export-Reihenfolge (aufsteigend). */
    public List<UserDataContributor> contributors() {
        return contributors;
    }

    @Transactional(readOnly = true)
    public UserDataDocument export(UUID ownerId) {
        UserDataDocument document = new UserDataDocument(json);
        contributors.forEach(contributor -> contributor.export(ownerId, document.writer(contributor.section())));
        return document;
    }

    /**
     * Datenauskunft als Datei (#52, FA-SET-06, Format {@link UserDataExport}): schreibt die Abschnitte nacheinander
     * direkt in {@code out}, ohne die Daten vorher im Speicher zu sammeln. {@code includeSection} wählt Abschnitte aus
     * (der Client spiegelt damit die Abschnitte, die er nicht selbst führt); Abschnitte ohne Datensätze fehlen.
     */
    @Transactional(readOnly = true)
    public void exportTo(UUID ownerId, Instant exportedAt, Predicate<String> includeSection, OutputStream out) {
        try (JsonGenerator generator = json.createGenerator(out)) {
            generator.writeStartObject();
            generator.writeStringProperty("format", UserDataExport.FORMAT);
            generator.writeNumberProperty("schemaVersion", UserDataExport.SCHEMA_VERSION);
            generator.writePOJOProperty("exportedAt", exportedAt);
            generator.writeName("sections");
            generator.writeStartObject();
            for (UserDataContributor contributor : contributors) {
                if (includeSection.test(contributor.section())) {
                    StreamingSectionWriter writer = new StreamingSectionWriter(generator, contributor.section());
                    contributor.export(ownerId, writer);
                    writer.finish();
                }
            }
            generator.writeEndObject();
            generator.writeEndObject();
        }
    }

    /** Namen aller Abschnitte in Export-Reihenfolge. */
    public List<String> sections() {
        return contributors.stream().map(UserDataContributor::section).toList();
    }

    /** Alle Abschnitte in einer Transaktion; im Trockenlauf wird nichts geschrieben. */
    @Transactional
    public List<ImportResult> importData(UUID ownerId, UserDataDocument document, ImportMode mode) {
        return contributors.stream().map(contributor -> contributor.importData(ownerId, document.reader(contributor.section()), mode)).toList();
    }

    /** Zahl der Datensätze je Abschnitt. */
    @Transactional(readOnly = true)
    public Map<String, Long> count(UUID ownerId) {
        Map<String, Long> counts = new LinkedHashMap<>();
        contributors.forEach(contributor -> counts.put(contributor.section(), contributor.count(ownerId)));
        return Collections.unmodifiableMap(counts);
    }

    /** Kennzahlen für die Einstellungen (FA-SET-08); jede Kennzahl ist enthalten, ohne Datensätze mit 0. */
    @Transactional(readOnly = true)
    public Map<UserDataStatistic, Long> statistics(UUID ownerId) {
        Map<UserDataStatistic, Long> totals = new EnumMap<>(UserDataStatistic.class);
        for (UserDataStatistic statistic : UserDataStatistic.values()) {
            totals.put(statistic, 0L);
        }
        contributors.forEach(contributor -> contributor.statistics(ownerId).forEach((statistic, value) -> totals.merge(statistic, value, Long::sum)));
        return Collections.unmodifiableMap(totals);
    }

    /**
     * Löscht alle Daten der Person in umgekehrter Reihenfolge (abhängige Daten zuerst, das Profil zuletzt). Läuft bei
     * der Kontolöschung (#52) in der Transaktion des Aufrufers, damit die Outbox für Keycloak mit committet.
     */
    @Transactional
    public void deleteAll(UUID ownerId) {
        contributors.reversed().forEach(contributor -> contributor.deleteAll(ownerId));
    }

    /**
     * Schreibt einen Abschnitt in den laufenden Export. Der Abschnitt beginnt erst mit dem ersten Datensatz; die
     * Datensätze eines Typs müssen zusammenhängend kommen, weil jeder Typ genau ein JSON-Feld ist.
     */
    private static final class StreamingSectionWriter implements UserDataWriter {

        private final JsonGenerator generator;
        private final String section;
        private final Collection<String> types = new HashSet<>();
        private String currentType;

        StreamingSectionWriter(JsonGenerator generator, String section) {
            this.generator = generator;
            this.section = section;
        }

        @Override
        public void write(String type, Object record) {
            if (!type.equals(currentType)) {
                if (currentType == null) {
                    generator.writeName(section);
                    generator.writeStartObject();
                } else {
                    generator.writeEndArray();
                }
                if (!types.add(type)) {
                    throw new IllegalStateException("Typ " + type + " im Abschnitt " + section + " nicht zusammenhängend");
                }
                currentType = type;
                generator.writeName(type);
                generator.writeStartArray();
            }
            generator.writePOJO(record);
        }

        void finish() {
            if (currentType != null) {
                generator.writeEndArray();
                generator.writeEndObject();
            }
        }
    }

    private void requireUnique() {
        Set<String> sections = new HashSet<>();
        Set<Class<?>> entities = new HashSet<>();
        Set<Integer> orders = new HashSet<>();
        for (UserDataContributor contributor : contributors) {
            if (!sections.add(contributor.section())) {
                throw new IllegalStateException("Abschnitt doppelt: " + contributor.section());
            }
            if (!orders.add(contributor.getOrder())) {
                throw new IllegalStateException("Reihenfolge doppelt vergeben: " + contributor.getOrder());
            }
            for (Class<?> entity : contributor.entities()) {
                if (!entities.add(entity)) {
                    throw new IllegalStateException("Entität in zwei Beiträgen: " + entity.getName());
                }
            }
        }
    }
}
