package app.gymprint.ai.service;

import java.util.Optional;
import java.util.regex.Pattern;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

/**
 * API-Schlüssel aus dem Geheimnisspeicher (#96, ADR 0069): Konfigurationen enthalten nur den Namen einer
 * Umgebungsvariablen mit Präfix {@code GYMPRINT_AI_KEY_}, der Wert wird erst beim Bau des Modells gelesen und nie
 * gespeichert, ausgegeben oder protokolliert. Das Präfix verhindert, dass eine Referenz andere Geheimnisse (etwa
 * {@code GYMPRINT_OIDC_CLIENT_SECRET}) an einen Anbieter schickt.
 */
@Component
public class AiSecrets {

    public static final Pattern REFERENCE = Pattern.compile("GYMPRINT_AI_KEY_[A-Z0-9_]{1,56}");

    private final Environment environment;

    public AiSecrets(Environment environment) {
        this.environment = environment;
    }

    public static boolean validReference(String reference) {
        return reference != null && REFERENCE.matcher(reference).matches();
    }

    /** Ob der Geheimnisspeicher einen Wert zur Referenz hat (für die Administration, ohne den Wert). */
    public boolean present(String reference) {
        return resolve(reference).isPresent();
    }

    Optional<String> resolve(String reference) {
        if (!validReference(reference)) {
            return Optional.empty();
        }
        String value = environment.getProperty(reference);
        return value == null || value.isBlank() ? Optional.empty() : Optional.of(value);
    }
}
