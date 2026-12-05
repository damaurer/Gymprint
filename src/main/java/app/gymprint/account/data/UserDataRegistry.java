package app.gymprint.account.data;

import java.util.ArrayList;
import java.util.EnumMap;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.core.OrderComparator;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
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

    /** Löscht alle Daten der Person in umgekehrter Reihenfolge (abhängige Daten zuerst, das Profil zuletzt). */
    @Transactional
    public void deleteAll(UUID ownerId) {
        contributors.reversed().forEach(contributor -> contributor.deleteAll(ownerId));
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
