# ADR 0039: Pause, Pausen-Benachrichtigung und Training beenden im Client

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #66 (Schritt 43 von 115), Epic #9 Aktives Training und Erfassungsarten
- Anforderungen: FA-WORK-04 · FA-WORK-07 · FA-WORK-09 · FA-WORK-12 · FA-LOG-07 · FA-RES-01 · FR-02 · FR-28 · E-32
- Bezug: docs/02 §4.3a (Timer, Benachrichtigung während der Pause), §4.4 · docs/04 §5.7, §8 · ADR 0013 (Service Worker) · ADR 0024 (lokale Datenhaltung) · ADR 0025 (Abgleich) · ADR 0038 (Training auf dem Server)

## Kontext

Nach jedem Satz startet eine Pause. Sie muss nach Bildschirmsperre, im Hintergrund, nach einem Neuladen und auf einem zweiten Gerät richtig weiterlaufen. Während der Pause soll eine Benachrichtigung Pausenende und nächsten Satz zeigen und, wo die Plattform Aktionen kann, den Satz direkt abschließen (E-32). Die App ist dann meist nicht sichtbar oder gar nicht geladen. Bisher schreibt im Client nur `LocalStore.write` (ADR 0024).

## Entscheidung

### Pause als Zeitstempel im Stand

- Die Pause steht im Stand des aktiven Trainings (`state.rest`: Beginn, Endzeitpunkt, Gesamtlänge) und wird mit ihm gespeichert und übertragen. Die Restzeit rechnet die Anzeige immer aus `endsAt` und der Uhr, nie aus gezählten Intervallen. Ein Takt (250 ms während der Pause, sonst 1 s) sorgt nur für das Neuzeichnen.
- Länge: Pausenwert des Zielsatzes, sonst Standard der Erfassungsart. Nach dem letzten Satz des Trainings, bei Intervall (Pause ist eine Phase im Satz, #69) und Ausdauer gibt es keine Satzpause.
- „+30 s“ verschiebt das Ende, „Überspringen“ (auch Taste P) entfernt die Pause, Rückgängig entfernt sie mit dem Satz.
- Zum Endzeitpunkt: Vibration und Ton (Web Audio, ohne Datei; beides auf dem Gerät abschaltbar, `DeviceSettingsService`), Ansage im Live-Bereich nur für Start und Ende. Eine schon abgelaufene Pause (Neuladen, anderes Gerät) wird still übernommen.
- Die Pausenanzeige erscheint ein Bild nach dem Bestätigungsband, der Audio-Kontext wird erst danach geweckt; so bleibt der Satzabschluss unter 100 ms (Abnahmekriterium 18).
- `state.lastInputAt` merkt jede Eingabe für das vergessene Ende (FA-RES-01).

### Pausen-Benachrichtigung

- Gezeigt über `registration.showNotification` (Kennung `gp-rest`), nur solange die App nicht sichtbar ist; in der App zeigt die Pausenanzeige alles selbst. Text: Pausenende als Uhrzeit (eine sekundengenaue Restzeit ist in Benachrichtigungen nicht verlässlich) und nächster Satz mit Werten. Läuft die Seite im Hintergrund noch, ersetzt sie die Benachrichtigung zum Pausenende durch „Pause vorbei“ mit Ton und Vibration des Systems. Notification Triggers (`showTrigger`) gibt es in keinem Browser mehr; ist die Seite eingefroren, bleibt es bei der Uhrzeit.
- Die Erlaubnis wird erst in der ersten Pause mit Erklärung erfragt („Benachrichtigungen erlauben“ / „Nicht jetzt“, gemerkt auf dem Gerät). Ohne Erlaubnis läuft alles in der App.
- Aktion „Satz abschließen“, wo `Notification.maxActions > 0` (Android, Chromium; nicht iOS).

### Satz aus der Benachrichtigung: Service Worker schreibt selbst

- Die App berechnet beim Anzeigen den Stand nach dem nächsten Satz mit derselben Fachlogik wie beim Tippen (`completeSet`, Vorbelegung FR-26, Eingabeweg `notification`) und legt ihn mit einer Prüfung (Übung, Satznummer, Beginn der Pause) und Texten in `notification.data`. Der Service Worker ist eine einzelne Datei ohne Bündelung (ADR 0013) und kennt die Fachlogik nicht.
- Bei der Aktion prüft der Service Worker in einer IndexedDB-Transaktion, ob das Training noch in genau dieser Pause steht, setzt Abschlusszeit, letzte Eingabe und die neue Pause ein und schreibt Objekt und Operation der Warteschlange gemeinsam, wie `LocalStore.write` (Feld-Uhren, `baseVersion`). Steht das Training anders, schreibt er nichts und öffnet die App. Danach zeigt er „Satz n erfasst“ mit dem Pausenende, meldet offenen Fenstern `WORKOUT_CHANGED` und überträgt wie der Background Sync (#50).
- Die App liest das Objekt auf `WORKOUT_CHANGED` über `LocalStore.refresh` neu, weil Dexie fremde Schreibvorgänge nicht sieht. Läuft sie im Hintergrund, zeigt sie gleich die Benachrichtigung für den nächsten Satz.
- Das ist die einzige Stelle neben `LocalStore`, die Fachobjekte schreibt. Sie ist auf `active-workout` beschränkt und in `tools/sw.test.mjs` mit echter IndexedDB (fake-indexeddb) getestet.
- Verworfen: die Aktion nur an die App weiterreichen. Ist die App nicht geladen, ginge der Satz verloren oder die App müsste sich öffnen; FA-LOG-07 verlangt Erfassen bei gesperrtem Bildschirm.

### Training beenden

- Sheet `TrainingBeenden`: Zeit, Sätze, Volumen, aktive Zeit und Pausenzeit nach FR-28 (wie `SessionCalculator.totals`, der Server rechnet verbindlich), noch offene Sätze; „Training speichern“, „Weitertrainieren“, „Training abbrechen“ mit zweitem Warn-Sheet (FR-02, nichts wird gespeichert).
- Liegt die letzte Eingabe mehr als 30 Minuten zurück, schlägt das Sheet das Ende nach der letzten Eingabe vor (vorausgewählt, abwählbar). Die Einheit trägt dann `endCorrected`.
- Nach dem Speichern eine Benachrichtigung mit Planname, Dauer und Sätzen (wenn erlaubt) und Wechsel nach `/history/<id>`; die Ergebnisansicht kommt mit #67.

## Folgen

- Satzarten (`warmup`, `drop`, `failure`) wählt die Oberfläche erst mit #68; bis dahin `normal`.
- Supersätze und Zirkel pausieren noch nach jedem Satz; die Pause erst nach der Runde kommt mit dem Ablauf der Gruppen.
- „Satz abschließen“ bleibt während der Pause bedienbar (Artboard: abgeblendet); ein Tippen beendet die Pause mit dem nächsten Satz.
- Ohne geladene App bietet die Benachrichtigung nach einem Satz aus der Benachrichtigung keine weitere Aktion an, bis die App wieder läuft.
