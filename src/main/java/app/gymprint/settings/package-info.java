/**
 * Fachmodul {@code settings}: Einstellungen der Person ({@code UserSettings}, #51), synchronisiert über alle Geräte
 * (FA-SET-05), und die Kennzahlen der Einstellungen (FA-SET-08). Gerätebezogene Einstellungen liegen nur im Client.
 *
 * <p>Hängt von {@code account} und {@code sync} ab; Fachmodule fragen Einstellungen über
 * {@link app.gymprint.settings.service.UserSettingsService} ab (z. B. „KI-Trainer verwenden“, FA-AI-14). Zuschnitt:
 * docs/02 §3.1 und ADR 0026.
 */
package app.gymprint.settings;
