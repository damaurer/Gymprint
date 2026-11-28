package app.gymprint.program.service;

import app.gymprint.admin.service.KpiSource;
import app.gymprint.program.repository.ProgramKpiStore;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Component;

/**
 * Programme auf der Kennzahlenseite (#110, FA-ADM-05, docs/03 A13 „Kennzahlen Programme“): Vorschläge der letzten 30
 * Tage je Auslöser, Annahme-, Teilannahme- und Ablehnungsquote (Anteil an den entschiedenen), fehlgeschlagene und
 * abgelaufene Vorschläge, Rückkehren und die drei häufigsten Austauschgründe; dazu Vorschläge je Tag. Nur Summen ohne
 * Personenbezug.
 */
@Component
class ProgramKpiSource implements KpiSource {

    /** Auslöser in fester Reihenfolge, damit die Kacheln stabil stehen. */
    static final List<String> TRIGGERS = List.of("initial", "manual", "performance", "profile_change", "gym_change", "follow_up");

    static final int TOP_REASONS = 3;

    private final ProgramKpiStore store;

    ProgramKpiSource(ProgramKpiStore store) {
        this.store = store;
    }

    @Override
    public int order() {
        return 25;
    }

    @Override
    public Section section(LocalDate from, LocalDate to) {
        java.time.Instant since = from.atStartOfDay(ZoneOffset.UTC).toInstant();
        Map<String, Long> triggers = store.proposalsByTrigger(since);
        Map<String, Long> outcomes = store.outcomes(since);
        long accepted = outcomes.getOrDefault("accepted", 0L);
        long partial = outcomes.getOrDefault("partially_accepted", 0L);
        long rejected = outcomes.getOrDefault("rejected", 0L);
        long decided = accepted + partial + rejected;
        List<Tile> tiles = new ArrayList<>();
        for (String trigger : TRIGGERS) {
            tiles.add(new Tile("trigger_" + trigger, (double) triggers.getOrDefault(trigger, 0L), Unit.COUNT));
        }
        tiles.add(new Tile("accepted_rate_30d", KpiSource.percent(accepted, decided), Unit.PERCENT));
        tiles.add(new Tile("partial_rate_30d", KpiSource.percent(partial, decided), Unit.PERCENT));
        tiles.add(new Tile("rejected_rate_30d", KpiSource.percent(rejected, decided), Unit.PERCENT));
        tiles.add(new Tile("failed_30d", (double) outcomes.getOrDefault("failed", 0L), Unit.COUNT));
        tiles.add(new Tile("expired_30d", (double) outcomes.getOrDefault("expired", 0L), Unit.COUNT));
        tiles.add(new Tile("reverts_30d", (double) store.reverts(since), Unit.COUNT));
        store
            .exchangeReasons(since)
            .entrySet()
            .stream()
            .limit(TOP_REASONS)
            .forEach(entry -> tiles.add(new Tile("reason_" + entry.getKey(), (double) entry.getValue(), Unit.COUNT)));
        Map<LocalDate, Long> perDay = store.proposalsPerDay(since);
        return new Section("program", List.copyOf(tiles), List.of(Series.daily("proposals", Unit.COUNT, from, to, day -> (double) perDay.getOrDefault(day, 0L))));
    }
}
