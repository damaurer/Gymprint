# ADR 0074: KI-Trainer-Chat im Client

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #101, Epic KI-Plattform und KI-Trainer
- Anforderungen: FA-AI-01 · FA-AI-07 · FA-AI-08 · FA-AI-10 · FA-AI-11 · FA-AI-13 · FA-AI-14 · FA-AI-15 · TNFA-03 · Abnahmekriterium 4 · docs/02 §3.7.1, §3.7.8, §4.2, §4.3 · docs/04 §4.3, §5.11 · Klärung #23 Punkt 8
- Bezug: ADR 0071 (Agentenlauf) · ADR 0072 (Agentenschleife und Werkzeuge) · ADR 0073 (Planerzeugung) · ADR 0020 (`gp-markdown`)

## Kontext

Der Server führt den Trainer seit #98 bis #100 aus (Lauf, Ereignisstrom, Werkzeuge, Pläne) und spiegelt Konversationen und Nachrichten in den Client. #101 macht ihn in der App nutzbar: fortlaufende Antworten, Chips, gleicher Verlauf auf allen Geräten, Wiederaufnahme nach dem Schließen, Zustand an der KI-Schaltfläche.

## Entscheidung

### KI-Store (`CoachService`, `core/coach/coach.service.ts`)

- **Verlauf** aus dem Spiegel (`conversation`, `chat-message`, `LocalStore.live`), daher offline lesbar. Aktuelle Konversation ist die zuletzt aktive; ohne Spiegel die des verfolgten Laufs, sonst eine neue UUID (der Server legt sie beim ersten Senden an).
- **Verfolgter Lauf** (`LiveRun`): Text, Chips, Phase und Warteposition aus dem Ereignisstrom. Er ergänzt den Spiegel, bis dieser die Antwort mit Endstatus hat; dann vergisst der Store ihn. Die Frage erscheint sofort aus dem Lauf, auch bevor der Abgleich sie bringt.
- **Ereignisstrom** über `fetch` mit Streams statt `EventSource` (`coach-stream.ts`, `SseParser`): Cookies wie bei allen Aufrufen, `Last-Event-ID` als Kopfzeile, Abbruch über `AbortSignal`. Senden, Abbrechen und „Chat leeren“ laufen über `HttpClient` (CSRF). Reißt der Strom ohne Endereignis ab, verbindet der Store neu (1 s, 2 s, 4 s … höchstens 15 s) mit der letzten Ereignis-ID; 404 beendet die Verfolgung (Lauf gelöscht), 401/403 auch.
- **Wiederaufnahme (Abnahmekriterium 4):** Der Lauf steht mit Profil-ID in `localStorage` (`gymprint.coach.run`). Beim Start der App, bei `visibilitychange` und wenn Verbindung oder Trainer zurückkommen, verbindet der Store sich mit diesem Lauf oder, ohne Eintrag, mit der jüngsten Nachricht im Status `streaming` (auch Läufe anderer Geräte). Ein Lauf wird je Sitzung nur einmal zu Ende verfolgt, damit ein veralteter Spiegel keine Schleife auslöst. Ein 409 beim Senden verfolgt den aktiven Lauf aus der Antwort.
- **Hinweise:** 429 `ai-quota-exceeded` mit `resetAt` (Freigabezeit im Hinweis, „Aktion nötig“ bis dahin), anderes 429 (Anfragebremse), 409, 503 mit `reason`, sonst allgemein. Fehler eines Laufs (`error.reason`) erscheinen als Nachricht mit „Erneut senden“.
- **KI-Schaltfläche:** Der Store setzt `ShellStateService.aiState`: arbeitet (blau) vor Fehler (rot, nur wenn der Chat nicht sichtbar war) vor Aktion nötig (gelb). „Aktion nötig“ ist eine kleine Schnittstelle `requireAction(key, { reason, target })`/`resolveAction(key)`; erster Grund ist das Kontingent, #102 und #108 melden ihre an. Der Grund erscheint übersetzt als Zusatz in der Seitenleiste.
- **Toast:** Wird eine Antwort fertig, während kein Chat sichtbar ist (`attachView` zählt Seite und Panel), erscheint „KI hat geantwortet · Chat öffnen“.

### Chips im Spiegel

Chips nur aus dem Ereignisstrom gingen beim Neuladen und auf anderen Geräten verloren. Deshalb trägt `chat-message` im Spiegel `actions` (Name, Erfolg, Plan-ID) aus `tool_invocation`; neue Spalte `tool_invocation.plan_id` (`ai-0003`) mit dem echten Plan aus `tool_finished`. Argumente und Ergebnisse bleiben auf dem Server. Den Text übersetzt der Client (`coach.tool.<name>`, gleiche Texte wie `coach*.properties`); live gilt das `label` des Servers. Nach 90 Tagen löscht der Aufbewahrungsjob die Werkzeugaufrufe; ältere Antworten zeigen dann keine Chips mehr. Ziele der Chips stehen in `ACTION_TARGETS` (Werkzeug → Route); „Trainingsplan erstellt“ und „Übung zum Plan hinzugefügt“ öffnen `/plans/:id`.

### Darstellung

- **Antworten** über `gp-markdown` mit `links="coach"`: erweitert um Tabellen, Codeblöcke und Bilder als Alternativtext; Links nur `https:` (neuer Tab) und Routen der App (`routerLink`), keine `http:`/`mailto:`/`//host`/`..`. HTML bleibt Text.
- **`gp-coach-chat`** (Seite `/coach` und Panel): Kopf mit Status („Bereit“, „Schreibt …“, „Wartet, Position 2“) und Menü „Chat leeren“ (Bestätigung über `ConfirmService`); leerer Verlauf mit Willkommen und den vier Schnellaktionen aus FA-AI-11 (Texte und Anfragen übersetzt); Eingabe mehrzeilig, Enter sendet, Umschalt+Enter neue Zeile, Fokus bleibt im Feld; während eines Laufs „Stopp“. Das Mikrofon ist bis #114 deaktiviert.
- **Gesperrt:** offline „Keine Verbindung“ statt Eingabe, Verlauf bleibt lesbar; Trainer aus: ohne Verlauf der Leerzustand, mit Verlauf ein Hinweis mit Weg zu den Einstellungen. In beiden Fällen sendet der Store nichts.
- **Tastatur:** Die Eingabe haftet unten über Navigation oder Tastatur (`--gp-keyboard-inset` aus `visualViewport`).
- **Desktop:** Schalter in der Kopfzeile (ab Stufe XL) öffnet das Panel rechts neben jedem Bildschirm (`@defer`, nicht im initialen Bundle); Zustand je Gerät in `DeviceSettingsService.coachPanel`. Unter `/coach` ist das Panel ausgeblendet.
- **Barrierefreiheit:** Live-Bereich sagt Beginn („Der Trainer schreibt …“) und die fertige Antwort an, nicht jedes Token; Chips nennen Fehler als Text; Tabellen mit Bildlauf sind fokussierbar.

### Tests

`coach.service.spec.ts` mit vorgespieltem Strom (Warteschlange, Chips, Abriss und Wiederaufnahme mit `Last-Event-ID`, Fehler, Kontingent, 409, Neuladen, Spiegel), `coach.spec.ts` (Screens `KiTrainer`, `KiTrainerLeer`, `KiTrainerOffline` mit axe), `markdown.spec.ts`; E2E `coach.e2e.ts` (Senden, Chip, Neuladen während der Antwort, Tastatur, Warteposition, Toast, offline, Panel) mit vorgespielter API für den Lauf. `AgentLoopIT` prüft `actions` im Spiegel.

## Folgen

- Ein Screenshot-Vergleich der drei Screens fehlt: Das Projekt hat noch keine Referenzbilder, und Schriftglättung unterscheidet sich je Plattform. Abgleich mit den Artboards bisher von Hand.
- Der E2E-Test spielt Lauf und Strom vor; den echten Lauf mit `ReplayChatModel` und Verzögerung prüfen `AgentRunIT` (Strom über HTTP, Wiederaufnahme) und `AgentLoopIT`. Ein E2E gegen den echten Lauf braucht eine aktivierte KI-Konfiguration in der Testumgebung.
- Spracheingabe (`M`/Strg+M, #114) und Bestätigungen von Vorschlägen (#102, #108) setzen auf `gp-coach-chat` und `requireAction` auf.

## Nachtrag 29.12.2026: Antwort erscheint Wort für Wort

Der Server reicht jedes Teilstück des Anbieters sofort weiter (`AnthropicStreamingTest`). Claude liefert aber große, ungleich verteilte Teilstücke; kurze Antworten kamen damit fast auf einmal. Deshalb gibt der Chat den vorhandenen Text in `gp-coach-text` schrittweise aus (Regeln in `features/coach/answer-reveal.ts`):

- Grundtempo 20 Wörter je Sekunde; bei Rückstand schneller, damit lange Antworten nicht warten. Das Ende des Laufs ändert daran nichts, der Rest läuft aus.
- Links und Tabellenzeilen erscheinen als Ganzes, offenes `**` und `` ` `` wird bis zum Schließen ergänzt.
- Was beim Öffnen schon da ist (Verlauf, Neuladen), steht sofort ganz. Mit „Bewegung reduzieren“ erscheint jeder Teil sofort.
- Live-Bereich und Vorlesen nutzen weiter die fertige Antwort. Die Antwortkarte im Training und das Erstgespräch sind unverändert.
