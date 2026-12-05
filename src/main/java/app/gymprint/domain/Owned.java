package app.gymprint.domain;

import java.util.UUID;

/**
 * Entität mit Eigentümer (Eigentümerprinzip, docs/02 §3.2). Fast immer über {@link OwnedEntity}; Entitäten, die auch
 * ohne Eigentümer bestehen, implementieren {@link OptionallyOwned}. Die Synchronisation ({@code EntitySyncHandler})
 * und der Test der Datenverträge ({@code UserDataRegistryIT}) arbeiten mit diesem Typ.
 */
public interface Owned {
    /** ID des {@code UserProfile}; bei {@link OptionallyOwned} auch {@code null}. */
    UUID getOwnerId();
}
