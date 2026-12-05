package app.gymprint.gym.service.catalog;

import app.gymprint.gym.domain.GymSearchText;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

/**
 * Schlägt für einen Gerätedatensatz der Mitglieder einen feinen Gerätetyp vor (#132, ADR 0104): Name und Modelltext
 * gegen Namen und Synonyme der aktiven Typen, als ganze Wörter nach {@link GymSearchText}. Der längste Treffer gewinnt,
 * ein Typ derselben Art geht vor. Gibt es zwei gleich gute Treffer verschiedener Typen, gibt es keinen Vorschlag: nichts
 * wird geraten. Der Vorschlag wirkt erst nach Freigabe in der Prüfliste.
 */
public final class DeviceTypeMatcher {

    /** Typ mit den Texten, die zählen. */
    public record Candidate(String id, String kindId, List<String> names) {}

    private final List<Prepared> types = new ArrayList<>();

    private record Prepared(String id, String kindId, List<String> keys) {}

    public DeviceTypeMatcher(Collection<Candidate> candidates) {
        for (Candidate candidate : candidates) {
            List<String> keys = candidate.names().stream().map(GymSearchText::normalize).filter(key -> !key.isEmpty()).distinct().toList();
            types.add(new Prepared(candidate.id(), candidate.kindId(), keys));
        }
    }

    /** Vorschlag für Name und Modelltext eines Datensatzes der Art {@code kindId}; leer ohne eindeutigen Treffer. */
    public Optional<String> suggest(String kindId, String name, String modelText) {
        String text = " " + GymSearchText.normalize((name == null ? "" : name) + " " + (modelText == null ? "" : modelText)) + " ";
        if (text.isBlank()) {
            return Optional.empty();
        }
        String best = null;
        int bestScore = 0;
        boolean tie = false;
        for (Prepared type : types) {
            int length = 0;
            for (String key : type.keys()) {
                if (key.length() > length && text.contains(" " + key + " ")) {
                    length = key.length();
                }
            }
            if (length == 0) {
                continue;
            }
            int score = length * 2 + (type.kindId().equals(kindId) ? 1 : 0);
            if (score > bestScore) {
                best = type.id();
                bestScore = score;
                tie = false;
            } else if (score == bestScore && !type.id().equals(best)) {
                tie = true;
            }
        }
        return tie ? Optional.empty() : Optional.ofNullable(best);
    }
}
