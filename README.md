# Gymprint

Gymprint ist der Nachfolger von LOCALlift: eine Trainings-PWA für strukturiertes Krafttraining, gebaut als **JHipster-Monolith**, der eine **Angular-PWA** ausliefert. Die Daten liegen in **PostgreSQL**, die Anmeldung erfolgt über **OAuth 2.0 / OpenID Connect mit Keycloak**, und der **KI-Trainer läuft als Agent auf dem Server**.

Das Projekt befindet sich in der Planungsphase. Die Planungsdokumente liegen unter [`docs/`](docs/):

| Dokument | Inhalt |
|---|---|
| [Fachliche Anforderungen](docs/01-fachliche-anforderungen.md) | Zielbild, Rollen, Begriffe, alle funktionalen Anforderungen mit IDs, fachliche Regeln, Migration aus LOCALlift, Abnahmekriterien |
| [Technische Anforderungen](docs/02-technische-anforderungen.md) | Architektur, Stack, Datenmodell, API, Keycloak, Offline-Synchronisation, serverseitiger KI-Agent, Push, Import/Export, Lehren aus LOCALlift |
| [Betriebshandbuch](docs/03-betriebshandbuch.md) | Teil A: Bedienung sämtlicher Funktionen. Teil B: Installation, Konfiguration, Updates, Überwachung, Sicherung, Störungsbehebung |
| [Aufbau Responsive / Mobile First](docs/04-aufbau-responsive-mobile-first.md) | Textuelle Beschreibung des Oberflächenaufbaus je Bildschirm und Haltepunkt |
| [Offene Entscheidungen](docs/05-offene-entscheidungen.md) | Punkte, die vor Beginn der Umsetzung geklärt werden sollten |
| [Übungs-Grundbestand](docs/06-uebungs-grundbestand.md) | Herkunft, Lizenzen, Umfang und offene Punkte der Übungsdatei [`docs/daten/uebungen-grundbestand.json`](docs/daten/uebungen-grundbestand.json) |
| [Benutzerhandbuch](docs/07-benutzerhandbuch.md) | Bedienung für Sportler und Administratoren, gegliedert nach Bildschirmen: jede Funktion aller Screens, Kontrahenten-Modus, Administration, Sprachbefehle, Offline-Übersicht, Verzeichnis der Bildschirme |
