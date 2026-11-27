/**
 * Werkzeuge des KI-Trainers (#99, docs/02 §3.7.5, §3.7.8): jedes Werkzeug ist eine {@link CoachTool}-Bean, die
 * {@link ToolRegistry} in fester Reihenfolge sammelt. Werkzeuge rufen nur Dienste anderer Module (ArchUnit), die
 * Person kommt aus dem Lauf und nie aus Modellargumenten; IDs gehen als Platzhalter des Laufs hinaus und kommen über
 * {@code AnonymizedToolCallback} zurück. Ergebnisse sind kompakt und enthalten keine UUIDs.
 */
package app.gymprint.ai.tool;
