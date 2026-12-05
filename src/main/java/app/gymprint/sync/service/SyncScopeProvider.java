package app.gymprint.sync.service;

import java.util.Set;
import java.util.UUID;

/**
 * Bereiche gemeinsamer Daten, die die Geräte einer Person spiegeln (#80, ADR 0053), z. B. {@code gym:<id>} für das
 * feste Gym, alle Standorte des Anbieters und die Favoriten. Fachmodule liefern ihn als Bean; die Synchronisation
 * kennt sie dadurch nicht einzeln. Der Umfang wird bei jeder Abfrage neu bestimmt.
 */
public interface SyncScopeProvider {
    Set<String> scopes(UUID ownerId);
}
