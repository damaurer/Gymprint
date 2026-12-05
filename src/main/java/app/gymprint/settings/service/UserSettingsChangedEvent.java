package app.gymprint.settings.service;

import java.util.UUID;

/**
 * Die Einstellungen einer Person haben sich geändert (#92), synchronisiert oder importiert. Synchron in der
 * Transaktion der Änderung veröffentlicht; z. B. rechnet das Modul {@code notification} den nächsten
 * Erinnerungszeitpunkt neu. Enthält nur die ID, keine Werte.
 */
public record UserSettingsChangedEvent(UUID ownerId) {}
