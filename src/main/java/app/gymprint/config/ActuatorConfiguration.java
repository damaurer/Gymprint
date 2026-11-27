package app.gymprint.config;

import org.springframework.boot.actuate.endpoint.SanitizingFunction;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

/**
 * Konfiguration und Umgebung in den Betriebsansichten (#44, FA-ADM-04): Admins sehen Werte, aber nie Geheimnisse.
 * Maskiert werden typische Schlüssel (Passwort, Geheimnis, Token, Schlüssel, Zugangsdaten), Adressen mit Zugangsdaten
 * und die Gymprint-eigenen Geheimnisse (Client-Geheimnis, VAPID, Schlüssel der KI-Anbieter, alles mit {@code GYMPRINT_AI_KEY_}, #96).
 */
@Configuration(proxyBeanMethods = false)
public class ActuatorConfiguration {

    @Bean
    SanitizingFunction secretMaskingSanitizer() {
        return SanitizingFunction.sanitizeValue().ifLikelySensitive().ifKeyContains("secret", "private", "signature", "vapid", "api-key", "apikey", "gymprint_ai_key_");
    }
}
