/**
 * Beispielmodul als Vorlage für neue Fachmodule (ADR 0005). Liegt nur im Test und zeigt den Aufbau:
 * {@code domain} (Entität), {@code repository} (nur eigentümergebundene Methoden), {@code service} (Transaktionen,
 * DTOs als Records, Abbildung von Hand) und {@code web.rest} (fachlicher Endpunkt, kein generisches CRUD).
 * Das Schema steht in {@code src/test/resources/db/changelog/test/example/}.
 */
package app.gymprint.example;
