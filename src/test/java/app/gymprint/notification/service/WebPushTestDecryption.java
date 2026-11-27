package app.gymprint.notification.service;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.interfaces.ECPrivateKey;
import java.security.interfaces.ECPublicKey;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyAgreement;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/** Entschlüsselung wie im Browser (RFC 8291, eine Datensatz-Nachricht), für Tests mit simuliertem Push-Dienst. */
public final class WebPushTestDecryption {

    private WebPushTestDecryption() {}

    public static byte[] decrypt(byte[] body, ECPrivateKey uaPrivate, byte[] uaPublic, byte[] authSecret) throws GeneralSecurityException {
        ByteBuffer buffer = ByteBuffer.wrap(body);
        byte[] salt = new byte[16];
        buffer.get(salt);
        int recordSize = buffer.getInt();
        if (recordSize != WebPushEncryption.RECORD_SIZE) {
            throw new GeneralSecurityException("Datensatzgröße " + recordSize);
        }
        byte[] asPublic = new byte[buffer.get()];
        buffer.get(asPublic);
        byte[] ciphertext = new byte[buffer.remaining()];
        buffer.get(ciphertext);

        ECPublicKey asKey = EcKeys.publicKey(asPublic);
        KeyAgreement agreement = KeyAgreement.getInstance("ECDH");
        agreement.init(uaPrivate);
        agreement.doPhase(asKey, true);
        byte[] ecdh = agreement.generateSecret();

        byte[] prkKey = WebPushEncryption.hmac(authSecret, ecdh);
        byte[] ikm = WebPushEncryption.hmac(prkKey, WebPushEncryption.concat(ascii("WebPush: info\0"), uaPublic, asPublic, new byte[] { 1 }));
        byte[] prk = WebPushEncryption.hmac(salt, ikm);
        byte[] cek = Arrays.copyOf(WebPushEncryption.hmac(prk, WebPushEncryption.concat(ascii("Content-Encoding: aes128gcm\0"), new byte[] { 1 })), 16);
        byte[] nonce = Arrays.copyOf(WebPushEncryption.hmac(prk, WebPushEncryption.concat(ascii("Content-Encoding: nonce\0"), new byte[] { 1 })), 12);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, new SecretKeySpec(cek, "AES"), new GCMParameterSpec(128, nonce));
        byte[] padded = cipher.doFinal(ciphertext);
        int end = padded.length - 1;
        while (end >= 0 && padded[end] == 0) {
            end--;
        }
        if (end < 0 || padded[end] != 2) {
            throw new GeneralSecurityException("Kein letzter Datensatz");
        }
        return Arrays.copyOf(padded, end);
    }

    private static byte[] ascii(String value) {
        return value.getBytes(StandardCharsets.US_ASCII);
    }
}
