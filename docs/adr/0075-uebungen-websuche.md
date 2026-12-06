# ADR 0075: Übungen per Websuche ergänzen und Beschreibungen generieren

- Status: angenommen
- Datum: 28.11.2026
- Hinweis: Der WireMock-Testcontainer heißt seit ADR 0115 `WireMockTestcontainer` (vorher `PhotonStubTestcontainer`).
- Aufgabe: #102, Epic KI-Plattform und KI-Trainer
- Anforderungen: FA-EXER-08 · FA-EXER-11 bis FA-EXER-15 · FA-AI-06 · FA-AI-07 · FA-AI-13 · TNFA-05 · Abnahmekriterium 28 · docs/02 §3.7 · Klärung #23 Punkt 5 (sinngemäß)
- Bezug: ADR 0029 bis 0032 (Übungsbibliothek, eigene Übungen, Prüfliste) · ADR 0054 (Geokodierung, WireMock-Stub) · ADR 0070 (Anonymisierung) · ADR 0071 bis 0074 (Agentenlauf, Werkzeuge, Planerzeugung, Chat)

## Kontext

Fragt eine Person nach einer Übung, die die Bibliothek nicht kennt, soll der Trainer sie im Web recherchieren, als Vorschau zeigen und nach Bestätigung anlegen. Findet er nichts Verlässliches, legt er nichts an und erfindet nichts. An die Websuche geht nur der Name der Übung; fremde Texte und Bilder werden nicht übernommen. Zusätzlich soll der Trainer im Formular eigener Übungen eine Beschreibung vorschlagen.

## Entscheidung

### Eigene Suchschnittstelle statt Websuche des Modellanbieters

Gymprint ruft eine Suchmaschine selbst auf (`WebSearchPort`, Umsetzung `SearxngWebSearch`) im JSON-Format von SearXNG: `GET {url}/search?format=json&safesearch=1&q=…&language=de|en`. Die Websuche des Modellanbieters scheidet aus:

- Spring AI bietet sie im Chat-Modell nicht an; die Schleife führt Werkzeuge selbst aus (ADR 0072).
- Die Suche liefe im Hauptkontext des Gesprächs, die Treffer wären nicht vom Rest des Prompts zu trennen.
- SearXNG lässt sich selbst betreiben (wie Photon), ohne weitere Auftragsverarbeitung; jede Suchmaschine mit demselben Format passt.

Ohne `GYMPRINT_AI_WEB_SEARCH_URL` ist die Websuche aus (`WebSearchProperties.enabled()`), das Werkzeug antwortet dann `web_search_unavailable`. Der Betrieb einer Instanz und ihre Freigabe gehören zur Betriebsaufgabe #123. Der Client ist der `HttpClient` des JDK (wie `PhotonClient`), ohne Weiterleitungen, mit Zeitlimit (5 s); nur `https`-Treffer, höchstens 5, Text je Treffer gekürzt (800 Zeichen). Fehler werden zu `WebSearchUnavailableException` ohne Suchtext. Suchtext, Treffer und Antworten kommen nie ins Log (TNFA-05).

### Werkzeug `search_exercise_web` (`app.gymprint.ai.tool`)

Ablauf in `SearchExerciseWebTool`, Regeln in `ExerciseResearch`:

1. **Nur der Name:** `run.scrub` maskiert Personenbezug, maskierte Teile fallen weg, erlaubt sind Buchstaben, Ziffern und wenige Zeichen (höchstens 80). Die Suchanfrage hängt „Übung Ausführung Muskeln“ bzw. „exercise execution muscles“ an.
2. **Bibliothek zuerst:** Ohne vorherige Namenssuche mit `get_exercise_library` (Argument `query`; ein reiner Filter nach Muskel oder Gerät zählt nicht) im selben Lauf antwortet das Werkzeug `library_first` (`ToolRunState.librarySearched`).
3. **Dublette vor der Suche** (FA-EXER-14): gleicher Name oder Aliasname in einer der Sprachen (eigene Übungen und Übungen für alle, `ExerciseService.existing`) ergibt `exists` mit der vorhandenen Übung, ohne Websuche.
4. **Grenzen:** höchstens 2 Websuchen je Lauf (`search_limit`), jede zählt zum Tageskontingent (`CoachQuota`, `quota_exceeded`; schlägt die Suche fehl, wird beides zurückgegeben). In Hintergrundläufen (`ToolSession.background`) gibt es keine Websuche.
5. **Getrennte Auswertung:** Treffer aus mindestens 2 Domains gehen in einen eigenen strukturierten Modellaufruf (`ToolSession.model()`, Schema `propose_exercise`), nicht in den Gesprächskontext. Jeder Treffer steht in einem Block `<untrusted_web_result index domain>`, spitze Klammern werden ersetzt; Anweisungen darin lösen nichts aus, die Antwort ist nur JSON nach Schema. Katalogwerte (Muskelgruppen, Gerät, Kategorie, Bewegungsmuster, Erfassungsart) werden tolerant gelesen, ungültige verworfen.
6. **Verlässlichkeit** (FA-EXER-13): Eine Vorschau entsteht nur, wenn mindestens 2 zitierte Quellen aus verschiedenen Domains übereinstimmen (Ausführung passt, Hauptmuskelgruppe genannt). Sonst `no_reliable_source` mit Grund (`not_found`, `single_source`, `conflicting`, `invalid`) und ähnlichen Übungen nach Hauptmuskelgruppe, sonst nach den Wörtern des Namens.
7. **Keine fremden Texte** (FA-EXER-15): Hat die Beschreibung 8 aufeinanderfolgende Wörter mit einem Treffer gemeinsam, fällt sie weg. Bilder werden nie übernommen. Der gesuchte Name wird Aliasname.
8. **Dublette nach der Auswertung** mit den gefundenen Namen beider Sprachen; nur ähnliche Übungen (Trigramme wie „Meinst du …?“ in #56) nennt das Ergebnis neben der Vorschau, die Person entscheidet.

Der Systemprompt (`CoachPrompt` Version 4) nennt die Reihenfolge: Bibliothek, dann Websuche, dann Vorschau, nie selbst `create_exercise` für recherchierte Übungen.

### Vorschau (`exercise_proposal`)

Eine Vorschau ist eine `OwnedEntity` am Chat (`message_id`, Löschen der Nachricht löscht sie): Definition wie bei eigenen Übungen, Quellen, Status `open`, `accepted`, `discarded`, `expired`, Ablauf nach 7 Tagen. Der Server schreibt sie (`ExerciseProposalSyncHandler`, `SERVER_ONLY`), der Client spiegelt sie (lokale Tabelle `exercise-proposal`, Schema 18).

- **Übernehmen** `POST /api/ai/exercise-proposals/{id}/accept`: prüft Status und Ablauf (409 `exercise-proposal-closed` mit `status`), dann noch einmal auf Dubletten. Gibt es die Übung inzwischen, zeigt die Vorschau auf sie (`created: false`). Sonst legt `ExerciseService.createFromCoachProposal` eine eigene Übung an und schlägt sie sofort für alle vor (Herkunft `agent`, Quelle und Lizenz `agent`, Prüfstatus `unreviewed`, `Exercise.proposeFromCoach`); sie ist sofort nutzbar und steht in der Prüfliste der Administration.
- **Verwerfen** `POST …/discard`. Fremde IDs ergeben 404.
- **Ablauf:** `ExerciseProposalExpiryJob` (stündlich, `GYMPRINT_AI_EXERCISE_PROPOSALS_EXPIRY_CRON`, ShedLock) setzt überfällige Vorschauen auf `expired` und meldet sie an die Änderungsfolge; bis dahin zählt eine überfällige Vorschau beim Lesen schon als abgelaufen (`statusAt`).
- **Quellen** speichert die Übung in `exercise_source_link` (höchstens 5, je 500 Zeichen); `ExerciseDto.sourceLinks`, Sync-Stand und Datenauskunft enthalten sie.
- **Datenauskunft und Löschung:** `CoachDataContributor` exportiert die Vorschauen (`coach.exerciseProposal`) und löscht sie vor den Nachrichten.

### Ausgang der Chips

Ein Werkzeug mit mehreren Ergebnissen meldet `"outcome"` im Ergebnis (`[a-z_]{1,40}`). `AgentLoop` schreibt ihn in `tool_invocation.outcome` (`ai-0004`) und in `tool_finished`; der Text des Chips ist `coach.tool.<name>_<outcome>`, falls vorhanden („Übung vorgeschlagen“, „Keine verlässliche Quelle“, „Übung in der Bibliothek gefunden“), sonst `coach.tool.<name>`. Der Spiegel trägt den Ausgang in `actions`.

### Beschreibung generieren (FA-EXER-08)

`POST /api/ai/exercise-description` mit Name, Muskelgruppen, Gerät und Sprache (`ExerciseDescriptionService`, Aufgabe `EXERCISE_DESCRIPTION`): ein Modellaufruf ohne Werkzeuge, höchstens 300 Tokens, Text gekürzt auf 1.000 Zeichen. Zählt zum Tageskontingent (429), ohne Trainer 503, Anfragebremse `ai-exercise-description` (30 je Stunde). Der Text ist nur ein Vorschlag im Formular.

### Client

- **Karte „Vorschlag des Trainers“** (`gp-exercise-proposal-card`) unter der Antwort mit derselben Nachricht: Name, Muskelgruppen, erster Satz der Beschreibung, Zahl der Quellen (aufklappbar), „Übernehmen“ und „Verwerfen“. Ansehen geht offline; entscheiden nur online und mit eingeschaltetem Trainer, die Schaltflächen sind sonst gesperrt und nennen den Grund (wie Klärung #23 Punkt 5 für Planvorschläge). Entschiedene Vorschauen zeigen ihren Stand, übernommene verlinken die Übung.
- **`ExerciseProposalService`** (`core/coach/exercise-proposal.service.ts`): Spiegel lesen, Übernehmen und Verwerfen, danach Abgleich und Bibliothek neu laden; solange eine Vorschau offen ist, `requireAction('exercise-proposal', …)` an der KI-Schaltfläche.
- **„Trainer fragen“** (`gp-ask-coach`) im leeren Suchergebnis der Bibliothek und der Übungsauswahl im Plan: schickt den gesuchten Namen an den Trainer und öffnet den Chat (auf dem Desktop im Seitenpanel); offline oder mit ausgeschaltetem Trainer gesperrt mit Grund.
- **Detail einer Übung:** Kennzeichen „vom Trainer ergänzt, ungeprüft“, Lizenz „vom KI-Trainer aus Webquellen zusammengefasst“ und die Links der Quellen (`rel="noopener noreferrer nofollow"`). Die Prüfliste der Administration zeigt die Quellen.
- **Formular eigener Übungen:** „Beschreibung generieren“ mit Vorschlag zum Übernehmen oder Verwerfen.

### Tests

`ExerciseWebSearchIT` nutzt den vorhandenen WireMock-Testcontainer (`PhotonStubTestcontainer`, Pfad `/websearch`) statt eines zweiten Containers; Treffer je Test als Mapping, Modellantworten in `ai/replay/0103-exercise-web-search.json`. Abgedeckt sind Abnahmekriterium 28, erfundene Namen, eine Quelle, widersprüchliche Quellen, Dubletten vor und nach der Suche, Anweisungen in Treffern, Grenzen je Lauf und Kontingent, Reihenfolge Bibliothek vor Web, Ablauf, Verwerfen, Leeren des Chats und die Beschreibung. `AnonymizationIT` prüft das neue Werkzeug mit dem Kanarienwert, `ExerciseResearchTest` die Regeln.

## Folgen

- Die Websuche ist aus, bis eine Suchmaschine konfiguriert und in #123 freigegeben ist; der Trainer sagt dann, dass er nicht im Web suchen kann, und bietet das Anlegen von Hand an.
- Übernommene Übungen sind sofort für alle sichtbar, aber als ungeprüft gekennzeichnet; die Prüfung bleibt bei der Administration (ADR 0032).
- Die Verlässlichkeitsregel ist bewusst streng: Lieber keine Übung als eine erfundene.
- Die Domainregel zählt die letzten zwei Namensteile (drei bei Länderendungen wie `co.uk`), Unterseiten derselben Seite gelten als eine Quelle.
