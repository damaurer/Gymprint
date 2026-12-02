/**
 * Aufbewahrungsfristen (#125, docs/03 B8, docs/02 §3.8a, TNFA-05, ADR 0098): Jedes Modul meldet seine Fristen als
 * {@link app.gymprint.retention.RetentionPolicy}-Bean, {@link app.gymprint.retention.RetentionJob} führt alle aus.
 * Technisches Paket ohne Abhängigkeit zu Fachmodulen.
 */
package app.gymprint.retention;
