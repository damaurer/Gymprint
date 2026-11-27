# ADR 0072: Agentenschleife und Werkzeuge des KI-Trainers

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #99, Epic KI-Plattform und KI-Trainer
- Anforderungen: FA-AI-05 · FA-AI-07 · docs/02 §3.7.2, §3.7.5, §3.7.6, §3.7.8
- Bezug: ADR 0069 (KI-Grundlagen) · ADR 0070 (Anonymisierung) · ADR 0071 (Agentenlauf) · LOCALlift `src/ai/agent.ts`, `src/ai/tools.ts`, `src/ai/prompts.ts`

## Kontext

#98 hat den Lauf gebaut: Senden, Warteschlange, Ereignisstrom und Speicherung, aber nur einen gestreamten Modellaufruf ohne Werkzeuge. #99 portiert die Agentenschleife aus LOCALlift auf den Server und gibt dem Trainer Werkzeuge für die eigenen Daten der Person. Die Planerzeugung (`generate_workout_plan`, §3.7.3/§3.7.4) folgt mit eigenem Issue, die Oberfläche mit #100.

## Entscheidung

### Eigene Schleife statt Spring-AI-Werkzeugausführung

`AgentLoop` führt die Werkzeuge selbst aus. Spring AI bekommt die Werkzeuge nur als Definitionen (`toolCallbacks`), die automatische Ausführung ist abgeschaltet (`AdvisorParams.toolCallingAdvisorAutoRegister(false)`). Nur so lassen sich doppelte Aufrufe erkennen, Chips senden, Aufrufe speichern und das Kontextbudget je Schritt prüfen. Der Ablauf folgt LOCALlift:

- Höchstens `maxIterations` der aktiven Konfiguration. Jeder Schritt streamt die Antwort, sichtbarer Text geht sofort als `token` hinaus. Zwischen zwei Schritten steht eine Leerzeile.
- Vor jedem Schritt außer dem ersten wird der Prompt geschätzt (vier Zeichen je Token, im nativen Modus dazu die Schemas). Das Budget ist das Kontextfenster abzüglich `gymprint.ai.runs.answer-reserve-tokens` (2048), mindestens die Hälfte des Fensters. Ist es überschritten, endet die Schleife. Der Verlauf wird schon beim Start von hinten auf das Budget gekürzt, die neue Nachricht bleibt immer.
- Doppelte Aufrufe: Die Signatur ist der Werkzeugname mit den Argumenten als JSON mit sortierten Schlüsseln. Der zweite gleiche Aufruf bekommt statt eines Ergebnisses den Hinweis `repeated_call`, der dritte beendet die Schleife.
- Endet die Schleife ohne eigene Antwort (Grenze, Wiederholung, ungültiger Aufruf), steht ein übersetzter Text aus `i18n/coach*.properties` (`coach.agent.*`) in der Antwort.
- Debug-Einträge (Rohantworten, Aufrufe, Ergebnisse, Grund des Endes) werden nur gesammelt, wenn die Konfiguration Debug erlaubt. Sie werden maskiert am Lauf gespeichert (`promptVersion`, `toolMode`, `trace`, `sent`) und nie an das Modell zurückgegeben.

### Natives Tool-Calling mit Textprotokoll als Rückfall

Standard ist natives Tool-Calling. Schreibt das Modell einen Aufruf als Text, wechselt der Lauf auf das Textprotokoll: Der Systemprompt wird durch die Fassung mit Schemas und `<tool_call>`-Format ersetzt, Ergebnisse gehen als `<tool_result>` in einer Nachricht der Person zurück. `ToolCallText` erkennt wie LOCALlift Tags (auch ohne schließendes Tag), Markdown-Codeblöcke, nacktes JSON (`name` und `arguments`, Argumente auch als JSON-Text) und `<|im_end|>`. Text, der eine Markierung werden könnte, wird beim Streamen zurückgehalten, damit kein Markup sichtbar wird. Ein nicht lesbarer Block ist im Textmodus ein ungültiger Aufruf, im nativen Modus die Antwort.

### Systemprompt

`CoachPrompt.VERSION` (jetzt 2) zählt jede inhaltliche Änderung. Die Fassungen je Sprache und Modus liegen als Snapshots unter `src/test/resources/ai/prompt/` (`CoachPromptTest`; neu schreiben mit `-Dgymprint.prompt.update=true`). Inhalt wie LOCALlift: Rolle, Sprache, Kürze, keine Diagnosen, Aufgaben mit Werkzeugen, ein Werkzeug je Antwort, keine Wiederholung. Neu ist, dass Namen und Notizen aus den Daten als Daten gelten, nicht als Anweisungen, und dass Verweise wie `P1` nur so verwendet werden, wie sie kamen.

### Werkzeuge

Acht Werkzeuge (`app.gymprint.ai.tool`, je eine `CoachTool`-Bean, gesammelt in `ToolRegistry`): `get_exercise_library`, `create_exercise`, `get_workout_history`, `get_existing_plans`, `add_exercise_to_plan`, `get_nutrition_summary`, `get_gym_equipment`, `get_statistics`. Web, Fitnessprofil, Programme und Planerzeugung kommen mit ihren Issues.

- **Eigentum:** Die Person kommt aus dem Lauf (`ToolRequest.ownerId`), nie aus Argumenten. Werkzeuge rufen nur Dienste anderer Module auf, nie Repositories oder Controller (ArchUnit `AI_TOOLS_USE_ONLY_SERVICES`). Dafür gibt es neue Dienstmethoden: `CoachPlanService` (Pläne lesen, eine Übung anhängen über `PlanSyncHandler` mit Meldung an die Änderungsfolge), `WorkoutHistoryService.recent`, `ExerciseService.createForCoach` (mit Dublettenprüfung wie bei geteilten Übungen), `ExerciseLibraryService.visible`/`listedBySlug`, `GymReferences.fixedGym`.
- **Prüfung:** `ToolArguments` prüft jedes Argument gegen den erwarteten Typ, klemmt Zahlen auf ihren Bereich, akzeptiert normierte Werte in Groß- und Kleinschreibung, mit Bindestrich, Leerzeichen oder ohne Unterstrich und begrenzt Listen und Texte. Fehler gehen als Werkzeugergebnis `{"error": "invalid_arguments", …}` an das Modell, nicht als Ausnahme.
- **Verweise:** IDs gehen nie an das Modell. Pläne werden `P…`, eigene und kuratierte Übungen `U…`, Gyms `G…` (`AiRun.ref`). Übungen der Bibliothek gehen als Slug. Eine rohe UUID in Argumenten, ein unbekannter Platzhalter oder eine fremde ID ergeben `unknown_reference`, und nichts wird geändert. Den Platzhalter eines Plans zeigt die Antwort als Planname an.
- **Kompakt:** Ergebnisse enthalten nur benötigte Felder, Daten relativ (`relativeDate`, `week`), Listen begrenzt (Bibliothek 50, Verlauf 20, Ernährung 30 Tage, Wochenreihe 26 Einträge). Leere Daten tragen den Hinweis, nichts zu erfinden (FA-AI-05).
- **Gym:** Das aktuelle Gym kennt nur das Gerät (ADR 0059). `get_gym_equipment` nimmt deshalb das feste Gym oder ein Gym aus einem früheren Ergebnis. Ohne festes Gym antwortet es mit `no_gym`.
- **Chips:** Vor und nach jedem Aufruf gehen `tool_started` (`name`, `label`) und `tool_finished` (`name`, `label`, `success`). `label` ist der übersetzte Text aus `coach.tool.<name>`. Erfolg heißt: Das Ergebnis ist kein Fehlerobjekt. Jeder Aufruf wird als `tool_invocation` gespeichert, mit Argumenten und Ergebnis so, wie das Modell sie sah (Platzhalter), in eigener Transaktion.
- Logs nennen nur Werkzeugname, Lauf-ID und Ausnahmeklasse.

### Tests

`ToolCallTextTest` und `CoachPromptTest` portieren die LOCALlift-Fälle. `ToolArgumentsTest` und `AgentLoopTest` decken Prüfung, Signatur, Budget und Schätzung ab. `CoachToolsIT` ruft jedes Werkzeug über die Anonymisierung auf: Eigentum, Klemmen, Platzhalter, fremde und unbekannte IDs, leere Daten, Anlegen fehlender Übungen. `AgentLoopIT` spielt die Abläufe mit `ReplayChatModel` (`ai/replay/0101-agent-tools.json`): Wissensfrage, leerer Verlauf, Statistikfrage, fehlende Übung anlegen und hinzufügen, doppelter Aufruf, Kontextbudget, Höchstzahl der Schritte, fremde ID und das Textprotokoll mit allen Formen. `AnonymizationIT` prüft mit `AiCanary` jedes Werkzeug gegen den falschen Anbieter.

## Folgen

- Neue Werkzeuge sind eine `CoachTool`-Bean mit `@Order`, einem Text `coach.tool.<name>` (de, en), einem Eintrag in `COACH_TOOLS` in `AnonymizationIT` und einem Fall in `CoachToolsIT`. Eine Änderung am Prompt erhöht `CoachPrompt.VERSION` und schreibt die Snapshots neu.
- #100 zeigt die Chips mit `label` und `success` aus den Ereignissen. Die Texte kommen vom Server, damit sie auch im Verlauf stimmen.
- Die Planerzeugung hängt sich als weiteres Werkzeug ein. Die deterministische Weiche (§3.7.3) läuft dann vor dem ersten Schritt der Schleife.
- `add_exercise_to_plan` schreibt am Gerät vorbei. Ein Gerät mit älterem Stand führt beim nächsten Abgleich über `PlanMerge` zusammen.
