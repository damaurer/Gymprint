package app.gymprint.account.service;

import java.util.UUID;

/**
 * Die Zeitzone eines Profils hat sich geändert (#92). Synchron in der Transaktion veröffentlicht; das Modul
 * {@code notification} rechnet damit den nächsten Erinnerungszeitpunkt neu.
 */
public record TimeZoneChangedEvent(UUID ownerId) {}
