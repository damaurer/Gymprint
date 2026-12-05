# ADR 0073: Planerzeugung mit Schema-Ausgabe und deterministischer Weiche

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #100, Epic KI-Plattform und KI-Trainer
- Anforderungen: FA-AI-03 · FA-AI-04 · FA-PLAN-11 · FR-07 · FR-08 · NFA-03 · E-24 · Abnahmekriterium 3 · docs/02 §3.7.3 bis §3.7.5
- Bezug: ADR 0072 (Agentenschleife und Werkzeuge) · ADR 0058 (Ausführbarkeit) · ADR 0059 (aktuelles Gym) · LOCALlift `src/ai/plan-generator.ts`, `src/ai/agent.ts` (`isPlanRequest`)

## Kontext

Kleine Modelle beantworten Planwünsche oft als Fließtext oder wählen das falsche Werkzeug; in LOCALlift half eine feste Weiche vor dem ersten Modellaufruf und ein Planaufruf, dessen Ausgabe per Grammatik auf erlaubte Übungen beschränkt ist. #100 portiert beides auf den Server und hängt `generate_workout_plan` als neuntes Werkzeug in die Schleife aus ADR 0072.

## Entscheidung

### Weiche (`PlanRequests`)

- Vor dem ersten Schritt prüft `AgentLoop`, ob die neue Nachricht genau einen Plan verlangt: Verb („erstell“, „mach“, „bau“, „gib mir“, „ich brauche“, „create“, „make“, „build“, „give me“, „I need“ …) und Planwort („Plan“, „Workout“, „Training“, „…-Tag“, „day“, „routine“). Ausgeschlossen sind Fragen und Tipps („warum“, „wie oft“, „was hältst du“, „why“, „how often“, „what do you think“, „ist mein“).
- Trifft sie, ruft die Schleife `generate_workout_plan` mit der Nachricht als `goal` selbst auf (Chips, `tool_invocation` und Wiederholungsschutz wie bei einem Aufruf des Modells). Das zählt nicht als Schritt; das Modell fasst danach nur das Ergebnis zusammen.
- Ebenfalls ausgeschlossen: Nachrichten, die mit einem Fragewort beginnen („Wie mache ich einen guten Push-Tag?“), und Änderungen an vorhandenen Plänen („Mach Bankdrücken in meinen Plan“, „Ich möchte meinen Plan ändern“, Verben wie „hinzufügen“, „ersetzen“, „add“, „change“); dafür ist `add_exercise_to_plan` da. Alle Muster mit `UNICODE_CHARACTER_CLASS`, damit Wortgrenzen auch an Umlauten gelten.
- Der Aufruf der Weiche trägt die Aufruf-ID `gpRoute01` (neun Zeichen aus Buchstaben und Ziffern, wie Mistral sie verlangt). Hat die Weiche den Plan angelegt, beantwortet die Schleife jeden weiteren `generate_workout_plan`-Aufruf dieses Laufs mit `plan_already_created`, ohne das Werkzeug auszuführen (kein zweiter Plan, wenn das Modell beim Zusammenfassen erneut aufruft).
- Nennt die Nachricht mehrere Splits (Push, Pull, Beine, Oberkörper, Unterkörper), greift die Weiche nicht: Das Modell ruft das Werkzeug je Plan auf (FA-AI-04, Hinweis im Systemprompt, `CoachPrompt.VERSION` 3).
- Testtabelle Deutsch und Englisch in `PlanRequestsTest`.

### Planerzeugung (`PlanGenerator`, `GenerateWorkoutPlanTool`)

- **Anfrage:** Zielmuskeln als grobe Gruppen wie die Filter der App (`TargetMuscle`: Brust, Rücken, Schultern, Bizeps, Trizeps, Bauch, Beine, Gesäß, je mit den feinen Gruppen). Splits zählen aus dem Ziel des Modells; aus der Originalnachricht nur, wenn das Ziel keinen nennt und die Nachricht genau einen. Genannte Muskeln und „Ganzkörper“ ebenso nur aus einer Nachricht mit höchstens einem Split; Equipment, Niveau, Fokus und Anzahl dagegen immer auch aus der Nachricht (bei „Push, Pull und Beine für Kraft“ gilt Kraft für alle drei Pläne). So bleibt bei „Push, Pull und Beine“ jeder Plan bei seinem Split (LOCALlift las beide Texte zusammen). Equipment, Niveau, Fokus und Anzahl kommen aus Ziel und Nachricht; was die Person sagt, schlägt die Angaben des Modells. Die Originalnachricht kommt über `ToolSession` aus der Schleife, nie aus Argumenten.
- **Kandidaten:** Mit festem Gym (oder einem Gym aus einem früheren Ergebnis) nur dort ausführbare Übungen (`GymExecutability.executable`, FA-AI-03). Das aktuelle Gym kennt nur das Gerät (ADR 0059); der Server nimmt deshalb wie `get_gym_equipment` das feste Gym. Ohne Gym nur verbreitete Geräte (`COMMON_EQUIPMENT`: Langhantel, SZ-Stange, Kurzhanteln, Kettlebell, Kabelzug, Maschine, Eigengewicht, Klimmzugstange, Band) und ein Hinweis im Ergebnis, dass nicht gegen ein Gym geprüft wurde (E-24). Vorfilter wie LOCALlift (kein Dehnen, keine Ausdauer, keine Experten- und olympischen Übungen ohne Anlass; genanntes Equipment, sonst mit Eigengewicht aufgefüllt; Zielmuskeln), jeder Schritt nur, wenn genug bleiben. Danach höchstens `gymprint.ai.plan.max-candidates` (40), reihum je Zielmuskel; geprüfte, beidseitige Grundformen zuerst.
- **Positionen:** reihum je Zielmuskel (Standard 5, 3 bis 8, FR-08), nur Übungen mit dieser Hauptmuskelgruppe (erste Muskelgruppe). Die erste Position einer großen Gruppe (Brust, Rücken, Schultern, Beine, Gesäß) bekommt eine Grundübung (mehrgelenkiges Bewegungsmuster), die übrigen Isolation, soweit vorhanden. Grundübungen stehen vorn. Bereiche je Fokus wie LOCALlift (Kraft 3–6 Wdh. und 120–240 s, Muskelaufbau 6–12 und 60–120, Einsteiger 8–15 und 60–90, Ausdauer 12–20 und 30–60); Grundübungen bekommen die untere Hälfte der Wiederholungen und die obere Hälfte der Pausen, Isolation umgekehrt. So gilt FR-07 schon im Schema.
- **Ein Aufruf mit JSON-Schema:** `exercises` ist ein Objekt mit einem Schlüssel je Position (`1_chest`), darin `exerciseId` als Aufzählung der erlaubten Kennungen (Slug oder `U…`-Platzhalter, ADR 0070), Sätze 2–5 und die Bereiche; `additionalProperties: false` überall (Mistral prüft strikt). Der Aufruf läuft im Lauf des Clients (`ToolModel` aus `AgentLoop`: Anonymisierung, Ausfallschutz, Tokens zählen zum Lauf) über die Kontextattribute der strukturierten Ausgabe von Spring AI. Kann der Anbieter keine Schema-Ausgabe, hängt Spring AI den Formathinweis an, und die Antwort wird tolerant gelesen (erstes JSON-Objekt, auch als Liste in beliebiger Reihenfolge).
- **Nachprüfung:** Jede Ausgabe wird geprüft: genau eine erlaubte, unbenutzte Übung je Position, Werte im Bereich. Sonst ein zweiter Versuch mit den Fehlern im Prompt, danach ein deterministischer Plan (erste freie Übung je Position, 3 Sätze, Mitte der Bereiche; Name des Modells, falls es einen lieferte). Fehler des Anbieters führen ebenfalls zum deterministischen Plan, nicht zu einem Fehler.
- **Speichern:** `CoachPlanService.createAiPlan` legt den Plan mit Herkunft `ai_plan` („KI Plan“, FA-PLAN-11) über `PlanSyncHandler` an (Prüfung der Übungen, Dauer, Fassung, Meldung an die Änderungsfolge). Das Ergebnis an das Modell nennt Plan (`P…`), Fokus und die Übungen kompakt.
- **Chip:** `tool_finished` trägt bei einem Ergebnis mit `planId` die echte ID des Plans der Person, damit der Chip „Trainingsplan erstellt“ den Plan öffnet (#101). Das gilt auch für `add_exercise_to_plan`.
- **Leistung:** `gymprint.ai.plan.duration` (Tag `outcome`: model, retry, fallback) und `gymprint.ai.plan.candidates`; Stellschraube ist `max-candidates`. Temperatur `gymprint.ai.plan.temperature` (0,3).

### Tests

`PlanGeneratorTest` portiert die LOCALlift-Fälle (Fokus, Muskeln, Equipment, Vorfilter, Positionen, Schema, Nachprüfung, Rückfall). `CoachToolsIT` prüft Abnahmekriterium 3 gegen die echte Bibliothek ohne Modell, mit einem Modell, das erst Unsinn und dann eine Schema-Antwort liefert, mit zweimal ungültigen Antworten, mit ausfallendem Anbieter und mit festem Gym. `AgentLoopIT` spielt Abnahmekriterium 3 über die Weiche und „Push, Pull und Beine“ über das Modell mit `ReplayChatModel` ab (`ai/replay/0102-plan-generation.json`). `AnonymizationIT` prüft das Werkzeug mit `AiCanary`.

## Folgen

- Der manuelle Test mit dem echten Modell (Mistral) steht noch aus: In der Cloud-Umgebung gibt es keinen Schlüssel. Er gehört vor das Aktivieren der Konfiguration (Ergebnis im PR nachtragen).
- Programme (#107) können `PlanGenerator` je Trainingstag wiederverwenden.
- Weitere Splits oder Wörter kommen zuerst als Fall in `PlanRequestsTest` bzw. `PlanGeneratorTest`.
