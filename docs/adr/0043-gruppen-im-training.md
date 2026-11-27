# ADR 0043: Gruppen im Training – Supersatz, Zirkel, AMRAP und EMOM

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #70 (Schritt 47 von 115), Epic #9 Aktives Training und Erfassungsarten
- Anforderungen: FA-TYPE-10 · FA-TYPE-11 · Abnahmekriterium 20 (Rest)
- Bezug: docs/04 §5.7 (Artboards `Training`, `TrainingIntervall`) · ADR 0035 (Gruppen im Plan) · ADR 0039 (Pause) · ADR 0040 (Kennzahlen) · ADR 0042 (Timer)

## Kontext

Seit #59 kann ein Plan Übungen zu Gruppen zusammenfassen (Supersatz, Zirkel, AMRAP, EMOM; Art und `groupParams` in jeder Planübung der Gruppe, ADR 0035). Das aktive Training kannte bisher nur einzelne Übungen nacheinander. Im Studio soll ein Supersatz nach jedem Satz die Übung wechseln und erst nach der Runde pausieren, ein AMRAP Runden in einem Zeitfenster zählen und ein EMOM jede Minute eine Aufgabe stellen. Neuladen, Bildschirmsperre und ein zweites Gerät dürfen Uhr, Runde und Übung nicht verlieren, und Planerfüllung und Bestleistungen müssen für Runden-Formate stimmen.

## Entscheidung

### Ziele je Runde beim Start

- Beim Start eines Trainings aus einem Plan werden die Zielsätze der Gruppenübungen ausgerollt (`groupTargets`, `core/workout/workout.ts`): Supersatz und Zirkel bekommen je Runde einen Zielsatz (Runde r nimmt Plansatz r, sonst den letzten; ein Satzpaar links/rechts zählt als ein Satz), AMRAP genau einen Zielsatz (Satz 1, gilt für jede Runde), EMOM so viele, wie Minuten auf die Übung fallen (Minute m gehört Übung (m − 1) mod n, ihr Ziel ist Plansatz ⌊(m − 1) / n⌋). Die Gruppenparameter wandern als `groupParams` in die Übung der Einheit (`session_exercise.group_params`).
- Jeder erfasste Satz einer Gruppe trägt seine Runde bzw. Minute (`round`, 1-basiert, `logged_set.group_round`). Die angefangene letzte AMRAP-Runde trägt `partial` (`logged_set.partial_round`).

### Supersatz und Zirkel

- Die Gruppenleiste über dem aktiven Satz zeigt Art und Runde („Supersatz · Runde 2 von 3“) und die Übungen als Chips mit Fortschritt; ein Tippen wechselt die Übung. Nach jedem Satz springt das Training zur nächsten offenen Übung der Runde, ohne Pause; nach dem letzten Satz der Runde beginnt die Pause der Gruppe (`restAfterSeconds`, sonst keine) und das Training steht wieder bei der ersten Übung mit offenem Satz.
- Die Satzpausen der einzelnen Übungen gelten innerhalb der Gruppe nicht. Rückgängig nimmt wie bisher den letzten Satz zurück.

### AMRAP und EMOM als Uhr der Gruppe

- AMRAP und EMOM laufen als eine Uhr der Gruppe im Stand (`state.roundClock`: Gruppe, Beginn, vorzeitiges Ende, Wiederholungen der angefangenen Runde), wie Pause und Timer nur als Zeitstempel (`core/workout/round-format.ts`). Restzeit, Minute und Runde ergeben sich aus Uhr und erfassten Sätzen; Neuladen stellt alles wieder her. Verpasstes wird nachgeholt, nicht nachgespielt (über 2 s zurück: ohne Ton, ADR 0042). Neben der Uhr der Gruppe läuft kein Satz-Timer, auch nicht bei einer Übung außerhalb der Gruppe (erst nach dem Ende des Zeitfensters wieder); „Start“ beendet eine laufende Pause.
- Für Übungen eines Runden-Formats gibt es keinen aktiven Einzelsatz (`activeSet` ist `null`); die Daumenzone zeigt die Aktion der Gruppe. Enter und Leertaste lösen sie aus.
- **AMRAP:** Vorher Zeitfenster und Übungen mit ihrem Ziel, „Start“. Laufend die Restzeit groß, „Runde n läuft“ bzw. die Zahl fertiger Runden und „Runde fertig“; das erfasst je Übung einen Satz mit den Zielwerten (einseitig ein Paar). Rückgängig nimmt die ganze letzte Runde zurück. Nach Ablauf (oder „Vorzeitig beenden“) fragt die App die Wiederholungen der angefangenen Runde je Übung ab; „Ergebnis speichern“ legt sie als Sätze mit `partial` an (Abschlusszeit = Ende des Zeitfensters), schließt die Gruppe ab (`groupDone`) und startet die Pause der Gruppe ab dem Ende des Zeitfensters.
- **EMOM:** Jede Minute zeigt Minute, Übung und Aufgabe mit anpassbaren Wiederholungen; „Minute geschafft“ erfasst den Satz, danach ist der Rest der Minute Pause. Jeder Minutenwechsel wird mit Ton und Vibration und im Live-Bereich angesagt, 3 s vorher eine Ankündigung. Verpasste Minuten werden nicht erfasst. Einseitige Übungen erfassen je Minute ein Paar links/rechts gegen das Zielpaar dieser Minute (wie „Runde fertig“ im AMRAP). Nach der letzten Minute ist die Gruppe von selbst abgeschlossen.
- Eine Übung eines Runden-Formats gilt erst als fertig, wenn das Zeitfenster abgeschlossen ist (`groupDone`), nicht nach Zahl der Sätze.

### Kennzahlen (Ergänzung zu ADR 0040)

Neue Fälle in `docs/formate/kennzahlen-fixtures.json`, gleich in `WorkoutMetrics` und `metrics.ts`:

- **Planerfüllung AMRAP:** je abgeschlossene Runde ein geplanter Satz je Übung (mindestens einer); eine Runde ist erfüllt, wenn alle Übungen der Runde mindestens 90 % ihres Ziels erreichen. Die angefangene Runde zählt nicht.
- **Planerfüllung EMOM:** je Minute das Ziel der Minute; erfasste Sätze werden über ihre Runde dem Ziel zugeordnet, verpasste Minuten sind nicht erfüllt.
- **Übersicht je Gruppe** (`groupSummaries`): Art, fertige Runden (EMOM: erfasste Minuten), Wiederholungen der angefangenen Runde, Zeitfenster. Das Ergebnis zeigt sie in „Runden je Zeitfenster“.
- **Meiste Runden je Zeitfenster:** neue Bestleistung `amrap_rounds` (Einheit Runden) mit dem Zeitfenster in Sekunden als Zusatz (`reps`, wie das Gewicht bei `heaviest_weight`); sie gilt nur gegen frühere AMRAPs mit genau diesem Zeitfenster und derselben ersten Übung. Sie hängt an der ersten Übung der Gruppe, der Satz ist deren Satz der letzten fertigen Runde.

## Folgen

- Liquibase `workout/0004-group-rounds`: `session_exercise.group_params`, `logged_set.group_round`, `logged_set.partial_round`. Der Export beschreibt die Felder (`groupParams`, `round`, `partial`) und die neue Art `amrap_rounds`.
- Einheiten vor #70 haben keine Runde und keine Gruppenparameter; ihre Gruppen werden wie bisher je Satz gerechnet und erscheinen nicht unter „Runden je Zeitfenster“ (ein AMRAP bzw. EMOM zählt nur mit Zeitfenster bzw. Minuten oder erfassten Runden als Runden-Format).
- Ändert sich der Plan während des Trainings, bleiben die beim Start ausgerollten Ziele.
- Ein Zirkel mit Zeit je Station (Intervall-Übungen) nutzt die Timer aus ADR 0042 je Satz; eine gemeinsame Stationsuhr gibt es nicht.
