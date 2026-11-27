package app.gymprint.notification.service;

import java.time.Duration;
import java.util.List;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Web Push (#91, docs/03 B4 „Push“, ADR 0064).
 *
 * @param vapidPublicKey öffentlicher VAPID-Schlüssel (P-256, unkomprimiert, Base64url), aus dem Geheimnisspeicher;
 *     erzeugen mit {@code node frontend/tools/vapid-keys.mjs}
 * @param vapidPrivateKey privater VAPID-Schlüssel ({@code d}, Base64url), nur aus dem Geheimnisspeicher
 * @param subject Kontaktangabe des Betreibers für die Push-Dienste ({@code mailto:} oder {@code https:}, RFC 8292)
 * @param generateKeys ohne Schlüssel beim Start ein Paar erzeugen (nur Entwicklung und Tests; nach jedem Neustart
 *     abonnieren die Geräte neu); sonst ist Web Push ohne Schlüssel aus
 * @param allowedHosts Push-Dienste, an die der Server sendet (Freigabeliste, docs/03 B4 „Netzwerk“); ein Eintrag mit
 *     führendem Punkt gilt für alle Unterdomänen. Andere Endpoints lehnt das Anmelden ab (kein Versand an beliebige
 *     Adressen).
 * @param allowInsecure auch {@code http:} (nur Tests mit simuliertem Push-Dienst)
 * @param timeout Zeitlimit je Zustellung
 * @param maxAttempts Versuche je Zustellung bei 429 und 5xx
 * @param initialRetryDelay erster Abstand zwischen zwei Versuchen; verdoppelt sich, {@code Retry-After} geht vor
 * @param maxRetryDelay längster Abstand; ein längeres {@code Retry-After} beendet die Versuche
 */
@ConfigurationProperties(prefix = "gymprint.push")
public record PushProperties(
    String vapidPublicKey,
    String vapidPrivateKey,
    @DefaultValue("mailto:betrieb@gymprint.app") String subject,
    @DefaultValue("false") boolean generateKeys,
    @DefaultValue(
        { "fcm.googleapis.com", ".push.apple.com", "updates.push.services.mozilla.com", ".notify.windows.com" }
    ) List<String> allowedHosts,
    @DefaultValue("false") boolean allowInsecure,
    @DefaultValue("10s") Duration timeout,
    @DefaultValue("5") int maxAttempts,
    @DefaultValue("2s") Duration initialRetryDelay,
    @DefaultValue("5m") Duration maxRetryDelay
) {}
