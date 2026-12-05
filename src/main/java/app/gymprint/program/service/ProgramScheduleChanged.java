package app.gymprint.program.service;

import java.util.UUID;

/**
 * Der Wochenplan der Person hat sich geändert (#106): Programm aktiviert, Tag verschoben, getauscht, ausgelassen oder
 * dauerhaft auf einen anderen Wochentag gelegt. Synchron in derselben Transaktion an Spring-Listener; die Erinnerungen
 * (#92) rechnen damit ihren nächsten Zeitpunkt neu (FA-DAY-05).
 */
public record ProgramScheduleChanged(UUID ownerId) {}
