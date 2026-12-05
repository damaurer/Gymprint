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
import java.util.function.Function;
import java.util.function.Predicate;
import org.springframework.core.OrderComparator;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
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
    private final PlatformTransactionManager transactions;

    public UserDataRegistry(List<UserDataContributor> contributors, JsonMapper json, PlatformTransactionManager transactions) {
        this.transactions = transactions;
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

    /** Alle Abschnitte eines Dokuments im Speicher (Tests, kleine Dateien); siehe {@link #importData(UUID, Function, Predicate, ImportMode)}. */
    public List<ImportResult> importData(UUID ownerId, UserDataDocument document, ImportMode mode) {
        return importData(ownerId, document::reader, section -> true, mode);
    }

    /**
     * Import aller Abschnitte in Export-Reihenfolge in einer Transaktion (#94). {@code readers} liefert je Abschnitt die
     * Quelle, {@code includeSection} wählt aus (Einstellungen nur auf Wunsch); ausgelassene Abschnitte fehlen im
     * Ergebnis. Alle Beiträge teilen sich die {@link ImportIds} des Laufs. Der Probelauf ({@link ImportMode#PREVIEW})
     * schreibt wie die Ausführung, läuft aber in einer eigenen Transaktion, die am Ende zurückgerollt wird.
     */
    public List<ImportResult> importData(UUID ownerId, Function<String, UserDataReader> readers, Predicate<String> includeSection, ImportMode mode) {
        TransactionTemplate template = new TransactionTemplate(transactions);
        if (mode == ImportMode.PREVIEW) {
            template.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        }
        return template.execute(status -> {
            if (mode == ImportMode.PREVIEW) {
                status.setRollbackOnly();
            }
            ImportIds ids = new ImportIds();
            List<ImportResult> results = new ArrayList<>();
            for (UserDataContributor contributor : contributors) {
                if (includeSection.test(contributor.section())) {
                    results.add(contributor.importData(ownerId, withIds(readers.apply(contributor.section()), ids), mode));
                }
            }
            return List.copyOf(results);
        });
    }

    private static UserDataReader withIds(UserDataReader reader, ImportIds ids) {
        return new UserDataReader() {
            @Override
            public <T> List<T> read(String type, Class<T> recordType) {
                return reader.read(type, recordType);
            }

            @Override
            public ImportIds ids() {
                return ids;
            }
        };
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
