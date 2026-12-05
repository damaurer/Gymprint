package app.gymprint.event;

import java.util.UUID;

/**
 * Fachliches Ereignis, zugestellt über die Outbox (#64, ADR 0038). Umsetzungen sind Records mit IDs und den nötigsten
 * Werten; sie werden als JSON gespeichert und beim Zustellen wieder gelesen. Eine umbenannte Klasse braucht deshalb
 * eine Migration der noch nicht zugestellten Zeilen ({@code domain_event.event_type}).
 */
public interface DomainEvent {
    /** Person, deren Daten das Ereignis betrifft; ihre Ereignisse werden mit dem Konto gelöscht. */
    UUID ownerId();
}
