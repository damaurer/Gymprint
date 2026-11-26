# ADR 0019: Administrationsbereich und Betriebsansichten

- Status: angenommen
- Datum: 25.11.2026
- Aufgabe: #44 (Schritt 21 von 115), Epic #5 Konto, Anmeldung und Einwilligung
- Anforderungen: FA-ADM-04 · FA-ADM-06
- Bezug: docs/02 §3.4 (Admin) · docs/04 §5.20 · ADR 0006 (Actuator) · ADR 0009 (Bausteine) · Klärung #23 Punkt 7

## Kontext

Alle späteren Admin-Funktionen (Einladungen, Datenschutzhinweise, Prüfliste, Moderation, KI, Reaktionsvorlagen …) brauchen einen gemeinsamen, geschützten Rahmen. Zum Start soll er die Betriebsansichten aus Actuator im Gymprint-Design zeigen und auf die Benutzerverwaltung in Keycloak verweisen.

## Entscheidung

### Zugriff

- `/api/admin/**` und `/management/**` erlaubt der Server nur `ROLE_ADMIN`. Ausgenommen sind `/management/health` sowie Liveness und Readiness.
  - Ohne Anmeldung antworten beide Pfade mit 401, ohne Rolle mit 403, jeweils als Problem Details.
  - `/management/health` bleibt öffentlich, weil Container-Prüfung, CI und Playwright darauf warten. Dort steht nur der Status. Komponenten und Details sehen nur Admins (`show-details`/`show-components: when-authorized`).
  - `/management/info` ist nicht mehr öffentlich. Das ist ein Nachtrag zu ADR 0006.
- Im Client schützt `adminGuard` (`canMatch`) den Bereich `/admin`. Ohne `ROLE_ADMIN` geht es zum Dashboard. Der Guard schützt nur die Oberfläche; jede Anfrage prüft der Server selbst.
- Der Einstieg für Admins steht in den Einstellungen in der Karte „Konto“.

### Betriebsansichten auf Actuator

- Freigeschaltet sind `metrics`, `env` und `configprops`, dazu wie bisher `health`, `info`, `prometheus` und `loggers`. Der Client liest die Endpunkte direkt; ein eigener Zwischen-Endpunkt würde nur dieselben Daten durchreichen.
- **Geheimnisse maskiert der Server.** `env` und `configprops` zeigen Werte nur Admins (`show-values: when-authorized`). Ein `SanitizingFunction`-Bean (`ActuatorConfiguration`) ersetzt durch `******`:
  - typische Schlüssel (`ifLikelySensitive`: Passwort, Geheimnis, Token, Schlüssel, Zugangsdaten, Adressen mit Zugangsdaten);
  - zusätzlich `secret`, `private`, `signature`, `vapid` und `api-key`.
  - Den Nachweis führt `AdminAccessIT`.
- **Log-Level** ändert ein POST auf `/management/loggers/{name}` mit CSRF-Token. Die Änderung wirkt sofort und gilt bis zum Neustart. `ROOT` kann nicht erben (Logback lehnt `null` ab, Actuator antwortet 500), deshalb fehlt dort die Auswahl „Erben“. Lehnt der Server eine Änderung ab, springt die Auswahl auf den alten Stand zurück.
- **Gesundheit:** Ist ein Dienst gestört, antwortet `/management/health` mit 503 und trotzdem mit dem vollständigen Zustand. Der Client wertet diese Antwort aus, statt „Laden fehlgeschlagen“ zu zeigen.
- Ein 401 aus `/management/**` setzt wie unter `/api/**` den Hinweis auf die abgelaufene Sitzung (ADR 0017).

### Bereiche und Prüflisten-Zähler

- Jeder Bereich ist eine `AdminArea`-Bean mit `key()` und `openItems()`. `GET /api/admin/overview` liefert:
  - die gemeldeten Bereiche mit ihren offenen Punkten;
  - die Summe der offenen Punkte (gemeinsamer Prüflisten-Zähler);
  - die Adresse der Keycloak-Konsole (`gymprint.admin.keycloak-console-url`, Umgebung `GYMPRINT_KEYCLOAK_CONSOLE_URL`).
- **Feature-Schalter je Bereich.** Der Client kennt alle Seiten (`ADMIN_PAGES`), zeigt aber nur die, deren Bereich der Server meldet. Ein neuer Bereich wird also sichtbar, sobald seine Aufgabe die Bean, die Route und den Eintrag in `ADMIN_PAGES` ergänzt.
- Zum Start gibt es zwei Bereiche:
  - `operations` mit den Seiten Gesundheit, Metriken, Konfiguration und Log-Level;
  - `users` als Absprung zu Keycloak.

### Gestaltung (Artboard `Admin`)

- Die Bereiche stehen als Reihe von Links im Chip-Stil, mit Zähler „· n“ und `aria-current`.
- Darunter folgt `gp-admin-page`: Überschrift (h2) mit Beschreibung und Aktionen, Inhalt, ab Stufe XL rechts der Detailbereich (`aside`), darunter unter dem Inhalt.
- Neuer Baustein `gp-data-table` (`shared/ui/data-table`, ADR 0009):
  - Ab Stufe M eine echte Tabelle mit Spalten- und Zeilenköpfen, darunter eine Kartenliste.
  - Zwei Darstellungen statt umgebauter Tabellenzellen, weil Browser einer Tabelle mit geänderter `display`-Eigenschaft die Rollen entziehen.
  - Eigene Zellen über `<ng-template gpCell="…">`; auswählbare Zeilen über eine Schaltfläche im Zeilenkopf.
- Zustände zeigt `gp-status-badge` als Punkt und Text, nie nur über Farbe: Läuft in `action-text`, Gestört in `error-text`, sonst `notice-text`.

## Folgen

- Spätere Admin-Aufgaben bringen eine `AdminArea`-Bean mit `openItems()`, eine Kindroute unter `admin.routes.ts` und einen Eintrag in `ADMIN_PAGES`. Liegt `AdminArea` in einem Fachmodul, darf `admin` dieses Modul nicht zusätzlich direkt nutzen (keine Zyklen).
- Der E2E-Test spielt die Antworten eines Admins vor, weil das Testkonto `admin` einen zweiten Faktor verlangt. Den Zugriff mit echter Rolle prüft `AdminAccessIT`.
