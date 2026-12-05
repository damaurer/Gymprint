# ADR 0080: Programmvorschläge – Momentaufnahme, Rahmen, Auswahl und Prüfung

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #107, Epic KI-Plattform und KI-Trainer
- Anforderungen: FR-12 bis FR-17 · FR-23 · FR-32 · FA-PROG-03 bis -05a · FA-PROG-09 · FA-FIT-01 · E-24 · NFA-11 · TNFA-05 · TNFA-11 · TNFA-12 · docs/02 §3.7.9 · Klärung #23 (Empfehlungen umgesetzt)
- Bezug: ADR 0018 (Eigentümerprinzip) · ADR 0027 (Datenauskunft, Kontolöschung) · ADR 0058 (Ausführbarkeit) · ADR 0062 (Homegyms) · ADR 0070 (Anonymisierung) · ADR 0071 (Agentenlauf) · ADR 0073 (Planerzeugung) · ADR 0078 (Fitnessprofil) · ADR 0079 (Programm)

## Kontext

Der Trainer soll ein Wochenprogramm vorschlagen und später fortschreiben: aus Profil, Gym und Verlauf, nachvollziehbar und ohne dass das Modell Übungen oder Gründe erfindet. Ein Vorschlag darf nicht den Chat blockieren (ein aktiver Agentenlauf je Person, ADR 0071), muss in unter zwei Minuten fertig sein (TNFA-11) und braucht für die Betreuung eine Grundlage, die erklärt, warum er so aussieht (NFA-11, TNFA-12). Ansehen, Annehmen und Ablehnen folgen in #108, automatische Auslöser in #109.

## Entscheidung

### Ablauf (docs/02 §3.7.9)

Die Fachlogik entscheidet, was erlaubt ist; das Modell wählt nur innerhalb dieser Grenzen und formuliert.

1. **Momentaufnahme** (`ProgramProposalJob.snapshot`): Profil, Gesundheit (nur mit Einwilligung, nur über `AiRun.health`), Gym, Auswertung und Programm als Fakten mit IDs `F1` … und Bereich (`profile`, `health`, `gym`, `history`, `program`, `decision`, `request`). Die Fakten stehen in der Grundlage des Vorschlags.
2. **Auswertung** (`ProgramDesign.stats`) seit Beginn der aktiven Version (ohne Programm die letzten zwölf Wochen): Einheiten, Überspringen, spontane Ergänzungen, bester Satz am Anfang und zuletzt, Stagnation nach FR-14 (drei Einheiten ohne Steigerung beim besten Satz), Trainingstreue. Daraus die Art (FA-PROG-05a): `rebuild`, wenn eine Übung ersetzt werden muss, häufig übersprungen wird oder die Person etwas wünscht, sonst `intensity`.
3. **Rahmen** (`ProgramDesign.newFrame`/`updateFrame`), deterministisch:
   - Split aus den Tagen (FA-PROG-03): 1 bis 3 Ganzkörper (A/B/C), 4 Oberkörper/Unterkörper, 5 bis 6 Push/Pull/Beine.
   - Übungen je Einheit aus der Dauer: so viele (3 bis 8), wie mit drei Sätzen und den Pausen des Fokus nach `PlanDuration` in die Minuten passen.
   - Kandidaten: im Gym ausführbar (`GymExecutability`), ohne Gym verbreitete Geräte (E-24), nicht ausgeschlossen (FA-FIT-08), ohne Konflikt mit Einschränkungen (Körperbereiche und gemiedene Bewegungen auf Bewegungsmuster abgebildet, nur mit Einwilligung), passende Schwierigkeit; Favoriten kommen immer in den Katalog und stehen vorn, ungeliebte nur, wenn sonst zu wenige bleiben. Je Tagestyp höchstens 40 Kandidaten (`PlanGenerator.select`, Positionen über `PlanGenerator.slots`). Wiederholte Tagestypen beginnen mit anderen Kandidaten, damit Ganzkörper A, B und C sich unterscheiden.
   - Aktualisierung bei gleicher Tageszahl: Positionen sind die bisherigen Übungen. Nicht mehr ausführbare oder verbotene müssen ersetzt werden (Ersatz nach FR-16: gleiches Bewegungsmuster, dann gleiche Hauptmuskelgruppe); eigene Änderungen an Übungen (`ProgramManualChange` mit Übung; eine Verschiebung des Wochentags fixiert nichts) und bei `intensity` alle bleiben fest. Selbst entfernte Übungen kommen in dem Tag nicht als Ersatz zurück. Höchstens ein Drittel der Übungen wird getauscht (FR-13), austauschpflichtige zusätzlich. Abgelehnte Austausche früherer Vorschläge kommen nicht wieder. Beibehalten ist immer erlaubt (Bereiche schließen die bisherigen Werte ein). Andere Tageszahl: Umbau mit neuem Rahmen.
4. **Auswahl**: ein Modellaufruf mit JSON-Schema (`ProgramDesign.schema`): je Tag und Position nur Kandidaten-IDs (Slug bzw. Platzhalter) und Bereiche für Sätze, Wiederholungen und Pause; je Änderung ein Grund aus fester Liste (FR-15), eine kurze Erklärung und Fakten-IDs. Als Änderung zählt ein Austausch und jede geänderte Satz-, Wiederholungs- oder Pausenzahl.
5. **Prüfung** (`ProgramDesign.check`): Struktur, erlaubte Übungen ohne Doppelung im Tag, Bereiche, Höchstzahl der Austausche, austauschpflichtige ersetzt, FR-16 (außer bei Grund `goal_change`, `new_limitation`, `user_request`), jede Änderung mit Grund und vorhandenen Fakten (TNFA-12), beim neuen Programm ein Eintrag je Tag. Passt es nicht, ein zweiter Versuch mit den Fehlern; danach Status `failed` mit Grund `invalid_output` und den Fehlern in der Grundlage (kein deterministischer Ersatzplan wie bei der Planerzeugung: ein Programm ohne geprüfte Begründung wäre nicht nachvollziehbar). Zielgewichte aus der Historie (Epley vom letzten besten Satz) gerundet auf die Schritte und in den Bereich des Geräts (FR-17, `WeightSteps.fit`); ohne Historie keines.
6. **Erklärung** (FA-PROG-05): ein zweiter, kurzer Aufruf ohne Schema mit Fakten und Ergebnis. Feste Sätze der Fachlogik hängen an: ohne Gym, dass verbreitete Geräte genutzt werden und die Ausführbarkeit nicht geprüft ist (FR-23, E-24), und welche Profilangaben fehlen (Ziel, Erfahrung, Tage, Dauer; FA-FIT-01); so fehlen die Hinweise nie. Ohne Einwilligung verwirft eine Begriffsprüfung Erklärungen, die Gesundheit oder Einschränkungen erwähnen (Abnahmekriterium 11); Körperteile allein zählen nicht, weil „Kniebeuge“ oder „Schulterdrücken“ Übungsnamen sind und das Modell ohne Einwilligung keine Gesundheitsangaben erhält. Scheitert beides, eine feste Erklärung aus Split und Umfang.
7. **Ablage** (`ProgramProposalService.complete`): `PlanProposal` „offen“ für 14 Tage mit Auslöser, Regel, Erklärung, vorgeschlagener Version (JSON: Tage mit Wochentag, Übungen mit Sätzen, Wiederholungen, Pause, Zielgewicht und bisheriger Übung) und Grundlage, dazu `ProposalChange` je Änderung (Tag eines neuen Programms, Austausch, Intensität, Wegfall). FR-12: Ein neuer Vorschlag ersetzt den offenen (`superseded`); Teilindizes erlauben je Person höchstens einen offenen und einen in Erstellung.

Gründe (FR-15): `stagnation`, `equipment_unavailable`, `new_limitation`, `goal_change`, `variety`, `often_skipped`, `user_request`. **Abweichung:** zusätzlich `new_program` für die Tage eines neuen Programms, weil dort nichts ersetzt wird und keiner der Gründe passt.

### Lauf im Hintergrund

- `POST /api/program/proposals` (Modul `ai`, `ProgramProposals.request`) prüft den KI-Zugang (503 ohne Trainer), legt den Vorschlag „in Erstellung“ an und antwortet sofort mit 202. Läuft schon einer, kommt dieser zurück. Die Grenze je Tag (FR-32, zehn Anforderungen durch die Person) zählt `ProgramSettings.countManualTrigger` (429 `program-proposal-limit`), dazu `@RateLimited` `program-proposal`.
- Die Erstellung ist kein Agentenlauf (kein `agent_run`, keine Konversation), sondern eine Hintergrundaufgabe in derselben Warteschlange (`AgentRunQueue.submit`, Priorität `PRIORITY_BACKGROUND`): Sie teilt die Plätze der Konfiguration, der Chat hat Vorrang, und die Person kann währenddessen chatten. Beide Modellaufrufe laufen in einem `AiRun` von `AiGateway.client(owner, PLAN_GENERATION)`, also durch Anonymisierung und Ausfallschutz; Tokens zählen zum Tag der Person (`CoachQuota.tokens`).
- Nach einem Neustart sind laufende Vorschläge verloren (Warteschlange im Speicher): Beim Start und bei der nächsten Anforderung gilt ein Vorschlag, der länger als fünf Minuten „in Erstellung“ ist, als `failed` (`interrupted`).
- Kennzahlen `gymprint.program.proposal.duration` (Tags `trigger`, `outcome`) und `gymprint.program.proposal.failures` (Tag `reason`), nie Inhalte; das Protokoll nennt nur Anzahlen (TNFA-05).
- Modul `program` kennt `ai` nicht (`NO_CYCLES_BETWEEN_MODULES`): Ablage, Zustand und Gym-Auswahl liegen in `program`, Erstellung, Endpunkt zum Anfordern und Werkzeug in `ai`.

### Gym des Programms (FR-23)

`ProgramProposalService.gymOptions` (`GET /api/program/proposals/gyms`): festes Gym, sonst Standorte des Anbieters (vorbelegt der meistgenutzte nach Einheiten, dann zuletzt genutzt), dazu mitgenutzte Homegyms (Abnahmekriterium 26, `GymReferences.programChoices`). Ein nicht lesbares Gym ergibt 404. Ohne Gym plant der Trainer mit verbreiteten Geräten und sagt das (E-24). Das gewählte Gym steht in `ProgramSettings.gymId`.

### Daten

- Tabellen `plan_proposal` und `proposal_change` (Liquibase `program-0002-plan-proposal`), beide mit `owner_id`, gespiegelt als `plan-proposal`/`proposal-change` (`SERVER_ONLY`, ohne Grundlage im Spiegel), Export im Abschnitt `program` (`proposal`, `proposalChange`), Löschung über `ProgramDataContributor`.
- Widerruf der Gesundheitseinwilligung schwärzt `health` und Fakten mit Bereich `health` in Grundlagen von Vorschlägen und Versionen (`ProgramHealthRedaction`).
- Serverseitige Rundung auf Gewichtsschritte `WeightSteps` (Modul `gym`) entspricht `roundToStep` im Client, beide gegen `docs/formate/gewichtsschritte-fixtures.json`.

### Client

`ProgramService.proposal` (aus dem Spiegel, auch offline), `proposalGyms`, `requestProposal` (danach gleicht das Gerät alle 4 s ab, solange der Vorschlag erstellt wird, höchstens 3 Minuten). „Programm erstellen lassen“ im Leerzustand des Programms und als Karte auf dem Dashboard, „Jetzt aktualisieren“ in der Aktualisierung des Programms; beide fragen im Bottom Sheet nach dem Gym (`ProgramProposalSheet`) und zeigen danach „Wird erstellt …“, den fertigen Vorschlag mit Erklärung und Tagen oder den Fehlschlag mit „Erneut versuchen“ (`gp-program-proposal`). Werkzeug `request_program_proposal` mit Chip „Programmvorschlag angefordert“, Ziel `/program`.

## Folgen

- Vorschläge sind reproduzierbar prüfbar: Regeln und Prüfung testet `ProgramDesignTest` ohne Modell, den ganzen Weg `ProgramProposalIT` mit einem Testmodell (Abnahmekriterien 8, 11, 26) und `ReplayChatModel` (`ai/replay/0107-program-proposal.json`).
- Ein Vorschlag mit abgelaufener Übung wird erst bei der Annahme (#108) erneut geprüft; Vorschläge melden keine Verwendungen über `ExerciseUsage`.
- Automatische Auslöser (Leistung, Profil, Gym) und ihr Abstand folgen in #109; die Werte für `trigger` sind vorgesehen.
