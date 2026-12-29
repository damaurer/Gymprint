# Gymprint – Aufbau der Oberfläche (Responsive Design, Mobile First)

| Feld | Inhalt |
|---|---|
| Dokument | Textuelle Beschreibung des geplanten Oberflächenaufbaus |
| Stand | 12.11.2026, Entwurf 0.1 |
| Grundlage | Eigenes Gymprint-Designsystem (zu erstellen), [Fachliche Anforderungen](01-fachliche-anforderungen.md) |

Dieses Dokument beschreibt den Aufbau ausschließlich in Worten. Es enthält bewusst keine Bilder, Wireframes, HTML-Vorlagen oder Code.

---

## 1. Leitgedanke

Gymprint wird zuerst für das Smartphone in der Hand im Studio entworfen: eine Hand frei, verschwitzte Finger, wechselndes Licht, kurze Blicke zwischen zwei Sätzen. Jeder Bildschirm wird zuerst für eine Breite von 360 Pixeln gestaltet und funktioniert ab 320 Pixeln. Größere Bildschirme erhalten **zusätzliche** Spalten und Informationen, aber keine anderen Abläufe. Was auf dem Smartphone funktioniert, bleibt auf dem Desktop gleich bedienbar; der Desktop ist eine Erweiterung, keine eigene App.

Drei Grundsätze:

1. **Eine Hauptaufgabe pro Bildschirm.** Auf dem Smartphone steht immer die eine Sache im Mittelpunkt, die jetzt zu tun ist (der aktive Satz, die verbleibenden Kalorien, der nächste Plan).
2. **Daumenzone zuerst.** Alle primären Aktionen liegen im unteren Viertel des Bildschirms.
3. **Progressive Erweiterung.** Mit mehr Platz kommen Nebenspalten, Detailbereiche und Tastaturkürzel hinzu. Inhalte werden nie nur auf großen Bildschirmen angeboten, wenn sie fachlich auch mobil gebraucht werden.

---

## 2. Gestaltungsgrundlage (eigenes Gymprint-Design)

Gymprint erhält ein **eigenes Designsystem**. Das Design wird mit **Claude Design** erstellt und dort **vollständig generiert**: Farben, Schriften, Symbole, Logo, Tokens, Komponenten und alle Bildschirme. Grundlage der Generierung sind ausschließlich die in diesen Planungsdokumenten festgelegten Funktionen (fachliche Anforderungen, Bildschirme in Abschnitt 5, Bausteine in Abschnitt 6) und die folgenden Gestaltungsregeln. Es gibt keine von Hand erstellten Vorlagen. Übernommen werden nur die Erfahrungen, die sich im Studio bewährt haben, als **verbindliche Gestaltungsregeln**:

| Regel | Vorgabe |
|---|---|
| Kontrast | Hoher Kontrast in hellem und dunklem Design; Kennzahlen im Training mindestens 7:1 |
| Kennzahlen | Eine dominante Kennzahl pro Bereich; große Werte mit kleiner Einheit daneben (z. B. große „120“ neben kleinem „KG“) |
| Akzent | Eine Akzentfarbe für die eine Aktion, die jetzt zu tun ist; nicht für Dekoration |
| Zustände | Zustände nie nur über Farbe, immer zusätzlich über Text, Symbol oder Form |
| Flächen | Gliederung über Flächen und Abstände; Linien nur, wo sie Lesbarkeit verbessern |
| Rundungen | Einheitliches, zurückhaltendes Rundungsmaß; voll gerundet nur für Chips und Mikrofonfläche |
| Schrift | Eine gut lesbare Schrift mit deutlich unterscheidbaren Ziffern (tabellarische Ziffern für Timer und Zahlen), lokal ausgeliefert für Offline-Betrieb |
| Symbole | Ein einheitlicher Symbolsatz, lokal ausgeliefert |
| Bewegung | Kurze, funktionale Übergänge; vollständig abschaltbar über „Bewegung reduzieren“ |
| Designs | Hell und dunkel gleichwertig, Standard folgt der Systemeinstellung |

Ablauf: Zuerst entsteht in Claude Design das Designsystem (Tokens und Komponenten), danach werden die Bildschirme aus Abschnitt 5 je Größenklasse (Smartphone, Tablet, Desktop) in hell und dunkel generiert und gegen die Anforderungen geprüft. Jede Funktion aus den fachlichen Anforderungen muss in mindestens einem Bildschirm vorkommen; Funktionen, die hier nicht beschrieben sind, werden nicht hinzugeneriert. Das Ergebnis ist die verbindliche Vorlage für die Angular-Umsetzung, die Tokens werden als versionierte Quelle übernommen.

Lieferumfang aus Claude Design: Token-Liste (Farben, Typografie, Abstände, Rundungen, Schatten bzw. Ebenen, Bewegung), Komponentenbibliothek für die Bausteine aus Abschnitt 6, Logo und App-Icons (inklusive maskierbarer Variante), Theme für die Keycloak-Anmeldeseite.

Alle Werte werden als Design-Tokens (CSS Custom Properties) zentral definiert. Komponenten verwenden ausschließlich Tokens, nie feste Farbwerte. Das Umschalten zwischen hell und dunkel tauscht nur die Token-Werte.

**Abstandsraster:** Vielfache von 4 Pixeln. Seitenrand auf dem Smartphone 16 Pixel, ab Tablet 24 Pixel, ab Desktop 32 Pixel. Abstand zwischen Listeneinträgen 16 Pixel statt Trennlinien.

**Typografische Skala:** Fließend mit der Bildschirmbreite skaliert (zwischen einem Mindest- und Höchstwert), damit Kennzahlen auf dem Smartphone groß genug und auf dem Desktop nicht übergroß sind. Grundschrift mindestens 16 Pixel, damit iOS beim Antippen von Eingabefeldern nicht zoomt.

---

## 3. Haltepunkte (Breakpoints)

Die Gestaltung startet ohne Medienabfrage für die kleinste Breite. Erweiterungen kommen jeweils ab einer Mindestbreite hinzu.

| Stufe | Ab Breite | Typisches Gerät | Navigation | Inhaltsraster |
|---|---|---|---|---|
| S (Basis) | 0 px (getestet ab 320) | Smartphone hochkant | Bottom-Navigation | eine Spalte |
| M | 600 px | großes Smartphone quer, kleines Tablet | Bottom-Navigation | eine Spalte, Karten in zwei Spalten |
| L | 900 px | Tablet quer, kleines Notebook | Navigationsschiene links (nur Symbole mit kurzer Beschriftung) | Liste und Detail nebeneinander |
| XL | 1200 px | Desktop | Seitenleiste links ausgeklappt (Symbol und Text) | bis zu drei Spalten, Inhalt maximal 1440 px breit und zentriert |

Zusätzlich werden **Container-Abfragen** für Komponenten genutzt: Eine Karte entscheidet anhand ihrer eigenen Breite, ob sie Kennzahlen untereinander oder nebeneinander zeigt. So funktioniert dieselbe Karte im Dashboard, in der Seitenspalte und im Detailbereich.

Weitere Anpassungen:

- **Querformat auf dem Smartphone** (geringe Höhe): Kopfzeile wird kompakter, im aktiven Training stehen Satzwerte und Bedienknöpfe nebeneinander statt untereinander.
- **Sichere Bereiche** (Notch, Home-Indikator) werden über die Safe-Area-Abstände berücksichtigt, vor allem für die Bottom-Navigation und schwebende Leisten.
- **Bevorzugte Bewegung:** Bei „Bewegung reduzieren" entfallen Übergänge und das Schimmern der KI-Schaltfläche wird durch eine statische Farbmarkierung ersetzt.
- **Zeigerart:** Bei feinem Zeiger (Maus) werden Hover-Zustände ergänzt und Ziehgriffe kleiner, bei grobem Zeiger (Touch) bleiben alle Ziele mindestens 48 × 48 Pixel.

---

## 4. App-Rahmen

### 4.1 Smartphone (Stufe S und M)

Von oben nach unten:

1. **Kopfzeile** (haftend beim Scrollen): links Zurück-Pfeil oder Logo, Mitte bzw. links daneben der Bildschirmtitel in Großbuchstaben, rechts höchstens eine kontextbezogene Aktion (z. B. Suche oder Menü). Höhe 56 Pixel plus oberer Sicherheitsbereich.
2. **Statuszeile** (nur bei Bedarf, direkt unter der Kopfzeile): Offline-Hinweis („Offline – alles außer KI verfügbar“), Anzahl nicht übertragener Änderungen, offene Konflikte, Update-Hinweis. Schmal, in gedämpfter Farbe, antippbar für Details.
3. **Inhaltsbereich**: eine Spalte, scrollt vertikal. Unten genügend Abstand, damit nichts unter der Navigation verschwindet.
4. **Schwebende Aktionsleiste** (nur auf Bildschirmen mit primärer Aktion, z. B. „Plan speichern", „Eintrag hinzufügen"): pillenförmig, glasartig, 20 Pixel über der Navigation.
5. **Bottom-Navigation**: fünf Ziele. Home, Pläne, **KI-Trainer in der Mitte** als hervorgehobene runde Schaltfläche, Ernährung, Einstellungen. Glasartig, mit Symbol und kurzer Beschriftung. Das aktive Ziel ist in der Akzentfarbe markiert. Sie steht fest am unteren Rand: Es scrollt nur der Inhalt, nie die ganze Seite.

Die KI-Schaltfläche zeigt ihren Zustand durch ein Leuchten: blau beim Arbeiten, rot bei Fehler, gelb bei nötiger Aktion. Ein langes Drücken startet die Spracheingabe direkt.

Der Bereich **Kontrahenten** hat keinen eigenen Platz in der Bottom-Navigation, damit diese bei fünf Zielen bleibt. Er ist über die Kontrahenten-Karte im Dashboard (5.3), über Einstellungen und über das Antippen einer Benachrichtigung erreichbar. Solange der Modus aus ist, führt der Weg nur über die Einstellungen. Bei eingeschaltetem Modus zeigt das Home-Symbol einen kleinen Punkt, solange es ungelesene Mitteilungen gibt (zusätzlich als Text für Screenreader: „neue Mitteilungen von Kontrahenten“).

**Dialoge** erscheinen auf dem Smartphone als **Bottom Sheets**, die von unten hereingleiten, mit einem Griff zum Herunterwischen. Bestätigungen (Training beenden, Löschen) stehen damit in der Daumenzone. **Toasts** (z. B. „KI hat geantwortet") erscheinen oberhalb der Navigation.

### 4.2 Tablet (Stufe L)

- Die Bottom-Navigation wird durch eine **Navigationsschiene** am linken Rand ersetzt (Symbole mit kurzer Beschriftung). Die KI-Schaltfläche steht oben in der Schiene.
- Die Kopfzeile wird zur Bereichsüberschrift im Inhalt.
- Listen-Bildschirme zeigen **Liste und Detail nebeneinander** (etwa ein Drittel zu zwei Dritteln). Antippen eines Eintrags öffnet das Detail rechts, statt den Bildschirm zu wechseln.
- Dialoge erscheinen als zentrierte Fenster mit maximal 560 Pixeln Breite.
- Schwebende Aktionsleisten werden zu Schaltflächen am unteren Rand des jeweiligen Bereichs.

### 4.3 Desktop (Stufe XL)

- Ausgeklappte **Seitenleiste** links mit Logo, Navigation (Home, Pläne, **Statistik**, bei eingeschaltetem Modus „Kontrahenten“ mit Zähler ungelesener Mitteilungen, Ernährung, Einstellungen), darunter der KI-Trainer-Eintrag mit Statusanzeige und ganz unten Konto und Abmelden. Statistik steht nur hier als eigener Eintrag; auf Smartphone und Tablet führt der Weg über das Dashboard (Klärung #23 Punkt 6).
- Optional ein **rechtes Seitenpanel** für den KI-Trainer: Der Chat kann neben jedem Bildschirm geöffnet bleiben, z. B. neben der Planbearbeitung, damit die Person dem Trainer Anweisungen gibt und das Ergebnis sofort sieht.
- Inhalte sind auf eine maximale Breite begrenzt und zentriert, damit Zeilen lesbar bleiben.
- Tastaturkürzel für häufige Aktionen (z. B. `/` Suche, Enter „Satz abschließen“), mit Übersicht hinter `?`. Die Belegung (Klärung #23 Punkt 8) steht in `docs/qualitaet/tastaturkuerzel.md` und im Benutzerhandbuch Anhang C, beide erzeugt aus dem Katalog der App.

---

## 5. Aufbau der einzelnen Bildschirme

Für jeden Bildschirm wird zuerst der Smartphone-Aufbau beschrieben, danach die Erweiterung für größere Stufen.

### 5.1 Willkommen und Anmeldung

- **Smartphone:** Vollflächiger Hintergrund im Gymprint-Design, oben das Logo, in der Mitte eine große Überschrift mit kurzem Satz zum Nutzen der App, unten in der Daumenzone die primäre Schaltfläche „Anmelden". Einen Registrieren-Knopf gibt es nicht; ein kurzer Text erklärt „Gymprint ist nur auf Einladung nutzbar“. Der Einladungslink führt direkt auf die Keycloak-Seite zum Passwortsetzen. Ein Textlink zu den Datenschutzhinweisen.
- **Größer:** Zweispaltig, links Botschaft und Schaltflächen, rechts eine typografische Darstellung der drei Kernfunktionen (Pläne, Training, KI-Trainer) als Text.
- Die Keycloak-Anmeldeseite folgt demselben Aufbau, damit der Wechsel nicht als Bruch wahrgenommen wird.

### 5.2 Datenschutzhinweise (Einwilligung)

- **Smartphone:** Bottom Sheet über fast die ganze Höhe. Oben Titel, darunter vier Punkte mit Symbol und kurzem Text (Speicherung auf dem Server, KI-Verarbeitung auf dem Server, keine Weitergabe an Dritte, Erinnerungen optional). Darunter das Kontrollkästchen. Unten fest stehend „Ablehnen" und „Bestätigen & fortfahren"; letzteres erst aktiv nach dem Häkchen.
- **Größer:** Zentriertes Fenster mit gleicher Reihenfolge.

### 5.3 Dashboard

- **Smartphone**, von oben nach unten:
  1. Begrüßungszeile mit Datum und Status „BEREIT". Direkt darunter ein **Gym-Chip** mit Ortssymbol und dem aktuellen Gym (z. B. „Studio Mitte“) bzw. „Ohne Gym“. Antippen öffnet die Gym-Auswahl als Bottom Sheet: oben die Gyms in der Nähe bzw. festes Gym, Anbieter-Standorte und Favoriten, darunter „Ohne Gym trainieren“ und „Gym anlegen“. Läuft gerade die Standortbestimmung, zeigt der Chip einen dezenten Ladezustand, ohne den Bildschirm zu blockieren. Wurde ein Gym automatisch erkannt, erscheint einmalig ein kleiner Toast „Erkannt: Studio Mitte · Ändern“. Unter dem Gym-Chip steht „Heute fällig: Tag B Pull“ bzw. „Nächster Trainingstag: Tag B Pull“ und ein Link „Statistik“ zu 5.8b.
  1a. Falls ein Planvorschlag offen ist: eine hervorgehobene Karte „Neuer Plan vorgeschlagen" mit einem Satz aus der Zusammenfassung, der Anzahl Änderungen, der Gültigkeit und der Schaltfläche „Ansehen". Sie steht vor allen anderen Inhalten, weil sie eine Entscheidung verlangt. Ohne Vorschlag zeigt diese Stelle kompakt das aktive Programm und den nächsten Trainingstag.
  2. **Hero-Kennzahl:** Volumen der laufenden Woche in sehr großer Schrift mit Einheit („VOLUMEN · WOCHE“), darunter Trainingszeit und Satzanzahl der Woche in kleineren Kacheln nebeneinander; Ausdauer (Arbeitszeit, Strecke) getrennt darunter (Klärung #23 Punkt 9).
  3. Streak-Anzeige in Wochen (FR-03, Klärung #23 Punkt 10) und Wochenbalken der Tage der laufenden Woche in einer Karte.
  4. Falls aktiv: Karte „Aktives Training" mit Planname, verstrichener Zeit und Schaltfläche „Fortsetzen".
  4a. Bei eingeschaltetem Kontrahenten-Modus: **Kontrahenten-Karte**, kompakt, zwei Zeilen. Oben die neueste Mitteilung („Sam hat vor 12 Min. gestartet · Tag A Push“ bzw. „Alex: neue Bestleistung Bankdrücken“) mit Zeitangabe und einer Schaltfläche „Reagieren“, darunter klein die Kontrahenten als Initialen-Kreise mit Punkt für „heute trainiert“. Antippen öffnet 5.21. Ohne Mitteilungen in den letzten 7 Tagen tritt die Karte zurück und zeigt nur „Kontrahenten“ mit Pfeil; ohne Kontrahenten „Kontrahent hinzufügen“. Ist der Modus aus, gibt es die Karte nicht. Hat jemand viele Kontrahenten, zeigt die Karte höchstens fünf Kreise und „+12“.
  5. **Schnellstart-Karte** mit dem vorgeschlagenen Plan, Anzahl Übungen und dem Hinweis „letzte Gewichte vorgeladen". Die große Schaltfläche „WORKOUT STARTEN" steht am unteren Rand der Karte. Darunter der Textlink „Anderen Plan starten".
  6. „Meine Pläne" als horizontal wischbare Kartenreihe.
  7. „Letzte Einheiten" als Liste mit drei Einträgen, abwechselnd getönt statt durch Linien getrennt.
- **Tablet:** Zwei Spalten. Links Hero-Kennzahl, Streak, Schnellstart. Rechts Meine Pläne (als Liste) und letzte Einheiten.
- **Kopfzeile:** ohne Glocke. Hinweise der App erscheinen als Karten auf dem Dashboard und in der Statuszeile; einen Posteingang gibt es im MVP nicht (Klärung #23 Punkt 3).
- **Desktop:** Drei Spalten. Links Wochenwerte, Mitte Schnellstart und Pläne, rechts letzte Einheiten und eine kompakte Ernährungsübersicht des Tages.
- **Leerzustand:** Statt der Kennzahlen ein Willkommensblock mit großer Schaltfläche „Ersten Plan erstellen" und dem Hinweis, dass der KI-Trainer einen Plan vorschlagen kann.

### 5.4 Planübersicht

- **Smartphone:** Titel „PLÄNE" mit Untertitel, darunter ein Suchfeld über die volle Breite. Darunter die Plankarten untereinander: Name groß, Tags als kleine Chips, Übungsanzahl und geschätzte Dauer, Kennzeichnung „KI Plan" falls zutreffend. Rechts auf jeder Karte ein großer Start-Knopf, ein Menüsymbol öffnet ein Bottom Sheet mit Bearbeiten, Duplizieren, Teilen, Exportieren, Löschen. Schwebende Schaltfläche „Neuer Plan", daneben „Importieren" im Menü der Kopfzeile.
- **Tablet:** Liste links, Plandetail (Übungen mit Sätzen, Aktionen) rechts.
- **Desktop:** Karten im Raster mit zwei bis drei Spalten oder Liste plus Detail, wählbar.

### 5.5 Plan anlegen und bearbeiten

- **Smartphone:** Zwei Abschnitte untereinander mit sichtbaren Schrittmarken.
  - „Schritt 1 – Plan-Info": großes Namensfeld im Stil „großer Wert, kleine Beschriftung", darunter Beschreibung und Tag-Chips zum Antippen.
  - „Schritt 2 – Übungen": zunächst abgedunkelt mit dem Hinweis, dass erst ein Name nötig ist. Danach Liste der Übungen mit Ziehgriff links, Name, Kurzinfo der Sätze und Pfeil zum Konfigurator. Am Ende „Übung hinzufügen".
  - Die Übungsauswahl öffnet sich als Bottom Sheet in voller Höhe mit Suchfeld oben, Filter-Chips darunter (Muskelgruppe, Equipment) und einer Trefferliste. Bereits gewählte Übungen sind markiert, ein Zähler zeigt „3 Übungen hinzugefügt".
  - Schwebende Leiste unten: „PLAN SPEICHERN", nach dem Speichern kurz „✓ GESPEICHERT".
- **Tablet und Desktop:** Links Plan-Info und Übungsliste, rechts die Übungsauswahl dauerhaft sichtbar, sodass Übungen per Antippen oder Ziehen in die Liste wandern.

### 5.6 Übungs-Konfigurator

- **Erfassungsart** als erste Zeile unter dem Übungsnamen, antippbar; ein Bottom Sheet zeigt die für die Übung erlaubten Arten mit je einem Satz Erklärung. Die Satzkarten darunter passen ihre Felder der gewählten Art an (z. B. Arbeitszeit, Pausenzeit und Runden als drei große Zahlen bei Intervallen; Vorlagen als Chips). Ein Abschnitt „Meine Einstellungen“ zeigt gespeicherte Übungs- und Geräteeinstellungen je Gym mit „Zurücksetzen“.
- **Smartphone:** Oben Übungsname groß, darunter Muskelgruppen und Equipment als Chips. Dann der Insight-Block „LETZTES TRAINING" mit zuletzt verwendetem Gewicht, bestem Set und einem schlichten Trendhinweis in Textform (steigend, gleich, fallend). Darunter die Sätze als Karten: je Satz drei große Werte (Gewicht, Wiederholungen, Pause) mit Plus- und Minus-Knöpfen. „Satz hinzufügen" am Ende der Liste. Schwebend „KONFIGURATION SPEICHERN".
- **Größer:** Insight und Beschreibung als Seitenspalte, die Sätze als Tabelle mit direkt editierbaren Zellen.

### 5.7 Aktives Training (wichtigster Bildschirm)

Das aktive Training läuft im **Vollbild ohne globale Navigation**, damit nichts ablenkt und keine Fehlberührung den Bildschirm wechselt.

- **Smartphone**, von oben nach unten:
  0. Vor dem ersten Satz, falls nötig, ein Hinweisblock: bei nicht ausführbaren Übungen „2 Übungen sind in diesem Gym nicht möglich“ mit „Ersatz ansehen“, beim Training ohne Gym „Ohne Gym: Ausführbarkeit nicht geprüft“ mit „Gym wählen“ und „Verstanden“. Ersetzte Übungen tragen im Akkordeon das Kennzeichen „nur heute ersetzt“.
  1. Schmale Kopfzeile: Planname, aktuelles Gym in kleiner Schrift, laufende Gesamtzeit, Knopf „Beenden" rechts. Darunter der Fortschrittsbalken über die gesamte Breite. Ein Symbol zeigt, ob alle Daten übertragen sind oder offline gespeichert werden.
     Bei eingeschaltetem Kontrahenten-Modus erscheint beim Start einmalig ein kleiner Toast „Deine Kontrahenten wissen Bescheid“ (bzw. „wird nachgemeldet“, wenn offline). Reaktionen der Kontrahenten während des Trainings erscheinen nur als kurzer, nicht blockierender Toast am oberen Rand ohne Ton, damit der Satz nicht gestört wird; sie stehen danach im Verlauf. Bei einer neuen Bestleistung zeigt die Bestätigung des Satzes zusätzlich „wird deinen Kontrahenten mitgeteilt“.
  2. **Akkordeon der Übungen.** Zugeklappte Übungen zeigen Name und „2 von 4 Sätzen". Die aktuelle Übung ist aufgeklappt.
  3. In der aufgeklappten Übung: die Liste der Sätze, erledigte gedämpft mit Häkchen, der **aktive Satz** hervorgehoben. Für ihn stehen **Gewicht** und **Wiederholungen** als sehr große Zahlen (aus etwa 1,5 m lesbar), jeweils mit großen Minus- und Plus-Flächen links und rechts. Das Zielgewicht steht klein darüber.
  3a. Unter den großen Zahlen eine Reihe **Schnellchips** („−1 Wdh.“, „−2 Wdh.“, „+1 Wdh.“) und die Gewichtsschritte des Geräts als Beschriftung der Plus/Minus-Flächen („+2,5“). Erledigte Sätze sind antippbar zum Korrigieren.
  3b. **Mikrofonfläche:** Rechts neben „Satz abschließen“ eine große runde Mikrofonfläche (mindestens 64 Pixel), daneben klein ein Fragezeichen für die Befehlsübersicht. Während des Zuhörens pulsiert die Fläche ruhig (bei reduzierter Bewegung statisch mit Textlabel „hört zu“), der erkannte Text erscheint darüber in großer Schrift. Im aktiven Training hört die App durchgehend zu: Die Mikrofonfläche zeigt dann dauerhaft den Zustand „hört zu“ mit Text und Symbol, ein Tippen schaltet auf „pausiert“ (durchgestrichenes Mikrofon und Text). Zusätzlich steht ein kleines Mikrofonsymbol in der Kopfzeile. Ohne Verbindung steht unter der Fläche „Nur Grundbefehle“. Verworfene Gespräche erzeugen keine Anzeige, damit der Bildschirm ruhig bleibt.
  3c. **Bestätigungsband:** Nach jeder Erfassung, ob per Tippen oder Sprache, erscheint für 5 Sekunden über der Daumenzone ein breites Band mit dem Ergebnis in großer Schrift („Satz 3 · 80 kg × 8“) und der Schaltfläche „Rückgängig“. Bei einer Rückfrage („80 Kilo?“) zeigt das Band „Ja“ und „Nein“ als große Flächen.
  4. In der Daumenzone, fest am unteren Rand: die breite Schaltfläche **„Satz abschließen"** im Akzentverlauf.
  5. **Pausenzustand:** Nach dem Abschließen wird der untere Bereich zur Pausenanzeige: Countdown in sehr großer Schrift, ringförmiger Fortschritt als reine Form (kein Bild), darunter „Überspringen" und „+30 s". Der nächste Satz ist darüber schon vorbereitet sichtbar. Die Anzeige ist eine Schublade: Sie fährt nach jedem Satz von unten aus, Wischen nach unten schiebt sie zu einer Leiste mit der Restzeit über der Hauptaktion zu, Wischen nach oben öffnet sie wieder; der Griff ist zugleich eine Schaltfläche für Tippen und Tastatur. Ihre Höhe ist begrenzt, damit Griff und Hauptaktion immer sichtbar bleiben.
  6. Wenn alle Sätze einer Übung erledigt sind, klappt sie zu und die nächste auf; eine kurze Vibration bestätigt.
  7. „Beenden" öffnet ein Bottom Sheet mit Zusammenfassung und den Schaltflächen „Training speichern", „Weitertrainieren" und „Training abbrechen". Abbrechen öffnet ein zweites Sheet mit Warnung.
- **Eingabebereich je Erfassungsart** (Aufbau 3 bis 4 bleibt gleich, nur der Inhalt des aktiven Satzes wechselt):
  - *Wiederholungen mit Gewicht, Körpergewicht, Unterstützung:* zwei große Zahlen wie oben beschrieben; bei Körpergewicht ist das Gewichtsfeld eingeklappt („+ Zusatzgewicht“).
  - *Einseitig:* zwei Zahlenblöcke „Links“ und „Rechts“ nebeneinander, die aktive Seite hervorgehoben; „Seite abschließen“ wechselt automatisch zur anderen Seite.
  - *Halten auf Zeit:* die Zielzeit als sehr große Zahl, darunter „Start“ als breite Fläche; während des Haltens läuft die Zeit in Display-Größe, die Fläche wird zu „Stopp“.
  - *Intervall:* Phasenname („ARBEIT“ bzw. „PAUSE“) groß, darunter die verbleibende Phasenzeit in Display-Größe und „Runde 3 von 8“; die Phasen unterscheiden sich durch deutlichen Flächenwechsel (Akzentfarbe gegen ruhige Fläche) und zusätzlich durch Text, nie nur durch Farbe. Darunter Intensität mit Plus/Minus, unten „Pause“ und „Beenden“.
  - *Ausdauer:* laufende Dauer groß, darunter Felder für Distanz und Intensität mit Zifferntastatur, „Beenden“ fest unten.
  - *Supersatz bzw. Zirkel:* eine schmale Leiste über dem aktiven Satz zeigt die Übungen der Gruppe als Chips mit Fortschritt; nach jedem Satz springt die Anzeige automatisch zur nächsten Übung der Gruppe.
- **Übungseinstellungen im Training:** Direkt unter dem Übungsnamen eine Zeile mit den Geräteeinstellungen für dieses Gym (z. B. „Sitz 4 · Polster 2“), antippbar zum Ändern. Geänderte Einstellungen tragen bis zum Trainingsende ein kleines Kennzeichen „geändert“. Beim Speichern des Trainings erscheint, falls Zielwerte geändert wurden, eine Karte „Auch im Plan übernehmen?“ mit „Ja“ und „Nur für mich merken“.
- **Querformat:** Links das Akkordeon, rechts Satzwerte, „Satz abschließen" und Mikrofonfläche.
- **Sperrbildschirm und Benachrichtigung:** Die Pausen-Benachrichtigung zeigt Restzeit, nächsten Satz mit Werten und die Aktion „Satz abschließen“; sie ist die einzige Ausnahme vom Grundsatz, dass Erfassung in der App geschieht.
- **Tablet:** Links die Übungsliste als Navigation, Mitte der aktive Satz groß, rechts die Übungsbeschreibung und die Werte vom letzten Training.
- **Desktop:** Wie Tablet. Tastaturkürzel für Plus/Minus, Satz abschließen und Pause überspringen.

### 5.8 Trainingshistorie

- **Smartphone:** Monatsüberschriften, darunter Einträge mit Datum links, Planname, Dauer, Volumen und Satzanzahl. Antippen öffnet die Detailansicht als eigenen Bildschirm: oben Kennzahlen der Einheit, darunter je Übung ein Block mit allen Sätzen in einer kompakten Zahlenreihe, Volumen und „Bestes Set".
- **Tablet und Desktop:** Liste und Detail nebeneinander. Ab Desktop zusätzlich eine Fortschrittsspalte für die gewählte Übung (Kennzahlen im Zeitverlauf als schlichte Datenreihe).

### 5.8a Ergebnis nach dem Training

- **Smartphone:** Vollbild nach dem Speichern. Oben die Gesamtdauer als Hero-Kennzahl, darunter in einer Reihe aktive Zeit und Pausenzeit. Danach eine Kachelreihe mit Sätzen, Volumen bzw. Arbeitszeit und Distanz und der Planerfüllung als großer Prozentwert mit schmalem Fortschrittsbalken. Neue Bestleistungen folgen als hervorgehobene Karten mit Übung, Art der Bestleistung und Wert. Darunter die Liste „Im Vergleich zum letzten Mal“, je Übung eine Zeile mit Pfeilsymbol und Text („+2,5 kg“, „gleich“, „−1 Wdh.“). Am Ende die optionale Bewertung als fünf große Flächen und ein Notizfeld, sowie gegebenenfalls die Karten „Stimmt das noch?“ und „Auch im Plan übernehmen?“. Unten fest „Fertig“.
- **Größer:** Zweispaltig: links Zeit, Leistung und Planerfüllung, rechts Bestleistungen und Vergleich.

### 5.8b Statistik

Diagramme sind auf dem Smartphone **eine Karte pro Diagramm**, untereinander, jeweils über die volle Breite. Jede Karte hat eine Überschrift, eine Kernaussage in einem Satz („3,2 Trainings pro Woche, Ziel 3“), das Diagramm und darunter „Als Tabelle“.

- **Kopf:** Zeitraum als wischbare Chip-Reihe (4 W, 3 M, 6 M, 1 J, Gesamt), darunter die Kennzahlen als Kacheln im Zwei-Spalten-Raster mit Veränderung zum Vorzeitraum als Text mit Pfeilsymbol („+12 %“).
- **Häufigkeit:** Säulendiagramm mit einer Säule je Woche, die geplante Anzahl als waagerechte gestrichelte Ziellinie. Wochen unter Ziel sind gedämpft.
- **Trainingszeit:** gestapelte Säulen je Woche mit drei Anteilen (Kraft, Intervall, Ausdauer) in klar unterscheidbaren Tönen der Akzentfarbe, mit Legende als Chips, die einzelne Anteile ein- und ausblenden.
- **Volumen:** Liniendiagramm je Woche; ein Umschalter „Gesamt“ bzw. „Nach Muskelgruppe“ wechselt zu gestapelten Säulen.
- **Muskelgruppen:** waagerechte Balken, nach Anzahl Sätze sortiert, Beschriftung links, Wert rechts; vernachlässigte Gruppen mit Hinweistext. Keine Kreisdiagramme, weil Balken auf kleinen Bildschirmen besser lesbar sind.
- **Fortschritt je Übung:** Übungsauswahl als Suchfeld bzw. Liste der zuletzt trainierten Übungen, darunter ein Liniendiagramm mit Punkten je Training, Bestleistungen als hervorgehobene Punkte, Programmwechsel als senkrechte Linie mit Kurzbeschriftung. Bei Kraftübungen ein Umschalter zwischen bestem Gewicht und geschätztem Maximum.
- **Kalender:** Monatsraster (Smartphone) bzw. Jahresraster (ab Tablet) mit kleinen Quadraten je Tag in vier Abstufungen der Akzentfarbe nach Trainingszeit; Antippen zeigt das Training des Tages.
- **Bestleistungen:** Liste, filterbar über Muskelgruppen-Chips.
- **Interaktion:** Antippen eines Punkts oder einer Säule zeigt eine Wertanzeige über dem Diagramm (nicht unter dem Finger), waagerechtes Wischen auf dem Diagramm verschiebt die Auswahl. Achsen beschriftet, wenige Hilfslinien ohne harte Linien im Sinne des Designsystems.
- **Barrierefreiheit:** Jede Karte hat eine Textzusammenfassung und die Tabellenansicht; Farben werden immer durch Legende und Beschriftung ergänzt; Kontraste in beiden Designs geprüft.
- **Tablet:** Zwei Diagrammkarten nebeneinander, Kennzahlen in einer Reihe.
- **Desktop:** Drei Spalten, Fortschritt je Übung über zwei Spalten breit, Übungsliste als dauerhafte Seitenspalte.
- **Leerzustand:** Bei weniger als zwei Wochen Daten erklärt ein Hinweis, ab wann Diagramme aussagekräftig sind, und zeigt die bisherigen Werte als Liste.

### 5.9 Übungsbibliothek

- **Smartphone:** Suchfeld, Filter-Chips in einer horizontal wischbaren Reihe, Liste der Übungen mit Name, Muskelgruppen und einer Kennzeichnung „global" oder „eigen". Antippen öffnet ein Bottom Sheet mit Details; eigene Übungen sind darin editierbar. Schwebend „Neue Übung".
- **Herkunft:** Statt „global“ oder „eigen“ zeigt jede Zeile ein Textkennzeichen: „geprüft“, „eigen“, „Mitglieder, ungeprüft“ oder „Trainer, ungeprüft“. Im Detail stehen bei Übungen des Trainers die Quellenlinks, bei eigenen Übungen im Menü „Für alle vorschlagen“.
- **Kein Treffer:** Die leere Trefferliste zeigt zwei große Schaltflächen untereinander: „Trainer fragen“ (offline deaktiviert mit Hinweis) und „Selbst anlegen“. Die Antwort des Trainers erscheint als Vorschau-Karte mit Name, Muskelgruppen, Kurzbeschreibung, Quellenlinks und den Schaltflächen „Übernehmen“ und „Verwerfen“; dieselbe Karte erscheint im Chat.
- **Formular:** Felder untereinander, Muskelgruppen und Equipment als Auswahl-Chips, Beschreibung mit der Schaltfläche „Beschreibung generieren" darunter.
- **Größer:** Filter dauerhaft als Seitenspalte, Liste in der Mitte, Detail und Formular rechts.

### 5.10 Ernährung

- **Smartphone:** Datumswahl oben mit Pfeilen für vorherigen und nächsten Tag. Darunter die **Hero-Kennzahl** „verbleibende Kalorien" groß, mit „Ziel", „Gegessen" und „Übrig" klein darunter. Danach drei Fortschrittsbalken für Protein, Kohlenhydrate und Fett, dann eine Wasser-Karte mit Schnelltasten. Darunter die Tages-Timeline gegliedert nach Mahlzeiten. Schwebend „Foto" (Essen per Foto, ADR 0128) und „Eintrag hinzufügen", das ein Bottom Sheet mit Formular öffnet; das Feld für Kalorien öffnet die Zifferntastatur.
- **Tablet:** Links Kennzahlen und Wasser, rechts Timeline.
- **Desktop:** Zusätzlich eine Spalte mit dem Verlauf der letzten Tage als Liste.

### 5.11 KI-Trainer

- **Smartphone:** Kopfzeile mit „KI-Trainer", Statustext („Bereit", „Schreibt…", „Wartet, Position 2") Schaltflächen „Chat-Verlauf“ und „Neuer Chat“ sowie Menü („Diesen Chat löschen“). Beim Öffnen der App beginnt ein leerer Chat; der Chat-Verlauf (Sheet) listet frühere Chats zum Öffnen, Weiterführen und Löschen (ADR 0124). Der Verlauf füllt den Bildschirm; eigene Nachrichten rechtsbündig, Antworten des Trainers linksbündig über die volle Breite, damit Pläne gut lesbar sind. Ausgeführte Aktionen erscheinen als kleine Chips unter der Antwort; ein Chip „Trainingsplan erstellt" ist antippbar und öffnet den Plan.
  - Bei leerem Verlauf: kurzer Willkommenstext und die vier Schnellaktionen als große Kacheln im Zwei-mal-zwei-Raster.
  - Eingabebereich fest am unteren Rand über der Tastatur: mehrzeiliges Textfeld, Mikrofon-Knopf, Senden-Knopf. Der Bereich bleibt beim Öffnen der Tastatur sichtbar (Berücksichtigung der sichtbaren Fensterhöhe).
  - Offline oder deaktiviert: Der Eingabebereich wird durch einen Hinweis mit passender Aktion ersetzt („Keine Verbindung" bzw. „In den Einstellungen aktivieren").
- **Tablet:** Chat in voller Breite des Inhaltsbereichs, maximale Zeilenlänge begrenzt.
- **Desktop:** Zusätzlich als rechtes Seitenpanel neben jedem Bildschirm verfügbar (siehe 4.3).

### 5.12 Einstellungen

- **Smartphone:** Gruppierte Liste mit Überschriften: Statistik (drei Kennzahlen nebeneinander), Erinnerungen, Kontrahenten (Schalter für den Modus, Werte mitteilen, Ruhezeiten als Von-bis-Auswahl, Details verbergen, blockierte Personen, „Einwilligung widerrufen“ farblich abgesetzt mit Bestätigung, die die Folgen nennt), KI-Trainer, App & Daten, Konto, Hilfe & Rechtliches, Gefahrenbereich (Konto löschen, farblich abgesetzt am Ende). Schalter rechts in jeder Zeile, Auswahlen öffnen Bottom Sheets. Die Wochentage der Erinnerung als sieben runde Chips in einer Reihe.
- **Größer:** Wie in den Artboards alle Gruppen in Spalten (ab 900 px zwei, ab 1200 px drei), jede Gruppe zusammenhängend (ADR 0026).

### 5.13 Geteilter Plan

- **Smartphone:** Vorschau des Plans mit Name, Beschreibung, Übungen und Sätzen, unten fest „Plan übernehmen". Ohne Anmeldung zuerst „Anmelden, um den Plan zu übernehmen".
- **Größer:** Zentrierte Karte mit derselben Reihenfolge.

### 5.14 Erstgespräch mit dem Agenten

Das Erstgespräch nutzt den Aufbau des KI-Trainer-Chats (5.11), ist aber auf ein Ziel ausgerichtet: in wenigen Minuten zum ersten Plan.

- **Smartphone**, von oben nach unten:
  1. Schmale Kopfzeile „Dein erster Plan“ mit einer Fortschrittsanzeige in Textform („Noch etwa 3 Fragen“) statt starrer Schrittpunkte, weil die Zahl der Fragen von den Antworten abhängt. Rechts „Formular“ als Textlink.
  2. **Gesprächsverlauf:** Fragen des Trainers linksbündig über die volle Breite, Antworten rechtsbündig. Unter einer Frage erscheinen bei Bedarf **Antwortvorschläge** als große Chips (z. B. „2 Tage“, „3 Tage“, „4 Tage“, „Mehr“), die eine Antwort mit einem Tippen geben.
  3. **Erkannte Angaben** erscheinen nach jeder Antwort als kleine, dezente Zeile unter der Antwort („Verstanden: Muskelaufbau · 3 × pro Woche · 60 Min“), damit der Sportler sofort sieht, was der Agent mitgenommen hat. Antippen öffnet die Korrektur.
  4. **Eingabebereich** fest am unteren Rand über der Tastatur. In der Mitte ein **großer Mikrofonknopf** (mindestens 64 Pixel) als gleichwertige Hauptaktion, links das Textfeld, rechts Senden. Während der Aufnahme wird der Knopf zur Stopp-Schaltfläche, ein ruhiger Pegelbalken als einfache Form zeigt, dass zugehört wird, und der erkannte Text erscheint im Feld. Nach dem Stopp kann der Text korrigiert und dann gesendet werden.
  5. **Einwilligungsfrage** zu Gesundheitsangaben als eigene Karte im Verlauf mit kurzer Erklärung und den Schaltflächen „Ja, verwenden“ und „Nein, nicht speichern“.
  6. **Zusammenfassung** als Karte über die volle Breite mit den Gruppen Ziel, Verfügbarkeit, Gym, Einschränkungen, Vorlieben, Notizen. Jede Zeile hat rechts „Ändern“, das ein Bottom Sheet mit dem passenden Eingabeelement öffnet. Annahmen des Agenten sind als „Annahme“ gekennzeichnet. Unten fest „Stimmt so, Plan erstellen“.
  7. Danach erscheint im Verlauf der Arbeitsstatus („Plan wird erstellt …“) und schließlich der Vorschlag als Karte, die den Bildschirm 5.16 öffnet.
- **Tablet:** Verlauf in der Mitte mit begrenzter Zeilenlänge, rechts eine dauerhaft sichtbare Spalte „Was ich bisher weiß“ mit allen erkannten Angaben, die sich nach jeder Antwort aktualisiert und direkt bearbeitbar ist.
- **Desktop:** Wie Tablet, zusätzlich Tastaturbedienung (Eingabetaste sendet, ein Kürzel startet die Aufnahme).
- **Formular als Alternative:** Ein Schritt pro Bildschirm mit großen Auswahlkarten für Ziel und Erfahrung, Zahlenwählern für Tage und Dauer, Gym-Auswahl (zwei Karten „Festes Gym“ und „Anbieter“, Suche, „In der Nähe“, „Gym anlegen“, „Homegym anlegen“) und der Frage nach automatischer Erkennung. Unten fest „Weiter“ und klein „Überspringen“.
- **Barrierefreiheit:** Neue Fragen werden über einen Live-Bereich angesagt. Der Mikrofonknopf hat eine Textbeschriftung und meldet Aufnahme und Ende. Die Audioeingabe ist nie der einzige Weg.

### 5.15 Mein Programm

- **Smartphone:** Oben Programmname, Version und „gültig seit", darunter die Gesamterklärung als zugeklappter Textblock mit „Mehr lesen". Dann die **Wochenleiste**: sieben schmale Tagesspalten von Montag bis Sonntag in einer Reihe, jede mit Wochentagskürzel und darunter dem Kürzel des geplanten Trainingstags („A“, „B“) bzw. leer. Der Zustand ist durch Form und Text erkennbar, nicht nur durch Farbe: erledigt mit Häkchen, heute mit Rahmen in der Akzentfarbe, verschoben mit Pfeilsymbol, ausgelassen gedämpft und durchgestrichen. Langes Drücken auf einen Tag oder Ziehen auf einen anderen Tag verschiebt ihn; danach fragt ein Bottom Sheet „Nur diese Woche“ oder „Dauerhaft“. Darunter die Trainingstage als Karten (z. B. „Tag A Push", Wochentag, Übungsanzahl, Dauer) mit Startknopf; der nächste fällige Tag steht oben und ist hervorgehoben. Darunter eine Karte „Aktualisierung" mit Schalter „Automatisch nach Leistung“, dem letzten Anlass bzw. „Keine Veränderung nötig“, und „Jetzt aktualisieren“ mit dem Zusatz „noch 7 von 10 heute“; offline ist die Schaltfläche deaktiviert mit Hinweis. Darunter ein Link „Verlauf".
- **Tablet:** Links Trainingstage, rechts Erklärung und Aktualisierung.
- **Desktop:** Drei Spalten: Trainingstage, Inhalt des gewählten Tags, Erklärung und Verlauf.

### 5.16 Planvorschlag prüfen (Vergleich und Begründung)

Dieser Bildschirm muss auf dem Smartphone eine Entscheidung über mehrere Änderungen ermöglichen, ohne dass die Person den Überblick verliert.

- **Smartphone**, von oben nach unten:
  1. Kopfzeile mit der Art des Vorschlags („Intensität angepasst“ oder „Programm überarbeitet“) und Gültigkeit („noch 12 Tage“). Bei einer reinen Intensitätsanpassung gibt es keine Karten mit „ersetzt“; jede Karte zeigt dieselbe Übung mit alter und neuer Belastung und einem Pfeil nach oben oder unten samt Text („erhöht“ bzw. „reduziert“).
  2. **Zusammenfassung** in zwei bis vier Sätzen, darunter eine Zeile mit Zählern: „3 ersetzt · 2 angepasst · 9 unverändert". Ein Textlink öffnet die vollständige Erklärung als Bottom Sheet.
  3. **Reiter je Trainingstag** als wischbare Chip-Reihe, mit einem Punkt an Tagen, die Änderungen enthalten.
  4. **Änderungsliste des Tags.** Geänderte Übungen stehen oben, unveränderte darunter zugeklappt („9 unverändert anzeigen"). Jede geänderte Übung ist eine Karte:
     - oben das Kennzeichen der Änderungsart (ersetzt, angepasst, neu, entfernt) in Textform und mit Symbol,
     - darunter **alt** (gedämpft, durchgestrichen) und **neu** (hervorgehoben) untereinander, jeweils mit Sätzen, Wiederholungen und Gewicht,
     - darunter der **Grund** als Chip (z. B. „Stagnation") und die **Erklärung** in ganzen Sätzen mit den konkreten Zahlen,
     - unten zwei Schaltflächen nebeneinander: „Übernehmen" (Standard, vorausgewählt) und „Behalten" (bisherige Übung behalten). Die Auswahl ist sofort sichtbar.
  5. Fest am unteren Rand die Entscheidungsleiste: primär „Annehmen" (zeigt bei Teilannahme „2 von 3 Änderungen annehmen"), daneben ein Menü mit „Ablehnen" und „Rückfrage stellen". „Ablehnen" öffnet ein Bottom Sheet mit optionalen Gründen als Chips und Freitext. „Rückfrage stellen" öffnet ein Eingabefeld mit Mikrofon.
  6. Nach der Entscheidung kurze Bestätigung und Rückkehr zu „Mein Programm".
- **Ohne Verbindung:** Ein bereits geladener Vorschlag lässt sich ansehen und die Auswahl je Karte ändern. „Annehmen“, „Ablehnen“ und „Rückfrage stellen“ sind gesperrt und nennen den Grund, weil die Annahme auf dem Server Pläne anlegt und gegen den aktuellen Stand geprüft wird (Klärung #23 Punkt 5, #108).
- **Tablet:** Zwei Spalten: links die bisherige Fassung des gewählten Tags, rechts die neue Fassung. Geänderte Zeilen stehen auf gleicher Höhe nebeneinander, die Begründung erscheint unter der neuen Zeile. Die Zusammenfassung steht über beiden Spalten.
- **Desktop:** Zusätzlich links eine Spalte mit allen Trainingstagen und deren Änderungszählern sowie rechts die vollständige Gesamterklärung dauerhaft sichtbar. Tastaturbedienung: Pfeiltasten wechseln zwischen Änderungen, eine Taste schaltet zwischen „Übernehmen" und „Behalten".
- **Barrierefreiheit:** Die Art der Änderung wird nie nur über Farbe oder Durchstreichen vermittelt, sondern immer auch als Text („ersetzt durch"). Screenreader lesen je Karte: alte Übung, neue Übung, Grund, Erklärung, aktuelle Auswahl.

### 5.17 Fitnessprofil

- **Smartphone:** Gruppierte Abschnitte wie in den Einstellungen (Ziel, Erfahrung, Verfügbarkeit, Körperdaten, Leistungswerte, Einschränkungen, Vorlieben, Notizen zum Training). Angaben aus dem Erstgespräch tragen ein kleines Herkunftskennzeichen „aus dem Gespräch“; ein Antippen zeigt Datum und Zitat. Ganz oben „Gespräch erneut führen“. Jeder Abschnitt zeigt den aktuellen Stand in einer Zeile und öffnet zum Bearbeiten ein Bottom Sheet. Über den Abschnitten Körperdaten und Einschränkungen steht der Einwilligungsstatus mit Schalter „Gesundheitsangaben verwenden“ und Erklärung. **Ohne Einwilligung sind beide Abschnitte gesperrt** (Hinweis „Gesperrt, solange du der Verwendung von Gesundheitsangaben nicht zugestimmt hast.“); Zustimmen geht nur online. Der Widerruf fragt nach und bietet zwei Wege: „Widerrufen, Angaben behalten“ oder „Widerrufen und Angaben löschen“ (#105, ADR 0078). Fehlende Angaben sind neutral als „keine Angabe" gekennzeichnet, ohne Warnfarbe, weil alles freiwillig ist. Einschränkungen werden über eine Liste von Körperbereichen als Chips gewählt, nicht über eine Körpergrafik.
- **Größer:** Links Abschnitte als Navigation, rechts das Formular des gewählten Abschnitts.

### 5.18 Gym-Suche und Gym-Seite

- **Smartphone:** Suchfeld mit „In der Nähe“, darunter Trefferliste mit Name, Anbieter, Entfernung (nur mit Standort) und Kennzeichen „festes Gym“. Am Listenende „Gym hinzufügen“. Die Gym-Seite zeigt oben Name, Anbieter und Adresse, die Schaltflächen „Als festes Gym hinterlegen“ und, falls ein Anbieter bekannt ist, „Anbieter hinterlegen“, und eine kleine Zeile „zuletzt aktualisiert vor 3 Tagen“. Darunter zwei Reiter: „Geräte“ und „Ausführbare Übungen“.
  - Im Reiter „Geräte“ sind die Geräte nach Bereichen gruppiert. Jede Zeile zeigt Name, Anzahl, Gewichtsbereich, Status und ein Herkunftskennzeichen. Ungeprüfte Angaben tragen ein dezentes Kennzeichen „ungeprüft“ mit direkt daneben stehender Schaltfläche „Stimmt“, damit Bestätigen ein Tippen kostet.
  - Wischen auf einer Zeile bietet „Defekt“ und „Nicht mehr da“, ein Antippen öffnet das Gerät zum Bearbeiten. Beides ist zusätzlich über ein Menü erreichbar.
  - Unten schwebend „Gerät hinzufügen“, im Menü der Kopfzeile „Verlauf“ und „Melden“.
- **Größer:** Geräte und Übungen nebeneinander, Verlauf als dritte Spalte auf dem Desktop.
- **Homegym:** Die Seite trägt das Kennzeichen „Homegym“ (bei Mitnutzung „Homegym, geteilt mit dir“) statt Adresse und Anbieter. Der Eigentümer hat in der Kopfzeile „Teilen“; das Bottom Sheet zeigt die Auswahl „Nur ansehen“ oder „Mitpflegen“, optional ein Ablaufdatum, die Schaltfläche „Link teilen“ (Teilen-Menü des Geräts), die Zeile „3 Personen nutzen mit“ und „Zugriff für alle beenden“. Wer einen Teilen-Link öffnet, sieht eine Vorschau mit Gerätebestand nach Bereichen und unten fest die Schaltfläche „Mitnutzen“.

### 5.19 Gym-Pflege (für alle Mitglieder)

Die Pflege ist auf das Smartphone ausgelegt, weil sie im Gym direkt am Gerät stattfindet. Ziel ist, dass niemand dafür ein Formular ausfüllen muss.

- **Im MVP** entfallen die Schritte „Hersteller“ und „Vorlage“ des folgenden Ablaufs. Nach Name und Ort folgt direkt die Geräteliste mit „Gerät hinzufügen“ und, falls vorhanden, „Als Kopie eines anderen Gyms starten“. Das Bottom Sheet „Gerät hinzufügen“ zeigt Treffer aus bereits erfassten Geräten und als letzte Zeile „Neues Gerät erfassen“. Dieses öffnet einen Ablauf mit drei kurzen Schritten, je einer pro Bildschirm: (1) Bezeichnung und Art als große Auswahlkarten, (2) Gewichtsbereich und Schrittweite mit großen Zahleneingaben (überspringbar), optional Hersteller und Modell als Text, (3) **Übungen zuordnen**: durchsuchbare, nach der Art vorsortierte Liste mit Mehrfachauswahl, ausgewählte Übungen als Chips oben, „Speichern“ fest am unteren Rand. Auf Tablet und Desktop stehen die drei Schritte als Abschnitte in einem Dialog untereinander.
- **Gym einrichten** als kurzer Ablauf mit vier Schritten:
  1. Name und Ort, darunter sofort die Liste ähnlicher Gyms mit „Das ist es“.
  2. **Hersteller:** Suchfeld mit Autovervollständigung, darunter die häufigsten Hersteller als große Chips zum Antippen (bei Gyms eines Anbieters die Hersteller seiner anderen Standorte zuerst). Ausgewählte Hersteller erscheinen als Chips oben. Unten „Weiter“ und „Hersteller unbekannt“.
  3. Nur ohne Hersteller: Vorlage als große Auswahlkarten.
  4. **Abhakliste:** Mit Herstellern oben eine Chip-Reihe zum Filtern nach Hersteller, darunter Bereiche als zuklappbare Abschnitte mit den Modellen der gewählten Hersteller (Modellname, Gerätetyp und Gewichtsbereich in einer Zeile); ohne Hersteller jeder Gerätetyp als Zeile mit großem Kontrollkästchen und einem kleinen Zahlenwähler für die Anzahl, der erst erscheint, wenn das Gerät abgehakt ist. Oben eine Zeile „18 Geräte ausgewählt · 142 Übungen ausführbar“, die sich mit jedem Haken aktualisiert. Am Ende jedes Bereichs „Anderes Gerät hinzufügen“ für herstellerlose Geräte oder andere Hersteller. Unten fest „Fertig“.
- **Gerät hinzufügen** als Bottom Sheet: oben ein Suchfeld mit Autovervollständigung über Gerätetypen und Herstellermodelle. Ein Treffer zeigt Hersteller, Modell und Gewichtsbereich in einer Zeile. Nach der Auswahl stehen nur noch Anzahl und Bereich zur Bestätigung da, alle anderen Werte sind vorbelegt und unter „Details“ zugeklappt. „Speichern“ fest am unteren Rand. Ohne Treffer bietet die letzte Zeile „‚…‘ als neues Modell eintragen“.
- **Per Foto erkennen** (#253, ADR 0109): Im Blatt „Gerät hinzufügen“ über dem Suchfeld eine Schaltfläche „Per Foto erkennen“ (nur mit KI-Trainer, offline deaktiviert). Erst ein kurzer Hinweis (keine Personen, Gesichter, Namensschilder; Bild ohne Metadaten, nicht gespeichert), dann zwei große Schaltflächen „Foto aufnehmen“ (Kamera erst nach Antippen) und „Aus Galerie wählen“. Fotos werden erst gesammelt (ADR 0125): Vorschau mit Nummer und Entfernen, „3 von 20 Fotos gesammelt“, weitere Fotos aufnehmen oder wählen, dann „3 Fotos auswerten“ in einer Anfrage; fällt sie aus, bleiben die Fotos gesammelt und der Grund steht darüber. Während der Erkennung die Fotos als Vorschau, darüber ein Lichtstreifen (`gp-scan`, bei reduzierter Bewegung nur ein violetter Rahmen) und „3 Fotos werden zusammen ausgewertet …“ als Live-Region. Danach je erkanntem Gerät eine Gruppe „Fotos 1, 3 · Gerät 2 · hinten links“, darunter Anzahl und abgelesene Gewichte („2 Stück · abgelesen: 5–100 kg · Schritt 5 kg“), mit bis zu drei Kandidaten als Auswahlkarten (Gerätetyp, Stufe „wahrscheinlich“, „möglich“, „unsicher“, Herstellermodell, Merkmale, Übungen unter „Details“) und „Nicht übernehmen“; ab „möglich“ ist der beste vorausgewählt. „Gerät übernehmen“ bzw. „3 Geräte übernehmen“: ein Gerät geht in denselben Bestätigungsschritt wie bei der Suche, mehrere werden mit erkannter Anzahl und Gewichten auf einmal übernommen (Abhakliste: abgehakt eingefügt). Unter dem Ergebnis lassen sich weitere Fotos anhängen. „Von Hand suchen“ steht immer darunter. Im Training bietet „Übung ersetzen“ „An diesem Gerät (Foto)“; dort sind die Übungen je Gerät und Kandidat direkt antippbar.
- **Gerät bearbeiten:** große Zahleneingaben für Gewicht von, bis und Schrittweite, Status als drei Chips, Herkunft und Stand der Herstellerdaten als kleine Zeile. Geänderte Werte zeigen ein Kennzeichen „weicht vom Hersteller ab“ mit der Möglichkeit, den Herstellerwert wiederherzustellen. Darunter die Übungen des Geräts mit „Ergänzen“ und „Ausschließen“.
- **Im aktiven Training:** Beim Überspringen einer Übung erscheint ein kleines Bottom Sheet mit vier großen Schaltflächen: „Gerät belegt“, „Gerät defekt“, „Nicht vorhanden“, „Einfach überspringen“. Kein weiterer Schritt.
- **Nach dem Training:** In der Zusammenfassung höchstens eine Karte „Stimmt das noch?“ mit dem Gerätenamen und drei Schaltflächen nebeneinander sowie „Überspringen“ als Textlink. Die Schaltflächen hängen vom Zustand ab: Gerät in Betrieb „Ja“, „Defekt“, „Nicht mehr da“; als defekt gemeldetes Gerät „Ja, noch defekt“, „Läuft wieder“, „Nicht mehr da“ (Klärung #23 Punkt 2, FA-GYM-11). Sie stört das Speichern des Trainings nicht.
- **Verlauf:** Liste der Änderungen mit Datum, Art und altem und neuem Wert, ohne Namen, je Zeile „Rückgängig“.
- **Tablet und Desktop:** Abhakliste und Geräteliste als Tabelle mit direkt änderbaren Zellen, rechts die Vorschau der ausführbaren Übungen, die sich live aktualisiert.

### 5.20 Administration

Zur Administration gehören auch die Reaktionsvorlagen des Kontrahenten-Modus (Liste je Anlass mit Ziehgriff zum Sortieren; im Bearbeiten eine Tabelle mit den Zeilen Deutsch und Englisch und den Spalten neutral, weiblich, männlich, daneben eine Vorschau der Benachrichtigung), Meldungen zum Kontrahenten-Modus, Herstellerquellen (Liste mit Status der letzten Abfrage als Text und Farbpunkt, Detail mit Abfrageergebnissen), Prüfliste (je Eintrag Vorschlag, Begründung und die Schaltflächen „Freigeben“ und „Verwerfen“) und Moderation (gemeldete Änderungen mit Vorher und Nachher). Die Administration wird primär für Tablet und Desktop gestaltet, bleibt aber auf dem Smartphone nutzbar: Tabellen werden dort zu Kartenlisten, bei denen jede Zeile eine Karte mit den wichtigsten Feldern ist. Formulare für KI-Konfiguration und Datenschutzhinweise sind einspaltig mit fester Speicherleiste.

### 5.21 Kontrahenten (Übersicht und Verlauf)

- **Smartphone:**
  1. Kopfzeile „KONTRAHENTEN“, rechts die Aktion „Kontrahent hinzufügen“ (Symbol QR-Code mit Plus). Bei pausiertem Modus darunter ein Hinweisband „Modus pausiert · Einschalten“; der Verlauf bleibt lesbar, „Reagieren“ und „Kontrahent hinzufügen“ sind deaktiviert.
  2. Horizontale Reihe der Kontrahenten als runde Initialen-Kreise mit dem Vornamen darunter. Ein Ring in der Akzentfarbe zeigt „in der letzten Stunde gestartet“ (ein „trainiert gerade“ gibt es nicht, weil das Ende eines Trainings nicht geteilt wird), ein kleiner Punkt „heute trainiert“, ein gedämpfter Kreis mit Text „pausiert“ einen pausierten Kontrahenten, ein durchgestrichenes Glockensymbol „stumm“. Antippen filtert den Verlauf auf diese Person. Die Reihe ist seitlich wischbar und sortiert nach letzter Aktivität; ab etwa 10 Kontrahenten steht am Ende „Alle“, das eine durchsuchbare Liste öffnet (bis zu 100).
  3. **Verlauf** als Liste, neueste oben, nach Tagen gruppiert („Heute“, „Gestern“, Datum). Jede Zeile: Symbol des Anlasses (Startflagge bzw. Pokal), Text der Mitteilung, Uhrzeit. Nachgemeldete Starts tragen „hat um 18:05 trainiert“. Darunter die Reaktionen als kleine Zeile („Du: Viel Erfolg!“, „Sam: Respekt!“). Bei Mitteilungen ohne eigene Reaktion steht rechts die Schaltfläche „Reagieren“.
  4. Eigene Mitteilungen erscheinen ebenfalls, rechtsbündig und schwächer getönt, mit den Reaktionen der Kontrahenten darunter, damit sichtbar ist, wer reagiert hat.
  5. Ohne Kontrahenten: Leerzustand mit kurzer Erklärung („Verbinde dich mit Menschen, die du kennst. Ihr erfahrt gegenseitig, wann ihr trainiert und wann ihr eine Bestleistung schafft.“) und großer Schaltfläche „Kontrahent hinzufügen“.
- **Detail eines Kontrahenten** (`/rivals/:id`, auf dem Smartphone eigener Bildschirm, Antippen auf den Namen): Name, „verbunden seit“, Verlauf nur mit dieser Person, darunter die Aktionen „Stummschalten“ (Schalter), „Melden“, „Verbindung beenden“ und „Blockieren“ (beide im farblich abgesetzten Gefahrenbereich, mit Bestätigung im Bottom Sheet). Optional (Kann-Anforderung) eine Zeile „Diese Woche: du 3 Trainings, Sam 2“.
- **Tablet:** Liste der Kontrahenten links, Verlauf der gewählten Person bzw. aller rechts.
- **Desktop:** Wie Tablet; zusätzlich lässt sich der Verlauf wie der KI-Chat im rechten Seitenpanel geöffnet halten.

### 5.22 Kontrahent hinzufügen

Der Bildschirm „Kontrahent hinzufügen“ ist nur erreichbar, wenn der Modus eingeschaltet und die Einwilligung erteilt ist; sonst öffnet „Kontrahent hinzufügen“ zuerst 5.23 und kehrt danach hierher zurück. Kein QR-Code, kein Platzhalter und kein Kamerabild erscheint vor der Einwilligung.

Ein Bildschirm mit zwei Reitern als Segmentschalter oben: „Meinen Code zeigen“ und „Code scannen“. Voreinstellung ist „Meinen Code zeigen“, weil meist die Person zeigt, die das Verbinden vorschlägt.

- **Meinen Code zeigen:** Großer QR-Code in der Mitte (mindestens 240 Pixel, dunkle Module auf hellem Grund auch im dunklen Design, mit hellem Rand), darüber der eigene Name, darunter der sechsstellige Zahlencode in sehr großer, gesperrter Schrift (z. B. „482 913“) und ein schmaler, ruhig ablaufender Ring um den QR-Code, der den Wechsel alle 10 Sekunden anzeigt mit dem Text „QR-Code wechselt alle 10 Sekunden“ (bei reduzierter Bewegung ohne Animation, Text „QR-Code wechselt laufend“). Der Wechsel geschieht ohne Zutun und ohne Flackern. Wechselt die Person die App oder wird der Bildschirm verdeckt, ersetzt eine neutrale Fläche „Code ausgeblendet · Antippen zum Anzeigen“ den Code. Unter dem Zahlencode steht klein „Zahlencode gültig noch 0:42“: Der Zahlencode gilt 60 Sekunden und nur einmal, unabhängig vom Wechsel des QR-Codes (Klärung #23 Punkt 1, E-73); die Eingabe nennt das als „Der Code gilt 60 Sekunden und nur einmal.“ Während der Code angezeigt wird, hält die App den Bildschirm wach. Die Helligkeit kann eine Web-App nicht anheben; deshalb liegt der Code auf einer großen, rein weißen Fläche, und bei dunklem Design erscheint der Hinweis „Bildschirm hell stellen“. Hinweis darunter: „Nur persönlich: Lass dein Gegenüber den Code scannen.“ Nach 5 Minuten ohne Scan pausiert die Anzeige („Antippen zum Fortsetzen“).
- **Code scannen:** Erst eine Erklärung mit Schaltfläche „Kamera öffnen“ (die Kamera startet nie von selbst). Danach Kamerabild bildschirmfüllend mit Rahmen in der Mitte, oben „Abbrechen“, unten der Link „Zahlencode eingeben“. Die Zahlencode-Eingabe sind sechs große Felder mit Zifferntastatur.
- **Bestätigen:** Nach dem Scannen erscheint bei beiden ein Bottom Sheet: Initialen-Kreis und Name des Gegenübers, darunter in einem Satz, was ab jetzt geteilt wird, und die Schaltflächen „Verbinden“ (primär) und „Abbrechen“. Bei der zeigenden Person erscheint das Sheet über dem QR-Code, sobald gescannt wurde. Sobald gescannt wurde, wechselt der Code nicht weiter. Solange die andere Seite noch nicht bestätigt hat, zeigt das Sheet „Warte auf Sam …“ mit der verbleibenden Zeit (2 Minuten). Bricht eine Seite ab, zeigt die andere „Nicht verbunden“. Erfolg: kurzer Bestätigungszustand mit Häkchen und Vibration, danach zurück zu 5.21.
- **Fehler** erscheinen direkt im Sheet mit klarer Handlung: „Code abgelaufen – neu scannen“, „Zeit abgelaufen – noch einmal versuchen“, „Höchstens 100 Kontrahenten“, „Verbinden ist gerade nicht möglich“ (ohne Grund bei Blockierung), „Keine Internetverbindung“.
- **Tablet und Desktop:** QR-Code und Zahlencode nebeneinander in einer zentrierten Karte. Scannen ist auf Geräten ohne rückseitige Kamera über die Frontkamera oder den Zahlencode möglich.

### 5.23 Kontrahenten-Modus einschalten (Einwilligung)

- Bottom Sheet bzw. eigener Bildschirm in drei kurzen Schritten mit Fortschrittspunkten:
  1. **Was geteilt wird:** zwei Spalten bzw. auf dem Smartphone zwei Blöcke untereinander, „Das erfahren deine Kontrahenten“ (mit Häkchen) und „Das erfahren sie nie“ (mit durchgestrichenem Symbol). Darunter der Satz, dass jeder Trainingsstart mitgeteilt wird.
  2. **So sehen dich Kontrahenten:** Vorschau einer Mitteilung mit dem echten Namen („Alex hat ein Training gestartet“) und dem Hinweis, dass der Name aus dem Konto kommt. Schalter „Wert bei Bestleistungen mitteilen“.
  3. **Reaktionen an dich:** Beispieltext in der Form, die zum Geschlecht im Fitnessprofil passt (bzw. neutral ohne Angabe), mit Link „im Fitnessprofil ändern“. Keine eigene Zustimmung.
- Abschluss mit „Zustimmen und einschalten“. Wurde 5.23 aus „Kontrahent hinzufügen“ geöffnet, geht es danach direkt zu 5.22. Sind Benachrichtigungen noch nicht erlaubt, folgt direkt die Abfrage; auf dem iPhone ohne Installation der Hinweis zur Installation.

### 5.24 Reaktion wählen

- **Bottom Sheet** über dem aktuellen Bildschirm, ausgelöst durch „Reagieren“ oder durch Antippen einer Benachrichtigung. Oben die Mitteilung, auf die reagiert wird. Darunter die Reaktionen des Anlasses als große, volle Breite einnehmende Schaltflächen (mindestens 56 Pixel hoch), je mit optionalem Emoji links und genau dem Text, der beim Empfänger ankommt. Ein Tippen sendet sofort; kein zweiter Bestätigungsschritt, aber ein Toast „Gesendet · Rückgängig“. Eine bereits gewählte Reaktion ist markiert; erneutes Tippen auf eine andere ändert sie, „Zurücknehmen“ steht klein darunter.
- Offline zeigt der Toast „Wird gesendet, sobald du online bist“.

### 5.25 Benachrichtigungen des Kontrahenten-Modus

Die Systembenachrichtigung ist nicht frei gestaltbar, ihr Inhalt wird aber festgelegt:

- **Titel:** Name des Kontrahenten, bei „Details verbergen“ „Gymprint“.
- **Text:** „hat ein Training gestartet: Tag B Pull · 6 Übungen“ bzw. „neue Bestleistung im Bankdrücken: 85 kg × 5“ bzw. „reagiert: Respekt!“; bei verborgenen Details „Neues von einem Kontrahenten“.
- **Symbol:** App-Icon; als Zusatz eine kleine Grafik für Start (Flagge) bzw. Bestleistung (Pokal), wo die Plattform das unterstützt.
- **Aktionen:** bis zu zwei Reaktionen und „Mehr …“ (öffnet 5.24). Bei Reaktionsbenachrichtigungen keine Aktionen.
- Mehrere Mitteilungen desselben Kontrahenten ersetzen sich, statt sich zu stapeln.

---

## 6. Wiederkehrende Bausteine

| Baustein | Verhalten auf dem Smartphone | Erweiterung auf größeren Stufen |
|---|---|---|
| Große Zahleneingabe | Wert in großer Schrift, Beschriftung klein oben links, Plus und Minus als 56-Pixel-Flächen, Antippen des Werts öffnet die Zifferntastatur | Pfeiltasten und Mausrad verändern den Wert |
| Karte | volle Breite, getönte Fläche, keine Rahmenlinie | Container-Abfrage ordnet Inhalte nebeneinander |
| Liste | Einträge mit 16 Pixel Abstand, abwechselnd getönt | Tabelle mit Spalten ab Stufe L, wo sinnvoll |
| Chip | voll gerundet, antippbar, mindestens 32 Pixel hoch mit 48 Pixel Trefferfläche | unverändert |
| Bottom Sheet | gleitet von unten, Griff zum Schließen, Fokus wird gefangen | wird zum zentrierten Dialog |
| Schwebende Aktionsleiste | pillenförmig über der Navigation | wird zur Schaltfläche am Bereichsende |
| Leerzustand | kurzer Text und eine eindeutige Aktion | unverändert, zentriert |
| Ladezustand | Platzhalterflächen in Form der Inhalte (Skeleton), kein Vollbild-Spinner | unverändert |
| Offline-Kennzeichnung | dezente Statuszeile und Hinweis an betroffenen Schaltflächen | unverändert |
| Toast | über der Navigation, mit Aktion (z. B. „Chat öffnen") | unten rechts |
| Initialen-Kreis | runder Kreis mit den Anfangsbuchstaben des Namens auf einer aus dem Namen abgeleiteten Tönung der Designpalette, Zustände als Ring und Punkt jeweils zusätzlich mit Text für Screenreader | unverändert |
| QR-Anzeige | großer Code auf weißer Fläche, Wechselring, Zahlencode mit Restzeit; hält den Bildschirm wach, blendet sich im Hintergrund aus | Code und Zahlencode nebeneinander |

---

## 7. Interaktion und Bedienbarkeit

- **Trefferflächen** mindestens 48 × 48 Pixel, im aktiven Training mindestens 56 × 56 Pixel, mit mindestens 8 Pixel Abstand zueinander.
- **Gesten** sind immer eine Abkürzung, nie der einzige Weg. Wischen zum Löschen hat zusätzlich einen Menüeintrag; Ziehen zum Sortieren hat zusätzlich Pfeiltasten.
- **Rückmeldung** bei jeder Aktion sofort sichtbar (optimistische Aktualisierung), Vibration bei Satzabschluss und Pausenende, falls aktiviert.
- **Zurück-Verhalten:** Die System-Zurück-Geste schließt zuerst offene Sheets, dann den Detailbereich, dann den Bildschirm. Im aktiven Training führt sie nicht unbemerkt hinaus, sondern fragt nach.
- **Eingabetypen:** Zahlenfelder öffnen die Zifferntastatur, Uhrzeitfelder die Zeitauswahl des Systems.
- **Bildschirm wach halten** im aktiven Training.
- **Lesbarkeit im Studio:** Kennzahlen im aktiven Training mindestens 48 Pixel Schriftgröße, Kontrast mindestens 7:1 für diese Werte.

---

## 8. Barrierefreiheit

- Kontrastverhältnis mindestens 4,5:1 für Text, 3:1 für Bedienelemente und Fokusmarkierungen, in beiden Designs.
- Sichtbarer Fokusring in der Akzentfarbe für Tastaturbedienung.
- Sinnvolle Überschriftenhierarchie pro Bildschirm, Landmarken für Navigation, Hauptinhalt und Ergänzungen.
- Alle Symbolschaltflächen mit Textbeschriftung für Screenreader.
- Live-Bereiche für Pausen-Countdown (nur Start und Ende ansagen, nicht jede Sekunde), Satzabschluss und eintreffende KI-Antworten.
- Statusfarben der KI-Schaltfläche zusätzlich als Text („arbeitet", „Fehler", „Aktion nötig"), nie nur über Farbe.
- Text bis 200 % Vergrößerung ohne Verlust von Inhalten, Layout bricht dann auf die einspaltige Darstellung um.

---

## 9. Leistung im mobilen Netz

- Jeder Fachbereich wird erst beim ersten Aufruf geladen (Lazy Loading). Das aktive Training wird nach dem Login im Hintergrund vorgeladen, damit es offline sicher verfügbar ist.
- Schriften als variable Schriften in WOFF2, nur benötigte Zeichensätze, lokal ausgeliefert.
- Keine Bilder in der Kernoberfläche. Darstellungen wie Fortschrittsringe und Balken werden als einfache Formen gezeichnet.
- Listen mit vielen Einträgen (Historie, Bibliothek) werden virtualisiert bzw. seitenweise nachgeladen.
- Antworten des KI-Trainers werden gestreamt, sodass erste Zeichen früh erscheinen.

---

## 10. Prüfung des Aufbaus

| Prüfung | Geräte bzw. Breiten |
|---|---|
| Manuelle Prüfung jedes Bildschirms | 320, 360, 390, 414 px (hochkant), 740 px (quer), 768, 1024, 1280, 1440 px |
| Reale Geräte | ein aktuelles Android-Gerät, ein aktuelles iPhone, ein iPad, ein Desktop-Browser |
| Automatisch | End-to-End-Tests mit Geräteemulation für Smartphone und Desktop, Barrierefreiheitsprüfung (axe, hell und dunkel), Ladezeitmessung mit Mittelklasse-Drosselung (LCP, Total Blocking Time) und Bundle-Budget (ADR 0014) |
| Studio-Test | Training mit einer Hand, im Flugmodus, bei hellem Licht und mit Handschuhen bzw. feuchten Fingern |
| Kontrahenten | Verbinden zweier echter Telefone (Android und iPhone) im Studio bei schlechtem Licht und Spiegelung, Zahlencode als Ersatz, Reaktion aus der Benachrichtigung bei gesperrtem Bildschirm, Benachrichtigung mit verborgenen Details |
