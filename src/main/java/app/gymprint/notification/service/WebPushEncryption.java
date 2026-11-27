package app.gymprint.notification.service;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.SecureRandom;
import java.security.interfaces.ECPrivateKey;
import java.security.interfaces.ECPublicKey;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.Mac;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/**
 * Verschlüsselung der Nutzlast nach RFC 8291 mit Inhaltskodierung {@code aes128gcm} (RFC 8188), nur JCA (ADR 0064).
 * Je Nachricht ein neues Schlüsselpaar des Servers und ein neues Salz; der Datensatz ist genau einer (Nutzlast unter
 * 4 KB), mit Begrenzer {@code 0x02}.
 */
public final class WebPushEncryption {

    /** Datensatzgröße im Kopf; größer als jede erlaubte Nutzlast, also genau ein Datensatz. */
    static final int RECORD_SIZE = 4096;
    /** Höchste Klartextlänge: Datensatz minus Begrenzer und GCM-Tag. */
    public static final int MAX_PLAINTEXT = RECORD_SIZE - 1 - 16;

    private static final byte[] KEY_INFO = "WebPush: info\0".getBytes(StandardCharsets.US_ASCII);
    private static final byte[] CEK_INFO = "Content-Encoding: aes128gcm\0".getBytes(StandardCharsets.US_ASCII);
    private static final byte[] NONCE_INFO = "Content-Encoding: nonce\0".getBytes(StandardCharsets.US_ASCII);
    private static final SecureRandom RANDOM = new SecureRandom();

    private WebPushEncryption() {}

    /** Verschlüsselt für ein Gerät mit seinem öffentlichen Schlüssel {@code p256dh} und Geheimnis {@code auth}. */
    public static byte[] encrypt(byte[] plaintext, byte[] uaPublic, byte[] authSecret) throws GeneralSecurityException {
        byte[] salt = new byte[16];
        RANDOM.nextBytes(salt);
        return encrypt(plaintext, uaPublic, authSecret, EcKeys.generate(), salt);
    }

    /** Wie {@link #encrypt(byte[], byte[], byte[])} mit festem Schlüsselpaar und Salz (Testvektor aus RFC 8291 Anhang A). */
    static byte[] encrypt(byte[] plaintext, byte[] uaPublic, byte[] authSecret, KeyPair server, byte[] salt) throws GeneralSecurityException {
        if (plaintext.length > MAX_PLAINTEXT) {
            throw new GeneralSecurityException("Nutzlast zu groß");
        }
        if (authSecret.length != 16 || salt.length != 16) {
            throw new GeneralSecurityException("Ungültiges Geheimnis");
        }
        ECPublicKey uaKey = EcKeys.publicKey(uaPublic);
        byte[] asPublic = EcKeys.encode((ECPublicKey) server.getPublic());

        KeyAgreement agreement = KeyAgreement.getInstance("ECDH");
        agreement.init((ECPrivateKey) server.getPrivate());
        agreement.doPhase(uaKey, true);
        byte[] ecdhSecret = agreement.generateSecret();

        // RFC 8291 §3.3/3.4: IKM aus ECDH und Geheimnis des Geräts, dann Schlüssel und Nonce nach RFC 8188
        byte[] prkKey = hmac(authSecret, ecdhSecret);
        byte[] ikm = hmac(prkKey, concat(KEY_INFO, uaPublic, asPublic, new byte[] { 1 }));
        byte[] prk = hmac(salt, ikm);
        byte[] cek = Arrays.copyOf(hmac(prk, concat(CEK_INFO, new byte[] { 1 })), 16);
        byte[] nonce = Arrays.copyOf(hmac(prk, concat(NONCE_INFO, new byte[] { 1 })), 12);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(cek, "AES"), new GCMParameterSpec(128, nonce));
        byte[] ciphertext = cipher.doFinal(concat(plaintext, new byte[] { 2 }));

        return ByteBuffer.allocate(16 + 4 + 1 + asPublic.length + ciphertext.length)
            .put(salt)
            .putInt(RECORD_SIZE)
            .put((byte) asPublic.length)
            .put(asPublic)
            .put(ciphertext)
            .array();
    }

    static byte[] hmac(byte[] key, byte[] data) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        return mac.doFinal(data);
    }

    static byte[] concat(byte[]... parts) {
        int length = 0;
        for (byte[] part : parts) {
            length += part.length;
        }
        ByteBuffer buffer = ByteBuffer.allocate(length);
        for (byte[] part : parts) {
            buffer.put(part);
        }
        return buffer.array();
    }
}
