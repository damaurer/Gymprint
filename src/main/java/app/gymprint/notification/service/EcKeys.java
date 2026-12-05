package app.gymprint.notification.service;

import java.math.BigInteger;
import java.security.AlgorithmParameters;
import java.security.GeneralSecurityException;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.ECPrivateKey;
import java.security.interfaces.ECPublicKey;
import java.security.spec.ECGenParameterSpec;
import java.security.spec.ECParameterSpec;
import java.security.spec.ECPoint;
import java.security.spec.ECPrivateKeySpec;
import java.security.spec.ECPublicKeySpec;
import java.util.Arrays;
import java.util.Base64;

/**
 * Schlüssel auf der Kurve P-256 im Format von Web Push (#91): öffentliche Schlüssel als unkomprimierter Punkt (65 Byte,
 * {@code 0x04 || x || y}), private als Skalar {@code d} (32 Byte), beide Base64url ohne Auffüllung. Nur JCA.
 */
final class EcKeys {

    static final int PUBLIC_KEY_LENGTH = 65;
    private static final int COORDINATE_LENGTH = 32;
    private static final ECParameterSpec P256 = p256();

    private EcKeys() {}

    static KeyPair generate() {
        try {
            KeyPairGenerator generator = KeyPairGenerator.getInstance("EC");
            generator.initialize(new ECGenParameterSpec("secp256r1"));
            return generator.generateKeyPair();
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("P-256 nicht verfügbar", e);
        }
    }

    static ECPublicKey publicKey(byte[] uncompressed) throws GeneralSecurityException {
        if (uncompressed.length != PUBLIC_KEY_LENGTH || uncompressed[0] != 0x04) {
            throw new GeneralSecurityException("Kein unkomprimierter P-256-Punkt");
        }
        BigInteger x = new BigInteger(1, Arrays.copyOfRange(uncompressed, 1, 1 + COORDINATE_LENGTH));
        BigInteger y = new BigInteger(1, Arrays.copyOfRange(uncompressed, 1 + COORDINATE_LENGTH, PUBLIC_KEY_LENGTH));
        // Der Provider prüft beim Schlüsselaustausch, dass der Punkt auf der Kurve liegt
        return (ECPublicKey) KeyFactory.getInstance("EC").generatePublic(new ECPublicKeySpec(new ECPoint(x, y), P256));
    }

    static ECPrivateKey privateKey(byte[] d) throws GeneralSecurityException {
        if (d.length != COORDINATE_LENGTH) {
            throw new GeneralSecurityException("Kein P-256-Skalar");
        }
        return (ECPrivateKey) KeyFactory.getInstance("EC").generatePrivate(new ECPrivateKeySpec(new BigInteger(1, d), P256));
    }

    static byte[] encode(ECPublicKey key) {
        byte[] result = new byte[PUBLIC_KEY_LENGTH];
        result[0] = 0x04;
        copyUnsigned(key.getW().getAffineX(), result, 1);
        copyUnsigned(key.getW().getAffineY(), result, 1 + COORDINATE_LENGTH);
        return result;
    }

    static byte[] encode(ECPrivateKey key) {
        byte[] result = new byte[COORDINATE_LENGTH];
        copyUnsigned(key.getS(), result, 0);
        return result;
    }

    static byte[] decode(String base64Url) {
        return Base64.getUrlDecoder().decode(base64Url.strip());
    }

    static String base64Url(byte[] bytes) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }

    private static void copyUnsigned(BigInteger value, byte[] target, int offset) {
        byte[] bytes = value.toByteArray();
        int start = Math.max(0, bytes.length - COORDINATE_LENGTH);
        int length = bytes.length - start;
        System.arraycopy(bytes, start, target, offset + COORDINATE_LENGTH - length, length);
    }

    private static ECParameterSpec p256() {
        try {
            AlgorithmParameters parameters = AlgorithmParameters.getInstance("EC");
            parameters.init(new ECGenParameterSpec("secp256r1"));
            return parameters.getParameterSpec(ECParameterSpec.class);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("P-256 nicht verfügbar", e);
        }
    }
}
