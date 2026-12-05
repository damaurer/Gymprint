package app.gymprint.plan.service;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.function.Function;
import java.util.stream.Collectors;

/**
 * Drei-Wege-Zusammenführung eines Plans (#58, E-45, ADR 0033). Alle Werte sind kanonisch ({@link PlanCodec}).
 *
 * <ul>
 *   <li><b>Planfelder:</b> Hat nur eine Seite ein Feld gegenüber der Basis geändert, gilt ihre Fassung. Haben beide es
 *       verschieden geändert, ist es ein Konflikt.
 *   <li><b>Planübungen</b> (über ihre UUID): ebenso je Übung als Ganzes. Löschen gewinnt gegen Ändern; neue Übungen
 *       beider Seiten bleiben erhalten.
 *   <li><b>Reihenfolge:</b> Die gemeinsamen Übungen folgen der Seite, die umsortiert hat; haben beide verschieden
 *       umsortiert, ist es ein Konflikt. Neue Übungen stehen hinter ihrem Vorgänger auf ihrer Seite.
 *   <li><b>Gruppen</b> (#61): Gruppenart und -parameter stehen in jeder Planübung der Gruppe; Gruppieren, Auflösen
 *       und Einstellen ändern also alle betroffenen Planübungen. Hängt eine Gruppe nach dem Zusammenführen nicht mehr
 *       zusammen oder ist sie uneinheitlich, ist es ein Konflikt.
 * </ul>
 *
 * Ohne Konflikt entsteht der vollständige neue Stand; die Felder ohne Änderung im Patch kommen vom Server.
 */
public final class PlanMerge {

    private static final String EXERCISES = "exercises";

    private PlanMerge() {}

    /**
     * @param base Stand der Version, auf der die Änderung des Geräts beruht
     * @param server aktueller Stand auf dem Server
     * @param patch geänderte Felder des Geräts; {@code exercises} immer als vollständige Liste
     * @return vollständiger zusammengeführter Stand oder leer bei Konflikt
     */
    public static Optional<Map<String, Object>> merge(Map<String, Object> base, Map<String, Object> server, Map<String, Object> patch) {
        Map<String, Object> merged = new LinkedHashMap<>(server);
        for (Map.Entry<String, Object> field : patch.entrySet()) {
            String name = field.getKey();
            if (EXERCISES.equals(name)) {
                Optional<List<PlanExerciseData>> exercises = mergeExercises(
                    PlanCodec.exerciseList(base.getOrDefault(EXERCISES, List.of())),
                    PlanCodec.exerciseList(server.getOrDefault(EXERCISES, List.of())),
                    PlanCodec.exerciseList(field.getValue())
                );
                if (exercises.isEmpty()) {
                    return Optional.empty();
                }
                merged.put(EXERCISES, exercises.get());
                continue;
            }
            Object original = base.get(name);
            Object mine = field.getValue();
            Object theirs = server.get(name);
            boolean mineChanged = !Objects.equals(original, mine);
            boolean theirsChanged = !Objects.equals(original, theirs);
            if (mineChanged && theirsChanged && !Objects.equals(mine, theirs)) {
                return Optional.empty();
            }
            if (mineChanged) {
                merged.put(name, mine);
            }
        }
        return Optional.of(merged);
    }

    static Optional<List<PlanExerciseData>> mergeExercises(List<PlanExerciseData> base, List<PlanExerciseData> server, List<PlanExerciseData> mine) {
        Map<UUID, PlanExerciseData> b = byId(base);
        Map<UUID, PlanExerciseData> s = byId(server);
        Map<UUID, PlanExerciseData> m = byId(mine);
        Set<UUID> all = new LinkedHashSet<>();
        all.addAll(s.keySet());
        all.addAll(m.keySet());
        all.addAll(b.keySet());

        Map<UUID, PlanExerciseData> result = new LinkedHashMap<>();
        for (UUID id : all) {
            PlanExerciseData original = b.get(id);
            PlanExerciseData theirs = s.get(id);
            PlanExerciseData own = m.get(id);
            if (original != null) {
                // Löschen gewinnt: fehlt die Übung auf einer Seite, bleibt sie weg
                if (theirs == null || own == null) {
                    continue;
                }
                boolean ownChanged = !own.equals(original);
                boolean theirsChanged = !theirs.equals(original);
                if (ownChanged && theirsChanged && !own.equals(theirs)) {
                    return Optional.empty();
                }
                result.put(id, ownChanged ? own : theirs);
            } else if (theirs != null && own != null) {
                // Dieselbe UUID auf beiden Seiten neu: nur gleich ohne Konflikt
                if (!theirs.equals(own)) {
                    return Optional.empty();
                }
                result.put(id, theirs);
            } else {
                result.put(id, theirs != null ? theirs : own);
            }
        }

        Optional<List<UUID>> order = order(ids(base), ids(server), ids(mine), result.keySet());
        // Gruppen müssen danach noch zusammenhängen und gleich eingestellt sein (#61), sonst Konflikt
        return order.map(ids -> ids.stream().map(result::get).toList()).filter(PlanGroups::consistent);
    }

    /** Reihenfolge der zusammengeführten Übungen; leer, wenn beide Seiten die gemeinsamen verschieden umsortiert haben. */
    static Optional<List<UUID>> order(List<UUID> base, List<UUID> server, List<UUID> mine, Set<UUID> kept) {
        Set<UUID> common = new HashSet<>(kept);
        common.retainAll(base);
        common.retainAll(server);
        common.retainAll(mine);
        List<UUID> inBase = base.stream().filter(common::contains).toList();
        List<UUID> inServer = server.stream().filter(common::contains).toList();
        List<UUID> inMine = mine.stream().filter(common::contains).toList();
        List<UUID> ordered;
        if (inMine.equals(inBase)) {
            ordered = new ArrayList<>(inServer);
        } else if (inServer.equals(inBase) || inServer.equals(inMine)) {
            ordered = new ArrayList<>(inMine);
        } else {
            return Optional.empty();
        }
        insertAdded(ordered, server, kept);
        insertAdded(ordered, mine, kept);
        return Optional.of(ordered);
    }

    /** Fügt Übungen aus {@code side}, die noch fehlen, hinter ihrem nächsten schon einsortierten Vorgänger ein. */
    private static void insertAdded(List<UUID> ordered, List<UUID> side, Set<UUID> kept) {
        for (int i = 0; i < side.size(); i++) {
            UUID id = side.get(i);
            if (!kept.contains(id) || ordered.contains(id)) {
                continue;
            }
            int position = 0;
            for (int j = i - 1; j >= 0; j--) {
                int index = ordered.indexOf(side.get(j));
                if (index >= 0) {
                    position = index + 1;
                    break;
                }
            }
            ordered.add(position, id);
        }
    }

    private static Map<UUID, PlanExerciseData> byId(List<PlanExerciseData> exercises) {
        return exercises.stream().collect(Collectors.toMap(PlanExerciseData::id, Function.identity(), (a, b) -> a, LinkedHashMap::new));
    }

    private static List<UUID> ids(List<PlanExerciseData> exercises) {
        return exercises.stream().map(PlanExerciseData::id).toList();
    }
}
