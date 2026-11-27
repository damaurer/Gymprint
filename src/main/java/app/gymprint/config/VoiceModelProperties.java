package app.gymprint.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * Sprachmodell für die Spracherkennung auf dem Gerät (#73, ADR 0046, docs/03 B4).
 *
 * @param modelLocation Ordner mit Whisper, Silero VAD und {@code model.json}, z. B. {@code file:/srv/gymprint/voice/}
 *     (angelegt mit {@code frontend/tools/voice-model.mjs fetch}); leer = kein Sprachmodell, die App zeigt das an
 */
@ConfigurationProperties(prefix = "gymprint.voice")
public record VoiceModelProperties(String modelLocation) {}
