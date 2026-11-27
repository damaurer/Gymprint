package app.gymprint.gym.service;

import java.util.UUID;

/**
 * Gyms zusammenführen (#90, FA-ADM-08, ADR 0063): Jedes Modul, das auf Gyms verweist (festes Gym und Favoriten,
 * Einheiten und aktives Training, Geräteeinstellungen, später das Programm), hängt seine Verweise von einem Gym auf ein
 * anderes um, für alle Personen und in der Transaktion der Moderation. Danach trägt das alte Gym den Status
 * {@code merged} mit {@code mergedIntoId}; {@link GymReferences#target} folgt dem für spätere Verweise.
 *
 * <p>Jede Änderung an synchronisierten Daten meldet das Modul über {@code SyncChangeRecorder}, damit die Geräte der
 * betroffenen Personen den neuen Verweis bekommen.
 */
public interface GymMergeParticipant {
    /**
     * Ersetzt alle Verweise auf {@code fromGymId} durch {@code toGymId}.
     *
     * @return Zahl der geänderten Datensätze, nur für Zählungen im Protokoll
     */
    long reassignGym(UUID fromGymId, UUID toGymId);
}
