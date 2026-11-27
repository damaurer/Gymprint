package app.gymprint.notification.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.interfaces.ECPrivateKey;
import org.junit.jupiter.api.Test;

/** Verschlüsselung nach RFC 8291 (#91, ADR 0064) gegen den Testvektor aus Anhang A und mit eigener Entschlüsselung. */
class WebPushEncryptionTest {

    // RFC 8291, Anhang A
    private static final String PLAINTEXT = "When I grow up, I want to be a watermelon";
    private static final String AS_PUBLIC = "BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8";
    private static final String AS_PRIVATE = "yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw";
    private static final String UA_PUBLIC = "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4";
    private static final String UA_PRIVATE = "q1dXpw3UpT5VOmu_cf_v6ih07Aems3njxI-JWgLcM94";
    private static final String AUTH = "BTBZMqHH6r4Tts7J_aSIgg";
    private static final String SALT = "DGv6ra1nlYgDCS1FRnbzlw";
    private static final String BODY =
        "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN";

    @Test
    void matchesTheTestVectorOfRfc8291() throws GeneralSecurityException {
        KeyPair server = new KeyPair(EcKeys.publicKey(EcKeys.decode(AS_PUBLIC)), EcKeys.privateKey(EcKeys.decode(AS_PRIVATE)));

        byte[] body = WebPushEncryption.encrypt(
            PLAINTEXT.getBytes(StandardCharsets.UTF_8),
            EcKeys.decode(UA_PUBLIC),
            EcKeys.decode(AUTH),
            server,
            EcKeys.decode(SALT)
        );

        assertThat(EcKeys.base64Url(body)).isEqualTo(BODY);
    }

    @Test
    void theDeviceCanDecryptWhatTheServerEncrypts() throws GeneralSecurityException {
        KeyPair device = EcKeys.generate();
        byte[] auth = EcKeys.decode(AUTH);
        byte[] plaintext = "{\"title\":\"Ä\"}".getBytes(StandardCharsets.UTF_8);

        byte[] first = WebPushEncryption.encrypt(plaintext, EcKeys.encode((java.security.interfaces.ECPublicKey) device.getPublic()), auth);
        byte[] second = WebPushEncryption.encrypt(plaintext, EcKeys.encode((java.security.interfaces.ECPublicKey) device.getPublic()), auth);

        assertThat(first).as("neues Salz und Schlüsselpaar je Nachricht").isNotEqualTo(second);
        assertThat(WebPushTestDecryption.decrypt(first, (ECPrivateKey) device.getPrivate(), EcKeys.encode((java.security.interfaces.ECPublicKey) device.getPublic()), auth)).isEqualTo(plaintext);
    }

    @Test
    void decryptionOfTheTestVectorGivesThePlaintext() throws GeneralSecurityException {
        byte[] plaintext = WebPushTestDecryption.decrypt(EcKeys.decode(BODY), EcKeys.privateKey(EcKeys.decode(UA_PRIVATE)), EcKeys.decode(UA_PUBLIC), EcKeys.decode(AUTH));
        assertThat(new String(plaintext, StandardCharsets.UTF_8)).isEqualTo(PLAINTEXT);
    }

    @Test
    void rejectsPayloadsOverOneRecordAndInvalidKeys() {
        KeyPair device = EcKeys.generate();
        byte[] publicKey = EcKeys.encode((java.security.interfaces.ECPublicKey) device.getPublic());
        assertThatThrownBy(() -> WebPushEncryption.encrypt(new byte[WebPushEncryption.MAX_PLAINTEXT + 1], publicKey, new byte[16])).isInstanceOf(
            GeneralSecurityException.class
        );
        assertThatThrownBy(() -> WebPushEncryption.encrypt(new byte[10], new byte[65], new byte[16])).isInstanceOf(GeneralSecurityException.class);
        assertThatThrownBy(() -> WebPushEncryption.encrypt(new byte[10], publicKey, new byte[8])).isInstanceOf(GeneralSecurityException.class);
    }

    @Test
    void topicsAndLanguagesAreNormalised() {
        assertThat(PushDispatcher.topic("rival-started/ä:1234567890123456789012345")).hasSize(32).matches("[A-Za-z0-9_-]+");
        assertThat(PushDispatcher.locale(null, "en-GB")).hasToString("en");
        assertThat(PushDispatcher.locale("de", "en")).hasToString("de");
        assertThat(PushDispatcher.locale("fr", null)).hasToString("de");
    }
}
