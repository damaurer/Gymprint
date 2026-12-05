package app.gymprint.ai.tool;

import java.util.Optional;

/**
 * Ein einzelner Modellaufruf, den ein Werkzeug selbst stellt (#100, {@code generate_workout_plan}): im Lauf der
 * Agentenschleife, also durch dieselbe Anonymisierung und denselben Ausfallschutz. Die Ausgabe ist per JSON-Schema
 * beschränkt, wenn der Anbieter strukturierte Ausgabe kann; sonst wird {@code format} an die Anfrage gehängt und das
 * Werkzeug parst tolerant. Ergebnis ist der Rohtext (Platzhalter bleiben, wie das Modell sie schrieb).
 */
@FunctionalInterface
public interface ToolModel {
    /** Kein Modell (z. B. direkter Aufruf ohne Lauf): das Werkzeug arbeitet deterministisch. */
    ToolModel NONE = request -> Optional.empty();

    /** Rohtext der Antwort; leer, wenn kein Modell zur Verfügung steht. Fehler des Anbieters als Ausnahme. */
    Optional<String> complete(Structured request);

    /**
     * @param prompt Anfrage als Nachricht der Person
     * @param schema JSON-Schema der Antwort
     * @param format Formathinweis für Anbieter ohne Schema-Ausgabe
     * @param maxTokens Obergrenze der Antwort
     * @param temperature Temperatur des Aufrufs
     * @param usage Art des Verbrauchs für die Kosten je Person (#254); leer = aus der Aufgabe des Laufs
     */
    record Structured(String prompt, String schema, String format, int maxTokens, double temperature, app.gymprint.ai.domain.AiUsageKind usage) {
        public Structured(String prompt, String schema, String format, int maxTokens, double temperature) {
            this(prompt, schema, format, maxTokens, temperature, null);
        }
    }
}
