package app.gymprint.rival.service;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Kontrahenten-Modus (#115, docs/02 §3.8a, ADR 0088).
 *
 * @param consentVersion aktuelle Fassung der Einwilligung; die Texte dazu stehen im Client unter {@code rivals.consent.*}.
 *     Ändert sich der Umfang, steigt sie zusammen mit den Texten, und der Modus ruht bis zur neuen Zustimmung.
 */
@ConfigurationProperties(prefix = "gymprint.rival")
public record RivalProperties(@DefaultValue("1") int consentVersion) {}
