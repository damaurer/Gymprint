/**
 * Native Apps für iOS und Android (Plan „Native Apps für Gymprint“, ADR folgt mit Stufe 1). Der Server liefert hier nur
 * die Dateien unter {@code /.well-known/}, mit denen Android und iOS die Verbindung zwischen App und Domain prüfen
 * (Digital Asset Links, Apple App Site Association): App Links, Universal Links und gespeicherte Zugangsdaten.
 * Technisches Modul ohne Abhängigkeit zu Fachmodulen, ohne Personenbezug.
 */
package app.gymprint.mobile;
