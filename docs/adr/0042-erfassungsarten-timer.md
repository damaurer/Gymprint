# ADR 0042: Erfassungsarten II – Halten auf Zeit, Intervall, Ausdauer, Gewicht und Strecke

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #69 (Schritt 46 von 115), Epic #9 Aktives Training und Erfassungsarten
- Anforderungen: FA-TYPE-04 · FA-TYPE-05 · FA-TYPE-06 · FA-TYPE-08 · FA-LOG-06 · Abnahmekriterium 20 (Teil)
- Bezug: docs/02 §4.3a (Timer auf Basis von Zeitstempeln) · docs/04 §5.7, §8 · ADR 0039 (Pause) · ADR 0040 (Kennzahlen) · ADR 0041 (Erfassungsarten I)

## Kontext

Bis #68 erfassten Halten, Intervall und Ausdauer nur Zahlen, die man von Hand einstellte. Im Studio sollen sie mit einem Timer laufen: Halten mit Countdown oder Stoppuhr, Intervalle mit Phasen und Runden, Ausdauer mit laufender Dauer. Der Bildschirm wird dabei oft gesperrt, die App läuft im Hintergrund oder wird neu geladen, und ein zweites Gerät sieht dasselbe Training. Phasenwechsel müssen ohne Farbe erkennbar sein und per Ton und Vibration angekündigt werden; iOS spielt Web Audio erst nach einer Bedienung ab.

## Entscheidung

### Timer als Zeitstempel im Stand

- Der laufende Timer steht wie die Pause im Stand des aktiven Trainings (`state.timer`, `core/workout/set-timer.ts`): Übung, ID des künftigen Satzes, Beginn, Unterbrechung (`pausedAt`, `pausedMs`), bei Halten Modus und Zielzeit, beim Intervall der Ablauf (Arbeit, Pause, Runden) zum Zeitpunkt des Starts. Laufzeit, Phase, Runde und Restzeit ergeben sich immer aus diesen Zeitstempeln und der Uhr (`timerElapsed`, `intervalPosition`), nie aus gezählten Takten. Der Takt (250 ms, solange ein Timer läuft) sorgt nur für das Neuzeichnen und die Prüfung.
- Höchstens ein Timer im Training. „Start“ beendet eine laufende Pause. Rückgängig, Löschen und Wechsel der Erfassungsart der Übung verwerfen ihn.
- Die Satz-ID steht ab dem Start fest. Endet ein Timer von selbst und zwei Geräte zeigen das Training, legen beide denselben Satz mit denselben Werten an; der Stand bleibt gleich.
- Von selbst enden Halten rückwärts (an der Zielzeit) und das Intervall (nach der letzten Arbeitsphase, ohne Pause danach). Abschlusszeit ist der berechnete Endzeitpunkt, auch wenn die App erst später wieder läuft. Danach beginnt bei Halten die Satzpause ab diesem Zeitpunkt (sie kann dann schon teilweise vorbei sein).
- **Nachholen statt Nachspielen:** Liegt ein Phasenwechsel oder das Ende mehr als 2 s zurück (`TIMER_CATCH_UP_MS`, Bildschirmsperre, Hintergrund, Neuladen), zeigt die App den richtigen Stand ohne Ton und Vibration. Die Ankündigung 3 s vorher kommt nur, wenn noch mindestens 2 s bleiben.

### Erfassung je Art

- Der aktive Satz bleibt `gp-active-set` (ADR 0041) und bindet je Art einen Timer aus `features/workout/set-timers.ts` ein; die Daumenzone zeigt statt „Satz abschließen“ den Start, laufend „Stopp“ (Halten) bzw. „Pause“/„Weiter“ und „Satz beenden“ (Intervall, Ausdauer). „Ohne Timer erfassen“ übernimmt die eingestellten Werte wie bisher. Enter und Leertaste lösen die Hauptaktion aus.
- **Halten auf Zeit** (FA-TYPE-06): Zielzeit als große Zahl mit Plus/Minus, darüber die Wahl „Countdown“ oder „Stoppuhr“ (gilt für die Übung in diesem Training, `timerMode`; ohne Zielzeit Stoppuhr), darunter das letzte Mal. Laufend die Zeit in Display-Größe. Gespeichert wird die gehaltene Zeit in vollen Sekunden, rückwärts höchstens die Zielzeit. Zusatzgewicht wie bei Körpergewicht.
- **Intervall** (FA-TYPE-04): vorher Arbeitszeit, Runden und Intensität einstellbar, die Pausenzeit aus dem Plan. Laufend Phasenname groß („ARBEIT“, „PAUSE“), Restzeit der Phase, „Runde 3 von 8“, Intensität der laufenden Phase mit Plus/Minus (Arbeit als Wert des Satzes, Pause als `params.restIntensity` der Übung, beides nur für dieses Training), was als Nächstes kommt und die Restzeit gesamt. Arbeit ist eine Akzentfläche, Pause eine ruhige Fläche; der Phasenname steht immer dabei. Gespeichert werden die Runden mit vollständiger Arbeitsphase und die Arbeitszeit je Runde (`durationSeconds`, ADR 0040); eine angefangene Arbeitsphase zählt nicht.
- **Ausdauer** (FA-TYPE-05): laufende Dauer groß, Distanz und Intensität wie bisher, dazu Steigung, Kalorien laut Gerät und Herzfrequenz als kleine Zahleneingaben. Diese drei gibt es nur bei der Erfassung (`LOG_ONLY_FIELDS`), nicht im Plan; sie werden nie vorbelegt. Ist eine Zieldauer geplant, meldet die App „Ziel erreicht“ einmal und läuft weiter. Steigung ist neu auf dem Server (`logged_set.incline_percent`, 0 bis 40 %), Kalorien und Herzfrequenz gab es schon.
- **Gewicht und Strecke** (FA-TYPE-08) bleibt bei Zahleneingaben je Durchgang (Gewicht und Distanz bzw. Zeit); ein Timer bringt beim Tragen wenig und kostet eine Hand.
- Mit Timer erfasste Sätze tragen `startedAt`; die aktive Zeit (FR-28) ist dann Start bis Abschluss, auf dem Gerät wie auf dem Server.

### Ton, Vibration und Text

- `RestSignalService` hat unterscheidbare kurze Signale ohne Audiodatei: Start (ein Ton), Ankündigung (drei Klicks im Sekundenabstand), Arbeit beginnt (aufsteigend), Pause beginnt (absteigend), Ende bzw. Ziel erreicht (drei Töne). Web Audio folgt der Lautstärke des Geräts. Der Audio-Kontext wird beim Tippen auf „Start“ geweckt, damit iOS danach spielt. Ton und Vibration bleiben über die Geräteeinstellungen aus #66 abschaltbar (Text jetzt „Töne bei Pausenende und Timern“).
- Der Live-Bereich meldet Start, Unterbrechung, Phasenwechsel („Pause · Runde 1 von 10“), Ziel erreicht und den erfassten Satz, nicht jede Sekunde (docs/04 §8). Die großen Zeiten sind `role="timer"` ohne Live-Ansage.
- Eine Benachrichtigung je Phasenwechsel im Hintergrund gibt es nicht: Bei gesperrtem Bildschirm laufen Seiten meist gar nicht, und eine Benachrichtigung alle 20 Sekunden wäre störender als hilfreich. Die Pausen-Benachrichtigung aus #66 bleibt für die Satzpause.
- „Beenden“ in der Kopfzeile erfasst einen laufenden Timer als Satz, damit gemessene Zeit nicht verloren geht: Der Stand zum Speichern enthält ihn mit der Zeit des Tippens. Auf dem Gerät läuft der Timer weiter, bis das Training wirklich endet; „Weiter trainieren“ im Beenden-Dialog setzt ihn fort.
- Rückgängig eines mit Timer erfassten Satzes stellt die Eingaben wieder her, nicht die gemessenen Werte (Haltezeit bzw. Dauer, Runden): Die Zielzeit bzw. die Runden des nächsten Starts bleiben wie vorher.
- Endet ein Timer, während eine andere Übung offen ist, bleibt diese offen.

### Rechenregeln (Ergänzung zu ADR 0040 und 0041)

Neue Fälle in `docs/formate/kennzahlen-fixtures.json`, gleich in `WorkoutMetrics` und `metrics.ts`:

- **Schnellstes Tempo je Distanz:** Die Bestleistung `fastest_pace` hat wie das schwerste Gewicht einen Zusatz, die Distanz in ganzen Metern (in `reps`, auch in `personal_record.reps` und im Ereignis `PersonalRecordAchieved`). Sie gilt gegen das schnellste frühere Tempo über mindestens diese Distanz: Ein Sprint über 400 m schlägt nicht das Tempo eines 10-km-Laufs, ein 5-km-Lauf ist eine Bestleistung, wenn er schneller ist als alle früheren Läufe über 5 km und mehr. Bei gleichem Tempo gewinnt die längere Distanz.
- Übersicht je Übung zusätzlich: längste Haltezeit (Halten), Runden gesamt (Intervall), Tempo über alle Sätze mit Dauer und Distanz (Ausdauer), Gesamtstrecke mit Last (Gewicht und Strecke: Distanz der Sätze mit Gewicht). Das Ergebnis zeigt sie je Übung.
- Längste Haltezeit und meiste Runden als Bestleistung gab es schon (ADR 0040).

## Folgen

- Frühere `fastest_pace`-Einträge in `personal_record` haben den Zusatz 0 und werden bei der nächsten Neuberechnung der Übung (Abschluss, Korrektur, Import) durch Einträge je Distanz ersetzt. Es gibt bisher nur Testdaten.
- Runden-Formate (AMRAP, EMOM, #70) nutzen dieselbe Uhr (`SetTimer`, `timerElapsed`) für die Gruppe.
- Eine Sprachausgabe der Phasen (FA-TYPE-04 „optionale Ansage“) kommt mit den Ansagen (#113); die Texte des Live-Bereichs sind dafür schon da.
- Wird ein Intervall in der Arbeitsphase beendet, geht deren angefangene Arbeitszeit nicht in die Kennzahlen ein.
