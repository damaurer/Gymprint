package app.gymprint.ai.service;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.bind.DefaultValue;

/**
 * Agentenläufe des KI-Trainers (#98, docs/02 §3.7.1, docs/03 B4 „KI“).
 *
 * @param timeout Zeitlimit je Lauf ab dem Start (nicht ab dem Einreihen)
 * @param flushInterval so oft schreibt ein Lauf die entstehende Antwort in die Datenbank
 * @param heartbeat Abstand der Kommentarzeilen im Ereignisstrom, damit Proxys die Verbindung halten
 * @param streamTimeout so lange hält der Server eine Verbindung zum Ereignisstrom; danach verbindet der Client neu
 * @param historyMessages so viele frühere Nachrichten der Konversation gehen mit an das Modell (danach kürzt das Kontextbudget weiter, #99)
 * @param retention Aufbewahrung von Läufen, Werkzeugaufrufen, Debug-Daten und Tageszählern (TNFA-05)
 * @param cleanupCron Zeitplan des Aufbewahrungsjobs ({@code -} schaltet ab)
 * @param defaultConcurrency Parallelität ohne aktive Konfiguration (sonst {@code concurrency} der Konfiguration)
 * @param answerReserveTokens so viele Tokens des Kontextfensters bleiben für die Antwort frei (Kontextbudget der
 *     Agentenschleife, #99)
 */
@ConfigurationProperties(prefix = "gymprint.ai.runs")
public record AgentRunProperties(
    @DefaultValue("120s") Duration timeout,
    @DefaultValue("500ms") Duration flushInterval,
    @DefaultValue("15s") Duration heartbeat,
    @DefaultValue("5m") Duration streamTimeout,
    @DefaultValue("20") int historyMessages,
    @DefaultValue("90d") Duration retention,
    @DefaultValue("0 40 3 * * *") String cleanupCron,
    @DefaultValue("2") int defaultConcurrency,
    @DefaultValue("2048") int answerReserveTokens
) {}
