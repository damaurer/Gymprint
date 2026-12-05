# ADR 0035: Supersätze, Zirkel und Runden-Formate im Plan

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #61 (Schritt 38 von 115), Epic #8 Trainingspläne und Konfigurator
- Anforderungen: FA-TYPE-10 · FA-TYPE-11 · FR-04 · E-33 · E-45
- Bezug: docs/01 §4.5b, §5a · docs/02 §3.3 · docs/07 5.2, 5.3 · ADR 0033 (Trainingspläne) · ADR 0034 (Konfigurator)

## Kontext

ADR 0033 hat die Felder `groupId`, `groupType` und `groupParams` an der Planübung schon vorgesehen, aber offen gelassen, was in `groupParams` steht, wie die Gruppe im Plan liegt, wie sie die geschätzte Dauer ändert und wie sie sich mit der Drei-Wege-Zusammenführung verträgt. Das Training mit Gruppen folgt in #70.

## Entscheidung

### Datenmodell

- Eine Gruppe ist keine eigene Entität. Jede Planübung der Gruppe trägt dieselbe `groupId`, dieselbe Art und dieselben Parameter. Damit bleibt das Sync-Protokoll unverändert, und eine Gruppenänderung ist eine Änderung aller betroffenen Planübungen.
- Die Planübungen einer Gruppe stehen im Plan hintereinander. Server (`PlanGroups.consistent`) und Client (`groupsConsistent`) prüfen das; ein Patch mit getrennter oder uneinheitlicher Gruppe wird abgelehnt (`error.validation`).
- Parameter je Art (`PlanGroups.checkParams`, im Client `GROUP_MAIN`), ganze Zahlen, andere Schlüssel sind nicht erlaubt:

| Art | Pflicht | Bedeutung |
|---|---|---|
| `superset` | `rounds` 1 bis 50 | Übungen direkt nacheinander, Pause nach der Runde; ab 2 Übungen |
| `circuit` | `rounds` 1 bis 50 | wie Supersatz, als Rundlauf mit mehreren Übungen; ab 2 Übungen |
| `amrap` | `timeCapSeconds` 60 bis 7200 | so viele Runden wie möglich im Zeitfenster |
| `emom` | `minutes` 1 bis 120 | zu Beginn jeder Minute die nächste Übung der Gruppe, der Rest der Minute ist Pause |

  Für alle optional: `restAfterSeconds` 0 bis 3600, die Pause nach jeder Runde bzw. nach dem Zeitfenster (FA-TYPE-11: Pause nach der Gruppe statt nach jeder Übung).
- Zielwerte bleiben die Satzvorlagen der Planübungen. Bei Supersatz und Zirkel gilt in Runde r der Satz r jeder Übung, fehlt er, der letzte (ein Satzpaar links/rechts zählt als ein Satz). Bei AMRAP ist Satz 1 das Ziel je Runde, bei EMOM die Aufgabe der Minute. Sätze über die Rundenzahl hinaus bleiben gespeichert und gehen beim Auflösen nicht verloren.
- Die Mindestzahl von zwei Übungen für Supersatz und Zirkel prüft nur die Oberfläche. Der Server lässt eine Gruppe mit einer Übung zu, weil sie nach dem Löschen einer Übung auf einem anderen Gerät entstehen kann (Löschen gewinnt, ADR 0033).

### Geschätzte Dauer

- AMRAP: Zeitfenster plus Pause danach. EMOM: Minuten × 60 plus Pause danach.
- Supersatz und Zirkel: je Runde die Ausführung des Satzes dieser Runde jeder Übung plus die Pause nach der Runde. Ausführung heißt Dauer des Satzes oder 45 Sekunden; die Pause der Sätze entfällt, nur Sätze mit Runden (Intervall) zählen ihre Pausenphasen weiter mit `(Arbeit + Pause) × Runden`.
- `PlanDuration` und `estimatePlanDuration` rechnen gleich, die gemeinsamen Fälle in `duration-cases.json` decken alle vier Arten, zu wenige Sätze, Intervall und Satzpaare ab.

### Zusammenführen

- Gruppieren, Auflösen und Einstellen ändern alle Planübungen der Gruppe. Ändert ein anderes Gerät auf derselben Basis eine dieser Planübungen, ist es ein Konflikt (E-45, `PlanMerge`); Änderungen außerhalb der Gruppe werden zusammengeführt.
- Hängt eine Gruppe nach dem Zusammenführen nicht mehr zusammen oder ist sie uneinheitlich (z. B. Gruppieren hier, Umsortieren dort), ist es ebenfalls ein Konflikt. Das Konflikt-Sheet zeigt wie bisher beide Fassungen.

### Oberfläche

- `PlanBearbeiten`: „Auswählen“ macht aus den Zeilen Umschalter, „Gruppieren“ öffnet das Sheet mit den vier Arten und fasst die gewählten Übungen an der Stelle der ersten zusammen (`groupExercises`, Startwerte: Runden = meiste Sätze, AMRAP 12 Min., EMOM 10 Min.). Eine Gruppe steht als Klammer mit Kopfzeile („Supersatz · 3 Runden · 1:30 Pause danach“, „AMRAP 12 Min.“), Link zum Gruppen-Konfigurator, ganze Gruppe verschieben und „Gruppe auflösen“ mit Rückgängig.
- Sortieren per Tastatur (`stepExercise`): An der Grenze einer Gruppe tritt eine Übung erst aus der Gruppe aus bzw. in die benachbarte Gruppe ein, ohne die Stelle zu wechseln; der nächste Schritt verschiebt sie. Beim Ziehen entscheidet die Lage (`dropExercise`): zwischen zwei Übungen einer Gruppe gehört sie dazu.
- Gruppen-Konfigurator `/plans/:id/group/:groupId`: Art, Runden bzw. Zeitfenster bzw. Minuten, Pause nach der Gruppe, Liste der Übungen mit Link zu ihren Zielwerten, geschätzte Dauer, „Gruppe auflösen“. Der Übungs-Konfigurator zeigt bei Übungen in einer Gruppe einen Hinweis mit Link und übernimmt beim Speichern die Gruppe aus dem gespeicherten Stand, damit er keine Gruppenänderung überschreibt.

## Konsequenzen

- Keine Schemaänderung; ältere Pläne haben keine Gruppen.
- #70 (Training) liest Gruppen über `planBlocks` und die Regel „Satz r in Runde r“.
- Ein späterer Wechsel zu eigenen Gruppen-Entitäten würde das Protokoll ändern; dafür gibt es derzeit keinen Bedarf.
- Korrektur zu ADR 0033: Abgeschlossene Trainings kommen mit #64, nicht mit #61. Das Kriterium „Löschen eines Plans entfernt keine Trainings“ wird deshalb erst mit #64 prüfbar.
