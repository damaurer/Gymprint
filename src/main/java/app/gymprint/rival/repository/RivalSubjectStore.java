package app.gymprint.rival.repository;

import java.security.SecureRandom;
import java.util.Collection;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

/**
 * Nummern der Personen für die Administration des Kontrahenten-Modus (#121, FA-RIVAL-22): „Mitglied 4 812“. Zufällig
 * beim ersten Bedarf vergeben und stabil, damit wiederholte Meldungen derselben Person erkennbar sind, aber weder Name
 * noch ID nach außen gehen. Wie das Pseudonym der Gym-Moderation, aber eigenständig, damit die beiden Bereiche keine
 * Person über eine gemeinsame Kennung verknüpfen.
 */
@Repository
public class RivalSubjectStore {

    static final int MIN = 1_000;
    static final int MAX = 999_999;

    private final NamedParameterJdbcTemplate jdbc;
    private final SecureRandom random = new SecureRandom();

    public RivalSubjectStore(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    /** Nummer der Person; beim ersten Bedarf vergeben. */
    public int number(UUID person) {
        Optional<Integer> existing = find(person);
        if (existing.isPresent()) {
            return existing.get();
        }
        for (int attempt = 0; attempt < 10; attempt++) {
            // „on conflict do nothing“ ohne Ziel: Eine Kollision der Nummer darf die Transaktion nicht abbrechen
            jdbc.update(
                "insert into rival_subject (user_id, number, created_at) values (:user, :number, now()) on conflict do nothing",
                new MapSqlParameterSource("user", person).addValue("number", MIN + random.nextInt(MAX - MIN + 1))
            );
            existing = find(person);
            if (existing.isPresent()) {
                return existing.get();
            }
        }
        throw new IllegalStateException("rival subject number");
    }

    /** Nummern mehrerer Personen (vergibt fehlende). */
    public Map<UUID, Integer> numbers(Collection<UUID> persons) {
        Map<UUID, Integer> result = new HashMap<>();
        for (UUID person : persons) {
            if (person != null && !result.containsKey(person)) {
                result.put(person, number(person));
            }
        }
        return result;
    }

    /** Person zu einer Nummer, nur für Ausschluss und Aufheben. */
    public Optional<UUID> person(int number) {
        List<UUID> found = jdbc.queryForList("select user_id from rival_subject where number = :number", Map.of("number", number), UUID.class);
        return found.stream().findFirst();
    }

    /** Kontolöschung: die Nummer verschwindet mit der Person. */
    public void erase(UUID person) {
        jdbc.update("delete from rival_subject where user_id = :user", Map.of("user", person));
    }

    private Optional<Integer> find(UUID person) {
        return jdbc.queryForList("select number from rival_subject where user_id = :user", Map.of("user", person), Integer.class).stream().findFirst();
    }
}
