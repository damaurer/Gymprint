# Gymprint – Betriebshandbuch

| Feld | Inhalt |
|---|---|
| Dokument | Betriebshandbuch (Bedienung und Betrieb) |
| Stand | 12.11.2026, Entwurf 0.1 (Planungsstand, vor Implementierung) |
| Zielgruppen | Teil A: Sportler und Administratoren. Teil B: Betreiber. |

Das Handbuch beschreibt den geplanten Soll-Zustand. Es wird mit der Implementierung fortgeschrieben.

---

# Teil A – Funktionen und Bedienung

## A1. Erste Schritte

### A1.1 Aufrufen und installieren

1. Gymprint im Browser unter der Adresse des Betreibers öffnen.
2. **Android (Chrome, Edge):** Es erscheint der Hinweis „Gymprint installieren". „Installieren" tippen. Die App liegt danach auf dem Startbildschirm.
3. **iPhone/iPad (Safari):** Der Hinweis erklärt den Weg: auf „Teilen" tippen, dann „Zum Home-Bildschirm". Erst nach der Installation sind Push-Benachrichtigungen unter iOS möglich.
4. **Desktop:** Über das Installationssymbol in der Adressleiste oder einfach im Browser nutzen.

Der Hinweis lässt sich mit „Nicht jetzt" schließen und erscheint dann vorerst nicht wieder.

### A1.2 Registrieren und anmelden

1. **Nur mit Einladung:** Eine Registrierung ist nur auf Einladung möglich. Wer eingeladen wird, erhält eine E-Mail mit einem Link, der 7 Tage gültig ist. Über den Link Passwort festlegen und die E-Mail bestätigen. Ohne Einladung gibt es keinen Registrieren-Knopf.
2. Danach und bei jedem weiteren Mal auf der Startseite „Anmelden“ wählen. Es öffnet sich die Anmeldeseite des zentralen Keycloak im Gymprint-Design.
3. Ist der Link abgelaufen, bei der einladenden Stelle eine neue Einladung anfordern.
4. „Angemeldet bleiben" sorgt dafür, dass man im Studio nicht erneut ein Passwort eingeben muss.
5. **Passwort vergessen:** Auf der Anmeldeseite „Passwort vergessen" wählen und dem Link in der E-Mail folgen.

### A1.3 Datenschutzhinweise bestätigen

Beim ersten Start erscheinen die Datenschutzhinweise. Sie erklären, dass die Daten auf dem Server des Betreibers gespeichert werden, dass der KI-Trainer auf dem Server arbeitet und dass Erinnerungen optional sind. Das Häkchen „Ich habe die Hinweise gelesen" setzen und „Bestätigen & fortfahren" wählen. Bei „Ablehnen" kann die App nicht genutzt werden. Werden die Hinweise geändert, erscheinen sie erneut.

### A1.4 Erstgespräch mit dem Trainer

Nach der ersten Anmeldung beginnt ein kurzes Gespräch mit dem KI-Trainer, an dessen Ende der erste Plan steht.

1. Der Trainer stellt sich vor und fragt, was man erreichen möchte.
2. **Antworten per Text oder Sprache:** Ins Eingabefeld schreiben oder das Mikrofon antippen und sprechen. Gesprochenes erscheint als Text und kann vor dem Absenden korrigiert werden. Beides lässt sich jederzeit abwechseln. Für häufige Antworten bietet der Trainer Vorschläge zum Antippen an.
3. **Rückfragen:** Der Trainer fragt nur, was ihm für den ersten Plan noch fehlt oder unklar ist, und immer nur eine Sache auf einmal. Was man schon erzählt hat, fragt er nicht noch einmal. Typische Themen: Ziel, Erfahrung, wie oft und wie lange man trainieren kann, in welchem Gym oder bei welchem Anbieter, ob das Gym automatisch erkannt werden soll, Beschwerden, Lieblingsübungen und Übungen, die man nicht machen möchte.
4. Erwähnt man Beschwerden oder Körperdaten, fragt der Trainer zuerst um Erlaubnis, diese Angaben zu verwenden. Ohne Erlaubnis werden sie nicht gespeichert.
5. Mit „Reicht so, erstell den Plan“ lässt sich das Gespräch jederzeit abkürzen; der Trainer nennt dann seine Annahmen.
6. **Zusammenfassung:** Vor dem Plan zeigt der Trainer alle verstandenen Angaben. Einzelne Punkte antippen und ändern oder im Gespräch korrigieren, dann „Stimmt so“.
7. Alle Angaben werden in den Einstellungen gespeichert (siehe A9a.2), und der Trainer erstellt den ersten Planvorschlag (siehe A9a.3).

Das Gespräch kann unterbrochen und später, auch auf einem anderen Gerät, fortgesetzt werden. Wer lieber nicht schreibt oder spricht, wählt „Lieber Formular ausfüllen“. Ohne Internet steht nur das Formular zur Verfügung. Über „Mein Programm“ → „Neues Gespräch“ lässt sich das Gespräch später erneut führen, etwa bei einem neuen Ziel; der Trainer fragt dann nur nach Änderungen.

### A1.5 Aufbau der Oberfläche

- **Smartphone:** Unten eine Navigationsleiste mit Home, Pläne, KI-Trainer (Mitte), Ernährung und Einstellungen. Oben eine schlanke Kopfzeile mit Titel und Zurück-Pfeil.
- **Tablet und Desktop:** Die Navigation wandert in eine Seitenleiste links, Inhalte werden in mehreren Spalten angezeigt. Auf dem Desktop hat die Statistik einen eigenen Eintrag in der Seitenleiste (Klärung #23 Punkt 6). Eine Glocke für Hinweise gibt es nicht; Hinweise stehen als Karten auf dem Dashboard und in der Statuszeile (Punkt 3).
- **KI-Schaltfläche:** Leuchtet **blau**, während der Trainer arbeitet, **rot** bei einem Fehler und **gelb**, wenn eine Aktion nötig ist (z. B. Trainer deaktiviert oder Kontingent erschöpft).
- **Offline-Banner:** Ein schmaler Hinweis oben zeigt an, dass keine Verbindung besteht. Angezeigte Daten können dann veraltet sein.

## A2. Dashboard (Home)

- **Mein Programm:** Liegt ein neuer Planvorschlag vor, erscheint ganz oben die Karte „Neuer Plan vorgeschlagen" mit Gültigkeit und der Schaltfläche „Ansehen". Sonst zeigt die Karte das aktive Programm und den nächsten Trainingstag.

- **Wochenwerte:** Volumen der laufenden Woche, darunter Trainingszeit und Sätze der Woche (Klärung #23 Punkt 9).
- **Streak:** Anzahl Wochen in Folge, in denen die geplante Zahl an Trainings erreicht wurde, ohne Programm mindestens eines (Klärung #23 Punkt 10).
- **Wochenaktivität:** Balken für die Tage der laufenden Woche.
- **Workout starten:** Startet den vorgeschlagenen Plan. Die letzten Gewichte sind vorgeladen. „Anderen Plan starten" öffnet die Planauswahl. Ohne Plan heißt die Schaltfläche „Ersten Plan erstellen".
- **Aktives Training:** Läuft bereits ein Training, erscheint eine Karte, die direkt zurück ins Training führt.
- **Letzte Einheiten:** Die drei letzten Trainings. Antippen öffnet die Details, „Verlauf" die gesamte Historie.
- **Meine Pläne:** Kurzliste mit Startknopf, „Alle anzeigen" öffnet die Planübersicht.

## A3. Trainingspläne

### A3.1 Übersicht

Unter „Pläne" stehen alle eigenen Pläne mit Tags, Übungsanzahl und geschätzter Dauer. Das Suchfeld filtert nach Namen. Vom KI-Trainer erstellte Pläne tragen die Kennzeichnung „KI Plan".

Aktionen pro Plan (über das Menü der Karte): Starten, Bearbeiten, Duplizieren, Teilen, Exportieren, Löschen.

### A3.2 Plan anlegen

1. „Neuer Plan" wählen.
2. **Schritt 1 – Plan-Info:** Planname eingeben (Pflicht), optional Beschreibung, Tags auswählen (Kraft, Hypertrophie, Ausdauer, Mobilität, Ganzkörper, Oberkörper, Unterkörper, Push, Pull, Beine).
3. **Schritt 2 – Übungen:** Wird erst freigeschaltet, wenn ein Name eingetragen ist. „Übung hinzufügen" öffnet die Auswahl mit Suche und Filtern nach Muskelgruppe und Equipment. Mehrere Übungen können nacheinander angetippt werden.
4. Reihenfolge per Ziehgriff (Touch) oder Pfeiltasten ändern, Übungen über „Entfernen" löschen.
5. Jede Übung antippen, um die Sätze zu konfigurieren (siehe A4).
6. „Plan speichern". Die geschätzte Dauer berechnet sich automatisch.

### A3.3 Plan bearbeiten, duplizieren, löschen

- Bearbeiten funktioniert wie das Anlegen. Haben zwei Geräte gleichzeitig denselben Plan geändert, weist die App darauf hin und zeigt den neueren Stand.
- Duplizieren erzeugt eine Kopie mit dem Zusatz „(Kopie)".
- Löschen verlangt eine Bestätigung. Bereits absolvierte Trainings bleiben in der Historie.

### A3.4 Plan teilen und importieren

- **Teilen per Link:** „Teilen" erzeugt einen Link und öffnet das Teilen-Menü des Geräts. Wer den Link öffnet und angemeldet ist, sieht eine Vorschau und kann den Plan als Kopie übernehmen. Eigene Übungen des Plans werden mitkopiert. Unter „Geteilte Links" lässt sich ein Link jederzeit widerrufen.
- **Datei exportieren:** Speichert den Plan als JSON-Datei.
- **Datei importieren:** „Plan importieren" wählen und eine Gymprint- oder LOCALlift-Plandatei auswählen. Auf dem Smartphone kann eine Plandatei auch aus einer anderen App über „Teilen" direkt an Gymprint geschickt werden. Ungültige Dateien werden mit „Ungültige Datei" abgelehnt.

## A4. Übungs-Konfigurator

- Oben steht die **Erfassungsart** der Übung (z. B. „Wiederholungen mit Gewicht“, „Halten auf Zeit“, „Intervall“, „Ausdauer“). Ein Antippen zeigt die für diese Übung möglichen Arten zur Auswahl.
- Je nach Art werden die Sätze bzw. Runden festgelegt: bei Wiederholungen **Gewicht** (bei Körpergewicht „Zusatzgewicht“, bei Maschinen mit Unterstützung „Unterstützung“), **Wiederholungen** und **Pause**; bei Halten auf Zeit die **Zielzeit**; bei Intervallen **Arbeitszeit, Pausenzeit, Runden** und optional **Intensität** (mit Vorlagen wie 20/10 × 8); bei Ausdauer **Dauer und/oder Distanz** und optional **Intensität**; bei einseitigen Übungen Werte **je Seite**.
- Übungen können zu einem **Supersatz oder Zirkel** gruppiert werden.
- **Meine Einstellungen:** Hier stehen die gespeicherten Übungseinstellungen (Erfassungsart, Parameter, Geräteeinstellungen je Gym wie „Sitzhöhe 4“). Sie lassen sich ändern oder zurücksetzen und gelten für alle Pläne mit dieser Übung.
- „Satz hinzufügen" kopiert die Werte des letzten Satzes. Sätze lassen sich einzeln entfernen.
- **Insight:** Zeigt das zuletzt verwendete Gewicht, das beste Set und den Volumentrend der Übung aus der eigenen Historie.
- Die Übungsbeschreibung ist über „Info" abrufbar.
- „Konfiguration speichern" übernimmt die Werte in den Plan.

## A5. Aktives Training

### A5.1 Ablauf

1. Training über das Dashboard oder die Planübersicht starten. Läuft schon ein Training, fragt die App, ob es fortgesetzt oder verworfen werden soll.
1a. Die App prüft die Übungen gegen das aktuelle Gym. Nicht ausführbare Übungen sind markiert; für jede wird eine Ersatzübung für dieses Training angeboten („Ersetzen“ oder „Trotzdem behalten“). Der Plan bleibt unverändert. Beim Training ohne Gym erscheint stattdessen einmal der Hinweis, dass die Ausführbarkeit nicht geprüft ist.
2. Oben stehen Planname, laufende Gesamtzeit und der Fortschrittsbalken.
3. Die aktuelle Übung ist aufgeklappt und zeigt den aktiven Satz mit Zielwerten in großer Schrift.
4. Gewicht und Wiederholungen über die großen Plus- und Minus-Schaltflächen anpassen oder direkt antippen und eintippen.
5. **„Satz abschließen"** speichert den Satz. Der **Pausen-Timer** startet automatisch. „Überspringen" beendet die Pause, „+30 s" verlängert sie. Zum Pausenende vibriert das Gerät (falls aktiviert).
6. Sind alle Sätze einer Übung erledigt, springt die App zur nächsten Übung. Andere Übungen lassen sich jederzeit aufklappen.
7. Optional: Übung überspringen oder spontan eine Übung hinzufügen.
8. Während des Trainings bleibt der Bildschirm eingeschaltet, sofern das Gerät es erlaubt.

### A5.1a Sätze schnell erfassen

- **Wie geplant:** Die Werte des aktiven Satzes sind vorbelegt. Lief der Satz so, reicht ein Tippen auf „Satz abschließen“.
- **Abweichung:** Plus/Minus ändern Gewicht in den Schritten des Geräts in diesem Gym; die Chips „−1 Wdh.“, „−2 Wdh.“, „+1 Wdh.“ passen die Wiederholungen an.
- **Korrigieren:** Nach jedem Satz erscheint kurz „Rückgängig“. Erledigte Sätze lassen sich jederzeit antippen und ändern oder löschen.
- **Optional:** Anstrengung und Notiz je Satz (in den Einstellungen einschalten), Satzart (Aufwärmen, Drop, bis Versagen) über das Menü des Satzes.
- **Zeitübungen:** Bei Übungen wie Plank startet ein Timer; Antippen oder „Stopp“ beendet den Satz.
- **Aus der Benachrichtigung:** Während der Pause zeigt eine Benachrichtigung Restzeit und nächsten Satz. „Satz abschließen“ funktioniert dort direkt, ohne die App zu öffnen (wo das Gerät es unterstützt).

### A5.1c Je nach Übung anders erfassen

| Erfassungsart | So läuft die Erfassung |
|---|---|
| Wiederholungen mit Gewicht | Gewicht und Wiederholungen vorbelegt, „Satz abschließen“ |
| Körpergewicht bzw. Unterstützung | Nur Wiederholungen, Zusatz- bzw. Unterstützungsgewicht bei Bedarf |
| Einseitig | Erst links, dann rechts; der Satz ist fertig, wenn beide Seiten erfasst sind |
| Halten auf Zeit | „Start“ antippen oder sagen, der Timer läuft (Countdown zur Zielzeit oder Stoppuhr), „Stopp“ beendet den Satz |
| Intervall | „Start“ startet den Intervall-Timer; er führt durch Arbeits- und Pausenphasen und kündigt jeden Wechsel mit Ton, Vibration und optional Ansage an. Runden werden automatisch gezählt, Intensität kann je Phase angepasst werden. Ein früheres Ende wird mit der Zahl der absolvierten Runden gespeichert. |
| Ausdauer | Timer starten oder Dauer eintragen, am Ende Distanz und optional Stufe, Steigung, Kalorien und Herzfrequenz vom Geräte-Display übernehmen |
| Gewicht und Strecke | Gewicht wählen, Strecke oder Zeit erfassen |

**Geräteeinstellungen:** Unter dem Übungsnamen stehen die gespeicherten Einstellungen für dieses Gym (z. B. „Sitz 4 · Polster 2“). „Einstellung ändern“ oder ein Sprachbefehl wie „Sitzhöhe fünf“ ändert sie.

**Wiederverwendung:** Alles, was man im Training an einer Übung einstellt (Erfassungsart, Intervalllängen, Rundenzahl, Zielzeit, Pause, Geräteeinstellungen), wird beim Abschluss gespeichert und beim nächsten Training automatisch wieder verwendet. Haben sich Zielwerte geändert, fragt die App beim Speichern einmal, ob sie auch in den Plan übernommen werden sollen.

### A5.1b Sprachbefehle

Im aktiven Training hört die App bei geöffneter App **von selbst zu**; einfach sprechen. Ein Mikrofonsymbol zeigt dauerhaft an, dass sie zuhört, ein Tippen darauf pausiert das Zuhören. Gespräche und Geräusche, die kein Befehl sind, verwirft die App schon auf dem Gerät. Liegt die App im Hintergrund oder ist der Bildschirm gesperrt, hört sie nicht zu. Außerhalb des Trainings (Chat, Erstgespräch) die Mikrofonfläche antippen und sprechen.

Mit Internet versteht die App auch frei formulierte Befehle, weil das Sprachmodell sie auswertet, z. B. „das waren nur sieben, nicht acht“ oder „die nächsten zwei Sätze mit fünf Kilo mehr“. Ohne Internet funktionieren die festen Grundbefehle aus der Tabelle; die App zeigt dann „Nur Grundbefehle“.

| Was man sagt (Beispiele) | Was passiert |
|---|---|
| „Fertig“, „Satz fertig“, „Wie geplant“ | Satz mit den angezeigten Werten speichern |
| „Acht Wiederholungen mit achtzig Kilo“, „Acht mal achtzig“, „Satz fertig, 80 Kilo, 8“ | Satz mit diesen Werten speichern |
| „Zehn Wiederholungen“, „Zweiundachtzig fünf“, „Plus zweieinhalb“ | Nur diesen Wert ändern |
| „Gleich wie letztes Mal“ | Werte vom letzten Training übernehmen |
| „Pause überspringen“, „Dreißig Sekunden mehr“ | Pause beenden oder verlängern |
| „Nächste Übung“, „Zurück“ | Übung wechseln |
| „Übung überspringen, Gerät belegt“ bzw. „… defekt“ | Übung überspringen; „defekt“ wird zum Gerät gemeldet |
| „Ersatz vorschlagen“ | Ausführbare Ersatzübung anzeigen |
| „Noch ein Satz“ | Satz hinzufügen |
| „Rückgängig“, „Letzten Satz korrigieren auf sieben“ | Letzte Erfassung zurücknehmen oder ändern |
| „Wie viele Sätze noch?“, „Was kommt als Nächstes?“, „Was hatte ich letztes Mal?“ | Antwort als Anzeige und Ansage |
| „Start“, „Stopp“, „Runde fertig“ | Timer bei Halten auf Zeit, Intervall und Ausdauer steuern |
| „Links zwölf“, „Rechts zehn“ | Werte je Seite bei einseitigen Übungen |
| „Distanz fünfhundert Meter“, „Stufe acht“ | Ausdauer- und Intervallwerte setzen |
| „Sitzhöhe fünf“ | Geräteeinstellung speichern |
| „Training beenden“ | Fragt zur Sicherheit nach |

Jeder Befehl wird groß angezeigt, mit Ton oder Ansage und Vibration bestätigt; „Rückgängig“ bleibt einige Sekunden verfügbar. Klingt ein Wert unplausibel, fragt die App nach („80 Kilo?“). Die Spracherkennung läuft direkt auf dem Gerät (kleines Whisper-Modell). Beim ersten Einschalten fragt die App, ob das Modell geladen werden soll (Größe wird angezeigt, auf Wunsch nur im WLAN). Danach funktionieren Sprachbefehle auch ohne Internet. Aufnahmen verlassen das Gerät nicht und werden nicht gespeichert. Unter „Einstellungen“ → „Sprache“ lässt sich das Modell löschen oder neu laden. Ist ein Gerät zu schwach, zeigt die App das an, und alles bleibt per Tippen bedienbar. Die Befehlsübersicht ist im Training über das Fragezeichen neben dem Mikrofon erreichbar.

### A5.2 Beenden oder abbrechen

- **„Beenden"** zeigt eine Zusammenfassung (Sätze, Dauer). „Training speichern" legt die Einheit in der Historie ab, es erscheint eine Benachrichtigung, und die Detailansicht öffnet sich. „Weitertrainieren" kehrt zurück.
- **„Training abbrechen"** warnt, dass alle Fortschritte verloren gehen. Nach „Ja, abbrechen" wird nichts gespeichert.

### A5.3 Ohne Internet

Die ganze App funktioniert auch ohne Internet, nicht nur das Training: Pläne anlegen und bearbeiten, Historie und Statistik ansehen, Ernährung eintragen, Gyms und Geräte pflegen, Einstellungen und Fitnessprofil ändern, sogar einen Teilen-Link erzeugen (er funktioniert für andere, sobald das Gerät wieder online war). Ein kleiner Zähler oben zeigt, wie viele Änderungen noch übertragen werden. Ohne Internet nicht verfügbar sind nur der KI-Trainer (Chat, Erstgespräch, Planvorschläge), Anmelden, Konto löschen und das Übernehmen eines fremden geteilten Plans. Wurde dieselbe Sache auf zwei Geräten unterschiedlich geändert, zeigt die App beide Fassungen und man wählt.

### A5.3a Training ohne Internet

Das Training funktioniert vollständig ohne Verbindung. Jeder Satz wird sofort auf dem Gerät gesichert. Ein kleines Symbol zeigt an, wie viele Änderungen noch nicht übertragen sind. Sobald wieder Empfang besteht, überträgt die App alles automatisch. Auch das Beenden eines Trainings funktioniert offline. Die App darf dabei geschlossen werden; die Daten bleiben erhalten und werden beim nächsten Öffnen übertragen.

### A5.4 Gerät wechseln

Wurde der letzte Stand übertragen, kann ein laufendes Training auf einem anderen angemeldeten Gerät über die Karte „Aktives Training" fortgesetzt werden.

## A6. Trainingshistorie

- Liste aller Einheiten, nach Monaten gruppiert, mit Datum, Planname, Dauer, Volumen und Satzanzahl.
- Antippen zeigt alle Übungen mit jedem protokollierten Satz, Volumen und bestem Set.
- Über das Menü lässt sich eine Einheit korrigieren (z. B. falsches Gewicht) oder löschen.
- **Fortschritt:** In der Übungsansicht zeigt ein Verlauf das beste Gewicht und das Volumen über die Zeit.

## A6a. Trainingstage und Wochenplan

- Unter „Mein Programm“ → „Woche“ steht der Wochenplan: welcher Trainingstag an welchem Wochentag geplant ist, was erledigt, verschoben oder ausgelassen wurde, und Trainings außerhalb des Plans.
- **Verschieben:** Einen Tag gedrückt halten oder über das Menü „Verschieben“ wählen und den neuen Tag antippen. „Tauschen“ tauscht zwei Tage. „Auslassen“ markiert einen Tag als ausgelassen. Beim Verschieben fragt die App, ob das nur für diese Woche oder dauerhaft gelten soll.
- **Einfach trainieren:** Man muss nichts verschieben. Das Dashboard schlägt immer den nächsten fälligen Trainingstag vor. Wer am Montag nicht konnte, bekommt am Dienstag den Montagstag vorgeschlagen. Zählt ist, ob die geplante Anzahl Trainings in der Woche erreicht wird.
- Erinnerungen kommen an geplanten Tagen und nennen den Trainingstag („Heute: Tag B Pull“).

## A6b. Ergebnis nach dem Training

Nach „Training speichern“ zeigt die Zusammenfassung:

| Bereich | Inhalt |
|---|---|
| Zeit | Gesamtdauer, aktive Zeit, Pausenzeit, Dauer je Übung |
| Leistung | Sätze, Volumen (Kraft), Arbeitszeit und Distanz (Intervall, Ausdauer) |
| Planerfüllung | Prozent der geplanten Sätze bzw. Runden, übersprungene und ersetzte Übungen |
| Bestleistungen | Neue Bestwerte, hervorgehoben |
| Vergleich | Je Übung mehr, gleich oder weniger als beim letzten Mal an diesem Trainingstag |
| Bewertung | Optional: Gefühl von 1 bis 5 und Notiz |

Wurde vergessen, das Training zu beenden, schlägt die App als Ende den Zeitpunkt der letzten Eingabe vor.

## A6c. Statistik

Erreichbar über das Dashboard („Statistik“) oder die Navigation. Oben den Zeitraum wählen (4 Wochen, 3 Monate, 6 Monate, 1 Jahr, gesamt).

| Abschnitt | Was man sieht |
|---|---|
| Kennzahlen | Trainings, Trainingszeit, Ø-Dauer, Trainingstreue, längste Streak, neue Bestleistungen, jeweils mit Veränderung zum vorherigen Zeitraum |
| Häufigkeit | Trainings je Woche als Balken, die geplante Anzahl als Linie |
| Trainingszeit | Zeit je Woche, aufgeteilt in Kraft, Intervall und Ausdauer |
| Volumen | Volumen je Woche, gesamt oder je Muskelgruppe |
| Muskelgruppen | Sätze je Muskelgruppe als Rangliste, vernachlässigte Gruppen markiert |
| Fortschritt je Übung | Übung wählen; Verlauf der passenden Kennzahl mit markierten Bestleistungen und Programmwechseln |
| Kalender | Trainingstage des Jahres bzw. Monats, abgestuft nach Trainingszeit |
| Planerfüllung | Verlauf je Woche |
| Körperdaten | Körpergewicht und Körperfett (nur mit Einwilligung) |
| Bestleistungen | Liste aller Bestwerte mit Datum |

Jedes Diagramm antippen zeigt die genauen Werte; „Als Tabelle“ zeigt dieselben Daten als Tabelle. Offline erscheint der zuletzt geladene Stand. Im KI-Trainer-Chat kann man nach der Statistik fragen, z. B. „Wie hat sich mein Bankdrücken entwickelt?“.

## A7. Übungsbibliothek

- Erreichbar über Einstellungen → „Übungen" oder bei der Übungsauswahl im Plan.
- Suche nach Namen, Filter nach Muskelgruppe, Equipment und Schwierigkeit.
- Die Bibliothek startet mit einem geprüften Grundbestand und wächst durch Mitglieder und den Trainer. Jede Übung zeigt ihre Herkunft: „geprüft“, „von Mitgliedern, ungeprüft“ oder „vom Trainer ergänzt, ungeprüft“ (mit Quellenlinks).
- **Geprüfte Übungen** werden vom Betreiber gepflegt und können nicht verändert werden. „Als eigene Variante kopieren" legt eine bearbeitbare Kopie an.
- **Neue Übung:** Name, Kategorie, Equipment, Muskelgruppen, Tags (kommagetrennt) und Beschreibung eingeben. „Beschreibung generieren" lässt den KI-Trainer einen Vorschlag schreiben (nur online und bei aktiviertem Trainer).
- **Für alle vorschlagen:** Eine eigene Übung lässt sich über das Menü für alle freigeben. Sie ist dann sofort für alle auffindbar und als „ungeprüft“ gekennzeichnet, bis der Betreiber sie geprüft hat.
- **Übung nicht gefunden?** In der Suche „Trainer fragen“ wählen oder im Chat danach fragen. Der Trainer sucht im Web. Findet er verlässliche Angaben, zeigt er eine Vorschau mit Beschreibung, Muskelgruppen und Quellenlinks; mit „Übernehmen“ wird die Übung angelegt und ist sofort nutzbar. Findet er nichts Verlässliches, sagt er das und bietet an, die Übung von Hand anzulegen. Die Suche braucht Internet; gesendet wird nur der Name der Übung.
- **Löschen:** Nur eigene Übungen, die in keinem Plan verwendet werden. Andernfalls erscheint „Diese Übung wird in einem Plan verwendet."

## A8. Ernährung

- **Tagesansicht:** Verbleibende Kalorien, Fortschritt bei Protein, Kohlenhydraten und Fett, Wasserstand.
- **Eintrag hinzufügen:** Bezeichnung (z. B. „Hähnchenbrust"), Kalorien, Protein, Kohlenhydrate, Fett und Mahlzeit (Frühstück, Mittagessen, Abendessen, Snack) eingeben und speichern. Funktioniert auch offline.
- **Tages-Timeline:** Einträge nach Mahlzeiten. Antippen zum Bearbeiten, Wischen oder Menü zum Löschen.
- **Wasser:** Schnelltasten fügen feste Mengen hinzu.
- **Ziele anpassen:** Kalorien, Makronährstoffe und Wasser als Tagesziele festlegen.
- **Verlauf:** Zwischen Tagen wechseln und vergangene Tage einsehen.

## A9. KI-Trainer

### A9.1 Nutzung

- Über die mittlere Schaltfläche der Navigation den Chat öffnen.
- Frei schreiben oder eine **Schnellaktion** wählen: „Plan analysieren", „Trainingstipp", „Regeneration", „Neuer Plan".
- Das Mikrofonsymbol startet die Spracheingabe (wenn der Browser es unterstützt).
- Die Antwort erscheint fortlaufend. Ausgeführte Aktionen erscheinen als Chips, z. B. „Trainingsplan erstellt", „Trainingsverlauf gelesen", „Übung hinzugefügt", jeweils mit Erfolg oder Fehler.

### A9.2 Was der Trainer kann

- Fragen zu Technik, Trainingshäufigkeit, Satz- und Wiederholungszahlen, Regeneration, Ernährung und Motivation beantworten.
- Trainingspläne erstellen und speichern, z. B. „Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln" oder „Mach mir einen Ganzkörperplan für Anfänger zu Hause". Für „Push/Pull/Beine" entstehen drei Pläne.
- Die eigene Historie analysieren und Feedback geben.
- Einem vorhandenen Plan eine Übung hinzufügen.
- Unbekannte Übungen im Web recherchieren und nach Bestätigung zur Bibliothek hinzufügen (siehe A7).
- Die Ernährung der letzten Tage zusammenfassen.

Der Trainer stellt keine medizinischen Diagnosen und erfindet keine Daten. Er verwendet nur Übungen aus der Bibliothek; fehlt eine gewünschte Übung, recherchiert er sie und legt sie erst nach Bestätigung an.

### A9.3 Hintergrundverarbeitung

Die Antwort entsteht auf dem Server. Man kann den Chat verlassen oder die App schließen. Ist die Antwort fertig, erscheint in der App ein Hinweis „KI hat geantwortet" bzw. eine Push-Benachrichtigung. Der Verlauf ist auf allen Geräten sichtbar. „Chat leeren" löscht die Konversation.

### A9.4 Grenzen

- Ohne Internet ist der Chat gesperrt.
- Es läuft immer nur eine Anfrage gleichzeitig. Bei hoher Auslastung zeigt die App eine Warteposition.
- Ein Tageskontingent begrenzt die Anzahl Anfragen. Ist es erschöpft, leuchtet die Schaltfläche gelb und ein Hinweis nennt den Zeitpunkt der Rücksetzung.
- In den Einstellungen lässt sich der Trainer abschalten. Dann werden keine Daten an das Sprachmodell gegeben.

## A9a. Gym, Fitnessprofil und persönliches Trainingsprogramm

### A9a.1 Gym wählen

1. Einstellungen → „Mein Gym“ öffnen.
2. Nach Name, Anbieter oder Ort suchen und entweder ein **festes Gym** hinterlegen oder einen **Anbieter** (z. B. eine Kette, wenn man in mehreren ihrer Standorte trainiert). Weitere Gyms lassen sich als Favoriten ergänzen.
3. Gibt es das Gym noch nicht, „Gym anlegen“ wählen (siehe A9a.1a).
4. Optional „Gym automatisch erkennen“ einschalten. Die App fragt dann nach der Standortfreigabe.

### A9a.1b Aktuelles Gym beim Öffnen der App

- **Mit automatischer Erkennung:** Beim Öffnen bestimmt die App den Standort und setzt das Gym, in dem man sich befindet. Ist es das feste Gym oder ein Standort des hinterlegten Anbieters, geschieht das ohne Rückfrage. Bei mehreren Gyms in der Nähe erscheint eine kurze Auswahl. Ist kein bekanntes Gym in der Nähe, bleibt das feste Gym gesetzt, und die App bietet „Gym hier anlegen“ an, mit vorbelegter Adresse. Der Standort wird nicht gespeichert, nur das erkannte Gym. Die Erkennung lässt sich in den Einstellungen jederzeit abschalten.
- **Ohne automatische Erkennung:** Oben auf dem Dashboard steht das aktuelle Gym (vorausgewählt: festes Gym bzw. zuletzt genutzter Standort des Anbieters). Antippen öffnet die Auswahl.
- **Ohne Gym:** In der Auswahl „Ohne Gym trainieren“ wählen. Pläne lassen sich dann normal trainieren, aber Gymprint kann nicht prüfen, ob alle Übungen ausführbar sind.

### A9a.1c Gym-Seite

1. Die Gym-Seite zeigt alle Geräte nach Bereichen, mit Gewichtsbereich, Status, Herkunft der Daten („Herstellerdaten“ oder „von Mitgliedern erfasst“) und dem Zeitpunkt der letzten Bestätigung. Angaben, die länger als 90 Tage nicht bestätigt wurden, sind als „ungeprüft“ markiert. Ein zweiter Reiter listet die dort ausführbaren Übungen.

In der Übungsauswahl und in der Bibliothek zeigt der Filter „In meinem Gym ausführbar“ nur passende Übungen.

### A9a.1a Gym und Geräte aktuell halten

Gyms und ihre Geräte werden von allen Mitgliedern gemeinsam gepflegt. Jede Änderung hilft allen, die in diesem Gym trainieren.

**Neues Gym einrichten**

**Im MVP (erste Fassung): alles selbst erfassen.** Es gibt noch keinen Herstellerkatalog und keine Vorlagen. Die Schritte 2 und 3 unten gelten erst ab Ausbaustufe 2. Bis dahin läuft das Einrichten so:

1. „Gym hinzufügen“, Name und Ort eingeben, Dubletten prüfen.
2. Gibt es schon ein ähnlich ausgestattetes Gym (z. B. derselben Kette), „Als Kopie starten“ wählen und nur noch abhaken.
3. Sonst über „Gerät hinzufügen“ jedes Gerät eintragen. Die Suche zeigt Geräte, die andere Mitglieder schon erfasst haben; ein Treffer wird mit allen Angaben übernommen.
4. Gibt es keinen Treffer, „Neues Gerät erfassen“: Bezeichnung, Art, bei Bedarf Gewichtsbereich und Schrittweite, optional Hersteller und Modell als Text, und die **Übungen, die an dem Gerät möglich sind**, aus der Bibliothek auswählen. Diese Angaben macht man nur beim ersten Mal; danach findet jedes Mitglied das Gerät in der Suche.
5. „Fertig“. Geräte ohne zugeordnete Übungen tragen den Hinweis „Übungen fehlen“ und können später ergänzt werden.

**Ab Ausbaustufe 2:**

1. Auf „Gym hinzufügen“ tippen und Name und Ort eingeben. Die App zeigt, falls vorhanden, ähnliche Gyms; gibt es das Gym schon, einfach dieses wählen.
2. **Hersteller zuweisen:** Die Hersteller auswählen, deren Geräte im Gym stehen (meist steht der Name gut sichtbar auf den Geräten). Mehrere sind möglich. Wer die Hersteller nicht kennt, überspringt den Schritt.
3. **Bestücken:** Mit zugewiesenen Herstellern erscheint deren Gerätekatalog nach Bereichen (z. B. Kraftstationen, Kabelzug, Freihantel). Die vorhandenen Modelle antippen und die Anzahl anpassen. Gewichtsbereich und Übungen werden automatisch übernommen. Ohne Hersteller eine Vorlage wählen („Typisches Fitnessstudio“, „Kleines Studio“, „Homegym“, „Leer“ oder „Kopie von …“) und die Gerätetypen abhaken.
4. Geräte ohne Hersteller (z. B. Hantelbank, Kurzhanteln) und Geräte anderer Hersteller über „Gerät hinzufügen“ ergänzen. Hersteller lassen sich später auf der Gym-Seite unter „Hersteller“ ergänzen oder entfernen.
5. „Fertig“. Das Gym steht sofort allen zur Verfügung.

### A9a.1a Homegym

Für das Training zu Hause „Homegym anlegen“ wählen. Ein Homegym ist nur für die eigene Nutzung gedacht: Es erscheint nicht in der Suche, braucht keine Adresse, und Änderungen gelten sofort. Die Vorlage „Homegym“ oder zugewiesene Hersteller helfen beim Bestücken.

**Homegym teilen:** Auf der Seite des Homegyms „Teilen“ wählen, festlegen, ob andere nur ansehen oder mitpflegen dürfen, und den Link verschicken. Wer den Link angemeldet öffnet, sieht den Gerätebestand und kann mit „Mitnutzen“ beitreten. Das Homegym steht dann bei den eigenen Gyms und kann als festes Gym und für das Programm verwendet werden. Der Eigentümer sieht nur, wie viele Personen mitnutzen, keine Namen. Er kann den Link widerrufen und mit „Zugriff für alle beenden“ das Teilen ganz aufheben. Mitnutzende können das Homegym jederzeit bei sich entfernen.

**Gerät hinzufügen oder ändern**

- „Gerät hinzufügen“ und lostippen: Die Suche schlägt Gerätetypen und Herstellermodelle vor (z. B. „Beinpresse“ oder Hersteller und Modellname). Auswahl antippen, Anzahl prüfen, speichern.
- Ist das Modell nicht bekannt, Hersteller und Modell frei eintragen. Der Eintrag wird anderen Gyms vorgeschlagen.
- Weichen die Werte im Gym ab (z. B. Kurzhanteln nur bis 30 kg statt laut Hersteller 50 kg), einfach den Wert ändern. Er bleibt dann auch bei Aktualisierungen der Herstellerdaten erhalten.
- Unter „Übungen an diesem Gerät“ lassen sich für dieses Gym Übungen ergänzen oder ausschließen.

**Nebenbei im Training**

- Ist ein Gerät belegt, defekt oder nicht vorhanden, beim Überspringen der Übung den Grund antippen. „Defekt“ und „nicht vorhanden“ werden automatisch als Hinweis zum Gerät gespeichert, auch offline.
- Nach dem Training fragt die App manchmal zu einem Gerät „Stimmt das noch?“. Ein Tippen auf „Ja“, „Defekt“ oder „Nicht mehr da“ genügt. Die Frage lässt sich in den Einstellungen abschalten.
- Erfolgreich absolvierte Übungen bestätigen die verwendeten Geräte automatisch.

**Wann wirkt eine Meldung?**

Meldet man ein Gerät als defekt oder nicht mehr da, gilt das für einen selbst sofort (der eigene Plan berücksichtigt es). Für alle anderen gilt es, sobald eine zweite Person es bestätigt oder 48 Stunden niemand widerspricht. „Wieder verfügbar“ gilt sofort für alle.

**Verlauf und Rückgängig**

Unter „Verlauf“ auf der Gym-Seite stehen alle Änderungen mit Datum, ohne Namen. Jede Änderung kann mit „Rückgängig“ zurückgenommen werden. Falsche oder mutwillige Einträge lassen sich über „Melden“ an die Administratoren geben.

### A9a.2 Fitnessprofil

Einstellungen → „Fitnessprofil“. Hier stehen alle Angaben, auch die aus dem Erstgespräch. Angaben aus dem Gespräch tragen den Hinweis „aus dem Erstgespräch“ mit Datum; ein Antippen zeigt auf Wunsch den Satz, aus dem sie stammen. Jede Angabe lässt sich hier ändern oder löschen; der geänderte Wert gilt ab sofort. Alle Angaben sind freiwillig:

| Abschnitt | Inhalt |
|---|---|
| Ziel | Hauptziel und optional Nebenziel (Kraft, Muskelaufbau, Fettabbau, Ausdauer, allgemeine Fitness, Beweglichkeit) |
| Erfahrung | Stufe und Trainingsjahre |
| Verfügbarkeit | Tage pro Woche, bevorzugte Wochentage, Dauer je Einheit |
| Körperdaten | Geburtsjahr, Größe, Körpergewicht mit Verlauf, optional Körperfett, optional Geschlecht |
| Leistungswerte | bekannte Bestwerte, ergänzt aus der eigenen Historie |
| Einschränkungen | betroffene Körperbereiche, zu meidende Bewegungen, Freitext |
| Vorlieben | Lieblingsübungen, ungeliebte und ausgeschlossene Übungen |
| Notizen zum Training | Aussagen aus dem Gespräch, die in kein Feld passen, aber für die Planung zählen (z. B. „Hindernislauf im Mai“). Änderbar und löschbar. |

Für Körperdaten und Einschränkungen fragt Gymprint eine **eigene Einwilligung** ab. Ohne sie nutzt der Agent diese Angaben nicht. Die Einwilligung lässt sich im Profil jederzeit widerrufen. Gymprint stellt keine Diagnosen; bei Beschwerden ist ärztlicher Rat einzuholen.

### A9a.3 Programm anfordern

1. Auf dem Dashboard oder unter „Mein Programm" auf „Programm erstellen lassen" tippen (alternativ im KI-Trainer-Chat danach fragen).
2. Gym für das Programm bestätigen.
3. Der Agent arbeitet im Hintergrund. Nach Fertigstellung kommen ein Hinweis in der App und, falls aktiviert, eine Push-Benachrichtigung.
4. Der Vorschlag öffnet sich mit der **Erklärung** (Aufbau der Woche, Gründe für Split, Sätze, Wiederholungen und Progression, berücksichtigte Angaben, fehlende Angaben, die helfen würden) und den Trainingstagen mit allen Übungen.
5. „Annehmen" übernimmt das Programm. Die Trainingstage erscheinen unter „Pläne" mit der Kennzeichnung „KI Programm". „Ablehnen" verwirft den Vorschlag.

### A9a.4 Aktualisierung einstellen

Unter „Mein Programm“ → „Aktualisierung“ festlegen, ob der Agent das Programm automatisch überarbeiten darf (ein oder aus).

- **Automatisch nach Leistung:** Ist die Aktualisierung eingeschaltet, schlägt der Agent dann etwas vor, wenn die Trainingsdaten es nahelegen: wenn mehrere Übungen stagnieren, wenn man die Zielwerte mehrfach deutlich übertrifft, wenn Übungen oft übersprungen werden oder die Trainingstreue sinkt. Geprüft wird jede Nacht: Der Agent entscheidet von Fall zu Fall, ob ein Vorschlag sinnvoll ist. Einen festen Abstand gibt es nicht; solange ein Vorschlag offen ist, kommt kein weiterer. Der Vorschlag nennt den Anlass.
- **Selbst auslösen:** „Jetzt aktualisieren“ fordert sofort einen Vorschlag an, bis zu 10-mal pro Tag. Die Schaltfläche zeigt, wie viele Anfragen heute noch möglich sind. Dafür ist eine Internetverbindung nötig.
- Ist die Aktualisierung aus, entstehen keine Vorschläge von selbst; „Jetzt aktualisieren“ bleibt möglich.

Ein Vorschlag entsteht außerdem, wenn sich Ziel, Trainingstage, Einschränkungen oder das feste Gym ändern oder ein Gerät im Gym ausfällt, das im Programm vorkommt.

### A9a.5 Einen Aktualisierungsvorschlag prüfen

Der Vorschlag zeigt:

- **Art:** „Intensität angepasst“ (gleiche Übungen, nur mehr oder weniger Belastung, z. B. +2,5 kg oder eine Runde weniger) oder „Programm überarbeitet“ (mit ausgetauschten Übungen).
- **Zusammenfassung:** was sich ändert und warum, in wenigen Sätzen.
- **Vergleich je Trainingstag:** bisherige und neue Fassung nebeneinander bzw. untereinander. Jede Übung ist gekennzeichnet als unverändert, angepasst (Sätze, Wiederholungen, Gewicht), ersetzt, neu oder entfernt.
- **Begründung je Änderung:** Bei jedem Austausch stehen die alte und die neue Übung, der Grund (z. B. „Stagnation", „Gerät nicht verfügbar", „neue Einschränkung", „Abwechslung", „häufig übersprungen", „Zieländerung", „dein Wunsch") und eine Erklärung mit konkreten Zahlen, etwa „Bankdrücken stagniert seit vier Einheiten bei 80 kg × 6. Kurzhantel-Schrägbankdrücken trainiert dieselben Muskeln mit neuem Reiz."
- **Gültigkeit:** bis wann der Vorschlag angenommen werden kann (Standard 14 Tage).

Entscheidungsmöglichkeiten:

| Aktion | Wirkung |
|---|---|
| Alles annehmen | Neue Programmversion gilt ab dem nächsten Training |
| Einzelne Änderungen ablehnen | Bei jeder Änderung „Behalten" wählen; der Rest wird angenommen, abgelehnte Übungen bleiben wie bisher |
| Ablehnen | Bisheriges Programm bleibt; optional einen Grund angeben |
| Rückfrage | Wunsch an den Agenten schreiben (z. B. „Bitte keine Beinpresse"); es entsteht ein überarbeiteter Vorschlag |
| Nichts tun | Nach Ablauf der Gültigkeit verfällt der Vorschlag, das bisherige Programm bleibt aktiv |

**Ohne Zustimmung ändert sich nichts.** Ein laufendes Training wird durch eine Annahme nicht verändert.

Lehnt man Vorschläge häufig ab, schlägt der Agent künftig weniger Änderungen vor und die App macht künftig seltener Vorschläge. Abgelehnte Austausche schlägt er nicht erneut vor, solange sich nichts Wesentliches geändert hat.

### A9a.6 Versionsverlauf

„Mein Programm" → „Verlauf" listet alle angenommenen Versionen mit Datum, Erklärung und Änderungen. „Zu dieser Version zurückkehren" stellt eine frühere Fassung wieder her. Manuelle Änderungen an den Plänen bleiben erhalten und werden vom Agenten respektiert.

## A9b. Kontrahenten

Der Kontrahenten-Modus hilft, am Ball zu bleiben: Man verbindet sich mit Menschen, die man persönlich kennt, und erfährt, wenn sie ein Training starten oder eine neue Bestleistung schaffen. Umgekehrt erfahren sie es von einem selbst. Der Modus ist freiwillig und standardmäßig aus.

### A9b.1 Einschalten

1. Einstellungen → „Kontrahenten“ → „Kontrahenten-Modus einschalten“.
2. Die Erklärung lesen. Sie nennt genau, was Kontrahenten erfahren: den eigenen Namen (Anzeigename aus dem Konto), Trainingsstart mit Bezeichnung des Trainingstags und Anzahl Übungen, neue Bestleistungen mit Übung und Wert, eigene Reaktionen und die Form der Reaktionen an einen selbst (neutral, weiblich oder männlich laut Fitnessprofil). Nicht geteilt werden E-Mail, Gym, Standort, Körperdaten, Ernährung, Pläne und vollständige Trainings.
3. Kontrahenten sehen den **echten Namen**, denn man kennt sich persönlich. Ändern lässt er sich nur im Konto.
4. Festlegen, ob bei Bestleistungen der Wert mitgeteilt wird (Standard: ja).
5. Reaktionen an einen selbst kommen in der Form, die zum Geschlecht im Fitnessprofil passt. Ist dort nichts oder „keine Angabe“ eingetragen, sind sie neutral. Die Einwilligung in den Modus deckt das ab, eine weitere Zustimmung gibt es nicht.
6. Zustimmen. Damit Mitteilungen ankommen, müssen Benachrichtigungen erlaubt sein (siehe A10); auf dem iPhone muss Gymprint dazu auf dem Home-Bildschirm installiert sein.

### A9b.2 Einen Kontrahenten hinzufügen

Verbinden geht nur, wenn man sich gegenübersteht, und nur mit Internetverbindung.

1. Beide öffnen „Kontrahenten“ (Karte auf dem Dashboard oder Einstellungen) → „Kontrahent hinzufügen“. Wer den Modus noch nicht eingeschaltet hat, wird zuerst durch A9b.1 geführt. **QR-Code und Scanner erscheinen erst nach der Einwilligung.**
2. Eine Person tippt „Meinen Code zeigen“. Es erscheint ein QR-Code mit einem sechsstelligen Zahlencode darunter. Der QR-Code wechselt alle 10 Sekunden; der Zahlencode gilt 60 Sekunden und nur einmal (Klärung #23 Punkt 1, E-73). Verlässt man den Bildschirm oder wechselt die App, verschwindet der Code. Den Bildschirm von Hand möglichst hell stellen; eine Web-App kann die Helligkeit nicht selbst steuern (docs/04 §5.22).
3. Die andere Person tippt „Code scannen“, erlaubt einmalig die Kamera und hält das Telefon auf den QR-Code. Geht die Kamera nicht, tippt sie stattdessen den Zahlencode ein.
4. Beide sehen den Namen des anderen und tippen innerhalb von 2 Minuten „Verbinden“. Erst dann besteht die Verbindung. Tippt eine Seite „Abbrechen“, entsteht nichts.
5. Ein Screenshot des Codes hilft niemandem: Er ist nach wenigen Sekunden ungültig, und die zeigende Person müsste das Verbinden mit einer fremden Person ausdrücklich bestätigen.

Höchstens 100 Kontrahenten sind möglich. Eine Verbindung gilt immer in beide Richtungen.

### A9b.3 Mitteilungen erhalten

- **Trainingsstart:** „Alex hat ein Training gestartet: Tag B Pull · 6 Übungen“. Jeder Start wird mitgeteilt; ein einzelnes Training lässt sich nicht ausnehmen.
- **Neue Bestleistung:** „Alex: neue Bestleistung im Bankdrücken, 85 kg × 5“. Mehrere Bestleistungen kurz hintereinander kommen gebündelt, höchstens drei Mitteilungen je Training.
- Als Bestleistung zählen bestes Gewicht, geschätztes Maximum, meiste Wiederholungen, längste Haltezeit, größte Distanz bzw. bestes Tempo und meiste Runden, sobald eine Übung mindestens in zwei Trainings ausgeführt wurde. Körpergewicht und Körperfett lösen nie etwas aus, ebenso wenig nachgetragene, importierte oder korrigierte Trainings.
- **Ohne Internet:** Ein offline gestartetes Training wird nachgemeldet. Kommt die Meldung mehr als 15 Minuten nach dem Start an, sehen Kontrahenten sie nur in der Übersicht. Bestleistungen werden bis 24 Stunden später noch als Benachrichtigung gemeldet.

### A9b.4 Reagieren

1. In der Benachrichtigung eine der angebotenen Reaktionen antippen oder die Benachrichtigung öffnen und im Reaktionsblatt wählen. Auf Geräten ohne Schaltflächen in Benachrichtigungen (z. B. iPhone) öffnet das Antippen direkt das Reaktionsblatt.
2. Das Blatt zeigt genau den Text, der beim anderen ankommt, bereits in der passenden Form (neutral, weiblich oder männlich, je nach Angabe im Fitnessprofil des Empfängers).
3. Je Mitteilung ist eine Reaktion möglich; sie lässt sich ändern oder zurücknehmen. Auf eine Reaktion kann man nicht erneut reagieren. Freie Texte gibt es bewusst nicht.
4. Ohne Internet wird die Reaktion gespeichert und nachgesendet.

### A9b.5 Übersicht, Ruhezeiten und Stummschalten

- „Kontrahenten“ zeigt alle Kontrahenten mit letzter Mitteilung und darunter den Verlauf der letzten 90 Tage. Ein Ring um einen Kontrahenten bedeutet, dass er in der letzten Stunde ein Training gestartet hat. Wann ein Training endet, erfährt niemand. Auch verpasste Benachrichtigungen stehen dort.
- **Ruhezeiten** (z. B. 22 bis 7 Uhr): In dieser Zeit kommt keine Benachrichtigung; die Mitteilungen stehen in der Übersicht.
- **Stummschalten** eines Kontrahenten: keine Benachrichtigungen mehr von ihm, der Verlauf bleibt.
- **Details verbergen:** Die Benachrichtigung zeigt nur „Neues von einem Kontrahenten“; Inhalte erst in der App. Empfohlen, wenn der Sperrbildschirm für andere sichtbar ist.
- **Pausieren:** Modus ausschalten. Es geht nichts mehr hinaus und nichts herein; Kontrahenten sehen „pausiert“. Was in der Pause geschieht, wird nicht nachgereicht. Beim Einschalten gelten die Verbindungen wieder.
- **Einwilligung widerrufen** (Einstellungen → „Kontrahenten“ → „Einwilligung widerrufen“): beendet alle Verbindungen und entfernt die eigenen Mitteilungen und Reaktionen auch bei den Kontrahenten. Wer nur eine Pause möchte, schaltet den Modus aus.

### A9b.6 Verbindung beenden, blockieren, melden

- Kontrahent öffnen → „Verbindung beenden“. Der andere wird nicht benachrichtigt; der gemeinsame Verlauf verschwindet bei beiden.
- „Blockieren“ beendet die Verbindung und verhindert ein erneutes Verbinden. Blockierte Personen stehen unter Einstellungen → „Kontrahenten“ und lassen sich dort freigeben.
- „Melden“ meldet Missbrauch an die Administratoren. Die gemeldete Person erfährt nicht, wer gemeldet hat.
- Beim Löschen des Kontos enden alle Verbindungen, und die eigenen Mitteilungen verschwinden auch bei den Kontrahenten.

Der KI-Trainer erhält keine Daten aus dem Kontrahenten-Modus.

### A9b.7 Nachweis: Wer sieht was

Die Tabelle ist der Nachweis nach TNFA-15 und NFA-14 (#122). Sie entspricht Zeile für Zeile `src/test/resources/rival-access-matrix.csv`; der Integrationstest `RivalAccessMatrixIT` prüft jede Zelle gegen alle Antworten, die die Rolle abrufen kann, und `RivalAccessMatrixDocTest`, dass diese Tabelle mit der Datei übereinstimmt. Die Daten gehören der Person „selbst“.

| Datum | selbst | Kontrahent | stummgeschaltet | pausiert | beendet | blockiert | dritte Person | Administrator | Modul `ai` |
|---|---|---|---|---|---|---|---|---|---|
| Name | ja | ja | ja | ja | nein | nein | nein | nein | nein |
| Startmitteilung | ja | ja | ja | nein | nein | nein | nein | nein | nein |
| Bestleistung mit Wert | ja | ja | ja | nein | nein | nein | nein | nein | nein |
| Bestleistung ohne Wert | ja | ja | ja | nein | nein | nein | nein | nein | nein |
| Reaktion | ja | ja | ja | ja | nein | nein | nein | nein | nein |
| Zustand pausiert | ja | ja | ja | ja | nein | nein | nein | nein | nein |
| Geschlecht | ja | nein | nein | nein | nein | nein | nein | nein | nein |

Rollen: **Kontrahent** ist verbunden und aktiv; **stummgeschaltet** hat die Person stummgeschaltet (keine Benachrichtigung, Verlauf bleibt); **pausiert** hat den eigenen Modus vor den Mitteilungen ausgeschaltet (nichts wird nachgereicht, Name und frühere Reaktionen bleiben sichtbar); **beendet** hat die Verbindung beendet; **blockiert** wurde von der Person blockiert; **dritte Person** hat den Modus eingeschaltet, ist aber nicht verbunden; **Administrator** sieht die Administration des Modus (Meldungen nur mit Nummern); **Modul `ai`** ist der KI-Trainer des verbundenen Kontrahenten (Ergebnisse seiner Werkzeuge). Zusätzlich prüft `AnonymizationIT`, dass auch der Trainer der Person selbst keine Kontrahenten-Daten im Prompt hat.

Zu den Zellen: „Bestleistung ohne Wert“ heißt, dass die Mitteilung sichtbar ist, der Wert aber bei keiner Rolle erscheint, wenn die Person Werte nicht teilt. Das Geschlecht verlässt den Server nie als Wert; Kontrahenten erhalten nur die fertigen Reaktionstexte in der passenden Form, die Person selbst sieht es in ihrem Fitnessprofil.

## A10. Erinnerungen und Benachrichtigungen

1. Einstellungen → „Erinnerungen". Beim ersten Mal „Benachrichtigungen aktivieren" und die Browser-Abfrage erlauben.
2. Uhrzeit wählen und Wochentage (Mo bis So) markieren.
3. Die Erinnerung kommt auch bei geschlossener App, in der eigenen Zeitzone, und nennt den vorgeschlagenen Plan. Antippen öffnet die Startseite mit dem Schnellstart. Wechselt das Gerät die Zeitzone (Reise), stellt Gymprint mit kurzem Hinweis um; von Hand lässt sich die Zeitzone unter „Erinnerungen“ ändern.
4. „Test senden" prüft die Zustellung.
5. Ist die Erlaubnis blockiert, zeigt die App, wo sie in den Browser- bzw. Systemeinstellungen freigegeben wird.
6. Unter „Einstellungen → Geräte" sind alle Geräte mit Benachrichtigungen aufgeführt und einzeln entfernbar; „Dieses Gerät" ist markiert. Dort stehen auch die Offline-Daten dieses Geräts (Größe, dauerhafter Speicher, Löschen).
7. Beim Abmelden wird das Abonnement dieses Geräts entfernt.

Nach jedem beendeten Training erscheint außerdem eine Benachrichtigung mit Planname, Dauer und Satzanzahl. Weitere Benachrichtigungen (neuer Planvorschlag, Vorschlag läuft bald ab, KI-Antwort fertig) lassen sich einzeln ein- und ausschalten. Mitteilungen von Kontrahenten haben eigene Einstellungen (Ruhezeiten, Stummschalten, Details verbergen, siehe A9b.5).

## A11. Einstellungen

| Einstellung | Wirkung |
|---|---|
| Gewichtseinheit | kg oder lbs für alle Anzeigen |
| Sprache | Deutsch oder Englisch |
| Design | Dunkel, Hell oder wie System |
| Vibration | Haptisches Feedback an oder aus (gilt pro Gerät) |
| Sprachbefehle | Ein oder aus, Zuhören im Training (Standard an, abschaltbar; dann Sprechtaste auch im Training), Ansagen (Pausenende, nächster Satz, Bestätigung), Sprache der Befehle (gilt pro Gerät) |
| Erfassung | Anstrengung und Notiz je Satz ein- oder ausblenden, Rückgängig-Dauer |
| KI-Trainer | An oder aus, Erklärung der Fähigkeiten und Statusfarben |
| Erinnerungen | siehe A10 |
| Mein Gym | Festes Gym oder Anbieter, Favoriten, eigene und mitgenutzte Homegyms (siehe A9a.1 und A9a.1a) |
| Gym automatisch erkennen | Standortbestimmung beim Öffnen an oder aus (gilt pro Gerät, siehe A9a.1b) |
| Gym-Fragen nach dem Training | Bestätigungsfragen zu Geräten ein oder aus (siehe A9a.1a) |
| Meine Mitwirkung | Anzahl gepflegter und bestätigter Geräte, nur für einen selbst sichtbar |
| Fitnessprofil | freiwillige Angaben und Einwilligung für Gesundheitsangaben (siehe A9a.2) |
| Kontrahenten | Modus ein oder aus, Werte bei Bestleistungen mitteilen, Ruhezeiten, Details in Benachrichtigungen verbergen, Liste der Kontrahenten und blockierten Personen, Einwilligung widerrufen (siehe A9b) |
| Programm-Aktualisierung | Automatisch nach Leistung ein oder aus; manuelle Anfragen bis 10 pro Tag (siehe A9a.4) |
| Übungen | Übungsbibliothek verwalten (siehe A7) |
| Daten exportieren | Lädt alle eigenen Daten als JSON-Datei herunter |
| Daten importieren | Gymprint- oder LOCALlift-Sicherung auswählen. Eine Vorschau zeigt, was übernommen wird. Mehrfaches Importieren erzeugt keine Duplikate. |
| Statistik | Anzahl Einheiten, Pläne und eigene Übungen |
| Geräte | Geräte mit Offline-Daten und Benachrichtigungen |
| Feedback & Probleme | Öffnet die GitHub-Issues-Seite. „Nicht mehr anzeigen" springt künftig direkt dorthin. |
| Datenschutzhinweise | Hinweise erneut lesen |
| Konto | Profil bei Keycloak bearbeiten (Name, Passwort, zweiter Faktor), Abmelden |
| Konto löschen | Löscht alle Daten und das Konto nach doppelter Bestätigung unwiderruflich |

### A11.1 Umzug von LOCALlift

1. In LOCALlift unter Einstellungen „Daten exportieren" wählen und die JSON-Datei speichern.
2. In Gymprint anmelden, Einstellungen → „Daten importieren" und die Datei wählen.
3. Die Vorschau prüfen und „Importieren" bestätigen. Übungen werden der Bibliothek zugeordnet, unbekannte als eigene Übungen angelegt.

Hinweise (#95, ADR 0068):

- **Fassung der Sicherung:** LOCALlift-Versionen ab 27.11.2026 schreiben Fassung 2 (`format: "localift-backup"`, `version: 2`) mit Einstellungen und Ernährung. Ältere Sicherungen (Fassung 1) enthalten nur Pläne, Einheiten und Übungen; die Vorschau sagt dann „Nicht in dieser Sicherung: Einstellungen, Ernährung“. Wer beides mitnehmen will, aktualisiert LOCALlift und exportiert neu.
- **Pfund:** Nennt die Datei Pfund (Satzvorlagen oder Einstellungen), fragt die Vorschau nach der Einheit der Gewichte ohne eigene Einheit. Gymprint speichert alles in kg.
- **Ernährung:** LOCALlift hat das Datum eines Tages nach UTC gespeichert; Gymprint übernimmt es unverändert (Hinweis in der Vorschau).
- **Zweimal importiert:** Ein zweiter Import derselben Datei legt nichts doppelt an (Abnahmekriterium 6). Importierte Einheiten lösen keine Mitteilungen aus.
- **Support:** Bei „Die Datei ist keine gültige Gymprint- oder LOCALlift-Sicherung“ ist die Datei beschädigt oder keine Sicherung. Inhalte der Datei stehen nicht im Protokoll, nur Format (`localift`), Modus und Mengen.

## A12. App-Updates

Steht eine neue Version bereit, erscheint „Neue Version verfügbar – Jetzt aktualisieren". Die App lädt danach neu. Noch nicht übertragene Trainingsdaten bleiben erhalten.

## A13. Administration (nur Administratoren)

Erreichbar über Einstellungen → „Administration".

| Bereich | Funktion |
|---|---|
| Übungsbibliothek | Geprüfte Übungen anlegen, ändern, deaktivieren. Import einer versionierten Übungsdatei mit Vorschau (neu, geändert, deaktiviert). **Übungsprüfung:** Liste der von Mitgliedern und vom Trainer ergänzten, ungeprüften Übungen mit Quellenlinks; je Eintrag freigeben, korrigieren, mit vorhandener Übung zusammenführen oder ablehnen. **Beschreibungen:** automatisch übersetzte oder verfasste Texte und fehlende Sprachen nach Nutzungshäufigkeit, Original und Übersetzung nebeneinander; freigeben, bearbeiten oder verwerfen. Ein späterer Dateiimport überschreibt geprüfte Texte nicht, die Vorschau zeigt Abweichungen als Konflikte. |
| KI-Konfiguration | Anbieter, Modellname, Region, Schlüssel-Referenz, Kontextgröße, Temperatur, maximale Iterationen, Tageskontingent, Parallelität, Debug-Freigabe. „Verbindung testen" prüft Erreichbarkeit, Werkzeugaufrufe, JSON-Schema-Unterstützung und die Anonymisierung. Erst danach kann aktiviert werden. **Claude (ADR 0108):** Der Server nutzt nur einen API-Schlüssel aus der Claude Console (eigene Abrechnung nach Tokens, Ausgabenlimit in der Console setzen, getrennte Schlüssel für Test und Produktion, Referenz z. B. `GYMPRINT_AI_KEY_ANTHROPIC`). Ein Claude-Abo (Pro, Max) darf den Server nach den Bedingungen von Anthropic nicht bedienen und gilt nur für die Entwicklung mit Claude Code; nie Abo- oder OAuth-Token hinterlegen. Vorschlag: Trainer `claude-opus-5-5`, Sprachbefehle `claude-haiku-5-5`; die Temperatur wirkt bei Claude nicht. |
| Abrechnung der KI-Kosten | Auf der Seite KI-Konfiguration (#255, ADR 0112): Stand der Abrechnung, Standard für neue Mitglieder, je Mitglied Name, E-Mail, Kostenweitergabe (weitergegeben oder „trägt der Betreiber seit …“), Zahlungsstand, letzter Einzug und offener Betrag, überfällige zuerst (zählen als offene Punkte). „Betreiber trägt“ bzw. „Weitergeben“ ab einem Tag; beim Aussetzen optional den noch nicht abgerechneten Verbrauch davor übernehmen. Änderungen stehen im Protokoll. Zahlungen selbst (Erstattung, Mahnung, Stornierung) nur im Stripe-Dashboard. **Einrichtung bei Stripe:** Meter mit Ereignisname `gymprint_ai_cost` (Aggregation Summe); Produkt mit nutzungsbasiertem Preis in EUR, 0,01 € je Einheit, monatlich, am Meter (ID nach `GYMPRINT_STRIPE_PRICE_ID`); Zahlungsarten Karte, SEPA-Lastschrift, PayPal; Customer Portal einschalten (Zahlungsmittel ändern, Rechnungen); Smart Retries und Kunden-E-Mails für fehlgeschlagene Zahlungen und Quittungen an; Webhook auf `https://gymprint.<domain>/api/public/billing/stripe/webhook` mit API-Version `2025-03-31.basil` und den Ereignissen `checkout.session.completed`, `invoice.created`, `invoice.paid`, `invoice.payment_failed`, `customer.subscription.deleted`. Geheimnisse `GYMPRINT_STRIPE_SECRET_KEY` (Restricted Key genügt nicht für Meter-Events, daher Secret Key) und `GYMPRINT_STRIPE_WEBHOOK_SECRET` über `bin/gymprint-secret`, Testmodus und Produktion getrennt. Erst im Testmodus mit Testkarte durchspielen (Hinterlegen, Monatsrechnung über die Test Clock, Fehlschlag mit Karte `4000 0000 0000 0341`), dann `GYMPRINT_BILLING_ENABLED=true`. |
| Debug-Ansicht | Bei Freigabe zeigt der Chat für Administratoren die anonymisierte Anfrage, rohe Modellausgaben, Werkzeugaufrufe und Ergebnisse (Chat-Menü „Debug anzeigen“, je Antwort aufklappbar, „Kopieren“). Nur für eigene Läufe; Debug-Daten entstehen nur, wenn Freigabe und Rolle beim Absenden bestehen (ADR 0076). Unter „Letzte Läufe“ stehen die letzten 50 Läufe aller Personen nur mit technischen Angaben (Zeit, Zweck, Status, Fehlercode, Iterationen, Werkzeuge, Prüffehler, Dauer, Tokens), Kennung als kurzer Hash; zum Nachstellen den eigenen Chat nutzen. |
| Datenschutzhinweise | Neue Version anlegen (Deutsch, Englisch). Mit Aktivierung müssen alle Personen erneut zustimmen. |
| Kennzahlen | Aktive Konten (7 und 30 Tage, täglich), KI-Anfragen pro Tag, Fehlerquote, Warteschlange und Zeit bis zum ersten Zeichen, Kontingent-Ablehnungen, Push-Zustellquote; Kacheln und Verlauf über 30 Tage (UTC-Tage), höchstens fünf Minuten alt, dieselben Kacheln als Messwert `gymprint.kpi`. Nur Summen je Tag, keine personenbezogenen Inhalte (ADR 0076). |
| Betrieb | Betriebsansichten (Spring Boot Actuator): Gesundheit, Metriken, Konfiguration, Log-Level zur Laufzeit. |
| Gerätekatalog | **Im MVP** (#90, ADR 0063): Arten mit Zuordnung zum Equipment der Übungsbibliothek, Gewichtsart und Standardbereich pflegen; Gerätedatensätze der Mitglieder suchen, nach Prüfstatus filtern (ungeprüft, geprüft, verworfen, zusammengeführt) und bearbeiten. **Ausbaustufe 2, nicht im MVP:** Import einer versionierten Katalogdatei mit Vorschau, globale Zuordnung der Übungen je Modell, Gym-Vorlagen. |
| Herstellerquellen (Ausbaustufe 2, nicht im MVP) | Liste mit Status als Text und Farbpunkt („Aktuell“, „12 Änderungen offen“, „Abfrage fehlgeschlagen“, „Pausiert“), Art, letzter und nächster Abfrage. Quelle anlegen (Hersteller, Art vorerst nur Datei, ADR 0103; Lizenzhinweis, Quellenangabe, Abfrageintervall, Zugangsdaten nur als Referenz, Spaltenzuordnung mit den ersten Werten im Probelauf), Datei hochladen (Größe und Format geprüft), Probelauf, aktivieren (nur mit Lizenzhinweis, freigegebenem Ziel und Probelauf), pausieren, „Jetzt abfragen“ (gesperrt während einer Abfrage). Je Abfrage: neue, geänderte, eingestellte Modelle mit Vorher und Nachher und betroffenen Gym-Geräten, Prüfpunkte, Fehler. „Quelle beenden“ mit Rückfrage und Anzahl: Modelle eingestellt, Herstellerangaben gelöscht, Werte an den Gym-Geräten bleiben (#134, ADR 0106). |
| Prüfliste | **Im MVP** eine gemeinsame Liste für Übungen (für alle vorgeschlagen, vom Trainer ergänzt, ungeprüfte Übungen des Grundbestands), **Gerätedatensätze der Mitglieder** („Neues Gerät“, #90) und Beschreibungen; Filter nach Art und Alter, häufig verwendete oben; je Eintrag freigeben, korrigieren, zusammenführen oder verwerfen. **Ausbaustufe 2:** zusätzlich Art „Herstellerdaten“ mit unbekannten Gerätetypen (Typ zuweisen oder Modell ignorieren), unsicheren Übungszuordnungen (Vorschlag mit Sicherheit und Herkunft Regel oder Modell) und Dubletten von Mitgliederdatensätzen (nebeneinander, Freigeben führt zusammen); Filter nach Quelle, Abfrage und Art, Alter sichtbar (ab 14 Tagen markiert), Sammelfreigabe nur für Vorschläge ab 90 % Sicherheit mit Rückfrage und Anzahl (#134, ADR 0106). |
| Moderation | Gemeldete Gyms und Änderungen prüfen, Änderungen zurücksetzen, Gyms zusammenführen oder sperren, Personen befristet oder dauerhaft von der Gym-Pflege ausschließen. Hinweise auf auffällige Änderungsmuster. |
| Kontrahenten-Modus | **Reaktionsvorlagen** je Anlass (Trainingsstart, Bestleistung) pflegen: Reihenfolge, Text in Deutsch und Englisch, jeweils neutral, weiblich und männlich (alle drei Fassungen sind Pflicht), aktivieren und deaktivieren. Die ersten beiden aktiven Vorlagen erscheinen als Schaltflächen in der Benachrichtigung. **Meldungen** zu Missbrauch prüfen, Personen befristet oder dauerhaft vom Modus ausschließen. Ein Nachtlauf legt automatische Meldungen bei auffällig vielen Verbindungen oder Reaktionen an (Schwellen `gymprint.rival.anomalies`, Zeitplan `GYMPRINT_RIVAL_ANOMALIES_CRON`, `-` schaltet ab). Höchstzahl an Kontrahenten je Person einstellbar (Standard 100, gilt beim nächsten Verbinden). Kennzahlen ohne Personenbezug: aktive Personen im Modus, Verbindungen, Mitteilungen und Reaktionen pro Tag. Personen erscheinen nur als Nummer, Administratoren sehen keine Namen und keine Verläufe (ADR 0094). |
| Planaktualisierung | Signale der nächtlichen Einzelfallentscheidung, Höchstzahl manueller Auslösungen pro Tag (10), Gültigkeit von Vorschlägen, maximaler Anteil auszutauschender Übungen, Schwelle der Akzeptanzquote, Zeitfenster für nächtliche Läufe. Werte mit Grenzen, wirksam ohne neue Auslieferung, jede Änderung im Admin-Protokoll (ADR 0083). |
| Kennzahlen Programme | Anzahl Vorschläge, Annahme-, Teilannahme- und Ablehnungsquote, häufigste Austauschgründe, fehlgeschlagene Vorschläge (ohne Personenbezug). |
| Einladungen | Personen per E-Mail einladen, Status sehen (offen, angenommen, abgelaufen, widerrufen), erneut senden, widerrufen. Kontingent für Einladungen durch Mitglieder festlegen. |
| Benutzer | Sperren, Rollen vergeben und Passwörter zurücksetzen erfolgen im zentralen Keycloak (Link). |

---

# Teil B – Betrieb

## B1. Systemlandschaft

| Komponente | Rolle | Erreichbarkeit |
|---|---|---|
| Reverse Proxy (Caddy) | TLS mit automatischer Erneuerung, Weiterleitung, Zugriffsprotokoll ohne Abfrageparameter; Sicherheitsheader setzt die App | öffentlich (Port 443, 80 nur für Weiterleitung und ACME) |
| Gymprint (Container) | Anwendung, API, PWA, Agent, Scheduler | nur über Proxy |
| Zentraler Keycloak | Anmeldung, Benutzer, Einladungs-E-Mails; wird zentral betrieben und von Gymprint nur genutzt | Login-Pfade öffentlich, Admin-Konsole nur intern |
| PostgreSQL (Container) | Daten für Gymprint (Datenbank `gymprint`) | nur intern |
| Photon (Container) | Geokodierung: Adressvorschläge und Rückwärtssuche aus OpenStreetMap-Daten | nur intern |
| Ausgehender Proxy (egress, Squid) | einziger Weg von Gymprint ins Internet, nur HTTPS zu freigegebenen Domains | nur intern erreichbar, ausgehend 443 |
| LLM-Anbieter (extern) | Sprachmodell; nur anonymisierte Anfragen | ausgehend über Freigabeliste |
| Überwachung (`ops/monitoring`) | Prometheus, Alertmanager (E-Mail), Grafana, Loki mit Alloy (Logs aus dem Journal), node_exporter, postgres_exporter, Blackbox; eigenes Compose-Projekt an den internen Netzen (ADR 0097) | intern, Grafana nur per SSH-Tunnel |
| Prüfung von außen (`ops/monitoring/external`) | Erreichbarkeit und Zertifikat von einem zweiten Standort, eigener Alertmanager | eigener kleiner Server |

Alle Gymprint-Komponenten laufen als Container auf einem Server in Deutschland (Rechenzentrum in Deutschland, Hosting-Vertrag mit Auftragsverarbeitung). Domains: `gymprint.<domain>` für die App; die Adresse des zentralen Keycloak gibt dessen Betrieb vor.

Aufbau (ADR 0028, ADR 0096, Dateien unter `deploy/`): Docker Compose mit drei Netzen. Gymprint, PostgreSQL und Photon hängen nur an Netzen ohne Verbindung nach außen; nach außen reichen nur Caddy (eingehend) und der ausgehende Proxy (ausgehend). Alle Container laufen ohne root, schreibgeschützt und mit Ressourcengrenzen; Images nur per Digest, Gymprint nur signiert. Einrichtung und Abnahme der Produktion: [`docs/betrieb/produktion.md`](betrieb/produktion.md), Testumgebung: [`docs/betrieb/testumgebung.md`](betrieb/testumgebung.md).

## B2. Systemvoraussetzungen

| Komponente | Mindestausstattung (bis ca. 500 aktive Personen) |
|---|---|
| Gymprint | 2 vCPU, 2 GB RAM, Java 21 im Container |
| PostgreSQL | 2 vCPU, 4 GB RAM, 50 GB SSD, Version 16 oder neuer |
| LLM | keine eigene Hardware; Vertrag und API-Schlüssel beim Anbieter |
| Photon | 2 vCPU, 4 GB RAM, 20 GB SSD für den Index Deutschland bzw. DACH (beim Neuaufbau des Index kurzzeitig doppelter Platz) |
| Caddy, ausgehender Proxy | je 0,5 bis 1 vCPU, 256 MB RAM (Grenzen in `deploy/compose.yaml`) |
| Server gesamt | 4 vCPU, 8 GB RAM, 100 GB SSD (Gymprint und PostgreSQL mit Grenzen 2 GB bzw. 4 GB) |
| Betriebssystem | Linux mit Docker Engine und Compose-Plugin ab 2.24 (ADR 0028) |

## B3. Installation

1. **Datenbank:** PostgreSQL bereitstellen, Datenbanken `gymprint` und `keycloak` mit je eigenem Benutzer anlegen. Die Erweiterungen `pg_trgm` und `unaccent` legt Liquibase beim ersten Start an; dafür muss der Benutzer von Gymprint Eigentümer der Datenbank `gymprint` sein oder dort das CREATE-Recht haben. Ohne dieses Recht beide vorab als Administrator anlegen (`CREATE EXTENSION pg_trgm; CREATE EXTENSION unaccent;`), sonst bricht der Start ab.
2. **Keycloak (zentral):** Mit dem Betrieb des zentralen Keycloak den Realm `gymprint` aus `keycloak/realm/` des Repositories mit keycloak-config-cli anwenden lassen; Ablauf, Variablen und Rechte stehen in [`docs/betrieb/keycloak.md`](betrieb/keycloak.md). Selbstregistrierung abgeschaltet, Gültigkeit der Aktions-E-Mails 7 Tage. Darin enthalten: Clients `gymprint-web` und `gymprint-admin-client`, Rollen `ROLE_USER` und `ROLE_ADMIN`, Standardrolle, Mapper, Theme, Passwortrichtlinie, Brute-Force-Schutz, zweiter Faktor für Administratoren.
3. **Client-Geheimnisse:** Für beide Clients zufällige Secrets erzeugen, im Geheimnisspeicher ablegen und keycloak-config-cli sowie Gymprint als Variablen übergeben (siehe [`docs/betrieb/keycloak.md`](betrieb/keycloak.md)).
4. **E-Mail:** SMTP-Server als Variablen für keycloak-config-cli setzen (für Einladung, Verifizierung und Passwort vergessen).
5. **LLM-Anbieter:** Anbieter und Modell nach Qualität und Kosten wählen (die Wahl ist frei, weil nur anonymisierte Daten übermittelt werden), zusätzlich ein schnelles Modell für die Auswertung der Sprachbefehle festlegen, API-Schlüssel mit `bin/gymprint-secret set GYMPRINT_AI_KEY_<NAME>` ablegen, Adresse des Anbieters in die ausgehende Freigabeliste aufnehmen (`deploy/egress/allowlist.txt`, ein Test prüft sie gegen `gymprint.ai.regions`), Anonymisierungstest ausführen.
6. **VAPID-Schlüssel** für Web Push einmalig mit `node frontend/tools/vapid-keys.mjs` erzeugen, den privaten mit `bin/gymprint-secret set GYMPRINT_VAPID_PRIVATE_KEY` ablegen und beide zusätzlich verschlüsselt bei den Betreibern sichern.
7. **Gymprint:** Container mit der Konfiguration aus B4 starten. Beim ersten Start legt Liquibase das Schema an und lädt die Übungsbibliothek.
8. **Reverse Proxy:** Caddy aus `deploy/Caddyfile`: TLS-Zertifikate über Let's Encrypt mit automatischer Erneuerung, Weiterleitung von HTTP, keine Kompression, keine Pufferung für Server-Sent Events (KI-Ereignisstrom, Kopplung), Lese-Zeitlimit 6 Minuten, Zugriffsprotokoll ohne Abfrageparameter mit gekürzten IP-Adressen. Die Sicherheitsheader (CSP ohne Inline-Skripte, HSTS, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `frame-ancestors 'none'`) setzt die App; Caddy ergänzt sie für eigene Antworten. Ausgehender Proxy aus `deploy/egress/`, Freigaben der Umgebung in `egress.local.txt` (zentraler Keycloak, Suchdienst).
9. **Ersten Administrator** im zentralen Keycloak anlegen und ihm `ROLE_ADMIN` zuweisen; bei der ersten Anmeldung richtet er einen zweiten Faktor (TOTP) ein. Alle weiteren Personen kommen über Einladungen.
10. **Abnahme:** `bin/gymprint-smoke`, `bin/gymprint-egress-check`, Login testen, KI-Verbindungstest im Admin-Bereich, Testbenachrichtigung senden; für die Produktion zusätzlich SSL Labs (Note A), Header-Prüfung, Ereignisstrom über 5 Minuten, Rücksprung, Standort aller Komponenten (Checkliste in [`docs/betrieb/produktion.md`](betrieb/produktion.md)). Der Start für die ersten Personen (Go/No-Go-Liste, Protokoll dieser Schritte, technische Startprüfung `bin/gymprint-start-check`, Einladungen in Wellen, Startphase, Notfallplan) steht in [`docs/betrieb/start.md`](betrieb/start.md) (#130).

### B3b. Produktion

Die Produktion nutzt dieselben Dateien wie die Testumgebung mit eigener `.env` (`GYMPRINT_ROBOTS=all`), eigenem Realm `gymprint`, eigenen Geheimnissen und einer anderen Signaturprüfung: Der Server nimmt nur Images an, die `release.yml` auf einem Tag `vX.Y.Z` signiert hat. Ausgeliefert wird nach Freigabe in der GitHub-Umgebung `production` (ADR 0096). Einrichtung, Abnahme, Update, Rücksprung und Tausch von Geheimnissen: [`docs/betrieb/produktion.md`](betrieb/produktion.md).

### B3a. Testumgebung

Die Testumgebung `staging` läuft wie die spätere Produktion mit Docker Compose auf einem Server in Deutschland (ADR 0028): Caddy als Reverse Proxy mit automatischem TLS, Gymprint und PostgreSQL als Container mit eigenem Volume, Dateien unter `deploy/`. Sie hat eine eigene Subdomain, eine eigene Datenbank und den eigenen Realm `gymprint-staging` im zentralen Keycloak; Konten nur über Einladungen, Mails über einen echten SMTP-Dienst, `X-Robots-Tag: noindex, nofollow` für alle Antworten.

- **Auslieferung:** Nach jedem Merge des geprüften Pull Requests von `develop` nach `qs` (ADR 0111) baut die CI das Image, signiert es mit cosign und ruft auf dem Server `bin/gymprint-deploy deploy <digest>` auf. Das Skript prüft die Signatur, sichert die Datenbank, startet das Image (Liquibase läuft beim Start) und wartet auf readiness; startet es nicht, läuft wieder das vorherige.
- **Rücksprung:** `bin/gymprint-deploy rollback` startet das vorherige Image mit denselben Prüfungen; `status` zeigt beide Digests und die letzten Läufe.
- **Einrichten, Bedienung und Checkliste für Gerätetests** (Android, iOS ab 16.4 als installierte App, Desktop): [`docs/betrieb/testumgebung.md`](betrieb/testumgebung.md).

## B4. Konfiguration

Alle Werte werden über Umgebungsvariablen bzw. den Geheimnisspeicher gesetzt, nie im Repository. Auf dem Server: Einstellungen in `gymprint.env`, Geheimnisse (Datenbank-Passwort, Client-Geheimnisse, privater VAPID-Schlüssel, `GYMPRINT_AI_KEY_*`) als Dateien in `secrets/`, die Gymprint unter demselben Namen liest (`SPRING_CONFIG_IMPORT=configtree:/run/secrets/gymprint/`, ADR 0096); nie als Umgebungsvariable des Containers.

| Bereich | Parameter | Beschreibung |
|---|---|---|
| Profil | Spring-Profil | `prod` im Betrieb |
| Datenbank | URL, Benutzer, Passwort | Verbindung zu `gymprint` |
| Datenbank | Pool-Größe | Startwert 20 |
| OIDC | Issuer-URI | Realm-URL von Keycloak |
| OIDC | Client-ID, Client-Secret | `gymprint-web`; dasselbe Secret erhält keycloak-config-cli (B3, [`docs/betrieb/keycloak.md`](betrieb/keycloak.md)) |
| Keycloak-Admin | Client-ID, Client-Secret | `gymprint-admin-client` für Einladungen und Kontolöschung: `GYMPRINT_KC_ADMIN_CLIENT_ID` (Vorgabe `gymprint-admin-client`), `GYMPRINT_KC_ADMIN_CLIENT_SECRET` (gleicher Wert wie für keycloak-config-cli) |
| Einladungen | Adresse, Gültigkeit, Kontingent, Aufräumlauf | `GYMPRINT_BASE_URL` (Ziel nach dem Passwort setzen: `<Adresse>/welcome`), `GYMPRINT_INVITATION_VALIDITY` (7d), `GYMPRINT_INVITATION_MEMBER_QUOTA` (Standard 0, danach in der Administration), `GYMPRINT_INVITATION_CLEANUP_CRON` (täglich 03:15 UTC; Sperre über ShedLock, ADR 0021) |
| Aufbewahrung | Gemeinsamer Löschlauf (#125, ADR 0098, Tabelle in B8): `GYMPRINT_RETENTION_DAILY_CRON`, `GYMPRINT_RETENTION_HOURLY_CRON` (UTC, `-` schaltet ab, Sperre über ShedLock); Fristen `GYMPRINT_SYNC_CHANGE_RETENTION` (Änderungsfolge, ältere Stände laden neu), `GYMPRINT_INVITATION_RETENTION` (geschlossene Einladungen) | täglich 03:30, stündlich zur Minute 5; 90 Tage; 90 Tage |
| Wiederherstellung | Abgleich der Konten mit Keycloak nach einer Wiederherstellung (B7): `GYMPRINT_RESTORE_RECONCILE_CRON` (Prüfung offener Wiederherstellungen), `GYMPRINT_RESTORE_RECONCILE_LIMIT` (mehr Profile ohne Keycloak-Konto stoppen den Abgleich); `GYMPRINT_SCHEDULING_ENABLED=false` schaltet alle geplanten Aufgaben ab (nur für die Wiederherstellungsprobe) | alle 5 Minuten; 10; an |
| Datensicherung | pgBackRest im Datenbank-Image (`GYMPRINT_DB_IMAGE` per Digest in `.env`): `GYMPRINT_BACKUP_S3_BUCKET`, `_ENDPOINT`, `_REGION` (leer = nur repo1), `GYMPRINT_BACKUP_RETENTION_DAYS`, `GYMPRINT_BACKUP_REPO2_QUOTA_BYTES`, `GYMPRINT_BACKUP_SUBNET`; Schlüssel `GYMPRINT_BACKUP_CIPHER_PASS`, `GYMPRINT_BACKUP_REPO2_CIPHER_PASS`, `GYMPRINT_BACKUP_S3_KEY`, `GYMPRINT_BACKUP_S3_KEY_SECRET` als Dateien in `secrets-backup/` (nur PostgreSQL liest sie) | 30 Tage; Netz 172.30.125.0/24 |
| Kontolöschung | Nachholen in Keycloak | `GYMPRINT_ACCOUNT_DELETION_RETRY_CRON` (jede Minute fällige Einträge prüfen, UTC; Sperre über ShedLock, ADR 0027) |
| Sitzung | Lebensdauer | an Keycloak-SSO angelehnt, z. B. 30 Tage bei „Angemeldet bleiben" |
| KI | Endpunkt, Modell | Startwerte; danach über Admin-Bereich änderbar |
| KI | Parallelität | gleichzeitige Agentenläufe gesamt |
| KI | Zeitlimit pro Lauf | Startwert 120 Sekunden |
| KI | Agentenläufe `gymprint.ai.runs.*` (ADR 0071): Zwischenspeichern, Herzschlag, Höchstdauer eines Ereignisstroms, Verlauf an das Modell, Aufbewahrung (gelöscht vom gemeinsamen Lauf, B8); Ratenbegrenzung `gymprint.rate-limits.ai-messages` | 500 ms; 15 s; 5 min; 20 Nachrichten; 90 Tage für Läufe, Werkzeugaufrufe und Tageszähler; 60 Nachrichten je Stunde und Person. Ereignisstrom braucht am Proxy abgeschaltete Pufferung (`X-Accel-Buffering: no` setzt der Server) |
| KI | Tageskontingent | Läufe pro Person und Tag |
| KI | Websuche nach Übungen (ADR 0075): Adresse einer Suchmaschine mit SearXNG-JSON (`GYMPRINT_AI_WEB_SEARCH_URL`, leer = aus; Freigabe in #123), Zeitlimit, Treffer und Zeichen je Treffer, Suchen je Lauf; Ablauf offener Vorschauen `GYMPRINT_AI_EXERCISE_PROPOSALS_EXPIRY_CRON` (`-` schaltet ab); Ratenbegrenzung `gymprint.rate-limits.ai-exercise-description` | aus; 5 s; 5 Treffer, 800 Zeichen; 2 Suchen; Vorschauen gelten 7 Tage, stündlich zur Minute 5; 30 Beschreibungen je Stunde und Person. Jede Websuche und jede Beschreibung zählt zum Tageskontingent |
| KI | API-Schlüssel | nur bei externem Anbieter, nach Freigabe: als Umgebungsvariable `GYMPRINT_AI_KEY_<NAME>` im Geheimnisspeicher, in der Administration nur der Name (ADR 0069) |
| KI | Freigegebene Anbieter `GYMPRINT_AI_ALLOWED_PROVIDERS`, Adressen je Region `gymprint.ai.regions.<anbieter>.<region>`, Zeitlimits, Wiederholungen bei 429 und 5xx, Ausfallschutz (ADR 0069) | `replay,anthropic,mistral` (seit der Anonymisierung #97, ADR 0070; nur `replay` sperrt echte Anbieter); Claude `https://api.anthropic.com` in den Regionen `global` und `us` (ADR 0108), Mistral EU `https://api.mistral.ai` als Alternative; Denktiefe und Prompt-Caching für Claude unter `gymprint.ai.anthropic`; 5 s Verbindung, 60 s Antwort; 3 Wiederholungen ab 1 s, höchstens 10 s; nach 5 Fehlschlägen 30 s Pause |
| Erinnerungen | Versand jede Minute (`GYMPRINT_REMINDERS_CRON`, `-` schaltet ab), Nachholfenster `gymprint.reminders.catch-up`, Aufbewahrung des Protokolls `gymprint.reminders.retention`, Zeitzone ohne Profilangabe `gymprint.reminders.default-zone` (ADR 0065) | jede Minute; 30 Minuten; 30 Tage; Europe/Berlin |
| Programm-Aktualisierung | Automatische Programmvorschläge (ADR 0082): Takt für Nacht und vorgemerkte Ereignisse `GYMPRINT_PROGRAM_AUTOMATION_CRON`, Ablauf offener Vorschläge mit Erinnerung `GYMPRINT_PROGRAM_PROPOSAL_EXPIRY_CRON` (beide UTC, `-` schaltet ab, Sperre über ShedLock); Personen je Seite `batch-size`, Ruhezeit `settle`, Entprellung `event-spacing`; Zeitfenster (Ortszeit), Signale und ihre Schwellen, Tageslimit, Gültigkeit, Austauschanteil und Akzeptanzschwelle pflegt die Administration unter „Planaktualisierung“ (ADR 0083, wirksam ohne Neustart, protokolliert) | alle 10 Minuten; stündlich zur Minute 15; 200; 1 Stunde; 24 Stunden; Fenster 01:00 bis 05:00. Rückkehren zählt `gymprint.program.reverts`. Kennzahlen `gymprint.program.nightly.*` und `gymprint.program.proposal.requests`; `gymprint.program.nightly.margin` unter 0 heißt: nicht bis 7 Uhr fertig (TNFA-11) |
| Push | VAPID-Schlüsselpaar `GYMPRINT_VAPID_PUBLIC_KEY` und `GYMPRINT_VAPID_PRIVATE_KEY` (Base64url, erzeugen mit `node frontend/tools/vapid-keys.mjs`, nur im Geheimnisspeicher), Kontakt `GYMPRINT_VAPID_SUBJECT`; Freigabeliste der Push-Dienste (`gymprint.push.allowed-hosts`), Wiederholungen bei 429 und 5xx (ADR 0064). Ohne Schlüssel bietet die App keine Benachrichtigungen vom Server an | Kontakt-Adresse des Betreibers (`mailto:`); Freigabe FCM, Apple, Mozilla, Windows; 5 Versuche ab 2 Sekunden, höchstens 5 Minuten Abstand |
| Erinnerungen | Scheduler aktiv | auf genau einer Instanz oder mit Datenbanksperre |
| Programme | Scheduler aktiv, Zeitfenster nächtlicher Läufe | Startwert 01:00 bis 06:00 Uhr, Läufe werden verteilt |
| Programme | Priorität und Anteil am Agent-Executor | Startwert höchstens die Hälfte der Plätze für Hintergrundläufe |
| Programme | Entprellzeit für Auslöser | Startwert 24 Stunden |
| Erstgespräch | Höchstzahl Rückfragen, Pflichtfelder | Startwerte 10; Ziel, Erfahrung, Tage pro Woche, Dauer |
| Spracherkennung | Ordner mit Whisper und Silero VAD, den Gymprint unter `/voice/models/` ausliefert (`GYMPRINT_VOICE_MODEL_LOCATION`, z. B. `file:/srv/gymprint/voice/`). Anlegen bzw. aktualisieren einmalig mit `node frontend/tools/voice-model.mjs fetch <ordner>` (lädt von Hugging Face und schreibt `model.json` mit Prüfsummen); die Geräte laden nur vom eigenen Server (ADR 0046). Leer = keine Sprachbefehle | whisper-tiny q8 und Silero VAD v5, rund 46 MB; dazu die Laufzeit aus dem Build (rund 15 MB); Deutsch und Englisch |
| Gym-Erkennung | Umkreis, maximale Wartezeit der Ortung, Rundung übermittelter Koordinaten | Startwerte 150 m, 5 Sekunden, drei Nachkommastellen |
| Gym-Pflege | Wartezeit bis zur Wirksamkeit unbestätigter Meldungen (`GYMPRINT_GYM_REPORT_EFFECTIVE_AFTER`), Tage bis „ungeprüft“, Tage bis zur erneuten Frage „Stimmt das noch?“, Lauf für fällige Meldungen (`GYMPRINT_GYM_REPORTS_CRON`, Sperre über ShedLock), Tageslimit an Änderungen je Person (ADR 0060) | Startwerte 48 Stunden, 90 Tage, 30 Tage, stündlich, 100 |
| Herstellerabfrage | Quellen in der Administration (Herstellerquellen, ADR 0105); Zeitplan `gymprint.gym.manufacturer-sync.cron` mit Zeitzone und Fensterbeginn (`-` schaltet ab, Sperre über ShedLock), Zeitlimit je Lauf, Pause nach Fehlschlägen in Folge, Wartezeit nach Fehlschlag (verdoppelt, höchstens), Schwelle für Dubletten; Hosts der Datenfeeds `GYMPRINT_GYM_MANUFACTURER_SYNC_ALLOWED_HOSTS` (zusätzlich in `egress.local.txt`), Zugangsdaten je Feed als Geheimnis `GYMPRINT_…` (Name in der Quelle) | alle 15 Minuten von 2 bis 5 Uhr Europe/Berlin, Fenster ab 2:00; 10 Minuten; 3; 1 Stunde, höchstens 24 Stunden; Ähnlichkeit 0,5; keine Feeds |
| Geokodierung | Adresse von Photon im internen Netz (`GYMPRINT_PHOTON_URL`, im Betrieb `http://photon:2322`; leer = keine Vorschläge, Eingabe nur von Hand), Zeitlimit je Anfrage, Länder und Begrenzung, Höchstzahl Vorschläge, Ausfallschutz, Ratenlimit je Person, Nachtragen fehlender Koordinaten (`GYMPRINT_GEO_BACKFILL_CRON`), Abfrage von Erreichbarkeit und Index (`GYMPRINT_GEO_STATUS_CRON`); Einstellungen des Index-Skripts in `/opt/gymprint/photon.env` (ADR 0054) | Startwerte 1 Sekunde, DE/AT/CH, 5 Vorschläge, nach 5 Fehlschlägen 30 Sekunden Pause, 30 Anfragen je Minute, alle 5 Minuten bis zu 10 Versuche je Gym, jede Minute |
| Herstellerdaten (Ausbaustufe 2) | Scheduler aktiv, Standardintervall, Zeitfenster, Zeitlimit je Abfrage, Pausieren nach Fehlschlägen | Startwerte wöchentlich, 02:00 bis 05:00 Uhr, 10 Minuten, 3 |
| Herstellerdaten (Ausbaustufe 2) | Zugangsdaten je Quelle | nur im Geheimnisspeicher, in der Quelle wird nur die Referenz gespeichert |
| Netzwerk | Ausgehende Freigaben über den Proxy `egress` (ADR 0096): feste Ziele in `deploy/egress/allowlist.txt`, Ziele der Umgebung in `/opt/gymprint/egress.local.txt`; Java über `-Dhttps.proxyHost=egress` (`JDK_JAVA_OPTIONS` in `compose.yaml`), alle Clients über `OutboundHttp` | nur HTTPS (443) zu LLM-Anbieter, Websuche, zentralem Keycloak, Push-Diensten (`fcm.googleapis.com`, `*.push.apple.com`, `updates.push.services.mozilla.com`, `*.notify.windows.com`) und aktiven Herstellerquellen |
| KI | Anbieter, Modell, Region, Schlüssel-Referenz, Anonymisierung (Masken für Freitext ein/aus nur für Tests) | Anbieter laut Vertrag; Anonymisierung immer an |
| Einladungen | Gültigkeit, Kontingent je Mitglied | 7 Tage, 0 |
| Kontrahenten | Höchstzahl Kontrahenten, Wechsel des QR-Codes, Gültigkeit eines QR-Tokens, Gültigkeit des Zahlencodes, Frist für die Bestätigung, Sammelfenster für Bestleistungen, Bestleistungs-Mitteilungen je Training, Nachmeldefenster Start und Bestleistung, Aufbewahrung des Verlaufs, Ratenlimits (Codes je Stunde, Reaktionen je Stunde, Fehlversuche Zahlencode) | Startwerte 100, 10 Sekunden, 15 Sekunden, 60 Sekunden, 2 Minuten, 60 Sekunden, 3, 15 Minuten und 24 Stunden, 90 Tage, 10, 30, 5 je 10 Minuten |
| Programme | Signale (FR-31), Zeitfenster des nächtlichen Laufs, Höchstzahl manueller Auslösungen pro Tag | Startwerte laut FR-31, 01:00 bis 05:00 Uhr Ortszeit des Sportlers, 10 |
| Feedback | URL der Issue-Seite | Link in den Einstellungen |
| Logging | Log-Level, JSON-Ausgabe; Zugriffsprotokoll des Proxys `GYMPRINT_ACCESS_LOG_KEEP` (`.env`) | `INFO`, JSON im Betrieb; Zugriffsprotokoll ohne Abfrageparameter, IP auf /24 bzw. /48 gekürzt, 7 Tage |
| Aufbewahrung | Tage für Agentenläufe, Debug-Daten, Tageszähler der Kennzahlen, Idempotenzschlüssel | 90, 90, 90, 30 |

## B5. Start, Stopp und Updates

- **Start-Reihenfolge:** PostgreSQL, Photon, Gymprint, Proxy (der zentrale Keycloak und der LLM-Anbieter laufen unabhängig). Gymprint wartet beim Start auf Datenbank und Issuer-Erreichbarkeit.
- **Stopp:** Gymprint fährt geordnet herunter, laufende Agentenläufe werden als „abgebrochen" markiert und können von der Person neu angestoßen werden.
- **Update der Anwendung** (ADR 0028, ADR 0096):
  1. Release-Hinweise lesen (Schema- und Konfigurationsänderungen, neue Freigaben); geänderte Dateien unter `deploy/` auf den Server kopieren.
  2. Release-Tag `vX.Y.Z` auf `prod`: `release.yml` baut, prüft und signiert das Image und wartet auf die Freigabe in der GitHub-Umgebung `production`.
  3. Nach der Freigabe ruft die CI `bin/gymprint-deploy deploy <digest>` auf: Signatur prüfen, Datenbank sichern (B7), Image per Digest starten (Liquibase beim Start), auf readiness warten, sonst automatisch zurück.
  4. Smoke-Test von außen (`bin/gymprint-smoke`, Header, TLS, readiness).
  5. Clients erhalten den Update-Hinweis automatisch über den Service Worker.
- **Verfügbarkeit beim Update:** eine Instanz mit Neustart-Richtlinie; beim Ausrollen etwa 15 Sekunden nicht erreichbar. Längere Arbeiten werden angekündigt, das aktive Training läuft offline weiter (NFA-04). Für längere Arbeiten und im Notfall schaltet `bin/gymprint-maintenance on` eine Wartungsseite am Proxy ein (503 mit `Retry-After`, API als Problem Details, ohne Neustart; ADR 0102).
- **Rollback:** `bin/gymprint-deploy rollback` startet das vorherige Image mit denselben Prüfungen. Liquibase-Änderungen sind abwärtskompatibel zu gestalten (zuerst erweitern, später aufräumen), damit ein Rollback ohne Datenbankrücksicherung möglich ist. Andernfalls Sicherung zurückspielen. Geprobt am 28.11.2026 (ADR 0096).
- **Keycloak-Update:** Nach Herstelleranleitung, vorher Sicherung der Keycloak-Datenbank. Theme auf Kompatibilität prüfen.
- **Modell- bzw. Anbieterwechsel:** Neues Modell bzw. neuen Anbieter im Admin-Bereich eintragen (Schlüssel vorher im Geheimnisspeicher ablegen), Verbindungstest inklusive Anonymisierungsprüfung ausführen. Vor dem Aktivschalten auf `staging` die KI-Abnahme gegen den neuen Anbieter laufen lassen: Workflow `abnahme.yml` von Hand mit dem Projekt `abnahme-ki` (lokal `cd frontend && pnpm abnahme --project=abnahme-ki`, ADR 0101); erst wenn alle Kriterien mit Tag `@ki` bestehen, aktiv schalten und das Ergebnis in `docs/abnahme.md` festhalten (#128). Bei neuem Anbieter Datenschutzhinweise als neue Version veröffentlichen (Abschnitt „KI-Trainer“ in `docs/datenschutz/`).
- **Photon-Daten aktualisieren:** Monatlich einen aktuellen OpenStreetMap-Auszug laden, den Index neben dem laufenden aufbauen, prüfen (Stichprobe bekannter Adressen) und umschalten. Den alten Index danach löschen. Das erledigt `ops/photon/photon-index.sh update` (systemd-Timer `gymprint-photon-index.timer`, erster Sonntag im Monat, ADR 0054):
  1. Die JSON-Auszüge aus `PHOTON_DUMP_URLS` (Photon-Projekt, Deutschland, Österreich, Schweiz) laden und mit `photon import` in ein neues Verzeichnis `index-<Zeitpunkt>` im Volume `gymprint_photon-data` importieren (Sprachen de, en, fr, it; Länder de, at, ch). Der Import dauert für DACH ein bis zwei Stunden und braucht kurzzeitig den doppelten Platz.
  2. Einen zweiten Container `photon-next` auf dem neuen Index starten und die Stichprobe aus `ops/photon/samples.txt` prüfen (jede Adresse mit der erwarteten Postleitzahl unter den ersten fünf Treffern).
  3. Besteht er, bekommt `photon-next` im internen Netz den Namen `photon`, der alte Container wird entfernt, und `photon-next` heißt fortan `photon` (ein zweiter Container auf demselben Index startet nicht, weil die eingebettete OpenSearch ihr Datenverzeichnis sperrt). Gymprint erreicht dabei immer einen Container unter `photon:2322`. Während des Wechsels laufen kurz zwei Photon-Container (je höchstens 4 GB RAM).
  4. Den alten Index löschen. Scheitert Import oder Stichprobe, bleibt der alte Index aktiv und der neue wird verworfen; das Skript endet mit Fehler (Journal des Timers prüfen).
- **Photon-Image aktualisieren:** Version und SHA-256 der Release-JAR in `ops/photon/Dockerfile` ändern, mit `ops/photon/photon-index.sh image` bauen, danach `update` ausführen (der neue Container startet mit dem neuen Image). Eine neue Photon-Version kann ein neues Indexformat verlangen; der Import im ersten Schritt baut ihn ohnehin neu.
- **Übungsbibliothek aktualisieren:** Neue Fassung der Datei `uebungen-grundbestand.json` im Admin-Bereich importieren, Vorschau prüfen (neu, geändert, deaktiviert), bestätigen. Clients laden die neue Version automatisch. Übungen aus fremden Quellen kommen als „ungeprüft“ an und werden in der Übungsprüfung nach und nach freigegeben; sinnvoll ist die Reihenfolge nach Nutzungshäufigkeit.
- **Gerätekatalog aktualisieren (ADR 0104):** Gerätetypen, Zuordnung zu Übungen und Hersteller stehen in `docs/daten/geraetetypen.json`, `geraetetypen-uebungen.json` und `hersteller.json`. Nach einer Änderung an Typen oder Bibliothek `node tools/geraetetypen/vorschlag.mjs` laufen lassen (unklare Übungen landen in `geraetetypen-offen.md` und werden in der Zuordnungsdatei als `entschieden` eingetragen). Auf dem Server lädt Liquibase die Dateien beim nächsten Start; zwischendurch in der Administration unter „Gerätetypen und Hersteller“ hochladen, Vorschau prüfen (neu, geändert, entfernt, betroffene Gyms) und einspielen. Änderungen der Administration bleiben dabei stehen. Vorschläge für Gerätetypen der Mitgliederdatensätze sucht ein nächtlicher Lauf (`GYMPRINT_GYM_CATALOG_SUGGESTION_CRON`, Standard 02:30 UTC), freigeben auf derselben Seite.
- **Übungsbeschreibungen ergänzen (vor dem Start, ADR 0077):** Der Stapellauf übersetzt bzw. verfasst fehlende Beschreibungen in der Datei `docs/daten/uebungen-grundbestand.json`. Er läuft in einer Entwicklungsumgebung mit Repository:
  1. `docker compose up -d`, Gymprint im Profil `dev` einmal starten und in der Administration eine KI-Konfiguration für den Zweck „Chat“ anlegen, testen und aktivieren (Schlüssel als `GYMPRINT_AI_KEY_…` in der Umgebung, Anbieter in `gymprint.ai.allowed-providers`).
  2. Schätzung: `./mvnw spring-boot:run -Dskip.frontend -Dspring-boot.run.profiles=dev,batch -Dspring-boot.run.arguments="--gymprint.description-batch.estimate=true --gymprint.description-batch.price-input-per-million=2 --gymprint.description-batch.price-output-per-million=6"`. Ergebnis in `.description-batch/report.md`.
  3. Stichprobe mit `--gymprint.description-batch.limit=20`, Bericht und Datei durchsehen, danach ohne `limit` weiterlaufen lassen. Ein abgebrochener Lauf setzt beim nächsten Start fort (`.description-batch/state.jsonl`); Aufrufe je Minute über `rate-per-minute` (Standard 30).
  4. Datei committen. Beim nächsten Start gleicht Liquibase sie ab; geprüfte Texte bleiben stehen. Übungen mit Lücke und automatische Texte stehen in der Prüfliste „Beschreibungen“.

## B6. Überwachung

| Prüfpunkt | Quelle | Schwellwert für Alarm |
|---|---|---|
| Anwendung erreichbar | Health-Endpunkt (Liveness, Readiness) | 2 Fehlversuche in Folge |
| Datenbank | Health-Indikator, Verbindungs-Pool | Pool-Auslastung über 80 % |
| Keycloak | Health-Endpunkt, Login-Fehlerrate | Fehlerrate über 5 % |
| API-Latenz | Metriken (p95) | über 500 ms für 5 Minuten |
| Fehlerrate API | HTTP 5xx | über 1 % für 5 Minuten |
| KI-Läufe | eigene Metriken (Dauer, Fehler, Warteschlange) | Fehlerquote über 10 %, Wartezeit über 60 s |
| LLM-Anbieter | Erreichbarkeit, Fehlerquote, Antwortzeit, Ratenlimit-Treffer, Token-Verbrauch und Kosten | Fehlerquote über 5 %, Kosten über Monatsbudget |
| Anonymisierung | Anzahl maskierter Angaben, fehlgeschlagene Prüfungen | jede fehlgeschlagene Prüfung |
| Befehlsauswertung | Antwortzeit, Anteil Rückfall auf Grundbefehle, Aufrufe je Training, Kosten | Antwortzeit über 1,5 s im Mittel, Rückfallanteil über 20 % bei bestehender Verbindung |
| Nächtliche Programmprüfung | Laufzeit, geprüfte Sportler, Entscheidungen (Vorschlag ja/nein), Fehler | Lauf nicht abgeschlossen, Fehlerquote über 5 % |
| Photon | Gesundheitskomponente `photon` (`DEGRADED` bei Ausfall, nicht Teil der Readiness: Gymprint bleibt bereit), Metriken `gymprint_geo_available`, `gymprint_geo_requests_seconds` (Art, Ergebnis), `gymprint_geo_index_age_seconds` | nicht erreichbar, Antwortzeit über 1 s, Index älter als 60 Tage (Alarme mit #124) |
| Gym-Moderation | Alter der ältesten offenen Meldung `gymprint_gym_abuse_reports_oldest_age_seconds`, Moderationsaktionen `gymprint_gym_moderation_actions_total` (`action`, je Tag über die Rate) | älteste offene Meldung über 7 Tage |
| Push-Versand | eigene Metriken | Zustellquote unter 90 % |
| Erinnerungen | `gymprint.reminders` (Ergebnis: sent, failed, no-devices, missed), `gymprint.reminders.delay` | `missed` > 0 (Job ausgefallen) oder Verspätung über 2 Minuten |
| Kontrahenten-Mitteilungen | Zeit vom Ereignis bis zum Versand, Rückstau der Outbox, Zustellquote, Fehlversuche bei Zahlencodes | p95 über 10 s, Outbox älter als 1 Minute, Zustellquote unter 90 %, auffällige Häufung von Fehlversuchen |
| Sync-Fehler | eigene Metriken | Anstieg abgelehnter Operationen |
| Programmvorschläge | eigene Metriken (Dauer, Fehlschläge, Rückstau nach dem Nachtfenster) | Fehlschlagquote über 5 % oder unerledigte Läufe nach 7 Uhr |
| Herstellerabfrage (Ausbaustufe 2) | Ergebnis je Quelle, Prüfliste | Fehlschlag einer Quelle dreimal in Folge, Prüfliste länger als 14 Tage unbearbeitet |
| Gym-Pflege | Änderungen und Rückgängig `gymprint_gym_changes_total` (`type`), Missbrauchsmeldungen `gymprint_gym_abuse_reports_total` (`reason`), offene `gymprint_gym_abuse_reports_open` und überfällige `gymprint_gym_abuse_reports_overdue`, Auffälligkeiten `gymprint_gym_anomalies_total` (`kind`) und offene Prüfpunkte `gymprint_gym_anomalies_open`, Meldungen `gymprint_gym_equipment_reports_total` (`event`), offene Meldungen `gymprint_gym_equipment_reports_pending`, Antworten auf „Stimmt das noch?“ `gymprint_gym_equipment_question_answers_total` | ungewöhnlicher Anstieg, offene Meldungen älter als 7 Tage |
| Akzeptanz | Annahmequote der Vorschläge | deutlicher Rückgang gegenüber dem Vormonat (Hinweis auf Qualitätsproblem des Modells oder der Regeln) |
| Datensicherung | `gymprint_backup_*` aus `bin/gymprint-backup metrics` (node_exporter, Textfile): letzte Vollsicherung je Repository, WAL-Archivierung, Prüfung, Wiederherstellungsprobe, Belegung, Realm-Abgleich | Vollsicherung oder Kopie in repo2 älter als 26 Stunden, WAL-Archivierung seit 10 Minuten fehlerhaft, Fehler bei `verify`, Probe fehlgeschlagen oder älter als 8 Tage, Repository über 80 %, Realm abweichend |
| Aufbewahrung | `gymprint_retention_last_success_seconds`, `gymprint_retention_deleted_total`, `gymprint_retention_failures_total` je Regel (B8) | eine Regel 48 Stunden ohne Erfolg |
| Speicherplatz | Datenbank-Volume | über 80 % |
| Zertifikate | Proxy | Ablauf in weniger als 14 Tagen |
| Überwachung | Ziele der Überwachung, Versand des Alertmanager, Auswertung der Regeln | Ziel fehlt 5 Minuten, jede fehlgeschlagene Benachrichtigung, jede fehlerhafte Regel |

Logs werden zentral gesammelt. Sie enthalten Korrelations-IDs, aber keine Trainings-, Ernährungs- oder Chatinhalte.

**Umsetzung (#124, ADR 0097):** Jeder Prüfpunkt hat Alarme in `ops/monitoring/prometheus/rules/gymprint.yml` (Label `b6` = Zeile oben, Tests mit promtool unter `prometheus/tests/`) und einen Eintrag in B10a; „Herstellerabfrage“ seit #133 (ADR 0105). `ops/monitoring/test/check.sh` prüft Abdeckung, Verweise, Metriknamen und Konfiguration, `test/probe.test.sh` den laufenden Stapel samt Testalarmen per E-Mail. Festlegungen zu den Schwellen:

- **Erreichbarkeit:** Blackbox prüft Liveness und Readiness direkt sowie die öffentliche Adresse über Caddy alle 30 s; zwei Fehlversuche = 30 s Dauer. Den Ausfall des ganzen Servers meldet die Prüfung von außen.
- **Keycloak:** Erreichbarkeit der OIDC-Konfiguration über den ausgehenden Proxy, Fehlerrate aus `gymprint_auth_logins_total` (`outcome`, `error`).
- **Kosten:** `gymprint_ai_cost_usd_total` (Tokens mal Preis aus `gymprint.ai.costs.prices`, je Zweck und Modell) gegen `gymprint_ai_budget_monthly_usd` (`GYMPRINT_AI_MONTHLY_BUDGET`) als gleitende 30 Tage, dazu eine Vorhersage aus den letzten 24 Stunden. Modelle ohne Preis zählt `gymprint_ai_tokens_unpriced_total`.
- **Anonymisierung:** `gymprint_ai_anonymization_failures_total` (`check`: `not_anonymized`, `excluded_content`, `canary_leak`, `other`).
- **Befehlsauswertung:** Rückfall bei bestehender Verbindung = Befehle, die der Server nicht erfolgreich innerhalb von 1,5 s beantwortet (SLO-Bucket von `gymprint_voice_interpret_seconds`).
- **Nächtliche Programmprüfung und Vorschläge:** „Lauf nicht abgeschlossen“ = Takt `gymprint_program_automation_last_tick_seconds` älter als 30 Minuten; „unerledigt nach 7 Uhr“ = `gymprint_program_nightly_late_total` sowie `gymprint_program_proposal_stuck` (länger als 30 Minuten in Erstellung).
- **Outbox:** `gymprint_rival_outbox_oldest_seconds` (Mitteilungen), `gymprint_events_outbox_oldest_seconds` und `gymprint_events_outbox_failed` (Domänenereignisse).
- **„Anstieg“ und „ungewöhnlich“:** mehr als das Dreifache des Mittels der letzten 7 Tage mit einer Mindestzahl; „deutlicher Rückgang“ der Akzeptanz = mehr als 15 Prozentpunkte unter dem Wert vor 30 Tagen (`gymprint_kpi`).
- **API-Latenz** ohne `/api/ai/**`, `/api/voice/**` und Ereignisströme, die eigene Prüfpunkte haben.

**Leistung (#126, ADR 0099):** Lasttests mit Lastprofil, Bedienung und Ergebnissen in [`docs/betrieb/leistung.md`](betrieb/leistung.md); der Kurzlauf läuft wöchentlich und vor jedem Release gegen `staging`. Dashboard „Gymprint Leistung“: Anteil der Lese- und Schreibanfragen unter 200 bzw. 300 ms (SLO-Buckets von `http_server_requests_seconds`), Web Vitals aus dem Betrieb (`gymprint_web_vitals_lcp_milliseconds`, `_inp_milliseconds`, `gymprint_web_vitals_cls` je `route` und `device`), Kennzahlen für den Dauerlauf. `gymprint_ai_run_first_token_seconds` trägt `queued` (`yes` nach mehr als 500 ms Wartezeit auf einen Platz). PostgreSQL lädt `pg_stat_statements` für die Suche nach langsamen Abfragen.

**Dashboards** (Grafana, Provisioning aus `ops/monitoring/grafana/`, Ordner „Gymprint“): Überblick, KI, Sprachbefehle, Programme, Push, Kontrahenten, Sync, Gyms und Photon, Infrastruktur. Logs mit Suche nach Korrelations-ID unter „Explore“ (Loki).

**Metriken nach außen:** `/management/prometheus` beantwortet Gymprint nur mit dem Token aus `secrets/GYMPRINT_METRICS_TOKEN` (oder einer Admin-Sitzung), Caddy sperrt den Pfad von außen (404). Labels tragen nie Personen: `MetricsPrivacyFilter` ersetzt Werte, die wie UUID oder E-Mail aussehen, durch `redacted`; `MetricsPrivacyIT` prüft die Ausgabe.

**Logs:** JSON (ECS) mit `correlationId`; der Client sendet je Anfrage eine eigene `X-Request-Id`, die Antwort und Problem Details zurückgeben. Docker schreibt alle Container ins Journal (Log-Treiber `journald`), Alloy liest es und gibt es an Loki weiter (Stufe als Label, Korrelations-ID als Metadaten, Abfrageparameter aus Adressen entfernt). Aufbewahrung in Loki 14 Tage, Metriken 62 Tage.

## B7. Datensicherung und Wiederherstellung

| Was | Wie | Häufigkeit | Aufbewahrung |
|---|---|---|---|
| Datenbank `gymprint` | Vollsicherung plus kontinuierliche WAL-Archivierung (Point-in-Time-Recovery) | täglich voll, WAL laufend | 30 Tage |
| Photon-Index | keine Sicherung nötig, wird aus dem OpenStreetMap-Auszug neu aufgebaut | — | — |
| Konfiguration und Geheimnisse | im Geheimnisspeicher versioniert | bei Änderung | dauerhaft |
| Realm-Export | Realm als Code im Repository (`keycloak/realm/`, ohne Geheimnisse); wöchentlich mit dem laufenden Keycloak abgeglichen | bei Änderung, Abgleich wöchentlich | dauerhaft |

- **Umsetzung** (#125, ADR 0098): pgBackRest im eigenen Datenbank-Image (gebaut, mit Trivy geprüft und signiert wie die Anwendung). WAL-Archivierung asynchron, spätestens alle 5 Minuten (`archive_timeout` 300). repo1 im Volume `pgbackrest-repo` auf dem Server, repo2 in S3 in einem zweiten Rechenzentrum in Deutschland, beide mit aes-256-cbc verschlüsselt, Aufbewahrung zeitbasiert 30 Tage. PostgreSQL erreicht S3 über das eigene Netz `backup` mit Firewall-Regel (pgBackRest kann keinen HTTP-Proxy).
- **Zeitplan** (systemd, `bin/gymprint-backup`): Vollsicherung täglich 22:30 (außerhalb der Nachtläufe 01:00 bis 05:00), `verify` sonntags 09:00, automatische Wiederherstellungsprobe aus repo2 sonntags 10:00 (`deploy/probe.compose.yaml`: Zurückspielen, `pg_amcheck`, Gymprint ohne geplante Aufgaben in einem internen Netz starten, readiness), Kennzahlen alle 5 Minuten, Realm-Abgleich montags 07:00 (`bin/gymprint-realm-drift`, nur Pfade, keine Werte). Alarme in B10a.
- **Vor jedem Ausrollen** sichert `bin/gymprint-deploy` (inkrementell) und setzt einen benannten Wiederherstellungspunkt `release-<digest>`; scheitert das, bricht das Ausrollen ab.
- **Wiederherstellung:** Runbook [`ops/backup/RESTORE.md`](../ops/backup/RESTORE.md) mit Szenario A (Server verloren, aus repo2) und B (Fehler nach dem Ausrollen, Wiederherstellungspunkt oder Zeitpunkt). Danach legt `bin/gymprint-backup post-restore` einen Eintrag `restore_event` an: neue Sync-Epoche (Geräte senden Warteschlange, Einheiten der letzten 24 Stunden und ein laufendes Training erneut und laden neu; ältere Stände erhalten 410), keine Benachrichtigungen für Anlässe vor der Wiederherstellung, Abgleich der Konten mit Keycloak zuerst als Probelauf (Stopp bei unvollständiger Liste oder mehr als 10 Konten; Freigabe mit `bin/gymprint-backup reconcile --apply --allow N`).
- **Abstimmung mit dem Betrieb des zentralen Keycloak:** Benutzer und Passwörter liegen in der Datenbank des zentralen Keycloak und werden dort gesichert, nicht von Gymprint. Vor jeder Wiederherstellung den Stand beider Seiten abstimmen; spielt der Keycloak-Betrieb eine ältere Sicherung zurück, meldet er das dem Gymprint-Betrieb, weil der Abgleich sonst Konten als gelöscht ansieht (B10).
- Wiederherstellung quartalsweise von Hand auf der Testumgebung üben, Protokoll in [`docs/betrieb/wiederherstellungsproben.md`](betrieb/wiederherstellungsproben.md).
- **Zielwerte:** Datenverlust höchstens 15 Minuten (RPO), Wiederanlauf innerhalb von 4 Stunden (RTO).
- Offline-Daten auf den Geräten sind keine Sicherung; sie werden bei der nächsten Verbindung übertragen.

## B8. Datenschutz im Betrieb

- **Auskunft:** Personen nutzen „Daten exportieren". Für Anfragen auf anderem Weg erzeugt ein Administrator den Export im Namen der Person nach Identitätsprüfung.
- **Löschung:** Personen nutzen „Konto löschen". Gymprint löscht die Daten sofort, beendet alle Sitzungen und löscht das Konto in Keycloak. War Keycloak nicht erreichbar, versucht Gymprint es automatisch weiter (Abstand 1 Minute bis 6 Stunden); die Administration zeigt solche Löschungen unter „Benutzer“ als offene Punkte, das Log als Warnung mit der ID des Eintrags. Bleibt ein Eintrag stehen, Keycloak und den Service-Account `gymprint-admin-client` prüfen. Gelöschte Daten verschwinden aus Sicherungen nach Ablauf der Aufbewahrungsfrist.
- **Aufbewahrung** (#125, ADR 0098): Ein gemeinsamer Lauf (`RetentionJob`, nachts 03:30 UTC, `GYMPRINT_RETENTION_DAILY_CRON`; stündliche Regeln 5 Minuten nach jeder vollen Stunde, `GYMPRINT_RETENTION_HOURLY_CRON`) bereinigt alle Regeln aus der Tabelle unten. Jede Regel löscht in Stapeln zu 1.000 Zeilen je Transaktion über einen Zeitindex. Metriken je Regel: `gymprint_retention_deleted_total{rule}`, `gymprint_retention_failures_total{rule}` und `gymprint_retention_last_success_seconds{rule}` (Alarm nach 48 Stunden ohne Erfolg, B10a). Die Tabelle ist mit den Regeln im Code abgeglichen (`RetentionPoliciesIT`); eine neue Regel braucht eine Zeile hier und einen Fall in `RetentionPoliciesIT`.

  | Regel | Daten | Frist | Takt | Einstellung |
  |---|---|---|---|---|
  | `ai-runs` | Agentenläufe samt Debug-Spur und Werkzeugaufrufe (die Konversation bleibt bis „Chat leeren“) | 90 Tage | täglich | `gymprint.ai.runs.retention` |
  | `ai-usage-days` | Tagesverbrauch des KI-Kontingents je Person | 90 Tage | täglich | `gymprint.ai.runs.retention` |
  | `ai-usage-costs` | KI-Kosten je Person, Tag, Art und Modell (#254) | 25 Monate (760 Tage) | täglich | `gymprint.ai.costs-retention` |
  | `billing-records` | Meldungen des Tagesverbrauchs an Stripe (außer offenen) und Rechnungen mit Gebühren (#255) | 25 Monate (760 Tage) | täglich | `gymprint.billing.records-retention` |
  | `billing-webhook-events` | Nummern verarbeiteter Webhooks von Stripe (Idempotenz, #255) | 30 Tage | täglich | `gymprint.billing.webhook-retention` |
  | `daily-counters` | Tageszähler der Kennzahlen ohne Personenbezug | 90 Tage | täglich | `gymprint.ai.runs.retention` |
  | `idempotency-keys` | Idempotenzschlüssel der Synchronisation | 30 Tage | täglich | `gymprint.sync.idempotency-retention` |
  | `sync-changes` | Änderungsfolge der Synchronisation; ältere Stände eines Geräts erhalten danach 410 und laden neu | 90 Tage | täglich | `GYMPRINT_SYNC_CHANGE_RETENTION` |
  | `domain-events` | zugestellte Domänenereignisse der Outbox | 7 Tage | täglich | `gymprint.events.retention` |
  | `reminder-dispatches` | Versandnachweise der Erinnerungen | 30 Tage | täglich | `gymprint.reminders.retention` |
  | `rival-events` | Mitteilungen des Kontrahenten-Modus samt Bestleistungen, Reaktionen und Zustellungen | 90 Tage | täglich | `gymprint.rival.events.retention` |
  | `rival-delivery-protocol` | Zustellprotokoll (Zustand und Zeitpunkte des Sendens) wird `archived` | 7 Tage | täglich | `gymprint.rival.events.delivery-retention` |
  | `rival-reaction-sends` | Zeitpunkte gesendeter Reaktionen (Grenze je Stunde) | 1 Tag | täglich | fest |
  | `rival-pairing` | abgelaufene Kopplungstoken, Anzeigen (nach 1 Stunde) und Fehlversuche (nach dem Zählfenster) | nach Ablauf | stündlich | `gymprint.rival.pairing.code-failure-window` |
  | `invitations` | abgelaufene und zurückgezogene Einladungen | 90 Tage | täglich | `GYMPRINT_INVITATION_RETENTION` |

  Außerhalb der Anwendung: Logs 14 Tage (Loki und Journal), Metriken 62 Tage (Prometheus), Sicherungen 30 Tage (pgBackRest, B7). Gelöschte Konten verschwinden aus den Sicherungen nach deren Frist; nach einer Wiederherstellung löscht der Abgleich mit Keycloak sie erneut (B7).
- **KI:** Das Sprachmodell wird von einem externen Anbieter bezogen. Es werden nur anonymisierte Daten übermittelt (siehe technische Anforderungen 3.7.16). Der Anbieter ist frei wählbar, weil die Daten nicht zuordenbar sind; umso wichtiger ist, dass die Anonymisierung nachweislich funktioniert (Test bei jedem Wechsel, Überwachung in B6). Die Datenschutzhinweise nennen den Anbieter und das Restrisiko bei freien Texten. Bei Anbieterwechsel neue Version der Datenschutzhinweise.
- **Logs und Metriken:** Logs 14 Tage in Loki (danach gelöscht; das Journal des Servers hält sie ebenfalls höchstens 14 Tage, `MaxRetentionSec`), Metriken 62 Tage, beide auf dem Server. Metriken enthalten keine Personenbezüge (B6).
- **Standort der Daten:** Datenbank, Sicherungen und Logs liegen auf Servern in Deutschland; der zweite Sicherungsstandort liegt ebenfalls in Deutschland.
- **Gesundheitsangaben:** Körperdaten und Einschränkungen werden nur mit eigener Einwilligung verarbeitet. Ein Widerruf entfernt sie aus künftigen Läufen; in gespeicherten Momentaufnahmen früherer Vorschläge werden sie beim Widerruf geschwärzt.
- **Audio:** Sprachaufnahmen werden nur umgewandelt und danach verworfen, weder gespeichert noch protokolliert.
- **Standort:** Koordinaten werden nur für die einmalige Gym-Bestimmung verwendet, weder gespeichert noch protokolliert. Der Reverse Proxy darf Abfrageparameter des Umkreis-Endpunkts nicht in Zugriffsprotokolle schreiben.
- **Gym-Beiträge:** Im Änderungsverlauf ist die Person intern gespeichert, für andere aber nicht sichtbar. Bei Kontolöschung bleiben Beiträge anonymisiert erhalten; darauf weisen die Datenschutzhinweise hin.
- **Kontrahenten-Modus:** Grundlage ist eine eigene, versionierte Einwilligung. Ihr Widerruf beendet alle Verbindungen und löscht die eigenen Mitteilungen und Reaktionen auch bei den Kontrahenten. Geteilt wird nur, was darin genannt ist, und nur mit bestätigten, persönlich verbundenen Kontrahenten. Kontrahenten sehen den echten Anzeigenamen. Die Geschlechtsangabe aus dem Fitnessprofil wird im Rahmen dieser Einwilligung nur für die Form der Reaktionstexte genutzt und nie als Wert übermittelt. Verläufe werden nach 90 Tagen gelöscht (Mitteilungen samt Reaktionen und Zustellungen), Zustellprotokolle (Zustand und Zeitpunkte des Sendens) nach 7 Tagen; Metrik `gymprint.rival.retention`. Push-Nachrichten laufen über die Push-Dienste der Browserhersteller (verschlüsselt); auf dem Sperrbildschirm sind sie lesbar, deshalb gibt es „Details verbergen“. Administratoren sehen keine Verläufe.
- **Datenschutzhinweise, Verarbeitungsverzeichnis und Schwellwertanalyse** (#129): Die erste Produktionsfassung der Datenschutzhinweise liegt auf Deutsch und Englisch in [`docs/datenschutz/`](datenschutz/), dazu das Verzeichnis der Verarbeitungstätigkeiten und die Schwellwertanalyse zur Datenschutz-Folgenabschätzung. Der Betreiber prüft die Texte (bei Bedarf mit Datenschutzberatung) und legt sie in der Administration unter „Datenschutzhinweise“ als neue Fassung an; mit der Aktivierung stimmen alle erneut zu (veröffentlicht in #130). Bei jeder Änderung an Anbietern, Fristen oder Datenkategorien zuerst die Dateien dort anpassen, dann eine neue Fassung aktivieren.
- **Kontrahenten-Modus, Grundlage für Datenschutzhinweise und Verarbeitungsverzeichnis** (#122, übernommen in `docs/datenschutz/` mit #129):
  - *Zweck:* Mitglieder, die sich persönlich kennen, erfahren gegenseitig von Trainingsstarts und neuen Bestleistungen und können mit festen Texten reagieren, um sich gegenseitig zu motivieren.
  - *Rechtsgrundlage:* Einwilligung (Art. 6 Abs. 1 lit. a DSGVO), eigene und versionierte Fassung, unabhängig von der Einwilligung in Gesundheitsangaben (vor der Veröffentlichung rechtlich prüfen); die Geschlechtsangabe aus dem Fitnessprofil wird im Rahmen dieser Einwilligung nur für die Form der Reaktionstexte genutzt.
  - *Kategorien von Daten:* Anzeigename, Zustand des Modus (an, pausiert), Trainingsstart mit Bezeichnung des Trainingstags und Zahl der Übungen, Bestleistungen mit Übung und Wert (Wert nur, wenn geteilt), Reaktionen, Einstellungen (Ruhezeiten, Details verbergen, Stummschaltungen), Verbindungen und Blockierungen, Meldungen an die Administration. Nicht verarbeitet für den Modus: E-Mail, Gym, Standort, Körperdaten, Ernährung, Pläne, Dauer und Ende eines Trainings.
  - *Empfänger:* nur bestätigte, persönlich verbundene Kontrahenten; Push-Nachrichten verschlüsselt über die Push-Dienste der Browserhersteller (Auftragsverarbeitung bzw. technische Übermittlung, Inhalt nur mit „Details verbergen“ aus). Administratoren sehen keine Namen und keine Verläufe, nur Meldungen mit Nummern. Der KI-Trainer erhält keine Daten aus dem Modus.
  - *Fristen:* Mitteilungen, Reaktionen und Zustellungen 90 Tage, Zustellprotokolle 7 Tage, Kopplungstoken bis zur stündlichen Bereinigung nach ihrem Ablauf (gültig 15 Sekunden, Bestätigung 2 Minuten), Zeitpunkte gesendeter Reaktionen 1 Tag. Meldungen bleiben für die Bearbeitung; nach der Kontolöschung ohne die gelöschte Person.
  - *Widerruf (E-71):* jederzeit unter Einstellungen → „Kontrahenten“; beendet alle Verbindungen und löscht eigene Mitteilungen und Reaktionen auch bei den Kontrahenten, eigene Blockierungen bleiben. Pausieren löscht nichts.
  - *Kontolöschung:* zusätzlich Profil des Modus, Blockierungen durch die und gegen die Person; offene Meldungen über die Person werden geschlossen, Meldungen behalten ihr Ergebnis ohne die Person, eigene Meldungen bleiben ohne meldende Person.
  - *Auskunft:* Der Export enthält Profil des Modus, Namen der Kontrahenten, eigene Mitteilungen, eigene Reaktionen und eigene Meldungen, nie Mitteilungen oder Reaktionen anderer.
  - *Technische Maßnahmen:* Prüfmatrix A9b.7, Token nur als Prüfsumme und nur im Fragment der Adresse, keine Namen und Inhalte in Logs (geprüft in `RivalPrivacyIT`).
- **Zugriff:** Administratoren haben keine Sicht auf Fachdaten der Sportler. Direkter Datenbankzugriff ist auf benannte Betreiber beschränkt und wird protokolliert.

## B9. Sicherheit im Betrieb

- Abhängigkeits- und Image-Prüfung bei jedem Build, kritische Lücken innerhalb von 7 Tagen beheben.
- Client-Secrets und VAPID-Schlüssel jährlich oder bei Verdacht rotieren. Beim Rotieren der VAPID-Schlüssel müssen sich alle Geräte neu für Push registrieren (geschieht beim nächsten App-Start automatisch).
- **VAPID-Schlüssel wechseln** (ADR 0064): Neues Paar mit `node frontend/tools/vapid-keys.mjs` erzeugen, beide Werte im Geheimnisspeicher ersetzen und Gymprint neu starten (der Start prüft, dass die Schlüssel zusammengehören). Bestehende Abonnements gelten nur für den alten öffentlichen Schlüssel: Bis ein Gerät die App wieder öffnet, lehnen die Push-Dienste Zustellungen an es ab (Metrik `gymprint.push.deliveries`, Ergebnis `failed`). Beim Öffnen vergleicht die App den Schlüssel und abonniert neu, ohne Zutun der Person. Geräte, die lange nicht geöffnet werden, erhalten bis dahin nichts.
- Keycloak-Admin-Konsole nicht öffentlich erreichbar, Administratoren mit zweitem Faktor.
- Rate-Limits in der Anwendung (`@RateLimited`, ADR 0006) und in Keycloak (Brute-Force-Schutz), zusätzlich KI-Kontingente.
- Content Security Policy, HSTS, X-Content-Type-Options, Referrer-Policy und Permissions-Policy setzt die Anwendung (ADR 0006), Caddy ergänzt sie für eigene Antworten. Jeder E2E-Lauf bricht bei einem CSP-Verstoß ab; `bin/gymprint-smoke` prüft die Header nach jedem Ausrollen.
- **Container** (ADR 0096): kein root, Wurzeldateisystem schreibgeschützt, keine Capabilities, `no-new-privileges`, Grenzen für Speicher, CPU und Prozesse, kein Docker-Socket; Images per Digest, Image-Prüfung mit Trivy im Build. `deploy/test/check.sh` prüft das an der Compose-Datei.
- **Server:** SSH nur mit Schlüssel und nur für benannte Betreiber und den auf `bin/gymprint-deploy` beschränkten CI-Schlüssel, Firewall eingehend nur 443, 80 und eingeschränkt 22, automatische Sicherheitsupdates.
- **Geheimnisse** nur als Dateien in `secrets/` (`bin/gymprint-secret`); Tausch von Client-Geheimnissen, Datenbank-Passwort und LLM-Schlüssel ohne Unterbrechung des Trainers: [`docs/betrieb/produktion.md`](betrieb/produktion.md).
- **Ausgehend** nur über die Freigabeliste; `bin/gymprint-egress-check` nach jeder Änderung.

## B10. Störungsbehebung

| Symptom | Mögliche Ursache | Maßnahme |
|---|---|---|
| Login-Schleife oder „Invalid redirect" | Redirect-URI oder Issuer stimmt nicht mit der Domain überein | Client-Einstellungen in Keycloak und Issuer-URI in Gymprint prüfen, Proxy-Header (Forwarded) prüfen |
| Nach Login „Zugriff verweigert" | Rolle `ROLE_USER` fehlt oder Mapper fehlt | Standardrolle und Rollen-Mapper im Realm prüfen |
| KI-Schaltfläche dauerhaft rot | LLM-Anbieter nicht erreichbar, Schlüssel ungültig, Ratenlimit oder Budget erreicht | Statusseite des Anbieters, Verbindungstest im Admin-Bereich, Schlüssel und Kontingent prüfen; die übrige App läuft weiter |
| KI-Antworten brechen nach Sekunden ab | Proxy puffert oder hat kurzes Zeitlimit für SSE | Pufferung abschalten, Lese-Zeitlimit erhöhen |
| Pläne werden als Text statt gespeichert geliefert | Modell ohne Tool- oder Schema-Unterstützung | Verbindungstest, geeignetes Modell wählen, Debug-Ansicht prüfen |
| Lange Wartezeiten beim Trainer | Ratenlimit des Anbieters erreicht, Parallelität zu gering | Ratenlimit beim Anbieter erhöhen lassen, Parallelität anpassen, Kontingente senken |
| Einladung kommt nicht an | E-Mail-Versand des zentralen Keycloak, Spam-Filter, Adresse falsch | Status der Einladung prüfen, erneut senden, SMTP-Protokoll des zentralen Keycloak prüfen lassen |
| Änderungen werden auf anderem Gerät nicht sichtbar | Gerät war offline, Abgleich fehlgeschlagen, Konflikt offen | Zähler nicht übertragener Änderungen prüfen, App öffnen und online gehen, offene Konfliktentscheidung treffen |
| Keine Erinnerungen | Push-Erlaubnis fehlt, Abonnement abgelaufen, VAPID falsch, Scheduler inaktiv, Anlass abgeschaltet, falsche Zeitzone im Profil | Testbenachrichtigung, Tabelle `reminder_dispatch` (Ergebnis je Zeitpunkt), `reminder_schedule` (nächster Zeitpunkt), Sperre `reminder-dispatch` in `shedlock`, Metrik `gymprint.reminders` |
| Erinnerung zur falschen Uhrzeit | Zeitzone im Profil falsch | Zeitzone in den Einstellungen der Person prüfen |
| iOS erhält keine Push-Nachrichten | App nicht auf dem Home-Bildschirm installiert oder iOS zu alt | Installation über „Zum Home-Bildschirm", iOS 16.4 oder neuer |
| „Nicht übertragene Änderungen" bleiben stehen | Sitzung abgelaufen oder Server lehnt Operation ab | Neu anmelden; bei Ablehnung Sync-Metriken und Logs (Korrelations-ID) prüfen |
| Kein automatischer Planvorschlag | Aktualisierung beim Sportler aus, kein Signal in den Daten, Agent hat sich im Einzelfall dagegen entschieden, ein Vorschlag ist noch offen, nächtlicher Lauf fehlgeschlagen | Programm-Einstellungen der Person (über die Person selbst), protokollierte Entscheidung der letzten Nacht mit Begründung, Status des nächtlichen Laufs |
| Vorschlag „fehlgeschlagen" | Modell hält Schema oder Prüfregeln nicht ein, zu wenige ausführbare Übungen im Gym | Debug-Ansicht des Laufs (Administrator), Gerätebestand und ausführbare Übungen des Gyms prüfen |
| Viele Vorschläge nach Gerätepflege | Entprellung zu kurz | Entprellzeit erhöhen |
| Herstellerquelle pausiert | Quelle nicht erreichbar, Format geändert, Zugangsdaten abgelaufen | Ergebnis der letzten Abfragen prüfen, Zugangsdaten erneuern, Adapter an neues Format anpassen lassen, danach „Jetzt abfragen“ |
| Gerätewerte springen nach Herstellerabfrage | Herstellerwert geändert und Gym-Wert nicht als abweichend markiert | Wert im Gym bewusst setzen (wird dadurch als abweichend markiert) |
| Keine Adressvorschläge beim Anlegen eines Gyms | Photon nicht erreichbar, Index fehlt oder Ausfallschutz offen (nach 5 Fehlschlägen 30 Sekunden) | Komponente `photon` in der Gesundheitsansicht, `ops/photon/photon-index.sh status`, `docker logs photon`; Eingabe von Hand geht weiter |
| Offline angelegtes Gym ohne Koordinaten | Adresse nicht eindeutig gefunden oder Photon war beim Abgleich nicht erreichbar | Wird bis zu 10 Mal mit wachsendem Abstand erneut versucht (`geocode_attempts`, `geocode_due_at`); danach Koordinaten über die Gym-Pflege setzen |
| Gym doppelt vorhanden | Dublettenprüfung nicht getroffen (anderer Name) | Gyms im Admin-Bereich zusammenführen |
| Mutwillige Änderungen in einem Gym | Missbrauch | Änderungen über den Verlauf zurücksetzen, Person von der Gym-Pflege ausschließen |
| Sprachbefehle im Training werden schlecht erkannt | Lärm, Mikrofon verdeckt, Sprachmodell auf dem Gerät nicht geladen, keine Verbindung (nur Grundbefehle), Auswertungsmodell langsam | Näher ans Mikrofon bzw. Kopfhörer-Mikrofon nutzen, Zuhören pausieren und Sprechtaste nutzen, Modell unter „Einstellungen“ → „Sprache“ neu laden; Antwortzeit und Fehlerquote der Befehlsauswertung sowie Metriken zu „Nicht verstanden“ prüfen |
| Spracheingabe funktioniert nicht | Mikrofonfreigabe fehlt, Sprachmodell nicht oder unvollständig geladen, Gerät zu schwach | Freigabe im Browser prüfen; unter „Einstellungen“ → „Sprache“ Modell neu laden; Speicherplatz prüfen; Texteingabe und Tippen stehen immer zur Verfügung |
| Debug-Ansicht zeigt bei einem fremden Lauf keine Inhalte | Gewollt (#103, ADR 0076): Debug-Daten entstehen nur für eigene Läufe, wenn beim Absenden Debug-Freigabe und Administratorrolle bestehen | Unter „KI-Konfiguration“ → „Letzte Läufe“ stehen fremde Läufe nur mit technischen Angaben (Zeit, Zweck, Status, Fehlercode, Iterationen, Werkzeuge, Dauer, Tokens, Kennung als Hash). Zum Nachstellen die Anfrage im eigenen Chat mit eingeschalteter Freigabe wiederholen |
| Nach einer Wiederherstellung fehlen Konten oder der Abgleich stoppt (`review`, `keycloak_incomplete`) | Gymprint und der zentrale Keycloak stehen auf verschiedenen Ständen (Keycloak älter zurückgespielt, falscher Realm), oder Keycloak lieferte keine vollständige Liste | Nicht freigeben. Zuerst mit dem Betrieb des zentralen Keycloak klären, welchen Stand dessen Datenbank hat und ob der Realm stimmt (Runbook [`ops/backup/RESTORE.md`](../ops/backup/RESTORE.md), Abschnitt Keycloak); erst danach `bin/gymprint-backup reconcile --apply --allow <Anzahl>` (#125, ADR 0098). Der Realm selbst ist Code und lässt sich mit keycloak-config-cli neu anlegen, Benutzer und Passwörter nicht |
| Erstgespräch fragt Bekanntes erneut | Extraktion hat Antwort nicht zugeordnet | Debug-Ansicht des Laufs (Administrator), Gesprächsverlauf in Regressionstests aufnehmen |
| Gym wird nicht automatisch erkannt | Zustimmung oder Standortfreigabe fehlt, Ortung ungenau (z. B. in Gebäuden), Koordinaten des Gyms falsch | Einstellung und Browserfreigabe prüfen; Koordinaten des Gyms von Mitgliedern korrigieren lassen; Umkreis in der Konfiguration prüfen |
| Programm enthält nicht ausführbare Übung | Bestand oder Zuordnung im Gym falsch | Mitglieder korrigieren das Gerät im Gym selbst; danach entsteht automatisch ein Vorschlag |
| Import meldet Konflikte | Daten bereits vorhanden oder ungültiges Format | Vorschau lesen, LOCALlift-Version des Exports prüfen |
| App zeigt alte Version | Service Worker noch nicht aktualisiert | „Jetzt aktualisieren" bestätigen oder App neu starten |
| Kontrahent erhält keine Mitteilungen | Modus bei einer Seite ausgeschaltet (pausiert), Kontrahent stummgeschaltet, Ruhezeit, Benachrichtigungen nicht erlaubt, iPhone ohne Installation auf dem Home-Bildschirm, Training offline gestartet und spät nachgemeldet | In „Kontrahenten“ prüfen, ob die Mitteilung im Verlauf steht (dann liegt es an Benachrichtigungen beim Empfänger); Einstellungen beider Seiten und Testbenachrichtigung prüfen; Metriken der Outbox |
| QR-Code wird nicht erkannt | Kamera nicht freigegeben, Bildschirm zu dunkel oder spiegelt, Code gerade gewechselt oder abgelaufen, Screenshot statt Live-Code | Helligkeit erhöhen, Zahlencode eintippen, neuen Code anzeigen lassen |
| „Verbinden nicht möglich“ | Höchstzahl erreicht, Blockierung, Ausschluss, keine Internetverbindung, Bestätigung nicht innerhalb von 2 Minuten | Liste der Kontrahenten prüfen, online gehen; bei Ausschluss gibt die Administration Auskunft |
| Reaktion aus der Benachrichtigung kommt nicht an | Sitzung abgelaufen, Gerät offline | App öffnen (Reaktion wird nachgesendet), ggf. neu anmelden |
| Reaktionen kommen in falscher Form an | Geschlecht im Fitnessprofil der empfangenden Person nicht oder falsch angegeben | Fitnessprofil der empfangenden Person prüfen; bereits gesendete Reaktionen bleiben in der gesendeten Form |

## B10a. Alarme

Jeder Alarm der Überwachung (`ops/monitoring`, ADR 0097) verweist mit `runbook_url` auf seinen Eintrag hier. Kritische Alarme kommen sofort per E-Mail, Warnungen nur zwischen 7 und 22 Uhr (gesammelt). Fällt Gymprint ganz aus (GymprintDown), schweigen die Folgealarme der Anwendung. Einrichtung, Stummschalten und Testalarme: [`docs/betrieb/ueberwachung.md`](betrieb/ueberwachung.md).

### GymprintDown

kritisch, Prüfpunkt „Anwendung erreichbar“ (B6). Die Gesundheitsprüfung ist zweimal in Folge (Abstand 30 s) fehlgeschlagen.

- **Mögliche Ursachen:** Container gestoppt oder im Neustart, Speicher voll (OOM), Datenbank beim Start nicht erreichbar, Ausrollen fehlgeschlagen
- **Maßnahme:** `docker compose ps` und `docker logs gymprint-gymprint-1` (bzw. Loki, Dashboard „Überblick“); bei fehlgeschlagenem Ausrollen `bin/gymprint-deploy rollback`. Solange der Alarm feuert, schweigen die Folgealarme der Anwendung.

### GymprintHttpsDown

kritisch, Prüfpunkt „Anwendung erreichbar“ (B6). Die Prüfung über Caddy unter der echten Adresse ist zweimal in Folge fehlgeschlagen (TLS, Proxy oder Anwendung).

- **Mögliche Ursachen:** Caddy gestoppt, Zertifikat ungültig, DNS falsch, Anwendung nicht bereit
- **Maßnahme:** `docker logs gymprint-caddy-1`, `bin/gymprint-smoke`; feuert zugleich GymprintDown, dort beginnen.

### GymprintMetricsMissing

Warnung, Prüfpunkt „Anwendung erreichbar“ (B6). Der Abruf von /management/prometheus schlägt fehl (Token, Netz oder Anwendung).

- **Mögliche Ursachen:** Token in `secrets/GYMPRINT_METRICS_TOKEN` geändert, ohne Gymprint neu auszurollen; Netz `gymprint_app` fehlt; Anwendung startet gerade
- **Maßnahme:** Ziel `gymprint` unter `gymprint-monitoring status`; nach Tokenwechsel Gymprint neu ausrollen. Ohne Metriken fehlen alle Alarme der Anwendung.

### DatabasePoolSaturated

Warnung, Prüfpunkt „Datenbank“ (B6). Mehr als 80 % der Verbindungen sind belegt.

- **Mögliche Ursachen:** Lastspitze, langsame Abfragen, hängende Transaktionen, zu kleiner Pool
- **Maßnahme:** Dashboard „Infrastruktur“ (Pool, CPU), `pg_stat_activity` auf lange Transaktionen prüfen; Pool (`spring.datasource.hikari.maximum-pool-size`) nur mit Blick auf `max_connections` erhöhen.

### DatabaseDown

kritisch, Prüfpunkt „Datenbank“ (B6). postgres_exporter erreicht die Datenbank nicht.

- **Mögliche Ursachen:** PostgreSQL gestoppt, Volume voll, Passwort der Rolle `gymprint_monitor` geändert
- **Maßnahme:** `docker compose ps postgresql`, `docker logs gymprint-postgresql-1`; Speicherplatz prüfen. Meldet nur der Exporter einen Fehler, `gymprint-monitoring setup` erneut ausführen.

### KeycloakUnreachable

kritisch, Prüfpunkt „Keycloak“ (B6). Die OIDC-Konfiguration des Realms ist über den ausgehenden Proxy nicht abrufbar; Anmeldungen schlagen fehl.

- **Mögliche Ursachen:** Zentraler Keycloak ausgefallen, Domain nicht in der Freigabeliste, ausgehender Proxy gestört
- **Maßnahme:** Betrieb des zentralen Keycloak informieren; `bin/gymprint-egress-check`. Angemeldete Personen arbeiten weiter, neue Anmeldungen scheitern.

### KeycloakLoginErrorsHigh

Warnung, Prüfpunkt „Keycloak“ (B6). Mehr als 5 % der Anmeldungen über Keycloak scheitern (15 Minuten, mindestens 20 Versuche).

- **Mögliche Ursachen:** Client-Geheimnis abgelaufen oder getauscht, Redirect-URI falsch, Keycloak überlastet, Angriff auf Konten
- **Maßnahme:** Fehlercode (Label `error` von `gymprint_auth_logins_total`) im Dashboard „Überblick“, Ereignisse in Keycloak; Client in Keycloak und `GYMPRINT_OIDC_CLIENT_SECRET` prüfen (siehe Tabelle B10, Login-Schleife).

### ApiLatencyHigh

Warnung, Prüfpunkt „API-Latenz“ (B6). Das 95. Perzentil der API-Antwortzeit liegt seit 5 Minuten über 500 ms (ohne KI, Sprache und Ereignisströme, die eigene Alarme haben).

- **Mögliche Ursachen:** Langsame Datenbank, volle Pools, Garbage Collection, Lastspitze
- **Maßnahme:** Dashboard „Überblick“ (Latenz je Endpunkt), „Infrastruktur“ (CPU, Speicher, Pool); langsame Endpunkte über Loki mit Korrelations-ID verfolgen.

### ApiErrorRateHigh

kritisch, Prüfpunkt „Fehlerrate API“ (B6). Mehr als 1 % der API-Aufrufe enden seit 5 Minuten mit 5xx (mindestens 20 Aufrufe).

- **Mögliche Ursachen:** Fehler nach einem Ausrollen, Datenbank oder Dienst nicht erreichbar, volle Platte
- **Maßnahme:** Loki: `{container=~"gymprint-gymprint-.+", level="ERROR"}`, Korrelations-ID aus der Problem-Details-Antwort; bei Zusammenhang mit einem Ausrollen `bin/gymprint-deploy rollback`.

### AiRunErrorRateHigh

Warnung, Prüfpunkt „KI-Läufe“ (B6). Mehr als 10 % der Agentenläufe enden mit Fehler (15 Minuten, mindestens 5 Läufe).

- **Mögliche Ursachen:** Anbieter gestört, Schlüssel ungültig, Werkzeugfehler, Modell hält das Protokoll nicht ein
- **Maßnahme:** Dashboard „KI“ (Ausgang der Läufe, Anbieterfehler); Verbindungstest in der Administration; Debug-Ansicht eines betroffenen Laufs (ADR 0076).

### AiRunQueueWaitHigh

Warnung, Prüfpunkt „KI-Läufe“ (B6). Ein Lauf hat länger als 60 s auf einen freien Platz gewartet (Parallelität oder Ratenlimit).

- **Mögliche Ursachen:** Parallelität der Konfiguration zu gering, Ratenlimit des Anbieters, viele gleichzeitige Läufe
- **Maßnahme:** Dashboard „KI“ (Warteschlange, Ratenlimit-Treffer); Parallelität in der KI-Konfiguration anpassen oder Ratenlimit beim Anbieter erhöhen lassen (Tabelle B10).

### LlmProviderErrorRateHigh

Warnung, Prüfpunkt „LLM-Anbieter“ (B6). Mehr als 5 % der Modellaufrufe scheitern (10 Minuten, mindestens 10 Aufrufe).

- **Mögliche Ursachen:** Störung beim Anbieter, Ratenlimit, Schlüssel abgelaufen, Freigabeliste
- **Maßnahme:** Statusseite des Anbieters, Dashboard „KI“ (Fehler je Zweck, Ausfallschutz); Verbindungstest. Die übrige App läuft weiter.

### LlmCostOverBudget

kritisch, Prüfpunkt „LLM-Anbieter“ (B6). Tokens mal Preis je Modell (gymprint.ai.costs) übersteigen das Monatsbudget.

- **Mögliche Ursachen:** Mehr Nutzung als geplant, Schleifen eines Werkzeugs, falscher Preis in `gymprint.ai.costs`
- **Maßnahme:** Dashboard „KI“ (Kosten je Zweck und Modell); Kontingente senken oder Budget (`GYMPRINT_AI_MONTHLY_BUDGET`) bewusst anheben; notfalls KI über den globalen Schalter abschalten. Rechnung des Anbieters ist maßgeblich, der Alarm schätzt über 30 Tage.

### LlmCostForecastOverBudget

Warnung, Prüfpunkt „LLM-Anbieter“ (B6). Beim Verbrauch der letzten 24 Stunden wird das Monatsbudget überschritten.

- **Mögliche Ursachen:** Verbrauch der letzten 24 Stunden hochgerechnet über dem Budget
- **Maßnahme:** Wie LlmCostOverBudget, aber vorbeugend: Ursache des Anstiegs im Dashboard „KI“ suchen.

### LlmModelWithoutPrice

Warnung, Prüfpunkt „LLM-Anbieter“ (B6). Für das Modell fehlt ein Preis in gymprint.ai.costs.prices; seine Kosten fehlen im Budgetalarm.

- **Mögliche Ursachen:** Neues Modell in der KI-Konfiguration ohne Eintrag in `gymprint.ai.costs.prices`
- **Maßnahme:** Preis des Modells in `application.yml` (bzw. per Umgebung) ergänzen und ausrollen; bis dahin fehlen seine Kosten im Budgetalarm.

### AnonymizationCheckFailed

kritisch, Prüfpunkt „Anonymisierung“ (B6). Eine Anfrage an den KI-Anbieter wurde gesperrt oder der Kanarientest hat eine Markierung gefunden. Jede einzelne zählt.

- **Mögliche Ursachen:** `not_anonymized`: Anfrage ohne Anonymisierung gesperrt (Programmfehler); `excluded_content`: ausgeschlossener Inhalt erreicht den Prompt; `canary_leak`: Verbindungstest fand eine Markierung in der Antwort
- **Maßnahme:** Sofort prüfen, Label `check` beachten. Es wurde nichts übertragen, wenn die Prüfung vor dem Senden griff (`not_anonymized`, `excluded_content`). Bei `canary_leak` das Modell nicht aktivieren. Ursache im Code beheben, Kanarientest `AnonymizationIT` ergänzen (ADR 0070).

### VoiceInterpretSlow

Warnung, Prüfpunkt „Befehlsauswertung“ (B6). Die mittlere Antwortzeit der Befehlsauswertung liegt über 1,5 s (15 Minuten, mindestens 10 Befehle).

- **Mögliche Ursachen:** Anbieter langsam, Modell zu groß, Warteschlange voll
- **Maßnahme:** Dashboard „Sprachbefehle“; kleineres Modell für den Zweck `VOICE_COMMAND` wählen. Die App fällt nach 1,5 s auf die Grundbefehle zurück.

### VoiceFallbackHigh

Warnung, Prüfpunkt „Befehlsauswertung“ (B6). Mehr als 20 % der Befehle, die den Server erreichen, sind nicht innerhalb von 1,5 s ausgewertet (der Client nimmt dann die Grundbefehle).

- **Mögliche Ursachen:** Wie VoiceInterpretSlow, zusätzlich Fehler oder unsichere Auswertungen
- **Maßnahme:** Dashboard „Sprachbefehle“ (Ausgänge, Antwortzeit); Anbieter und Modell prüfen.

### ProgramAutomationStalled

Warnung, Prüfpunkt „Nächtliche Programmprüfung“ (B6). Der Takt der nächtlichen Prüfung (alle 10 Minuten) ist seit über 30 Minuten nicht durchgelaufen.

- **Mögliche Ursachen:** Anwendung hängt, ShedLock-Sperre `program-automation` nicht freigegeben, Zeitplan abgeschaltet
- **Maßnahme:** Tabelle `shedlock` (Eintrag `program-automation`, `lock_until`), Logs des `ProgramAutomationJob`; Zeitplan `gymprint.program.automation`.

### ProgramNightlyErrorRateHigh

Warnung, Prüfpunkt „Nächtliche Programmprüfung“ (B6). Mehr als 5 % der nächtlichen Entscheidungen blieben offen (Trainer nicht verfügbar oder Fehler; 12 Stunden, mindestens 20).

- **Mögliche Ursachen:** Trainer in der Nacht nicht verfügbar (Anbieter, Kontingent), Fehler in einzelnen Entscheidungen
- **Maßnahme:** Dashboard „Programme“ (Entscheidungen je Ausgang); Anbieterstatus der Nacht. Offene Entscheidungen holt die nächste Nacht nach.

### GeocodingUnavailable

Warnung, Prüfpunkt „Photon“ (B6). Adressvorschläge und Rückwärtssuche fallen aus; die Eingabe von Hand geht weiter.

- **Mögliche Ursachen:** Photon gestoppt, Index fehlt, Ausfallschutz offen
- **Maßnahme:** `ops/photon/photon-index.sh status`, `docker logs gymprint-photon-1` (Tabelle B10, keine Adressvorschläge).

### GeocodingSlow

Warnung, Prüfpunkt „Photon“ (B6). Das 95. Perzentil der Antwortzeit von Photon liegt über 1 s.

- **Mögliche Ursachen:** Photon ohne genug Speicher, Index-Wechsel läuft
- **Maßnahme:** Dashboard „Gyms und Photon“; Speicher von Photon prüfen (B2).

### GeocodingIndexOld

Warnung, Prüfpunkt „Photon“ (B6). Der Index ist älter als 60 Tage; der monatliche Wechsel (gymprint-photon-index.timer) läuft nicht.

- **Mögliche Ursachen:** Timer `gymprint-photon-index.timer` aus oder fehlgeschlagen, Download des Auszugs gescheitert
- **Maßnahme:** `systemctl status gymprint-photon-index.timer`, `journalctl -u gymprint-photon-index`; Wechsel von Hand nach `ops/photon/` anstoßen.

### GymAbuseReportStale

Warnung, Prüfpunkt „Gym-Moderation“ (B6). Eine Meldung zu einem Gym wartet seit über 7 Tagen auf die Administration.

- **Mögliche Ursachen:** Meldungen in der Administration nicht bearbeitet
- **Maßnahme:** Administration → Moderation; Meldungen prüfen und entscheiden.

### PushDeliveryRateLow

Warnung, Prüfpunkt „Push-Versand“ (B6). Weniger als 90 % der Benachrichtigungen wurden vom Push-Dienst angenommen (1 Stunde, mindestens 20; abgelaufene Abonnements zählen nicht).

- **Mögliche Ursachen:** VAPID-Schlüssel getauscht (Geräte noch nicht neu abonniert), Push-Dienst gestört, Freigabeliste
- **Maßnahme:** Dashboard „Push“ (Ergebnis je Dienst); nach VAPID-Wechsel normal (B9). `bin/gymprint-egress-check` für die Push-Dienste.

### ReminderMissed

Warnung, Prüfpunkt „Erinnerungen“ (B6). Der Versand der Erinnerungen ist ausgefallen; mindestens eine Erinnerung kam zu spät und wurde übersprungen.

- **Mögliche Ursachen:** Anwendung war beim Zeitpunkt nicht erreichbar, Sperre `reminder-dispatch` hing
- **Maßnahme:** Zeitraum des Ausfalls prüfen; Tabelle `reminder_dispatch` (Ergebnis `missed`). Verpasste Erinnerungen werden nicht nachgeschickt (ADR 0065).

### ReminderDelayed

Warnung, Prüfpunkt „Erinnerungen“ (B6). Eine Erinnerung ging mehr als 2 Minuten nach ihrem Zeitpunkt hinaus.

- **Mögliche Ursachen:** Lastspitze zur vollen Stunde, langsamer Push-Versand
- **Maßnahme:** Dashboard „Push“ (Verspätung); bei Dauerzustand Zeitplan und Push-Dienste prüfen.

### RivalPushLatencyHigh

Warnung, Prüfpunkt „Kontrahenten-Mitteilungen“ (B6). Zwischen Ereignis und Versand vergehen beim 95. Perzentil mehr als 10 s.

- **Mögliche Ursachen:** Outbox staut sich, Push-Dienste langsam
- **Maßnahme:** Dashboard „Kontrahenten“; zugleich RivalOutboxBacklog bzw. DomainEventBacklog prüfen.

### RivalOutboxBacklog

Warnung, Prüfpunkt „Kontrahenten-Mitteilungen“ (B6). Die älteste offene Zustellung oder fällige Sammlung ist älter als 1 Minute.

- **Mögliche Ursachen:** Versand hängt, Fehler beim Zustellen, Sperre des Versands nicht freigegeben
- **Maßnahme:** Dashboard „Kontrahenten“ (Rückstau, Zustellungen); Logs von `RivalDispatcher`; Tabellen `rival_delivery` (pending) und `rival_event` (collecting).

### DomainEventBacklog

Warnung, Prüfpunkt „Kontrahenten-Mitteilungen“ (B6). Das älteste nicht zugestellte Ereignis der Outbox (Mitteilungen, Statistik, Gyms) ist älter als 1 Minute.

- **Mögliche Ursachen:** Verarbeitung eines Ereignisses scheitert wiederholt oder läuft lange
- **Maßnahme:** Tabelle der Outbox (älteste offene Einträge, Typ), Logs des `OutboxDispatcher`.

### DomainEventsFailed

Warnung, Prüfpunkt „Kontrahenten-Mitteilungen“ (B6). Ereignisse wurden nach allen Versuchen nicht zugestellt und bleiben liegen.

- **Mögliche Ursachen:** Empfänger eines Ereignisses wirft dauerhaft einen Fehler
- **Maßnahme:** Fehlgeschlagene Einträge der Outbox und Logs (Korrelations-ID) prüfen; nach der Korrektur erneut zustellen.

### RivalDeliveryRateLow

Warnung, Prüfpunkt „Kontrahenten-Mitteilungen“ (B6). Weniger als 90 % der Mitteilungen erreichten ein Gerät (1 Stunde, mindestens 20).

- **Mögliche Ursachen:** Push-Dienste lehnen ab (abgelaufene Abonnements, VAPID), Freigabeliste
- **Maßnahme:** Dashboard „Kontrahenten“ und „Push“; wie PushDeliveryRateLow.

### RivalPairingCodeFailuresSpike

Warnung, Prüfpunkt „Kontrahenten-Mitteilungen“ (B6). Auffällige Häufung von Fehlversuchen beim Verbinden (Hinweis auf Raten von Codes).

- **Mögliche Ursachen:** Raten von Zahlencodes, fehlerhafter Client
- **Maßnahme:** Ratenbegrenzung `gymprint.rival.pairing` greift; Anfragen nach Quelle in Caddy prüfen; bei Missbrauch Personen ausschließen (ADR 0094).

### SyncRejectionsRising

Warnung, Prüfpunkt „Sync-Fehler“ (B6). Deutlich mehr abgelehnte Operationen als im Mittel der letzten 7 Tage (mehr als das Dreifache, mindestens 20).

- **Mögliche Ursachen:** Neuer Client mit fehlerhaften Operationen, Validierung verschärft, Schemaänderung
- **Maßnahme:** Dashboard „Sync“ (Ablehnungen je Entität und Grund); betroffene Version des Clients bestimmen.

### SyncOperationsFailing

Warnung, Prüfpunkt „Sync-Fehler“ (B6). Operationen scheitern unerwartet und werden vom Gerät wiederholt (Logs mit Korrelations-ID prüfen).

- **Mögliche Ursachen:** Programmfehler in einem `SyncHandler`, Datenbankfehler
- **Maßnahme:** Loki nach Fehlern mit Logger `SyncService` bzw. der Korrelations-ID; Dashboard „Sync“.

### ProgramProposalFailureRateHigh

Warnung, Prüfpunkt „Programmvorschläge“ (B6). Mehr als 5 % der Programmvorschläge sind fehlgeschlagen (6 Stunden, mindestens 10).

- **Mögliche Ursachen:** Modell hält Schema oder Prüfregeln nicht ein, zu wenige ausführbare Übungen
- **Maßnahme:** Debug-Ansicht eines fehlgeschlagenen Laufs, Dashboard „Programme“ (Tabelle B10, Vorschlag fehlgeschlagen).

### ProgramProposalStuck

Warnung, Prüfpunkt „Programmvorschläge“ (B6). Vorschläge sind seit über 30 Minuten in Erstellung (TNFA-11 verlangt 2 Minuten bzw. bis 7 Uhr).

- **Mögliche Ursachen:** Hintergrundaufgabe abgebrochen (Neustart während der Erstellung), Warteschlange voll
- **Maßnahme:** Dashboard „Programme“; Tabelle `plan_proposal` mit Status `generating` prüfen. Ein Vorschlag, dessen Erstellung ein Neustart abgebrochen hat, bleibt in diesem Zustand und sperrt neue Anforderungen der Person: von einem benannten Betreiber auf `failed` setzen lassen (B8).

### ProgramNightlyLate

Warnung, Prüfpunkt „Programmvorschläge“ (B6). Mindestens eine nächtliche Entscheidung fiel erst nach 7 Uhr Ortszeit (TNFA-11).

- **Mögliche Ursachen:** Zu viele Personen für das Zeitfenster, langsamer Anbieter, später Start
- **Maßnahme:** Dashboard „Programme“ (Dauer, Reserve); Parallelität oder Zeitfenster (`program_rules`) anpassen.

### GymChangesSpike

Warnung, Prüfpunkt „Gym-Pflege“ (B6). Ungewöhnlicher Anstieg der Gym-Pflege (mehr als das Dreifache des Mittels der letzten 7 Tage, mindestens 50); Verlauf auf Missbrauch prüfen.

- **Mögliche Ursachen:** Mutwillige Änderungen, Sammelpflege eines Gyms, fehlerhafter Client
- **Maßnahme:** Verlauf der betroffenen Gyms prüfen, ggf. zurücksetzen und Personen ausschließen (Tabelle B10, mutwillige Änderungen).

### GymAbuseReportsSpike

Warnung, Prüfpunkt „Gym-Pflege“ (B6). Ungewöhnlicher Anstieg der Meldungen zu Gyms (mehr als das Dreifache des Mittels, mindestens 10).

- **Mögliche Ursachen:** Missbrauch in einem Gym, Kampagne gegen ein Gym
- **Maßnahme:** Administration → Moderation; Meldungen nach Gym sichten.

### GymReportsOverdue

Warnung, Prüfpunkt „Gym-Pflege“ (B6). Offene Meldungen warten seit über 7 Tagen auf die Administration.

- **Mögliche Ursachen:** Meldungen nicht bearbeitet
- **Maßnahme:** Administration → Moderation.

### ProposalAcceptanceDropped

Warnung, Prüfpunkt „Akzeptanz“ (B6). Die Annahmequote (ganz oder teilweise, 30 Tage) liegt mehr als 15 Prozentpunkte unter der des Vormonats: Qualität des Modells oder der Regeln prüfen.

- **Mögliche Ursachen:** Neues Modell oder neue Regeln mit schlechteren Vorschlägen, geänderter Prompt
- **Maßnahme:** Dashboard „Programme“ (Annahmequote, Ablehnungsgründe); letzte Änderungen an Modell, `program_rules` oder Prompt prüfen und ggf. zurücknehmen.

### BackupFullMissing

kritisch, Prüfpunkt „Datensicherung“ (B6). Die tägliche Vollsicherung in repo1 oder ihre Kopie in repo2 ist älter als 26 Stunden.

- **Mögliche Ursachen:** Timer `gymprint-backup-full.timer` aus, Lauf abgebrochen (Speicher, Sperre), repo2 nicht erreichbar (Firewall, Zugangsdaten, Kontingent)
- **Maßnahme:** `journalctl -u gymprint-backup@full`, `systemctl list-timers 'gymprint-backup*'`; Lauf von Hand mit `bin/gymprint-backup full`. Bei repo2: Netz `gymprint_backup` und Freigabe in der Firewall, `secrets-backup/GYMPRINT_BACKUP_S3_*`.

### WalArchivingFailing

kritisch, Prüfpunkt „Datensicherung“ (B6). Seit mehr als 10 Minuten wird keine WAL-Datei archiviert, der letzte Versuch ist fehlgeschlagen.

- **Mögliche Ursachen:** repo1-Volume voll, Schlüssel geändert ohne Neustart, Stanza fehlt (`stanza` nicht ausgeführt), Spool voll
- **Maßnahme:** `docker logs gymprint-postgresql-1` (Meldungen von `archive-push`), `bin/gymprint-backup stanza`. Nicht archivierte WAL-Dateien bleiben in `pg_wal` und füllen das Datenbank-Volume: zügig beheben (DiskSpaceLow beobachten).

### BackupVerifyFailed

kritisch, Prüfpunkt „Datensicherung“ (B6). `pgbackrest verify` hat fehlerhafte Dateien gefunden.

- **Mögliche Ursachen:** beschädigtes Volume, unvollständige Übertragung nach repo2, manuell gelöschte Dateien im Repository
- **Maßnahme:** Ausgabe in `journalctl -u gymprint-backup@verify`; sofort eine neue Vollsicherung (`bin/gymprint-backup full`) und danach `verify` erneut. Bis dahin gilt die betroffene Sicherung als unbrauchbar.

### RestoreProbeFailed

kritisch, Prüfpunkt „Datensicherung“ (B6). Die wöchentliche Wiederherstellungsprobe ist fehlgeschlagen oder seit mehr als 8 Tagen nicht gelaufen.

- **Mögliche Ursachen:** Sicherung in repo2 unvollständig, Schlüssel für repo2 falsch, Image von Gymprint startet nicht gegen den Stand der Sicherung, Timer aus
- **Maßnahme:** `journalctl -u gymprint-backup@probe` zeigt den Schritt (Zurückspielen, pg_amcheck, Schema, Start); Probe von Hand mit `bin/gymprint-backup probe`, aus repo1 mit `--repo 1`. Reste entfernt `docker compose -p gymprint-probe down -v`.

### BackupRepoFull

Warnung, Prüfpunkt „Datensicherung“ (B6). Ein Repository ist zu mehr als 80 % belegt.

- **Mögliche Ursachen:** Datenbank gewachsen, Aufbewahrung von 30 Tagen größer als geplant, Kontingent in repo2 zu klein (`GYMPRINT_BACKUP_REPO2_QUOTA_BYTES`)
- **Maßnahme:** `docker compose exec postgresql pgbackrest --stanza=gymprint info`; Volume bzw. Kontingent vergrößern. Die Aufbewahrung nicht unter 30 Tage senken (Zusage in B7).

### BackupMetricsStale

Warnung, Prüfpunkt „Datensicherung“ (B6). `bin/gymprint-backup metrics` läuft seit mehr als 15 Minuten nicht.

- **Mögliche Ursachen:** Timer `gymprint-backup-metrics.timer` aus, Sperre durch einen langen Lauf, Datenbank-Container gestoppt
- **Maßnahme:** `systemctl status gymprint-backup-metrics.timer`, `journalctl -u gymprint-backup@metrics`. Solange der Alarm feuert, sehen die übrigen Alarme der Datensicherung nur den alten Stand.

### RealmDrift

Warnung, Prüfpunkt „Datensicherung“ (B6). Der wöchentliche Realm-Export unterscheidet sich von `keycloak/realm/gymprint.yaml`.

- **Mögliche Ursachen:** Einstellung in der Konsole geändert, Release ohne erneutes Anwenden von keycloak-config-cli, `/opt/gymprint/keycloak/gymprint.yaml` nicht nachgezogen
- **Maßnahme:** `journalctl -u gymprint-realm-drift` nennt die Pfade; keycloak-config-cli erneut anwenden (`docs/betrieb/keycloak.md`) oder die Änderung ins Repository übernehmen. Exporte liegen unter `/opt/gymprint/backups/realm/`.

### ManufacturerSourcePaused

Warnung, Prüfpunkt „Herstellerabfrage (Ausbaustufe 2)“ (B6). Mindestens eine Herstellerquelle ist pausiert: dreimal in Folge fehlgeschlagen (ADR 0105) oder von Hand angehalten. Ihre Daten bleiben auf dem letzten Stand, Geräte zeigen weiter „Herstellerdaten, Stand …“.

- **Mögliche Ursachen:** Datei mit geändertem Aufbau (Spalten fehlen, Formeln, HTML), Feed nicht erreichbar oder nicht freigegeben, Zugangsdaten abgelaufen (`credentials-rejected`) oder fehlen im Geheimnisspeicher, Abrufgrenze der Quelle
- **Maßnahme:** Administration → Herstellerquellen, Protokoll der Quelle (Grund je Lauf). Datei: korrigierte Fassung hochladen (Probelauf), dann „Jetzt abfragen“. Feed: Host in `egress.local.txt` und `GYMPRINT_GYM_MANUFACTURER_SYNC_ALLOWED_HOSTS`, Zugangsdaten mit `bin/gymprint-secret`; danach „Jetzt abfragen“ (ein Erfolg hebt die Pause auf) oder „Fortsetzen“. Bleibt eine Quelle dauerhaft aus, beim Hersteller nachfragen (docs/hersteller/quellen.md).

### CatalogReviewStale

Warnung, Prüfpunkt „Herstellerabfrage (Ausbaustufe 2)“ (B6). Der älteste offene Prüfpunkt des Gerätekatalogs (unbekannter Gerätetyp, unsichere Übung, wahrscheinliche Dublette eines Mitgliederdatensatzes) ist älter als 14 Tage.

- **Mögliche Ursachen:** neue Herstellerdatei mit vielen unbekannten Typen, Prüfliste nicht bearbeitet
- **Maßnahme:** Administration → Prüfliste, Art „Herstellerdaten“ (unbekannte Typen aus Quellen, Übungen, Dubletten; sichere Vorschläge gesammelt freigeben), unbekannte Typen von Mitgliederdatensätzen unter Gerätetypen abarbeiten. Bis zur Freigabe sind Modelle ohne Typ nicht auffindbar und unsichere Übungen fehlen am Gerät.

### RetentionStalled

Warnung, Prüfpunkt „Aufbewahrung“ (B6). Eine Aufbewahrungsregel (B8) hat seit mehr als 48 Stunden nicht erfolgreich gelöscht.

- **Mögliche Ursachen:** Lauf scheitert (Log `Aufbewahrung … fehlgeschlagen` mit Regelname), Sperre `retention-daily` hängt, Zeitplan auf `-` gesetzt
- **Maßnahme:** Loki nach `RetentionJob` filtern, `gymprint_retention_failures_total{rule=…}`; die Regel löscht beim nächsten Lauf alles Fällige nach, in Stapeln zu 1.000.

### DiskSpaceLow

Warnung, Prüfpunkt „Speicherplatz“ (B6). Das Dateisystem mit den Volumes (Datenbank, Logs) ist zu mehr als 80 % belegt.

- **Mögliche Ursachen:** Datenbank gewachsen, Logs, alte Images, Sicherungen auf dem Server
- **Maßnahme:** `df -h`, `docker system df`; alte Images entfernen (`docker image prune`), Aufbewahrung prüfen; Volume vergrößern.

### CertificateExpiresSoon

Warnung, Prüfpunkt „Zertifikate“ (B6). Caddy hat das Zertifikat nicht rechtzeitig erneuert (Ablauf in weniger als 14 Tagen).

- **Mögliche Ursachen:** ACME-Erneuerung scheitert (Port 80 gesperrt, DNS, Ratenlimit von Let's Encrypt)
- **Maßnahme:** `docker logs gymprint-caddy-1` nach ACME-Fehlern; Port 80 und DNS prüfen.

### MonitoringTargetDown

Warnung, Prüfpunkt „Überwachung“ (B6). Ein Exporter oder Dienst der Überwachung liefert keine Werte; Alarme auf seiner Grundlage fehlen.

- **Mögliche Ursachen:** Exporter gestoppt, Rolle `gymprint_monitor` fehlt, Netz fehlt
- **Maßnahme:** `gymprint-monitoring status`; Dienst neu starten (`gymprint-monitoring up`).

### AlertmanagerNotificationsFailing

kritisch, Prüfpunkt „Überwachung“ (B6). Alertmanager kann Benachrichtigungen nicht versenden (SMTP prüfen).

- **Mögliche Ursachen:** SMTP-Passwort falsch, Server nicht erreichbar, Absender abgelehnt
- **Maßnahme:** `docker logs gymprint-monitoring-alertmanager-1`; `secrets/GYMPRINT_SMTP_PASSWORD` und `monitoring.env` prüfen, danach `gymprint-monitoring test-alert`. Alarme sind solange nur in Grafana sichtbar.

### PrometheusRuleFailures

Warnung, Prüfpunkt „Überwachung“ (B6). Mindestens eine Alarmregel lässt sich nicht auswerten.

- **Mögliche Ursachen:** Fehlerhafte Regel nach einer Änderung
- **Maßnahme:** Prometheus → Status → Rules; `ops/monitoring/test/check.sh` vor jeder Änderung.

### GymprintUnreachableFromOutside

kritisch, Prüfpunkt „Anwendung erreichbar“ (B6). Die Prüfung vom zweiten Standort ist zweimal in Folge (Abstand 30 s) fehlgeschlagen: Server, Netz, DNS, TLS oder Caddy.

- **Mögliche Ursachen:** Server, Netz oder Rechenzentrum ausgefallen, DNS, Firewall, Caddy
- **Maßnahme:** Kommt von der Prüfung von außen. Erreichbarkeit des Servers per SSH prüfen; fehlt zugleich jede Mail der Überwachung auf dem Server, ist der Server selbst betroffen (Hoster). Sonst wie GymprintHttpsDown.

## B11. Rollen und Verantwortlichkeiten im Betrieb

| Aufgabe | Verantwortlich |
|---|---|
| Server, Container, Netzwerk, Zertifikate | Betreiber |
| Datenbank, Sicherung, Wiederherstellung | Betreiber |
| Keycloak (Realm, Clients, Benutzer, Theme) | Betreiber, Benutzerpflege durch Administratoren |
| Übungsbibliothek, Gerätekatalog, Gym-Vorlagen, Herstellerquellen und Prüfliste, Moderation, KI-Konfiguration, Planaktualisierung, Datenschutzhinweise | Administratoren |
| Gyms und Gerätebestand aktuell halten | alle Mitglieder gemeinsam |
| Klärung der Nutzungsrechte an Herstellerdaten | Betreiber |
| Releases und Updates | Entwicklung und Betreiber gemeinsam |
| Bearbeitung von Feedback (GitHub Issues) | Entwicklung |
