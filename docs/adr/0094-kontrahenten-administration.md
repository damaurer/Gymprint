# ADR 0094: Administration des Kontrahenten-Modus

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #121, Epic Kontrahenten-Modus (#19)
- Anforderungen: FA-RIVAL-14, FA-RIVAL-21, E-66 (Höchstzahl 100), TNFA-05 · docs/04 §5.20 (Artboard `AdminReaktionen`) · Benutzerhandbuch 12.4, 12.5
- Bezug: ADR 0019 (Administration, `AdminArea`) · ADR 0076 (Kennzahlen, `KpiSource`, `DailyCounterStore`) · ADR 0088 (Zugriff, `RivalAccessPolicy`) · ADR 0089 (Verbinden) · ADR 0092 (Reaktionen) · ADR 0093 (Meldungen) · ADR 0063 (Moderation als Muster)

## Kontext

#119 legte die Reaktionsvorlagen als globale Tabelle mit Grundbestand an, #120 die Meldungen von Mitgliedern. Beide brauchten eine Pflege in der Administration: Vorlagen bearbeiten und sortieren, Meldungen prüfen und schließen, Personen vom Modus ausschließen. Dazu kommen eine automatische Erkennung auffälliger Muster, Kennzahlen ohne Personenbezug und die einstellbare Höchstzahl an Kontrahenten (E-66). Die Administration darf dabei weder Namen noch Verläufe sehen.

## Entscheidung

### Reaktionsvorlagen (`RivalAdminService`, `/api/admin/rivals/reaction-templates`)

- Anlegen, Ändern (Versionsprüfung über `rival_reaction_template.version`, sonst 409), Sortieren je Anlass (vollständige Liste der IDs, sonst 409 `error.rival.templateOrder`) und Löschen. Alle sechs Fassungen (Deutsch und Englisch, je neutral, weiblich, männlich) sind Pflicht, je höchstens 120 Zeichen (400 `error.rival.templateInvalid` mit `field`), Emoji optional bis 16 Zeichen.
- Je Anlass bleibt mindestens eine Vorlage aktiv (409 `error.rival.templateLastActive`). Eine schon verwendete Vorlage lässt sich nicht löschen, nur abschalten (409 `error.rival.templateInUse`); alte Reaktionen bleiben lesbar, weil sie ihren Text kopiert haben (ADR 0092). Der Anlass einer Vorlage steht nach dem Anlegen fest.
- Die ersten beiden aktiven Vorlagen je Anlass erscheinen als Aktionen der Benachrichtigung (`notificationActions`); die Antwort liefert dazu das Format der Benachrichtigung je Sprache (`reaction.push` aus `i18n/rival*.properties`) für die Vorschau. Änderungen wirken sofort: die Reaktionsauswahl wird bei jeder Mitteilung neu berechnet, das Gerät lädt sie online zuerst (Netz vor Lese-Cache).
- Jede Änderung protokolliert `AdminAuditService.record` (`rival.template.create|update|reorder|delete`), nur mit ID und geänderten Feldnamen, nie mit Texten.

### Meldungen und Ausschluss (`/api/admin/rivals/reports`, `/exclusions`)

- Personen erscheinen nur als Nummer (`rival_subject`, zufällig 1000 bis 999 999, beim ersten Bedarf vergeben, bei Kontolöschung gelöscht). Die Nummern sind getrennt von den Pseudonymen der Gym-Moderation, damit sich beide Bereiche nicht verknüpfen lassen. Kein Endpunkt liefert Namen, Verbindungen, Mitteilungen oder Verläufe; je Person nur Zahl offener Meldungen und Ausschlussstand.
- Meldung: Anlass, Herkunft (`member` mit Nummer der meldenden Person oder `auto` mit Zählung, Grenze und Zeitraum), Notiz, „Verbindung beendet“, Zeit. Schließen mit Pflicht-Ergebnis (`close`, zweites Schließen 409 `error.rival.reportClosed`) oder mit Ausschluss (`exclude`, schließt die Meldung mit dem Grund als Ergebnis).
- Ausschluss in `rival_profile` (`excluded_at`, `excluded_until`, `excluded_reason`): befristet (7, 30, 90 Tage wie die Gym-Moderation) oder dauerhaft, Ende in der Vergangenheit = 400. Der Ausschluss schaltet den Modus aus (`active = false`, Feldstand und `SyncChangeRecorder` wie eine Änderung der Person). `RivalAccessPolicy.status` meldet `EXCLUDED`, solange die Frist läuft: kein Einschalten, keine Mitteilungen, keine Zustellung; Kontrahenten sehen nur „pausiert“. Nach Ablauf der Frist oder Aufheben (`/exclusions/{nummer}/lift`) ist der Modus aus und die Person schaltet ihn selbst wieder ein. Die Einstellungsseite zeigt das Ende der Frist (`excludedUntil` im Spiegel).
- Protokoll: `rival.exclude` (Nummer und Ende), `rival.exclusion.lift`, `rival.report.close`; nie Gründe oder Notizen in Logs.

### Nachtlauf (`RivalAnomalyJob`)

- Täglich (`gymprint.rival.anomalies.cron`, Standard 03:55, ShedLock `rival-anomalies`) zwei Muster, Schwellen unter `gymprint.rival.anomalies`:
  - `many_connections`: mindestens `connections` (Standard 50) neue Verbindungen in `connection-window` (Standard 2 Tage); angezeigt als „n von Höchstzahl in d Tagen“.
  - `many_reactions`: mindestens `reactions` (Standard 100) Reaktionen in 24 Stunden, angezeigt gegen die Stundengrenze. Dafür bewahrt `rival_reaction_send` Einträge einen Tag statt einer Stunde auf (`RivalReactionService.SEND_RETENTION`).
- Je Person und Muster höchstens eine automatische Meldung pro Zeitraum (`autoExists`); die Meldung trägt keine meldende Person.

### Höchstzahl und Kennzahlen

- Höchstzahl je Person in `rival_setting` (eine Zeile, `null` = Eigenschaft `gymprint.rival.max-rivals`, 1 bis 1000, Versionsprüfung), gelesen nur über `RivalSettingsService.maxRivals()`. Sie gilt beim nächsten Verbinden; bestehende Verbindungen bleiben. Pflege auf der Seite „Kontrahenten-Meldungen“ (Handbuch 12.5), Protokoll `rival.settings.change` mit altem und neuem Wert.
- Abschnitt „Kontrahenten“ der Kennzahlen (`RivalKpiSource`): aktive Personen, bestätigte Verbindungen, Mitteilungen und Reaktionen der letzten 30 Tage, Höchstzahl; Tagesreihen für Verbindungen, Mitteilungen und Reaktionen über `DailyCounterStore` (`rival.connections`, `rival.events`, `rival.reactions`, gezählt in `RivalCounters`), ohne Personenbezug.

### Client

- Admin-Bereiche `reactions` (`/admin/reactions`, `AdminReactions`) und `rivalReports` (`/admin/rival-reports`, `AdminRivalReports`, offene Meldungen als Zähler), Aufrufe nur über `RivalAdminApi`.
- `AdminReaktionen`: Listen je Anlass mit Ziehgriff (Angular CDK, Pfeiltasten am Griff, Ansage über `LiveAnnouncer`), „aus“ und „in der Benachrichtigung“, Editor mit Tabelle der sechs Fassungen und Beispielzeile, Vorschau der Benachrichtigung mit neutral/weiblich/männlich/EN, daneben die ersten offenen Meldungen mit „Ansehen“ (`?report=`). Spalten nach der Breite des Inhalts (Container-Abfrage), damit die Tabelle neben der Seitenleiste Platz hat.
- Meldungen, Ausschluss und Schließen folgen dem Muster der Gym-Moderation (Sheets `RivalExcludeSheet`, `RivalCloseSheet`); ein eigenes Artboard gibt es dafür nicht.

## Konsequenzen

- Neue Admin-Endpunkte unter `/api/admin/rivals/**` (nur `ROLE_ADMIN`); `RivalAdminIT` prüft, dass keine Antwort Namen oder IDs von Personen enthält.
- Neue Tabellen (`rival_subject`, `rival_setting`) haben keinen Abschnitt im Export: die Nummer ist ein Hilfsmittel der Administration, die Einstellung gehört niemandem. `rival_subject` löscht `RivalDataEraser.eraseAccount` (und die Fremdschlüssel-Kaskade). Das Ende eines Ausschlusses steht als `excludedUntil` neben `excludedAt` im Abschnitt des Kontrahenten-Profils.
- Widerrufen geht auch während eines Ausschlusses (E-71). Der Ausschluss bleibt dabei im Profil stehen, ein Widerruf mit neuer Einwilligung umgeht ihn also nicht.
