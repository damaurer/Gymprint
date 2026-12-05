# ADR 0069: KI-Grundlagen – Modellkonfiguration, Zugriffsschutz und Aufzeichnungen

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #96, Epic KI-Agent
- Anforderungen: FA-ADM-02 · FA-SET-04 (#51) · TNFA-05 · docs/02 §3.3, §3.7 · docs/03 B4, B5 · docs/04 §5.20 (`AdminKi`)
- Bezug: ADR 0001 (Module) · ADR 0019 (Administration) · ADR 0026 (Einstellungen, „KI-Trainer verwenden“) · ADR 0020 (Datenschutzhinweise, #45)

## Kontext

Gymprint bekommt einen KI-Trainer auf dem Server. Bevor Werkzeuge (#98 ff.) und die Anonymisierung (#97) kommen, braucht es den Rahmen: Anbieter und Modell zur Laufzeit wechseln, ohne Schlüssel in Datenbank oder Oberfläche; sicherstellen, dass ohne Freigabe keine Anfrage den Server verlässt; Tests ohne Netz und ohne echten Anbieter; robust gegen Ratenlimits und Ausfälle.

## Entscheidung

### Bibliothek

Spring AI 2.0.3 über die BOM, nur `spring-ai-client-chat` und `spring-ai-mistral-ai`, **ohne Starter und ohne Autokonfiguration**: Modelle baut `ChatModelRegistry` aus der Datenbank, nicht aus Eigenschaften. Spring AI 2.0.3 ist gegen Spring Framework 7.0.11 gebaut; dafür steigt der Parent auf Spring Boot 4.1.3 (Spring AI 2.1 verlangt Framework 7.1 bzw. Boot 4.2, das der Enforcer mit `requireUpperBoundDeps` ablehnt). Das OpenAI-Modul bringt Kotlin und OkHttp mit und bleibt draußen. `antlr4-runtime` ist wegen der Konvergenzprüfung in `dependencyManagement` festgelegt.

### Erster Anbieter: Mistral AI (EU)

Anbieter mit Rechenzentren in der EU und nativem Werkzeugaufruf sowie JSON-Schema-Ausgabe. Weitere Anbieter sind je eine `AiProviderFactory`. Die Basisadresse wählt die Administration nicht frei: sie wählt eine Region, die Adresse steht in `gymprint.ai.regions.<anbieter>.<region>` (Freigabeliste, passend zu den ausgehenden Netzfreigaben aus docs/03 B4). HTTP über den JDK-`HttpClient` mit Zeitlimits, HTTP/2 nur bei `https`.

### Modul `ai` und Konfiguration

- `AiModelConfig` (Tabelle `ai_model_config`): Zweck (`chat` für Trainer und Chat, `voice` für Sprachbefehle), Anbieter, Modell, Schlüssel-Referenz, Region, Kontextgröße, Temperatur, maximale Schritte, Tageskontingent, Parallelität, Debug erlaubt, aktiv. Je Zweck ist höchstens eine aktiv (partieller eindeutiger Index `ux_ai_model_config_purpose`). Globale Daten, keine `OwnedEntity`.
- **Schlüssel nur als Referenz**: `apiKeyRef` ist der Name einer Umgebungsvariablen `GYMPRINT_AI_KEY_[A-Z0-9_]{1,56}` aus dem Geheimnisspeicher (`AiSecrets`). Der Wert steht nie in Datenbank, Oberfläche, Logs, Antworten oder Export; die Oberfläche erfährt nur, ob er vorhanden ist. `/management/env` maskiert `gymprint_ai_key_*`.
- `ChatModelRegistry` baut je Zweck einen `ChatClient` aus der aktiven Konfiguration und baut ihn neu, sobald sich Konfiguration oder Version ändern (Zwischenspeicher je ID und Version): kein Neustart, keine Auslieferung. Laufende Antworten enden mit dem alten Client.
- Der globale Schalter „Trainer für alle aus“ steht in `ai_platform_setting` (eine Zeile).

### Zugriff nur über `AiGateway`

Fachmodule holen Modelle nur über `AiGateway.client(ownerId, purpose)`. Davor prüft `AiAccessGuard` in dieser Reihenfolge: „KI-Trainer verwenden“ der Person (`UserSettingsService.aiEnabled`, #51), globaler Schalter, aktive Konfiguration, Anbieter freigegeben, Ausfallschutz. Scheitert eine Prüfung, gibt es `AiUnavailableException` (503, `ai-unavailable`, Grund als Eigenschaft) und **keinen** Aufruf beim Anbieter; `AiGatewayIT` zählt das mit WireMock nach. ArchUnit: `ai` greift nicht auf `rival` zu, fremde Daten nur über Dienste.

### Beratungskette und Platz für die Anonymisierung

Jeder Client hat die Kette `AiResilienceAdvisor` (Ausfallschutz, Parallelität, Kennzahlen) und danach alle `AiRequestAdvisor`-Beans. #97 hängt die Anonymisierung dort ein, ohne den Rahmen zu ändern. Werkzeugaufrufe übernimmt der `ToolCallingAdvisor` von Spring AI.

### Echte Anbieter bis #97 gesperrt

`gymprint.ai.allowed-providers` (`GYMPRINT_AI_ALLOWED_PROVIDERS`) ist überall `replay`. Konfigurationen für Mistral lassen sich anlegen und speichern, aber nicht aktivieren (`error.ai.providerBlocked`), und `ChatModelRegistry` baut sie nicht. Erst mit der Anonymisierung (#97) wird Mistral im Betrieb freigegeben; Tests geben ihn nur gegen den WireMock-Stub frei (Region `test`).

### Aufzeichnungen: `ReplayChatModel`

Anbieter `replay` (Region `local`) antwortet aus Aufzeichnungen unter `classpath*:ai/replay/*.json` (`gymprint.ai.replay-fixtures`): Rolle und Textstück der letzten Nachricht wählen die Antwort, Antworten können Text, Werkzeugaufrufe oder JSON für strukturierte Ausgabe sein. Ohne passende Aufzeichnung scheitert der Aufruf laut. `gymprint.ai.record-dir` schaltet einen Aufnahmemodus ein (`RecordingChatModel` schreibt Anfrage und Antwort eines echten Anbieters als neue Aufzeichnung, nur lokal). So laufen alle späteren Agententests ohne Netz und deterministisch.

### Verbindungstest und Aktivieren

„Verbindung testen“ (`AiConnectionTest`) ruft den Anbieter mit festen Prüfdaten auf: Erreichbarkeit, nativer Werkzeugaufruf (`gymprint_probe`), Ausgabe nach JSON-Schema; die Anonymisierungsprüfung steht als „folgt“ (#97). Ergebnis je Prüfung mit Dauer und Fehlerschlüssel, nie mit Antworttext. Bestanden wird ein **Fingerabdruck** (SHA-256 über Anbieter, Modell, Schlüssel-Referenz, Region, Kontextgröße, Temperatur) gespeichert; Aktivieren verlangt, dass der Test für genau diesen Stand bestanden ist. Eine aktive Konfiguration lässt sich in diesen Feldern nicht ändern (`error.ai.activeNeedsTest`: neue anlegen, testen, aktivieren) und nicht löschen. Der Test läuft auch bei ausgeschaltetem Trainer, damit man vor dem Einschalten prüfen kann; er ist `@RateLimited` (`ai-connection-test`). Anlegen, Ändern, Löschen, Test, Aktivieren und Schalter protokolliert `AdminAuditService` nur mit Zweck, Anbieter, Region und Modell.

Wechselt das Aktivieren den Anbieter, weist die Oberfläche auf eine neue Fassung der Datenschutzhinweise hin (#45, docs/03 B5).

### Robustheit und Beobachtung

- Zeitlimits je Verbindung und Antwort; bei 429, 5xx und Netzfehlern Wiederholungen mit wachsendem Abstand (Spring `RetryTemplate`), andere Fehler ohne Antworttext (`AiHttpErrors`).
- Ausfallschutz je Zweck (`AiCircuitBreaker`): nach `failure-threshold` Fehlschlägen in Folge für `open-duration` sofort ablehnen, dann eine Probeanfrage.
- Parallelität je Konfiguration (Semaphore); weitere Anfragen warten bis zu 30 Sekunden.
- Micrometer: `gymprint.ai.calls` (Timer, `purpose`, `outcome`) und `gymprint.ai.tokens` (`purpose`, `type`). Die Auslastung heute in der Administration gilt je Instanz seit Mitternacht (Europe/Berlin); das Tageskontingent je Person setzt #98 durch.
- Keine Prompt- oder Antwortinhalte in Logs, Traces oder Beobachtungen (TNFA-05): `AiGatewayIT` prüft Logausgabe und Beobachtungskontext auf Prüftexte und Schlüssel.

### Oberfläche `AdminKi`

`/admin/ai` (`AdminArea` `ai`): globaler Schalter mit Rückfrage, Zweck, Tabelle der Konfigurationen, einspaltiges Formular mit fester Speicherleiste, Verbindungstest mit Ergebnis je Prüfung, Aktivieren/Deaktivieren/Löschen über `ConfirmService`, Änderungsprotokoll und daneben die Auslastung heute.

## Folgen

- Spätere KI-Aufgaben bauen auf `AiGateway` und Aufzeichnungen auf; neue Testfälle sind neue Dateien unter `src/main/resources/ai/replay/` (bzw. Testressourcen).
- Der Wechsel auf Spring AI 2.1 kommt mit Spring Boot 4.2.
- Bis #97 ist der Trainer im Betrieb nur mit Aufzeichnungen nutzbar, also faktisch aus. Seit #97 (ADR 0070) ist Mistral freigegeben und die Anonymisierung Pflicht; die Anonymisierungsprüfung im Verbindungstest ist echt.
