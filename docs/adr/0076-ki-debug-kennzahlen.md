# ADR 0076: KI-Debug-Ansicht und anonymisierte Kennzahlen

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #103, Epic KI-Plattform und KI-Trainer
- Anforderungen: FA-AI-17 · FA-ADM-05 · TNFA-05 · TNFA-06 · Klärung #23 Punkt 7 (Empfehlung)
- Bezug: ADR 0019 (Administration) · ADR 0070 (Anonymisierung) · ADR 0071 (Agentenlauf, `debug`-Ereignis) · ADR 0072 (Agentenschleife) · ADR 0074 (Chat im Client)

## Kontext

Administratoren sollen nachvollziehen können, was der Trainer getan hat, ohne in fremde Inhalte zu sehen. Im eigenen Chat zeigt eine Debug-Ansicht die anonymisierte Anfrage, rohe Modellausgaben, Werkzeugaufrufe und Ergebnisse. Für fremde Läufe gibt es nur technische Angaben. Eine Kennzahlenseite zeigt den Zustand des Dienstes ohne Personenbezug. Für Sportler ist davon nichts sichtbar.

Bis #102 hat jeder Lauf Debug-Daten geschrieben, sobald die Konfiguration Debug erlaubte, auch für Sportler; nur das `debug`-Ereignis ging allein an Administratoren. Einen Tagesstand aktiver Konten, Ablehnungen des Kontingents oder Push-Zustellungen gab es nur als Micrometer-Zähler ohne Verlauf.

## Entscheidung

### Debug nur bei Freigabe und Rolle

- Beim Absenden prüft der Server beides: Debug in der aktiven Chat-Konfiguration (`AiModelConfig.debugAllowed`) und `ROLE_ADMIN` der Person (`HttpServletRequest.isUserInRole` in `CoachResource`). Nur dann setzt `AgentRunService.send` `agent_run.debug_enabled` (ai-0005). Der Worker der Warteschlange kennt keinen Sicherheitskontext; er holt den Client über `AiGateway.client(owner, task, debugRequested)`, und `Client.debugAllowed` ist `debugRequested && config.debugAllowed`. Ohne beides entstehen keine Einträge (`AgentLoop.State.trace` ist dann leer).
- Die Daten stehen wie bisher in `agent_run.debug`, getrennt vom Verlauf (`chat_message`), und gehen nie an das Modell zurück (docs/02 §3.7.2). Sie fallen unter die 90-Tage-Löschung (`AgentRunRetentionJob`, TNFA-05).
- Das `debug`-Ereignis im Strom trägt nur noch `{"available": true}` (nur an Abonnenten mit Rolle). Die Daten holt der Client bei Bedarf über `GET /api/ai/messages/{messageId}/debug`.
- Abruf: nur die Person, die den Lauf gestartet hat (`findFirstByOwnerIdAndMessageId`), nur mit Rolle und nur, solange die aktive Konfiguration Debug erlaubt. Alles andere ergibt 404 wie fremde Daten, auch für einen zweiten Administrator. `GET /api/ai/debug` sagt dem Client, ob er den Menüpunkt zeigen soll (`available` = Rolle und Freigabe).

### Inhalt (Fassung 2)

`format`, `promptVersion`, `toolMode`, `stop` (`done`, `cancelled`, `timeout`), `ending` (Abbruchgrund der Schleife: `limit` für Kontextbudget oder Höchstzahl, `repeated` für Doppelaufruf, `invalid`), Summen der Tokens und `trace`. Jeder Eintrag der Spur hat `iteration`, `kind`, `label`, `content`:

- `request`: die anonymisierte Fassung, wie sie den Server verlassen hat (`AiRun.sent()`, nach dem `AnonymizationAdvisor`), vor jeder rohen Ausgabe; auch die eigenen Modellaufrufe von Werkzeugen (Planerzeugung, Auswertung der Websuche). `AiRun.sentCount()` zählt über die 50 behaltenen Fassungen hinaus.
- `completion`: rohe Ausgabe mit nativen Aufrufen, dazu `mode` (`native`, `text`, `structured`), `promptTokens`, `completionTokens`, `durationMs`.
- `tool_call` mit Argumenten, `tool_result` auf 2.000 Zeichen gekürzt, `route`, `tool_mode`, `prompt_limit`, `invalid_tool_call`, `stop`.

Alles geht durch `AiRun.scrub`; andere Inhalte sind auf 40.000 Zeichen begrenzt. Originale, die Zuordnung der Platzhalter und die IDs der Person stehen nie darin (Test `CoachDebugIT`). Der Export der eigenen Daten enthält die Debug-Daten der eigenen Läufe (`coach.run.debug`), die Kontolöschung entfernt sie mit den Läufen.

### Anzeige im Chat

`CoachDebugService` (`core/coach/coach-debug.service.ts`) fragt `GET /api/ai/debug` nur für Administratoren. Das Chat-Menü bekommt dann „Debug anzeigen“/„Debug ausblenden“; unter jeder fertigen Antwort steht `gp-coach-debug`, ein `<details>`-Bereich, der erst beim Aufklappen lädt, die Spur je Iteration in Monospace (`--gp-font-mono`) zeigt und mit „Kopieren“ das JSON in die Zwischenablage legt. Nichts wird lokal gespeichert, der Schalter gilt bis zum Neuladen. Für alle anderen fehlen Menüpunkt und Anfragen.

### Fremde Läufe

`GET /api/admin/ai/runs` (`AgentRunAdminService`, Abfrage `AgentRunStore.recent`) liefert die letzten 50 Läufe aller Personen: Zeit, Zweck, Status, Fehlercode, Iterationen, Werkzeugnamen, Fehlercodes fehlgeschlagener Aufrufe (`outcome` oder `error` des Ergebnisses, nur `[a-z_]`, z. B. Prüffehler der Planerzeugung `too_few_exercises`), Wartezeit, Dauer, erstes Zeichen, Tokens. Keine Nachrichten, Argumente, Ergebnisse, Namen oder E-Mail; die Kennung ist ein kurzer SHA-256-Hash der Lauf-ID. Die Prüfprobleme eines ungültigen Modellplans (Wiederholung, Rückfall) bleiben Kennzahl `gymprint.ai.plan.duration{outcome}`, weil ihr Text Ausgaben des Modells zitiert. Anzeige als Tabelle `gp-admin-ai-runs` auf der Seite KI-Konfiguration.

### Kennzahlen

- Neue Admin-Seite `/admin/kpis` (Bereich `kpis` in `CoreAdminAreas`) nach den Mustern der vorhandenen Admin-Screens (Klärung #23 Punkt 7): Kacheln je Abschnitt, Tabelle der Verläufe, Diagramm der gewählten Reihe im Detailbereich (`gp-chart-bars` für Anzahlen, `gp-chart-line` für Quoten und Zeiten).
- `KpiService` (Modul `admin`) sammelt die Abschnitte, rechnet höchstens alle fünf Minuten neu und meldet jede Kachel als Micrometer-Messwert `gymprint.kpi{section,key,unit}` für die Dashboards in #124. Module liefern Abschnitte als `KpiSource`-Bean (KI: `AiKpiSource`, Push: `PushKpiSource`); Programme (#110) und Kontrahenten (#121) hängen sich so an.
- Konten: aktive Konten in 7 und 30 Tagen und täglich aktive Konten. Die erste Anfrage einer Person an einem Tag (UTC) setzt `user_profile.last_seen_on` (nur ein Datum, account-0008) und zählt `accounts.active` (`AccountActivityService.touch` aus `CurrentUserService.ownerId`, eigene Transaktion, höchstens einmal je Person und Tag). Der Tag steht im Export des Profils.
- KI: Anfragen je Tag, Fehlerquote, Warteschlange jetzt und Wartezeit, Zeit bis zum ersten Zeichen, Ablehnungen wegen Kontingent; Quelle `agent_run` (90 Tage) und Tageszähler `ai.rejected.<grund>`.
- Push: Zustellquote (angenommen / alle Versuche) und Zustellungen je Tag aus `push.delivered|gone|failed`.
- Tageszähler ohne Personenbezug in `daily_counter` (core-0005, `DailyCounterStore` im technischen Paket `app.gymprint.repository`): Tag, Name, Summe. Löschung nach 90 Tagen mit dem Aufbewahrungsjob der KI.
- Die Antwort enthält nur Schlüssel, Einheiten, Tage und Summen, keine Aufschlüsselung nach Person (Test `KpiAdminIT` prüft die Feldnamen).

## Folgen

- Bestehende Tests, die Debug-Daten erwarten, senden als Administrator (`send(…, true)`).
- `AgentRunService.send(owner, conversation, text)` ohne Rolle bleibt für Hintergrundläufe und schreibt nie Debug-Daten.
- Neue Kennzahlen eines Moduls: Tageszähler über `DailyCounterStore.increment` mit eigenem Namensraum, Abschnitt als `KpiSource`, Texte unter `admin.kpis.*`.
