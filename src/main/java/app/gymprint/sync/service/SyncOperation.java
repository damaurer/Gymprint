package app.gymprint.sync.service;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;

/**
 * Eine Operation aus der Offline-Warteschlange (docs/02 §3.6, #48).
 *
 * @param idempotencyKey vom Client erzeugt; dieselbe Operation wirkt genau einmal
 * @param entity Name des {@link SyncHandler}, z. B. {@code settings}
 * @param id UUID des Objekts, beim Anlegen vom Client vergeben
 * @param baseVersion Version, auf der die Änderung beruht (Versionsprüfung); beim Anlegen leer
 * @param op Art der Operation
 * @param patch nur die geänderten Felder
 * @param fieldClock Änderungszeitpunkt je Feld auf dem Gerät; fehlt ein Feld, gilt {@code clientTs}
 * @param clientTs Zeitpunkt der Operation auf dem Gerät
 */
public record SyncOperation(
    @NotNull UUID idempotencyKey,
    @NotBlank @Size(max = 64) @Pattern(regexp = "[a-z][a-z0-9-]*") String entity,
    @NotNull UUID id,
    Long baseVersion,
    @NotNull SyncOperationType op,
    @Size(max = 100) Map<String, Object> patch,
    @Size(max = 100) Map<String, Instant> fieldClock,
    Instant clientTs
) {
    public Map<String, Object> patchOrEmpty() {
        return patch == null ? Map.of() : patch;
    }
}
