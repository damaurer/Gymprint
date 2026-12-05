# ADR 0044: Übungs- und Geräteeinstellungen

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #71 (Schritt 48 von 115), Epic #9 Aktives Training und Erfassungsarten
- Anforderungen: FA-SET-EX-01 bis FA-SET-EX-05 · E-35 · Abnahmekriterium 19
- Bezug: docs/02 §4.3a · ADR 0023 (Synchronisation) · ADR 0026 (Einstellungen) · ADR 0031 (eigene Übungen) · ADR 0034 (Erfassungsarten) · ADR 0041/0042 (Erfassung, Timer)

## Kontext

Wer im Training die Intervalle am Rudergerät von 40/20 auf 30/30 ändert oder an der Beinpresse „Sitz 5“ einstellt, will das beim nächsten Mal wieder vorfinden, ohne den Plan anzufassen (FA-SET-EX-01 bis -03). Die Einstellungen gelten je Person und Übung für alle Pläne (FA-SET-EX-05), Geräteeinstellungen zusätzlich je Gym (FA-SET-EX-02; Gyms kommen mit #80). Beide müssen offline geändert werden können, auch auf zwei Geräten gleichzeitig.

## Entscheidung

### Daten und Abgleich

- Modul `settings`, zwei Tabellen: `user_exercise_setting` (Erfassungsart, Parameter als JSON, Satzanzahl, Pause, Herkunft `workout`/`configurator`/`agent`, `changed_at`) und `user_equipment_setting` (Gym, Gerät, Einträge `[{name, value}]`, höchstens 20, je 1 bis 40 Zeichen, Namen ohne Groß-/Kleinschreibung eindeutig). Eindeutig je Person und Übung bzw. Person, Übung und Gym (`unique nulls not distinct`). `gym_id` und `gym_equipment_id` bleiben bis #80 leer, der Server lehnt Werte ab.
- Synchronisiert als `exercise-setting` und `equipment-setting` mit „neuester gewinnt“ je Feld (`ConflictRule.FIELD_LATEST_WINS`). Damit zwei Geräte offline am selben Datensatz schreiben, leiten Client und Server die ID ab: UUID v8 aus den ersten 16 Byte von SHA-256 über `gymprint/exercise-setting/{Person}/{Übung}` bzw. `gymprint/equipment-setting/{Person}/{Übung}/{Gym|none}` (`ExerciseSettingIds`, `exerciseSettingId`). Eine andere ID ergibt 404; das zweite `CREATE` wird zur Änderung des vorhandenen Datensatzes, `exerciseId` ist danach fest.
- Gelöscht wird nicht: „Zurücksetzen“ leert alle Felder (FA-SET-EX-04). Kein Fremdschlüssel auf `exercise`; die Übung muss beim Anlegen verwendbar sein (Grundbestand oder eigene). Beim Zusammenführen hängt `ExerciseSettingUsage` die Einstellungen um (Ziel hat schon eine: die des Ziels bleibt), beim Löschen einer eigenen Übung entfernt es sie über den neuen Haken `ExerciseDeletionListener`.
- Export, Import und Kontolöschung über `ExerciseSettingDataContributor` (Abschnitt `exerciseSettings`, Reihenfolge `EXERCISE_SETTINGS`); im Client ist der Abschnitt lokal (`exerciseSettingsExportSection`). Lokale Tabellen ab Version 9.

### Vorrang beim Start eines Trainings (`resolveExercise`)

| Wert | Quelle |
|---|---|
| Erfassungsart | Planübung, sonst Einstellung, sonst Übung |
| Zielwerte je Satz | Plan |
| Satzanzahl, Pause | Plan; die Einstellung nur für Planübungen ohne Sätze und für neue Planübungen (`newPlanSets`) |
| Parameter der Art (je Seite, Arbeits-/Pausenzeit und Runden beim Intervall, Pausenintensität, Countdown/Stoppuhr) | Einstellung, wenn sie zur geltenden Art gehört, sonst Plan |
| Geräteeinstellungen | Einstellung („ohne Gym“) |

Die Parameter der Einstellung schlagen also die Werte im Plan. Das weicht vom Wortlaut von FA-SET-EX-05 („sofern im Plan nichts anderes festgelegt ist“) ab: Jede Planübung mit Intervall hat Arbeits- und Pausenzeit, der Vorbehalt würde die Einstellung immer verdrängen und Abnahmekriterium 19 mit „Nur für mich merken“ unerfüllbar machen. Wer den Plan ändern will, antwortet „Ja“; dann stimmen Plan und Einstellung überein.

### Im Training

- Änderungen gelten sofort im Stand des Trainings: Erfassungsart (ADR 0034), Seiten, Arbeitszeit und Runden über die Satzwerte, die Pausenphase des Intervalls über ein eigenes Feld (`intervalRest`), Geräteeinstellungen über die Zeile unter dem Übungsnamen (Sheet, „geändert“ markiert).
- Beim Start merkt sich jede Übung ihren Ausgangsstand (`settingBase`, `equipmentSettingsAtStart`). Beim Abschluss wird nur die Abweichung als Einstellung gespeichert (`settingUpdates`, Herkunft `workout`), als eigene Operationen in derselben Transaktion wie die Einheit. Kommt eine Übung mehrfach vor, zählt ihr letzter Stand.
- Getrennt davon: Sätze, deren Zielwerte die Person geändert hat, tragen `adjusted`. Gibt es solche in Planübungen ohne Gruppe, zeigt das Ergebnis genau einmal „Auch im Plan übernehmen?“ (E-35) mit „Ja“ (Zielwerte satzweise in den Plan, nicht bei inzwischen geänderter Art oder Satzzahl) und „Nur für mich merken“. Die Frage liegt lokal (`meta.planProposal`) und verschwindet mit Antwort oder Verlassen des Ergebnisses.

### Konfigurator und Bibliothek

- Abschnitt „Meine Einstellungen“ (`gp-my-settings`) in der Übungsdetailansicht und im Konfigurator: Art und Parameter, Satzanzahl, Pause, Geräteeinstellungen ansehen und ändern, „Zurücksetzen“ mit Rückfrage, Stand „Zuletzt geändert am … (Herkunft)“. Im Konfigurator zusätzlich „Werte aus diesem Plan übernehmen“; das Sheet der Erfassungsart bietet „Als meine Übungseinstellung merken“.

## Folgen

- Liquibase `settings/0002-exercise-settings`. Der Export beschreibt `exerciseSettings`.
- Mit #80 kommen Gyms: Geräteeinstellungen werden je Gym gelesen, „ohne Gym“ bleibt der Rückfall; die abgeleitete ID enthält das Gym schon.
- Gruppen (ADR 0043) bekommen keine Plan-Rückfrage, weil ihre Ziele je Runde ausgerollt sind; Einstellungen der Übungen gelten trotzdem.
- Der Agent (#99 ff.) schreibt Einstellungen mit Herkunft `agent` über denselben Abgleich.
