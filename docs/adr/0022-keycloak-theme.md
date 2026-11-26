# ADR 0022: Keycloak-Theme „gymprint“ für Anmeldung und E-Mails

- Status: angenommen
- Datum: 25.11.2026
- Aufgabe: #47 (Schritt 24 von 115), Epic #5 Konto, Anmeldung und Einwilligung
- Anforderungen: FA-AUTH-01
- Bezug: docs/02 §3.5 (Login-Design) · docs/04 §2, §5.1 · docs/07 2.2 · ADR 0007 (Tokens) · ADR 0015 (Realm als Code) · ADR 0021 (Einladungen)

## Kontext

Anmeldung, Passwort setzen und die Einladungs-E-Mail kommen von Keycloak. Sie sollen aussehen wie Gymprint (Artboard „Keycloak“, hell und dunkel), auf dem Smartphone gut bedienbar sein (Trefferflächen ab 48 px, Schrift ab 16 px) und Keycloak-Updates nicht erschweren.

## Entscheidung

### Nur Stil und Texte über `keycloak.v2`

- Login-Theme `gymprint` mit `parent=keycloak.v2`. Alle Seiten (Anmeldung mit „Angemeldet bleiben“, Passwort vergessen, Passwort setzen, E-Mail bestätigen, zweiter Faktor, Fehler, Abmelden) und ihre FreeMarker-Logik bleiben die von Keycloak.
- Eigene Dateien:
  - `css/gymprint.css`: bildet die Variablen von PatternFly 5 auf die Gymprint-Tokens ab und gestaltet Karte, Felder, Schaltflächen, Hinweise, Kopf mit Bildmarke (CSS-Maske aus `img/logo.svg`).
  - `css/tokens.css`: die Tokens der App als reines CSS, dunkel als Grundzustand, hell über `prefers-color-scheme`.
  - `footer.ftl`: der von Keycloak vorgesehene Erweiterungspunkt; zeigt „Gymprint ist nur auf Einladung nutzbar“.
  - `messages_de.properties`, `messages_en.properties`: Überschriften und Hinweise in der Du-Form der App. Die deutschen Standardtexte von Keycloak siezen; jeder Text, der im Ablauf von Einladung, Passwort setzen und zweitem Faktor erscheint, wird deshalb überschrieben (`InvitationIT` prüft die Seiten der Einladung auf „Sie“/„Ihr“).
- Schriften Inter und Space Grotesk (Latin, SIL OFL 1.1, Lizenztexte daneben) liegen im Theme. Keycloak liefert sie selbst aus; keine fremden Quellen, die CSP von Keycloak bleibt unverändert.

### Tokens aus einer Quelle

`frontend/tools/keycloak-theme.mjs` erzeugt `tokens.css` aus `frontend/src/styles/tokens.scss` (mit dem Parser des Kontrasttests) und kopiert die Schriften aus `node_modules`. Beide Ergebnisse stehen im Repository, damit Compose und Testcontainer das Verzeichnis direkt einbinden können. `pnpm test:ci` bricht ab, wenn sie veraltet sind, wenn `gymprint.css` feste Farben oder fremde Adressen enthält oder wenn deutsche und englische Texte auseinanderlaufen.

### E-Mails

- E-Mail-Theme `gymprint` mit `parent=base`: eigener Rahmen (`html/template.ftl`, nur Layout) und Texte für Einladung (`executeActions`), Passwort zurücksetzen und E-Mail bestätigen, je als HTML und Text, Deutsch und Englisch.
- Jede E-Mail nennt die Gültigkeit des Links (bei Einladungen „7 Tage“, aus dem `lifespan` von ADR 0021).
- E-Mail-Programme kennen keine CSS-Variablen. Der Rahmen enthält deshalb die Werte der hellen Tokens als feste Farben; das ist die einzige Ausnahme von ADR 0007 und im Kopf von `template.ftl` vermerkt.

### Auslieferung

- `./mvnw package` packt `keycloak/theme/src/main/resources` als `target/gymprint-<version>-keycloak-theme.jar` (mit `META-INF/keycloak-themes.json`). Das Release hängt das JAR an; im Betrieb kommt es nach `/opt/keycloak/providers/` (docs/betrieb/keycloak.md).
- Lokal bindet `compose.yaml` das Theme-Verzeichnis ein, die Testcontainer kopieren es. Der Realm setzt `loginTheme` und `emailTheme` auf `gymprint`.
- Kein eigenes Maven-Modul: Es ist ein Verzeichnis ohne Code, eine zusätzliche Ausführung des `maven-jar-plugin` reicht.

### Tests

- `KeycloakRealmIT`: Realm nutzt das Theme, die Anmeldeseite ist deutsch, mit Hinweis auf die Einladung, `gymprint.css`, `tokens.css` und Schrift kommen von Keycloak.
- `InvitationIT`: Die Einladung kommt in Mailpit mit Betreff „Deine Einladung zu Gymprint“, im Gymprint-Rahmen und mit „7 Tage“ an.
- `frontend/e2e/keycloak.e2e.ts`: Anmeldeseite und „Passwort vergessen“ im Gymprint-Stil, nur Quellen von Keycloak, axe ohne Befund in hell und dunkel.

## Konsequenzen

- Keycloak-Updates brauchen nur einen Blick auf die Seiten; ändert PatternFly Klassennamen, passt nur `gymprint.css` an.
- Der zentrale Keycloak muss das JAR installiert haben, bevor der Realm angewendet wird. Fehlt es, zeigt Keycloak die Standardseiten und schreibt einen Fehler ins Log.
- Ein Verweis auf die Datenschutzhinweise unter der Anmeldung (Klickdummy) folgt, sobald die App eine öffentliche Seite dafür hat; bisher gibt es sie nur als API (`/api/public/privacy-notice`) und in den Einstellungen.
