/**
 * Anonymisierung vor dem KI-Anbieter (#97, docs/02 §3.7.16, ADR 0070): Lauf mit Platzhaltern ({@code AiRun}), Angaben
 * zur Person nur zum Maskieren ({@code AiSubject}, {@code AiSubjectSource}), Freitextprüfung ({@code FreeTextMasker}),
 * der Pflicht-Advisor in jedem {@code ChatClient} ({@code AnonymizationAdvisor}) und die Rückführung von Platzhaltern in
 * Werkzeugargumenten ({@code AnonymizedToolCallback}).
 */
package app.gymprint.ai.anonymization;
