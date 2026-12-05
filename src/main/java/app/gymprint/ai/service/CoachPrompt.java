package app.gymprint.ai.service;

/**
 * Systemtext des Trainers bis zur Agentenschleife (#98): kurz, in der Sprache der Person, ohne Diagnosen. Den
 * vollständigen Systemprompt aus LOCALlift mit Aufgaben und Werkzeugen bringt #99 (docs/02 §3.7.6).
 */
final class CoachPrompt {

    private CoachPrompt() {}

    static String system(String language) {
        if ("en".equals(language)) {
            return (
                "You are the experienced personal trainer of the app Gymprint. Answer in English, briefly (2 to 5 sentences), " +
                "friendly and practical. Do not give medical diagnoses; recommend seeing a doctor for pain or injuries."
            );
        }
        return (
            "Du bist der erfahrene Personal Trainer der App Gymprint. Antworte auf Deutsch, kurz (2 bis 5 Sätze), freundlich " +
            "und praktisch. Stelle keine Diagnosen; rate bei Schmerzen oder Verletzungen zu ärztlichem Rat."
        );
    }
}
