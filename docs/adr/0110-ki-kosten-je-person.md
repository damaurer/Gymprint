# ADR 0110: KI-Kosten je Person erfassen und anzeigen

- Status: angenommen
- Datum: 03.12.2026
- Aufgabe: #254 (nachträglich ergänzt, nicht im Fahrplan #2), Grundlage für #255 (Abrechnung)
- Anforderungen: FA-AI-19 (neu) · FA-AI-16 · TNFA-05 · TNFA-06
- Bezug: ADR 0069 (KI-Grundlagen) · ADR 0071 (Agentenlauf, Kontingent) · ADR 0076 (Kennzahlen) · ADR 0097 (Überwachung) · ADR 0098 (Aufbewahrung) · ADR 0108 (Claude)

## Kontext

Bisher zählte `ai_usage_day` je Person nur Läufe und Tokens für das Tageskontingent, die Kosten gab es nur als Metrik ohne Person (`gymprint.ai.cost`, in Euro). Maurer möchte die verursachten Kosten im Profil je Person sehen (Einstellungen → KI-Trainer), und #255 soll diese Kosten später umlegen. Claude rechnet in USD und unterscheidet vier Token-Arten: Eingabe, Zwischenspeicher schreiben, Zwischenspeicher lesen und Ausgabe. Ein Agentenlauf besteht aus mehreren Modellaufrufen.

## Entscheidung

### Erfassung je Aufruf

- `AiResilienceAdvisor` sieht jeden Modellaufruf, auch jede Runde der Agentenschleife und Aufrufe in Werkzeugen. Nach Erfolg ruft er `AiCostRecorder.record`, der in einer eigenen Transaktion (`REQUIRES_NEW`) in `ai_usage_cost` hochzählt: Person, Tag, Art, Modell, Aufrufe, vier Token-Arten, Kosten, Aufrufe ohne Preis. Ein Fehler beim Erfassen bricht die Antwort nicht ab und erscheint nur mit dem Klassennamen im Log.
- Token-Arten über `AiTokens.of(Usage)`: Spring AI zählt bei Anthropic die Tokens des Zwischenspeichers in den Prompt-Tokens mit, deshalb Eingabe = Prompt − Lesen − Schreiben. Anbieter ohne Zwischenspeicher (Mistral) liefern nur Eingabe und Ausgabe.
- Der Tag ist der Kalendertag in der Zeitzone der Person (wie Kontingent und Dashboard); ohne Person (Stapellauf, Verbindungstest) zählt nichts je Person, nur die Metrik.
- Art des Verbrauchs `AiUsageKind`: `chat`, `plan`, `voice`, `equipment_photo`, `web_search`, `background`, `admin`. Standard aus der Aufgabe (`AiUsageKind.of(AiTask)`), abweichend über den Kontextschlüssel `gymprint.ai.usage-kind`: Websuche im Werkzeug `search_exercise_web` = `web_search`, Planerzeugung im Chat = `plan`, Programmvorschläge aus nächtlichen Signalen (Leistung, Profil, Gym) = `background`, sonst `plan`.

### Preis zum Zeitpunkt

- Preise stehen in `gymprint.ai.costs.prices` (USD je Million Tokens, je Modell mit `valid-from`, optional getrennte Preise für Zwischenspeicher schreiben und lesen; fehlen sie, gilt der Eingabepreis). Es gilt der Preis mit dem jüngsten `valid-from` bis zum Tag des Aufrufs (UTC). Eine neue Preiszeile mit späterem Datum ändert gespeicherte Kosten nicht, weil die Kosten beim Erfassen berechnet und als Betrag gespeichert werden.
- Beträge als Ganzzahl in Millionstel der Währung (`cost_micros`, Preis je Million mal Tokens = Millionstel, kaufmännisch gerundet je Aufruf), dazu die Währung je Zeile. Modelle ohne Preis zählen als `unpriced_calls`; die Oberfläche zeigt dann „Kosten teilweise unbekannt“.
- Preise bleiben Konfiguration und nicht Teil der KI-Konfiguration in der Datenbank (`AiModelConfig`): Sie brauchen eine Historie mit Gültigkeit, ändern sich selten und gehören wie das Budget zum Betrieb.
- Metrik und Budget in USD: `gymprint_ai_cost_usd_total` (Tags `purpose`, `kind`, `model`) und `gymprint_ai_budget_monthly_usd` (`GYMPRINT_AI_MONTHLY_BUDGET`, Vorgabe 50). Der bestehende Alarm für die Monatsgrenze (docs/03 B6) läuft damit gegen 50 USD. Token-Metrik `gymprint.ai.tokens` mit `type` = `input`, `cache_write`, `cache_read`, `output`.

### Anzeige

- Person: `GET /api/ai/usage` (Zeitraum `from`/`to` als Monate, Vorgabe die letzten sechs, höchstens 24) liefert Monate, Aufteilung nach Art für den letzten Monat und das heutige Kontingent. Keine Person im Pfad, also keine fremden IDs. Seite Einstellungen → KI-Trainer → „Verbrauch“ (`/settings/ai-usage`); offline zeigt sie den zuletzt geladenen Stand mit Zeitpunkt (Lese-Cache).
- Administration: `GET /api/admin/ai/usage?month=` (nur `ROLE_ADMIN`, sonst 403 wie alle Admin-Endpunkte) mit Anzeigename und E-Mail je Person, teuerste zuerst, auf der Seite KI-Konfiguration (`gp-admin-ai-costs`). Name und E-Mail sind nötig, weil #255 die Kosten umlegt; Inhalte, Zwecke einzelner Läufe oder Nachrichten gibt es dort nicht.

### Datenschutz und Aufbewahrung

- Nur Zähler und Beträge, keine Inhalte (TNFA-05). Die Tabelle hat `owner_id` und gehört zum `UserDataContributor` des Moduls `ai`: Abschnitt `coach.usageCost` in der Datenauskunft (nicht importiert, weil Kosten nicht übertragbar sind), gelöscht mit dem Konto.
- Aufbewahrung 25 Monate (`ai-usage-costs`, `gymprint.ai.costs-retention`), damit ein Jahr plus Vorjahresmonat und die Abrechnung (#255) möglich bleiben.

### Nicht umgesetzt

- Ein monatlicher Abgleich mit der Abrechnungs-API des Anbieters ist nicht geplant. Die Werte sind eine Berechnung aus den gemeldeten Tokens und den hinterlegten Preisen; Abweichungen zur Rechnung des Anbieters (Rundung, Rabatte, Stapelpreise) sind möglich.

## Folgen

- Jeder Modellaufruf schreibt eine Zeile mehr (Upsert auf Person, Tag, Art und Modell); die Last ist gering gegenüber dem Modellaufruf selbst.
- Neue Modelle brauchen eine Preiszeile, sonst meldet `LlmModelWithoutPrice` und die Anzeige „teilweise unbekannt“.
- Der Preis für das Lesen aus dem Zwischenspeicher bei Haiku 5.5 ist geschätzt (ein Zehntel der Eingabe) und vor der Abrechnung zu prüfen.
- Replay-Aufzeichnungen können Tokens über `usage` (`input`, `cacheWrite`, `cacheRead`, `output`) angeben, damit Tests Kosten nachrechnen (`0115-usage-cost.json`, `AiUsageCostIT`).
