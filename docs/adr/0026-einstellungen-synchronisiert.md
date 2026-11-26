# ADR 0026: Einstellungen als erstes synchronisiertes Fachobjekt

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #51 (Schritt 28 von 115), Epic #6 Offline-Kern und Synchronisation
- Anforderungen: FA-SET-01 bis FA-SET-05 · FA-SET-08 · FA-SET-10 · FA-SET-11 · FA-AI-14 · FA-LOG-04 · E-39
- Bezug: docs/02 §3.3, §3.6 · docs/04 §5.12 · ADR 0012 (Darstellung) · ADR 0023 bis 0025 (Synchronisation)

## Kontext

Die Offline-Kette (lokale Datenbank, Warteschlange, Abgleich, Server) stand bisher nur mit Testentitäten. Die Einstellungen sind das erste echte Fachobjekt: Sie gelten auf allen Geräten (FA-SET-05), werden auf mehreren Geräten gleichzeitig geändert und steuern die Darstellung, die bis #50 nur im Browser lag (ADR 0012).

## Entscheidung

### Server: eigenes Modul `settings`

- Neues Fachmodul `app.gymprint.settings` (docs/02 §3.1 ergänzt). `account` darf von keinem Fachmodul abhängen und `sync` hängt an `account`; ein Handler in `account` ergäbe einen Zyklus.
- Entität `UserSettings` (Tabelle `user_settings`), 1:1 zum Profil, **ID = Profil-ID** (Prüfung `ck_user_settings_id_owner`, eindeutig über `ux_user_settings_owner_id`). Jedes Gerät kennt die ID ohne vorherige Abfrage; eine andere ID ergibt 404, auch die einer anderen Person.
- Felder: `weightUnit`, `theme`, `language`, `reduceMotion`, `weekStart` (ISO 1 bis 7, Standard Montag, E-39), `aiEnabled` (Standard an), `logEffort`, `logNote`, `undoSeconds` (5, 10 oder 20, Standard 10). **Alle Felder dürfen leer sein** und heißen dann „nicht gewählt“: Es gilt der Standard, bei Design und Sprache die Einstellung des Geräts. So schreibt ein Gerät, das nur ein Feld anlegt, auf anderen Geräten keine Standardwerte über deren Wahl.
- `UserSettingsSyncHandler` auf Basis von `EntitySyncHandler`, Konfliktregel „neuester gewinnt“ je Feld. Ein Gerät ohne Serverstand sendet `CREATE`; gibt es die Einstellungen schon, wirkt es als Änderung. `DELETE` ist nicht erlaubt (`error.sync.operationNotAllowed`), zurücksetzen heißt `null`.
- `UserSettingsDataContributor` (Reihenfolge `UserDataOrder.SETTINGS = 30`): Export ohne Eigentümer und Feld-Uhren, Import nur, wenn es noch keine Einstellungen gibt.
- `UserSettingsService.aiEnabled(ownerId)` ist die Abfrage für das Modul `ai`: Ist der KI-Trainer aus, startet kein Agentenlauf und nichts geht an ein Sprachmodell (umgesetzt in #96 und #98).
- Kennzahlen (FA-SET-08) über den Datenvertrag: `UserDataContributor.statistics()` meldet `WORKOUTS`, `PLANS`, `EXERCISES`; `UserDataRegistry.statistics()` summiert, `GET /api/settings/statistics` liefert sie. Module ohne solche Daten melden nichts; bis #55, #57 und #64 sind alle Werte 0.
- `GET /api/account` liefert zusätzlich `links.account` (Kontoseite des Realms, aus `gymprint.oidc.issuer-uri`) und `links.feedback` (`gymprint.help.feedback-url`, Umgebung `GYMPRINT_FEEDBACK_URL`, Standard die GitHub-Issues; leer blendet den Link aus).

### Client

- Lokale Tabelle `settings` (Schema Version 3). `SettingsService` liest sie über `LocalStore.live` und schreibt Änderungen über `LocalStore.write` (`CREATE`, solange lokal nichts liegt, sonst `UPDATE`; Änderungen nacheinander). Die Profil-ID kommt aus dem Konto oder, wenn die App offline ohne Konto startet, aus der lokalen Datenbank (`LocalStore.profileId`, beim Öffnen in `meta` abgelegt). Jeder neue Stand, auch einer vom Abgleich, geht über `PreferencesService.applySynced` in die Darstellung; leere Felder lassen den Wert des Geräts stehen.
- Der `PreferencesService` behält seinen Speicher im Browser nur als Startwert, damit die App vor dem Öffnen der Datenbank und vor der Anmeldung schon richtig aussieht. Wahrheit ist die Tabelle `settings`. Darstellungseinstellungen aus #37, die nur im Browser lagen, werden nicht automatisch hochgeladen; die nächste Änderung legt sie im Konto an.
- „Bewegung reduzieren“ setzt `data-motion="reduce"` an `<html>`; Tokens und Effekte reagieren darauf wie auf `prefers-reduced-motion`.
- Gerätebezogenes (`DeviceSettingsService`, nie übertragen): vorerst Vibration (FA-SET-04), später Standortzustimmung, Sprachmodell und „nur im WLAN laden“. Gespeichert im Browser des Geräts.
- Bildschirm nach Artboard `Einstellungen`: Gruppen mit Überschrift (Statistik, KI-Trainer, Training, App und Daten, Konto, Hilfe und Rechtliches), auf dem Smartphone untereinander, ab 900 px in zwei, ab 1200 px in drei Spalten. Schalter rechts, Auswahlen öffnen ein Sheet (`gp-choice-row`). Erinnerungen, Kontrahenten, Gym und Gefahrenbereich kommen mit ihren Aufgaben.
- Der KI-Trainer-Bereich zeigt bei abgeschaltetem Trainer einen Hinweis mit dem Weg in die Einstellungen (docs/04 §5.11).

### Korrektur an #50

Der Client las die Antwort von `POST /api/sync/push` als Liste, der Server liefert `{ "results": [...] }` (ADR 0023). Jede Übertragung galt deshalb als unbeantwortet und wurde endlos wiederholt; der Komponententest spielte dieselbe falsche Form vor. Der E2E-Test dieser Aufgabe hat es aufgedeckt; Client und Test lesen jetzt `results`.

## Abweichungen

- docs/04 §5.12 beschreibt ab Tablet „links die Gruppen, rechts der Inhalt“. Die Artboards `EinstellungenTablet` und `EinstellungenDesktop` zeigen dagegen alle Gruppen in Spalten; umgesetzt ist das Artboard (Akzeptanzkriterium von #51). docs/04 ist angeglichen.
- docs/02 §3.3 nennt in `UserSettings` Erinnerung, Uhrzeit und Wochentage; diese Felder kommen mit den Erinnerungen (#81) als neue Spalten dazu.

## Folgen

- Der E2E-Test mit zwei Geräten läuft nur im Projekt `desktop-chromium`, weil alle Projekte dasselbe Konto `sportler1` nutzen und sich gleichzeitige Läufe die Einstellungen gegenseitig änderten. Das Aussehen prüft ein zweiter Test auf allen Geräten.
- Neue Einstellungen späterer Module: Spalte per Liquibase, Feld in `UserSettings`, `UserSettingsSyncHandler.FIELDS` und `set`, Export-Record, Client-Typ `UserSettings`.
