/**
 * Fachmodul {@code plan}: Trainingspläne mit Planübungen und Satzvorlagen (docs/02 §3.3, #58, ADR 0033).
 *
 * <p>Pläne werden nur über die Synchronisation geschrieben ({@code PlanSyncHandler}, Versionsprüfung mit
 * Drei-Wege-Zusammenführung, E-45). Die Oberfläche folgt in #59, Gruppen und Runden-Formate in #61.
 */
package app.gymprint.plan;
