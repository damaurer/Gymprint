package app.gymprint.ai.service;

import java.util.function.Consumer;

/**
 * Führt eine Antwort im Erstgespräch aus (#111), aufgerufen von {@link AgentRunService} für Läufe der Aufgabe
 * {@code onboarding}: Extraktion, feste Regeln, Frage oder Zusammenfassung. Text geht über {@code tokens} in die
 * Antwort und den Ereignisstrom.
 */
interface OnboardingRunner {
    /** Modellaufrufe und Tokens des Laufs (für Kennzahlen und Kontingent). */
    record Outcome(int calls, long promptTokens, long completionTokens) {}

    Outcome run(RunChannel channel, AiGateway.Client client, Consumer<String> tokens);
}
