# ADR 0071: Agentenlauf, Ereignisstrom und Kontingente

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #98, Epic KI-Plattform und KI-Trainer
- Anforderungen: FA-AI-09 · FA-AI-16 · docs/02 §3.7.1 · docs/03 B4
- Bezug: ADR 0069 (KI-Grundlagen) · ADR 0070 (Anonymisierung) · ADR 0064 (Web Push) · ADR 0027 (Datenauskunft und Kontolöschung) · ADR 0021 (geplante Aufgaben)

## Kontext

#96 und #97 haben Modellzugriff, Ausfallschutz und Anonymisierung gebaut, aber noch keinen Lauf: Niemand konnte dem Trainer schreiben. #98 liefert den Lauf vom Senden bis zur gespeicherten Antwort. Werkzeuge kommen mit #99, die Oberfläche mit #100. Bis dahin ist der Lauf ein einfacher gestreamter Modellaufruf ohne Werkzeuge.

## Entscheidung

### Datenmodell (Modul `ai`, Changelog `ai/0002-coach.yaml`)

- `conversation` (Titel, letzte Aktivität), `chat_message` (Rolle `user`/`assistant`, Inhalt, Status `streaming`/`done`/`error`, Fehlergrund, Lauf), `tool_invocation` (für #99: Werkzeug, Argumente, gekürztes Ergebnis, Erfolg, Dauer) und `agent_run` (Aufgabe, Priorität, Status `queued`/`running`/`done`/`error`/`cancelled`, Zeitpunkte, Zeit bis zum ersten Token, Iterationen, Tokens, Fehlergrund, Debug-Daten). Alle sind `OwnedEntity`. Kinder hängen mit `ON DELETE CASCADE` an der Konversation.
- Höchstens ein aktiver Lauf je Person: Das erzwingt der Teilindex `ux_agent_run_owner_id_active` (`status in ('queued','running')`), nicht nur eine Abfrage vorher. Ein paralleler zweiter Lauf scheitert am Index und wird zu 409 `ai-busy` (mit `runId` des laufenden Laufs).
- Kontingent je Person und Tag in `ai_usage_day` (Person, Datum in der Zeitzone der Person, Läufe, Tokens). Der Name weicht vom Entwurf `AiUsage` ab, weil `AiUsage` schon die Kennzahlen-Klasse aus #96 ist. Reserviert wird atomar beim Senden (`insert … on conflict … do update … where runs < quota`). Ist kein Platz, antwortet der Server mit 429 `ai-quota-exceeded`, `resetAt` (nächste Mitternacht der Person) und `Retry-After`. Ging nichts an den Anbieter (`AiUnavailableException`, etwa abgeschaltet oder Ausfallschutz offen), wird die Reservierung zurückgegeben. Die Grenze ist `dailyQuota` der aktiven Chat-Konfiguration.
- Konversation und Nachrichten sind synchronisierte Entitäten (`conversation`, `chat-message`), die nur der Server schreibt (`ConflictRule.SERVER_ONLY`). Jede Änderung meldet `SyncChangeRecorder.record`. Der Client spiegelt sie in IndexedDB (Schema 17), damit der Verlauf offline lesbar ist. Läufe, Werkzeugaufrufe und Zähler bleiben auf dem Server.

### Ablauf

1. `POST /api/ai/conversations/{id}/messages` (202, `@RateLimited` `ai-messages`): `AiAccessGuard` prüfen, Lauf und Kontingent prüfen, Konversation anlegen (die ID darf der Client setzen) oder als eigene laden (fremd = 404), Personennachricht, leere Antwort und Lauf in einer Transaktion anlegen, dann einreihen. Antwort: IDs von Konversation, Nachrichten und Lauf.
2. `AgentRunQueue`: Worker auf virtuellen Threads, eine Prioritätswarteschlange (Chat 0, Hintergrund 10, innerhalb gleicher Priorität nach Eingang). Die Zahl gleichzeitiger Läufe ist `concurrency` der aktiven Chat-Konfiguration und wird bei jeder Entnahme neu gelesen. Wartende Läufe bekommen ihre Position als Ereignis `queued`, das bei jeder Änderung neu verschickt wird.
3. Der Lauf ruft `AiGateway.client(ownerId, AiTask.CHAT)` und streamt (`ChatClient.stream()`). Systemtext je Sprache (`CoachPrompt`), dazu die letzten `history-messages` fertigen Nachrichten. Tokens gehen als Ereignisse hinaus. Platzhalter der Anonymisierung werden über Teilstücke hinweg zurückgeführt: `StreamingText` hält ein angefangenes Wort zurück, bis es vollständig ist. Die entstehende Antwort wird alle `flush-interval` (500 ms) gespeichert. Das geschieht ohne Versionssprung, damit das Speichern der fertigen Antwort nie mit einem Zwischenstand kollidiert.
4. Ende: Status, Antwort, Tokens und Kennzahlen in einer Transaktion, dann Ereignis `done` (`status: done` oder `cancelled`) oder `error` (`reason`: `timeout`, `provider_error`, `interrupted` oder der Grund aus `AiUnavailableException`). Ist kein Client verbunden, geht „Antwort ist fertig“ als Push (`PushOccasion.COACH_ANSWER`, Ziel `/coach`).
5. Zeitlimit 120 s (`timeout`), Abbruch über `POST /api/ai/runs/{id}/cancel` (204). Beides beendet den Strom über `takeUntilOther`, ohne den Worker zu blockieren. Der bisherige Text bleibt gespeichert. Ein wartender Lauf wird beim Abbruch sofort aus der Warteschlange genommen.

### Ereignisstrom und Wiederaufnahme

- `GET /api/ai/runs/{id}/events` liefert `text/event-stream` mit `Cache-Control: no-cache` und `X-Accel-Buffering: no`. Ein Kommentar-Herzschlag alle 15 s hält Proxys offen. Die Verbindung ist auf `stream-timeout` (5 min) begrenzt.
- Jedes Ereignis hat eine fortlaufende ID je Lauf. Der Kanal (`RunChannel`) hält Text und Ereignisse des Laufs im Speicher. Mit `Last-Event-ID` innerhalb dieses Bereichs spielt er die verpassten Ereignisse nach. Ohne gültige ID beginnt er mit `snapshot` (bisheriger Text, Status) und streamt weiter. Positionsmeldungen (`queued`) werden nicht nachgespielt, nur die aktuelle wird gesendet.
- Ist der Lauf schon beendet, kommt der Stand aus der Datenbank: `snapshot` und das Abschlussereignis.
- Jeder Abonnent hat einen begrenzten Puffer mit eigenem Schreib-Thread (`SseRunSubscriber`). Ein langsamer Client bremst den Lauf nicht. Läuft der Puffer über, wird die Verbindung geschlossen, und der Client verbindet sich mit `Last-Event-ID` neu.
- `debug`-Ereignisse (Modell, Iterationen, Tokens, gesendete anonymisierte Fassung) gehen nur an Abonnenten mit `ROLE_ADMIN`, wenn die Konfiguration Debug erlaubt. Sie werden am Lauf gespeichert, nie im Verlauf an das Modell gegeben und nicht exportiert.
- Die Kanäle leben im Speicher der Instanz (eine Instanz, docs/03). Für mehrere Instanzen bräuchte es einen gemeinsamen Ereignisbus. Der gespeicherte Stand macht die Wiederaufnahme nach einem Neustart trotzdem möglich: Läufe, die beim Start noch `queued` oder `running` sind, beendet `recoverInterrupted` mit `interrupted`.

### Streaming durch die Beratungskette

`ChatClient.stream()` durchläuft nur `StreamAdvisor`. Ein Advisor, der nur `CallAdvisor` ist, wird dort stillschweigend übergangen. Deshalb ist `AiRequestAdvisor` jetzt beides, und `AiResilienceAdvisor` setzt Parallelitätsgrenze, Ausfallschutz, Kennzahlen und Tokenzählung auch für Ströme um. Der Ausfallschutz zählt einen abgebrochenen Strom weder als Erfolg noch als Fehler. `ReplayChatModel` streamt Aufzeichnungen wortweise, optional mit `chunkDelayMs` für Tests mit künstlicher Verzögerung. `RecordingChatModel` zeichnet gestreamte Antworten zusammengesetzt auf. Mistral streamt über den JDK-`HttpClient` mit dem Lese-Zeitlimit der Konfiguration.

Der Ausfallschutz gilt je Zweck. Wird eine andere Konfiguration aktiv, beginnt er neu, damit Fehler eines abgelösten Anbieters den neuen nicht sperren.

### Aufbewahrung, Verlauf leeren, Datenauskunft

- `AgentRunRetentionJob` (`@Scheduled` mit `gymprint.ai.runs.cleanup-cron`, ShedLock `agent-run-retention`) löscht nach `retention` (90 Tage) beendete Läufe, Werkzeugaufrufe und Tageszähler. Konversationen und Nachrichten bleiben, bis die Person sie löscht. Seit #125 Aufbewahrungsregeln `ai-runs`, `ai-usage-days` und `daily-counters` im gemeinsamen Lauf (ADR 0098), ohne eigenen Zeitplan.
- „Verlauf leeren“: `DELETE /api/ai/conversations/{id}` und `DELETE /api/ai/conversations` (204, 409 `ai-busy` bei aktivem Lauf). Gelöschte Objekte gehen als Löschungen an die Geräte.
- `CoachDataContributor` (Abschnitt `coach`, Reihenfolge `UserDataOrder.COACH`) exportiert Konversationen, Nachrichten, Werkzeugaufrufe, Läufe ohne Debug-Daten und Zähler. Er importiert Konversationen und Nachrichten mit ersetzten IDs; eine beim Export noch entstehende Antwort wird `error`/`interrupted`. Bei der Kontolöschung löscht er alles. Ohne Verbindung exportiert der Client die gespiegelten Konversationen und Nachrichten.

### Kennzahlen

Unter `gymprint.ai.run.*`: Zeit bis zum ersten Token, Wartezeit, Dauer, Iterationen, Tokens, Fehler je Grund, Ablehnungen (`busy`, `quota`), Länge der Warteschlange und aktive Läufe. Alle Werte sind nur nach `task` und Status getrennt, nie nach Person oder Inhalt. Logs enthalten nur IDs und Gründe.

## Folgen

- #99 hängt die Werkzeugschleife in `AgentRunService.stream` ein (Iterationen, `tool_started`/`tool_finished`, `tool_invocation`). Ereignistypen und Speicherung stehen schon bereit.
- #100 baut die Oberfläche auf den Spiegel (`conversation`, `chat-message`) und den Ereignisstrom: Wiederaufnahme mit `Last-Event-ID`, `snapshot` ersetzt den Text, `queued` zeigt die Position.
- Mehrere Server-Instanzen bräuchten einen gemeinsamen Ereignisbus für die Kanäle und eine verteilte Warteschlange. Bis dahin bleibt es bei einer Instanz.
- Die Fehlerschlüssel `error.ai.busy` und `error.ai.quotaExceeded` sind übersetzt. Die Texte zu den Gründen im `error`-Ereignis kommen mit #100.
