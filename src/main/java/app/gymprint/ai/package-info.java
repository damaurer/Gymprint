/**
 * Fachmodul {@code ai}: KI-Agent, Werkzeuge, Prompt-Bausteine, Planerzeugung, Anonymisierung und Agentenläufe.
 *
 * <p>Grundlagen (#96, ADR 0069): Modellkonfigurationen je Zweck ({@code AiModelConfig}), Bau der {@code ChatClient}s
 * über {@code ChatModelRegistry} und Anbieter ({@code AiProviderFactory}: Mistral AI, {@code ReplayChatModel}),
 * Prüfung vor jedem Aufruf für eine Person ({@code AiAccessGuard}, Zugang nur über {@code AiGateway}), Ausfallschutz und
 * Metriken ({@code AiResilienceAdvisor}), weitere Beratung ({@code AiRequestAdvisor}) und „Verbindung testen“
 * ({@code AiConnectionTest}). Anonymisierung (#97, ADR 0070) im Paket {@code app.gymprint.ai.anonymization}.
 *
 * <p>Zuschnitt und Regeln: docs/02 §3.1 und docs/adr/0001-projektgeruest-und-versionen.md. Hängt von {@code admin}
 * (Bereich, Protokoll), {@code account} (aktuelle Person, Name und E-Mail zum Maskieren), {@code gym} (Gym-Namen und
 * Adressen zum Maskieren) und {@code settings} („KI-Trainer verwenden“) ab, nie von {@code rival}.
 */
package app.gymprint.ai;
