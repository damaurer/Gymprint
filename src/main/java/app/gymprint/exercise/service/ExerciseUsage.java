package app.gymprint.exercise.service;

import java.util.List;
import java.util.Map;
import java.util.UUID;

/**
 * Erweiterungspunkt für den Löschschutz (FA-EXER-06, #56, ADR 0031): Jedes Modul, das auf Übungen verweist (Pläne
 * ab #58, später Training, Gyms, Programme), meldet als Bean, ob eine Übung bei der Person verwendet wird. Eine
 * verwendete Übung lässt sich nicht löschen; der Hinweis nennt die Verwendung.
 */
public interface ExerciseUsage {
    /**
     * Verwendungen der Übung bei {@code ownerId}; leer, wenn sie dieses Modul nicht nutzt.
     *
     * @param exerciseId Übung
     * @param ownerId Person aus dem Sicherheitskontext
     */
    List<ExerciseUse> uses(UUID exerciseId, UUID ownerId);

    /**
     * Wie oft die Übung über alle Personen verwendet wird (Pläne, Trainings …), nur als Zahl: Die Prüfliste der
     * Administration zeigt häufig verwendete Vorschläge zuerst (#57), später auch #104. Ohne Angabe 0.
     */
    default long countUses(UUID exerciseId) {
        return 0;
    }

    /**
     * {@link #countUses} für alle Übungen auf einmal, nur Übungen mit Verwendung (#104: Prüfliste „Beschreibungen“
     * mit über tausend Einträgen). Ohne Angabe leer.
     */
    default Map<UUID, Long> countAllUses() {
        return Map.of();
    }

    /**
     * Eine Verwendung: Bereich wie {@code plans} (Schlüssel {@code exercises.usage.<area>} im Client) und Namen der
     * Objekte, z. B. Planname. Namen gehen nur an die Person selbst, nie ins Protokoll.
     */
    record ExerciseUse(String area, List<String> names) {
        public ExerciseUse {
            names = List.copyOf(names);
        }
    }
}
