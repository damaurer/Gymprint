package app.gymprint.importexport.service;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.UUID;

/**
 * IDs aus einer LOCALlift-Sicherung (#95, MIG-03, docs/02 §3.9): LOCALlift vergibt Texte der Form
 * {@code Date.now()-zufall}. Gymprint leitet daraus UUIDs Version 5 ab, mit festem Namensraum und dem Typ im Namen
 * ({@code localift:plan:<id>}), damit ein zweiter Import derselben Datei dieselben IDs trifft. Gehört eine solche ID
 * schon einer anderen Person (dieselbe Datei in zwei Konten), ersetzt der Importrahmen sie wie jede fremde ID
 * ({@link app.gymprint.account.data.ImportIds#replacement}).
 */
final class LocalliftIds {

    /** Fester Namensraum für LOCALlift-IDs; nie ändern, sonst legt ein zweiter Import alles doppelt an. */
    static final UUID NAMESPACE = UUID.fromString("6f1c2a64-58f4-4b8e-9d2a-3c7e1f0b9a41");

    private LocalliftIds() {}

    /** UUID Version 5 (RFC 9562) für {@code localift:<type>:<id>}. */
    static UUID of(String type, String id) {
        return v5(NAMESPACE, "localift:" + type + ":" + id);
    }

    static UUID v5(UUID namespace, String name) {
        MessageDigest sha1;
        try {
            sha1 = MessageDigest.getInstance("SHA-1");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        ByteBuffer prefix = ByteBuffer.allocate(16).putLong(namespace.getMostSignificantBits()).putLong(namespace.getLeastSignificantBits());
        sha1.update(prefix.array());
        byte[] hash = sha1.digest(name.getBytes(StandardCharsets.UTF_8));
        hash[6] = (byte) ((hash[6] & 0x0f) | 0x50);
        hash[8] = (byte) ((hash[8] & 0x3f) | 0x80);
        ByteBuffer bytes = ByteBuffer.wrap(hash, 0, 16);
        return new UUID(bytes.getLong(), bytes.getLong());
    }
}
