## Worum es geht
<!-- Kurz: was und warum. Ein Issue ist ein PR gegen `develop`. -->

Closes #

## Änderungen
-

## Definition of Done (#2)
- [ ] Alle Akzeptanzkriterien erfüllt und hier abgehakt; `Closes #…` oben gesetzt.
- [ ] Tests grün: Unit- und Integrationstests (Testcontainers), bei Oberflächen E2E mit Playwright inklusive axe-Prüfung. Die CI prüft nur PRs `develop` → `qs` und `qs` → `main` (ADR 0111); bis dahin lokal, Befehle in `CLAUDE.md`.
- [ ] Alle Texte über Übersetzungsdateien (de, en), keine festen Texte (NFA-08).
- [ ] Barrierefreiheit: keine schweren axe-Befunde, Trefferflächen mindestens 48 × 48 px (im aktiven Training 56 × 56 px), Zustände nie nur über Farbe.
- [ ] Offline-Verhalten: schreibende Aktionen lokal und über die Warteschlange; reine Online-Funktionen offline deaktiviert und erklärt (FA-PWA-03, FA-PWA-04).
- [ ] Neue benutzerbezogene Ressourcen: Eigentümer aus dem Sicherheitskontext, Test mit zweitem Benutzer (fremde ID → 404).
- [ ] Neue Entitäten: Sync-Handler, `UserDataContributor` (Export, Import, Löschung, Zählung), bei Bedarf Zusammenführungs-Hook für Übungen.
- [ ] Keine Trainings-, Ernährungs-, Chat- oder Standortinhalte in Logs (TNFA-05).
- [ ] Entscheidungen als ADR unter `docs/adr/` bzw. in `docs/05`; Planungsdokumente angeglichen, wenn die Umsetzung abweicht.
- [ ] Neue Pakete nur mit Begründung (Lizenz, Pflegezustand, Größe), exakte Versionen, Lockdatei mitgeliefert.

## Tests
<!-- Was lokal gelaufen ist, mit Ergebnis. -->
