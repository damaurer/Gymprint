# ADR 0108: Claude als KI-Anbieter

- Status: angenommen
- Datum: 03.12.2026
- Aufgabe: #252 (nachträglich ergänzt, nicht im Fahrplan #2), Epic KI-Agent
- Anforderungen: FA-ADM-02 · NFA-06 · E-03 · E-31 · E-40
- Bezug: ADR 0069 (KI-Grundlagen, erster Anbieter Mistral) · ADR 0070 (Anonymisierung) · ADR 0071/0072 (Agentenlauf und Werkzeuge) · ADR 0086 (Befehlsauswertung) · ADR 0096 (ausgehender Proxy)

## Kontext

ADR 0069 hat Mistral AI als ersten Anbieter gewählt; E-40 lässt den Anbieter frei, weil nur anonymisierte Daten hinausgehen. Für die Qualität bei Werkzeugaufrufen und strukturierter Ausgabe und für das Bildverständnis der Geräteerkennung (#253) soll Claude von Anthropic der Anbieter werden. Die Kosten-Nutzen-Rechnung vom 02.12.2026 empfiehlt Claude Opus 5.5 für den Trainer und Claude Haiku 5.5 für Sprachbefehle (typisch etwa 2,70 USD je Person und Monat); Maurer bleibt bei Opus 5.5.

Maurer hat ein Max-Abo von Claude. Nach den Bedingungen von Anthropic (Claude Code, „Legal and compliance“, Abschnitt „Authentication and credential use“, abgerufen am 02.12.2026) ist die Anmeldung mit einem Abo nur für Claude Code und die Anwendungen von Anthropic gedacht. Wer einen eigenen Dienst baut, nutzt einen API-Schlüssel aus der Claude Console; Anfragen dürfen nicht über Abo-Zugangsdaten laufen, und Anthropic kündigt an, das ohne Vorwarnung durchzusetzen.

## Entscheidung

### Anbieter `anthropic` über `spring-ai-anthropic`

Claude ist ein weiterer Anbieter als `AiProviderFactory` (`AnthropicProviderFactory`) neben `mistral` und `replay`; E-40 bleibt, Mistral bleibt als austauschbare Alternative konfigurierbar. Angebunden wird über `spring-ai-anthropic` 2.0.3 aus der Spring-AI-BOM (E-03), das auf dem offiziellen Java-SDK `com.anthropic:anthropic-java-core` 2.75.0 (MIT) aufbaut. Geprüft: adaptives Denken, Denktiefe (`output_config.effort`), strukturierte Ausgabe über `output_config.format`, Ort der Verarbeitung (`inference_geo`), Prompt-Caching, Proxy und Zeitlimits sind über `AnthropicChatOptions` erreichbar; ein eigenes `ChatModel` ist nicht nötig. Das SDK bringt OkHttp und die Kotlin-Bibliotheken mit (etwa 6 MB). Für die Konvergenzprüfung stehen `error_prone_annotations` 2.50.0 und die `jsonschema-*`-Module von victools 5.0.0 in `dependencyManagement`; das SDK braucht den Schema-Generator nur für Schemas aus Klassen, Spring AI übergibt das Schema als Text.

### Nur API-Schlüssel, nie das Abo

- Der Server meldet sich ausschließlich mit einem API-Schlüssel aus der Claude Console an. Der Schlüssel liegt im Geheimnisspeicher, die Konfiguration nennt nur die Referenz (`GYMPRINT_AI_KEY_ANTHROPIC`, ADR 0069). `AnthropicProviderFactory` setzt ihn immer ausdrücklich und lehnt einen leeren Schlüssel ab, damit das SDK nie auf `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN` oder ein Anmeldeprofil aus der Umgebung ausweicht. Gesendet wird nur `x-api-key` (Test: kein `Authorization`).
- Kein OAuth- oder Abo-Token, kein Claude-Login, keine Konstruktion mit Claude Code als Vermittler.
- Das Max-Abo bleibt für die Entwicklung: Claude Code in den Projekt-Threads, Planung, Reviews und Umsetzung. Bietet Anthropic künftig eine erlaubte Verbindung von Abo und eigener App an, wird diese Entscheidung überprüft.
- Offen beim Betrieb: Konto in der Claude Console, Zahlungsmittel, Ausgabenlimit (Vorschlag 50 USD im Monat, passend zum Budgetalarm), getrennte Schlüssel für Test- und Produktionsumgebung.

### Modelle, Denken und Anpassung der Anfragen

- Modelle nur über `AiModelConfig`: Vorschlag für neue Konfigurationen `claude-opus-5-5` für Trainer, Chat, Planerzeugung und Erstgespräch, `claude-haiku-5-5` für Sprachbefehle (E-31). Sonnet 5.5 bleibt eine Option nach Messung mit den Aufzeichnungen.
- Denken ist adaptiv, die Denktiefe je Zweck kommt aus `gymprint.ai.anthropic` (`chat-effort` Standard `medium`, `voice-effort` `low`). Sprachbefehle auf den Modellen aus `voice-thinking-off-models` (Standard Haiku 5.5) laufen ohne Denken, damit sie unter 1,5 s bleiben; Opus 5.5 und Sonnet 5.5 lehnen `thinking: disabled` ab und denken immer.
- `AnthropicChatModelAdapter` passt die Anfragen an, ohne dass Aufrufer den Anbieter kennen: Temperatur, `top_p` und `top_k` entfallen (Opus 5.5 lehnt jede Angabe mit 400 ab, die Temperatur der Konfiguration bleibt für andere Anbieter); mit Denken gilt eine Mindestgrenze der Ausgabe (`min-max-tokens`, 8000), weil das Denken zur Ausgabe zählt; Schemas der strukturierten Ausgabe bringt `AnthropicSchemas` in die angenommene Form (jedes Objekt mit `additionalProperties: false`, ohne Zahlen- und Längengrenzen, die Gymprint nach der Antwort selbst prüft); Fehler des SDK werden wie bei Mistral gemeldet (429, 5xx und 529 vorübergehend, sonst `ProviderRejected` mit Status, Netzfehler als `ResourceAccessException`, nie mit Antworttext).
- Nachtrag 29.12.2026: Eine Auswahl, die auch `null` erlaubt (`"type": ["string", "null"]` neben `enum`), nimmt Claude nicht an; laut Schemaregeln von Anthropic gehört sie in ein `anyOf` mit `{"type": "null"}`. Seit ADR 0125 stand so ein Feld (`weightUnit`) im Schema der Geräteerkennung, ebenso in Sprachbefehlen und Erstgespräch. `AnthropicSchemas` formt es jetzt für alle Aufgaben um; `AnthropicSchemasTest` prüft die Schemas dieser Aufgaben.
- Erzwungene Werkzeugwahl und vorausgefüllte Antworten verwendet Gymprint nicht; beide lehnen die aktuellen Modelle ab.
- Die Agentenschleife (`AgentLoop`) gibt die Denkblöcke einer Antwort mit dem Werkzeugaufruf unverändert zurück (`PROVIDER_STATE`, der Metadatenschlüssel von `spring-ai-anthropic`). Wechselt der Lauf auf das Textprotokoll, ändert sich der Systemprompt; dann entfernt sie die früheren Denkblöcke, weil Claude Blöcke eines geänderten Verlaufs ablehnt.
- Nachtrag 25.12.2026: Claude bindet jeden Denkblock an alles, was vor ihm steht. `spring-ai-anthropic` 2.0.3 (auch 2.0.4) sendet je Nachricht aber erst den Text, dann die Denkblöcke; schrieb das Modell vor dem Werkzeugaufruf einen Satz („Ich schaue mir zuerst dein letztes Training an.“), galt der Verlauf als geändert, was Claude mit 400 ablehnen kann („Der Trainer konnte nicht antworten“). `AgentLoop.assistantTurn` stellt die Reihenfolge der Antwort über aufeinanderfolgende Nachrichten des Assistenten wieder her (die Messages-API fasst sie zusammen), und `disable_parallel_tool_use` hält es bei einem Aufruf je Antwort, weil die Schleife nur einen ausführt. Lehnt der Anbieter eine Fortsetzung trotzdem mit 400 ab, sendet die Schleife sie einmal ohne Denkblöcke. Tests: `AnthropicAgentLoopIT`.
- Systemprompt und Werkzeugliste gehen mit Cache-Markierung hinaus (`prompt-caching`, Strategie „System und Werkzeuge“).
- Ausweichen auf ein anderes Modell bei einer Ablehnung aus Sicherheitsgründen (`fallbacks`) bietet `spring-ai-anthropic` 2.0.3 noch nicht; eine Ablehnung endet wie eine leere Antwort.

### Region, Datenstandort und Netz

- Regionen in `gymprint.ai.regions.anthropic`: `global` (Ort der Verarbeitung wählt Anthropic) und `us` (nur USA, `inference_geo: us`). Eine Verarbeitung nur in der EU bietet Anthropic derzeit nicht an.
- Freigabeliste der ausgehenden Verbindungen: `api.anthropic.com` (`deploy/egress/allowlist.txt`); das SDK nimmt den ausgehenden Proxy über `OutboundHttp.externalProxy`. `api.mistral.ai` bleibt, solange Mistral als Alternative konfigurierbar ist.
- Anthropic ist ein US-Anbieter. Die Anonymisierung (ADR 0070) bleibt Pflicht und trägt den Schutz; die Kanarientests laufen zusätzlich in der Anfrageform von Claude (`AnonymizationIT`, `…WithClaude`). Vor der Freischaltung in der Produktion prüft Maurer: Commercial Terms mit Auftragsverarbeitungsvertrag (DPA), Speicherdauer beim Anbieter und Grundlage der Drittlandübermittlung. Die Datenschutzhinweise und das Verarbeitungsverzeichnis nennen Anthropic als Empfänger mit diesen offenen Punkten in eckigen Klammern (Entwurf aus #129).

### Kosten

Listenpreise in `gymprint.ai.costs.prices` (Opus 5.5 4/20, Sonnet 5.5 2/10, Haiku 5.5 0,10/0,50 USD je Million Tokens, vorerst 1:1 als Euro für den Budgetalarm). Cache-Anteile, Abrechnung in USD und die Anzeige der Kosten je Person folgen mit #254, die Umlage mit #255.

### Tests

CI nutzt weiter nur `ReplayChatModel`. `AnthropicProviderIT` prüft gegen WireMock die Form der Anfrage an `/v1/messages`, Haiku ohne Denken, das Schema, den Strom mit Denkblöcken, einen abgewiesenen Schlüssel („Verbindung testen“ meldet `unauthorized`) und 529 mit Wiederholungen des SDK. Aufzeichnungen echter Claude-Antworten (`gymprint.ai.record-dir`) entstehen, sobald ein Schlüssel vorhanden ist; die Aufzeichnungen sind anbieterneutral (Text und Werkzeugaufrufe), die vorhandenen bleiben gültig.

## Folgen

- Claude ist nach dem Anlegen und Testen einer Konfiguration in der Administration der Anbieter für Trainer und Sprachbefehle; die Umstellung braucht keine Neuauslieferung. Mistral lässt sich jederzeit wieder aktivieren.
- Der Bildzweck „Geräteerkennung“ kommt mit #253 als neuer Zweck dazu.
- „Verbindung testen“ mit echtem Claude-Schlüssel steht aus, bis Maurer den Schlüssel angelegt hat; ebenso die Messung, ob Haiku 5.5 für Sprachbefehle reicht.
