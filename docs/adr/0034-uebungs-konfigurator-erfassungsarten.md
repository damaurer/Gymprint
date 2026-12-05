# ADR 0034: Übungs-Konfigurator: Planwerte je Erfassungsart

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #60 (Schritt 37 von 115), Epic #8 Trainingspläne und Konfigurator
- Anforderungen: FA-CONF-01 bis FA-CONF-04 · FA-TYPE-02 bis FA-TYPE-09 · FR-04 · FR-05 · E-33
- Bezug: docs/01 §4.4, §5a · docs/04 §5.6 · ADR 0033 (Trainingspläne)

## Kontext

Die Satzvorlage (ADR 0033) hat für alle Erfassungsarten dieselben Felder: Gewicht, Wiederholungen, Dauer, Distanz, Runden, Intensität mit Einheit, Seite und Pause. docs/01 §5a legt fest, welche davon eine Art plant. Offen waren: wie „einseitig“ gespeichert wird, wo die Intensität der Pausenphase eines Intervalls steht, was Runden für die geschätzte Dauer bedeuten und woher der Insight „LETZTES TRAINING“ seine Daten hat, solange es noch kein Training gibt.

## Entscheidung

### Planwerte je Art

- `TRACKING_SPECS` (`frontend/src/app/core/plans/set-fields.ts`) beschreibt je Art die Felder, die Pflichtfelder (mit Startwert), optionale Felder und Ziele mit Auswahl. Wechselt die Art, formt `convertSets` jeden Satz um: passende Werte und Satzzahl bleiben, fremde Felder werden geleert.

| Art | Pflicht | Optional | Auswahl |
|---|---|---|---|
| `reps_weight` | Wiederholungen, Pause | Gewicht | |
| `reps_bodyweight` | Wiederholungen, Pause | Zusatzgewicht (`weightKg`) | |
| `reps_assisted` | Wiederholungen, Pause | Unterstützung (`weightKg`) | |
| `hold_time` | Zielzeit (`durationSeconds`), Pause | Zusatzgewicht | |
| `interval` | Arbeitszeit (`durationSeconds`), Pausenzeit (`restSeconds`), Runden | Intensität der Arbeitsphase | |
| `endurance` | | Intensität | Dauer und/oder Distanz |
| `weight_distance` | Pause | Gewicht | Distanz oder Zeit |

- Das Gewicht ist auch bei `reps_weight` optional: Ohne Zielgewicht belegt das Training nach FR-26 mit dem zuletzt erreichten Wert vor. Die Startsätze aus #59 haben deshalb kein Gewicht.
- Die Intensitätseinheit (`level`, `watt`, `kmh`) gilt im Konfigurator für alle Sätze einer Planübung.

### Einseitig

- „Einseitig“ ist keine eigene Erfassungsart (docs/01 §5). Ein einseitiger Satz ist ein Paar aufeinanderfolgender Satzvorlagen mit `side` = `left` und `right`. So sind Werte je Seite möglich (FA-TYPE-07), und die Plandauer zählt beide Seiten ohne Sonderregel. Die linke Seite hat keine Pause, weil die Seite sofort wechselt; die Pause des Satzes steht auf der rechten Seite.
- Werte je Seite gibt es für die drei Wiederholungsarten und Halten auf Zeit. Die Grenze von 30 Satzvorlagen ergibt einseitig höchstens 15 Sätze.
- Neue Planübungen beginnen mit Werten je Seite, wenn die Übung in der Bibliothek als einseitig gekennzeichnet ist und die Standardart das erlaubt. Im Sheet `Erfassungsart` lässt es sich je Planübung ein- und ausschalten.

### Intervalle

- Ein Intervallblock ist eine Satzvorlage: Arbeitszeit in `durationSeconds`, Pausenzeit in `restSeconds`, Runden in `rounds`, Intensität der Arbeitsphase in `intensityValue`/`intensityUnit`.
- Die Intensität der Pausenphase steht als Parameter `restIntensity` der Planübung (`params`, gleiche Einheit). Ein eigenes Feld in der Satzvorlage hätte eine Schemaänderung gebraucht; Intervalle haben in der Regel einen Block.
- Vorlagen: 20/10 × 8, 40/20 × 10, 1 Minute an / 1 Minute aus × 10 (FA-TYPE-04).

### Geschätzte Dauer (Korrektur zu ADR 0033)

- Runden wiederholen Ausführung **und** Pause: je Satz `(Ausführungszeit + Pause) × Runden`. Bisher zählte die Pause nur einmal, ein Tabata (20/10 × 8) ergab 2:50 statt 4:00 Minuten. `PlanDuration` und `estimatePlanDuration` rechnen gleich, die gemeinsamen Fälle in `duration-cases.json` sind angepasst. Gespeicherte Dauern älterer Pläne gleichen sich bei der nächsten Änderung an; vor dem Start gibt es keine Bestandsdaten.

### Schrittweiten

- Bis die Gerätewerte im Gym kommen (#86), gilt ein Standard je Equipment-Klasse (`weightStep`, z. B. Langhantel 2,5 kg, Kurzhantel 2 kg, Kettlebell 4 kg, Maschine 5 kg; in lb eigene Schritte).

### Insight

- Der Konfigurator liest die Historie über `EXERCISE_HISTORY` (Einheiten je Übung, neueste zuerst) und rechnet über `INSIGHT_CALCULATOR`. Die Standardquelle liefert nichts, bis das Training (#65) Einheiten speichert; der Bildschirm zeigt dann einen Leerzustand. Die einfache Rechnung folgt FR-05 und vergleicht für den Trend den Umfang der letzten beiden Einheiten. Die gemeinsame Rechenbibliothek (#67) ersetzt beide Provider.

### Darstellung

- Satzkarten je Art (`gp-reps-set-card`, `gp-hold-set-card`, `gp-interval-set-card`, `gp-endurance-set-card`, `gp-weight-distance-set-card`) teilen die Schnittstelle `SetCard` (Satz, Kontext, Name, Ereignis `changed`); `gp-set-card` wählt die Karte. Das Training (#68, #69) nutzt dieselbe Aufteilung.
- Ab 600 px (Stufe M) stehen Insight und Beschreibung in einer Seitenspalte und die Sätze in einer Tabelle mit direkt editierbaren Zellen (`gp-set-table`). Leere Zellen optionaler Spalten bleiben leer.
- `gp-number-input` kann jetzt kompakt (Wert oben, Plus und Minus darunter) und Zeiten als „m:ss“ anzeigen und annehmen.

## Folgen

- Das Training muss Paare mit `side` als einen Satz behandeln und die Pausenintensität aus `params.restIntensity` lesen.
- Die übungsweite Übernahme der Erfassungsart und „Meine Einstellungen“ kommen mit #71.
