package app.gymprint.account.data;

import java.util.Map;
import java.util.Set;
import java.util.UUID;
import org.springframework.core.Ordered;

/**
 * Vertrag, über den jedes Fachmodul die Daten einer Person bereitstellt (#43). Datenauskunft und Kontolöschung
 * (#52), Zählung in den Einstellungen (#51) und Import (#94) arbeiten nur über die {@link UserDataRegistry} und
 * kennen die Module nicht einzeln.
 *
 * <p>Die Reihenfolge ({@link #getOrder()}, Werte aus {@link UserDataOrder}) folgt den Abhängigkeiten: Export und
 * Import laufen aufsteigend (Profil zuerst, Übungen vor Plänen vor Einheiten), das Löschen absteigend. Jede Entität
 * mit {@code ownerId} muss genau ein Beitrag in {@link #entities()} nennen; das prüft ein Test.
 */
public interface UserDataContributor extends Ordered {
    /** Abschnitt im Export, eindeutig und stabil, z. B. {@code profile} oder {@code workout}. */
    String section();

    /** Entitäten, deren Datensätze dieser Beitrag vollständig exportiert, importiert, zählt und löscht. */
    Set<Class<?>> entities();

    /** Schreibt alle Datensätze der Person in ihren Abschnitt. */
    void export(UUID ownerId, UserDataWriter writer);

    /**
     * Liest den eigenen Abschnitt; {@link ImportMode#PREVIEW} schreibt nichts. Der Eigentümer ist immer
     * {@code ownerId} aus der Anmeldung, nie ein Wert aus der Datei.
     */
    ImportResult importData(UUID ownerId, UserDataReader reader, ImportMode mode);

    /** Löscht oder anonymisiert alle Datensätze der Person (Kontolöschung). */
    void deleteAll(UUID ownerId);

    /** Zahl der Datensätze der Person, z. B. für „Deine Daten“ in den Einstellungen. */
    long count(UUID ownerId);

    /**
     * Kennzahlen für die Einstellungen (FA-SET-08), z. B. {@code WORKOUTS → 12}; Module ohne passende Datensätze
     * melden nichts. Die {@link UserDataRegistry} summiert über alle Beiträge.
     */
    default Map<UserDataStatistic, Long> statistics(UUID ownerId) {
        return Map.of();
    }
}
