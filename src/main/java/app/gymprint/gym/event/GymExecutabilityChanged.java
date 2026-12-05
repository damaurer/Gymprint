package app.gymprint.gym.event;

import app.gymprint.event.DomainEvent;
import com.fasterxml.jackson.annotation.JsonIgnore;
import java.util.List;
import java.util.UUID;

/**
 * Die ausführbaren Übungen eines Gyms haben sich geändert (#85, FA-GYM-16, ADR 0058): nach einer Neuberechnung genau
 * einmal je Gym, mit den hinzugekommenen und weggefallenen Übungen. Das Modul {@code program} sucht damit in #109
 * betroffene aktive Programme. Betrifft keine einzelne Person ({@link #ownerId} leer); die erste Berechnung eines Gyms
 * meldet nichts.
 */
public record GymExecutabilityChanged(UUID gymId, List<UUID> added, List<UUID> removed) implements DomainEvent {
    public GymExecutabilityChanged {
        added = List.copyOf(added);
        removed = List.copyOf(removed);
    }

    @Override
    @JsonIgnore
    public UUID ownerId() {
        return null;
    }
}
