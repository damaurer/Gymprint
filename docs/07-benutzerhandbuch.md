# Gymprint – Benutzerhandbuch

| Feld | Inhalt |
|---|---|
| Dokument | Benutzerhandbuch für Sportler und Administratoren, gegliedert nach Bildschirmen |
| Stand | 14.11.2026, Entwurf 0.1 (Planungsstand, vor der Umsetzung) |
| Grundlage | [Aufbau der Oberfläche](04-aufbau-responsive-mobile-first.md), Designentwurf „Neon Flow“ (Design-Canvas mit 39 Bildschirmen in je sechs Fassungen und zwei Administrationsansichten), [Betriebshandbuch Teil A](03-betriebshandbuch.md), [Fachliche Anforderungen](01-fachliche-anforderungen.md), [Entscheidungen](05-offene-entscheidungen.md) E-01 bis E-70 |
| Zielgruppen | Teil I bis III: Sportler. Teil IV: Administratoren. |

Dieses Handbuch erklärt jeden Bildschirm von Gymprint und jede Funktion darauf. Es beschreibt den geplanten Stand; Bezeichnungen und Zahlen in den Beispielen (etwa „Tag B Pull“ oder „Studio Mitte“) stammen aus dem Designentwurf. Das Handbuch wird mit der Umsetzung fortgeschrieben.

Das [Betriebshandbuch](03-betriebshandbuch.md) bleibt das Dokument für Betreiber (Installation, Konfiguration, Sicherung). Dieses Handbuch ist für die Menschen geschrieben, die mit Gymprint trainieren.

**So ist das Handbuch aufgebaut:** Jeder Bildschirm hat einen eigenen Abschnitt mit denselben Teilen: wozu er dient, wie man hinkommt, was man dort sieht und tun kann, und, wo nötig, was auf Tablet oder Desktop anders bedient wird und was ohne Internet gilt. Unterschiede zwischen Smartphone, Tablet und Desktop stehen nur dort, wo sie die Bedienung ändern. Was überall gleich ist (helles und dunkles Design, größere Abstände, mehr Spalten), steht einmal in Kapitel 1.

---

## Inhalt

- **Teil I – Grundlagen**
  - 1 Bedienung allgemein
- **Teil II – Bildschirme für Sportler**
  - 2 Erste Schritte (Willkommen, Anmeldung, Datenschutzhinweise, Erstgespräch)
  - 3 Startseite und Auswertung (Dashboard, Statistik, Trainingshistorie)
  - 4 Trainieren (Aktives Training, Pause, Ergebnis)
  - 5 Pläne und Programm (Planübersicht, Plan bearbeiten, Übungs-Konfigurator, Geteilter Plan, Mein Programm, Planvorschlag prüfen)
  - 6 Übungsbibliothek
  - 7 KI-Trainer
  - 8 Ernährung
  - 9 Gym und Geräte (Gym-Suche, Gym-Seite, Gym einrichten, Gerät erfassen, Gerät bearbeiten, Homegym)
  - 10 Einstellungen und Fitnessprofil
- **Teil III – Kontrahenten**
  - 11 Kontrahenten-Modus (15 Ansichten)
- **Teil IV – Administration**
  - 12 Administration
- **Anhang**
  - A Sprachbefehle im Training
  - B Was ohne Internet geht
  - C Tastaturkürzel auf dem Desktop
  - D Benachrichtigungen im Überblick
  - E Verzeichnis der Bildschirme
  - F Hinweise für die Überarbeitung

---

# Teil I – Grundlagen

## 1 Bedienung allgemein

### 1.1 Gymprint aufrufen und installieren

Gymprint ist eine Web-App (PWA). Sie läuft im Browser und lässt sich wie eine App auf dem Gerät installieren.

1. Gymprint im Browser unter der Adresse des Betreibers öffnen.
2. **Android (Chrome, Edge):** Beim Hinweis „Gymprint installieren“ auf „Installieren“ tippen. Gymprint liegt danach auf dem Startbildschirm.
3. **iPhone und iPad (Safari):** Der Hinweis erklärt den Weg: „Teilen“ antippen, dann „Zum Home-Bildschirm“. Erst nach der Installation kann Gymprint auf dem iPhone Benachrichtigungen senden. Das betrifft Erinnerungen, die Antworten des KI-Trainers und den Kontrahenten-Modus.
4. **Desktop:** Über das Installationssymbol in der Adressleiste installieren oder einfach im Browser nutzen.

„Nicht jetzt“ schließt den Hinweis; er erscheint dann vorerst nicht wieder.

### 1.2 Der App-Rahmen je Gerät

Gymprint ist zuerst für das Smartphone in der Hand im Studio gebaut. Auf größeren Bildschirmen kommen Spalten dazu, die Abläufe bleiben gleich.

| | Smartphone | Tablet | Desktop |
|---|---|---|---|
| Navigation | Leiste unten mit fünf Zielen: Home, Pläne, KI-Trainer (Mitte, runde Schaltfläche), Ernährung, Einstellungen | Schiene am linken Rand mit Symbolen und kurzer Beschriftung, KI-Trainer oben in der Schiene | Ausgeklappte Seitenleiste links mit Logo, Home, Pläne, Statistik, Kontrahenten (nur bei eingeschaltetem Modus, mit Zähler), Ernährung, Einstellungen, darunter KI-Trainer mit Status, ganz unten Konto und Abmelden |
| Kopfzeile | Oben, bleibt beim Scrollen stehen: Zurück-Pfeil oder Logo, Titel, rechts höchstens eine Aktion (z. B. Suche oder Menü) | Titel als Überschrift im Inhalt | wie Tablet |
| Listen | Antippen öffnet einen neuen Bildschirm | Liste links, Detail rechts. Antippen öffnet das Detail rechts, der Bildschirm wechselt nicht | wie Tablet, teils mit dritter Spalte |
| Dialoge | Blatt, das von unten hereingleitet (Bottom Sheet), mit Griff zum Herunterwischen | Zentriertes Fenster | Zentriertes Fenster |
| Hauptaktion | Schwebende, pillenförmige Leiste über der Navigation (z. B. „Plan speichern“) | Schaltfläche am unteren Rand des Bereichs | wie Tablet |
| Kurze Meldungen (Toasts) | Über der Navigation | Unten rechts | Unten rechts |
| Zusatz | – | – | KI-Trainer als rechtes Seitenpanel neben jedem Bildschirm, Tastaturkürzel (Anhang C) |

Im **aktiven Training** gibt es keine Navigation: Das Training läuft im Vollbild, damit keine Fehlberührung den Bildschirm wechselt.

Der Bereich **Kontrahenten** hat auf dem Smartphone und Tablet keinen eigenen Platz in der Navigation. Er ist über die Kontrahenten-Karte im Dashboard, über die Einstellungen und über das Antippen einer Benachrichtigung erreichbar. Gibt es ungelesene Mitteilungen, zeigt das Home-Symbol einen kleinen Punkt.

### 1.3 Die KI-Schaltfläche

Die runde Schaltfläche in der Mitte der Navigation öffnet den KI-Trainer (Kapitel 7). Ihr Leuchten zeigt den Zustand, zusätzlich als Text für Screenreader:

| Leuchten | Bedeutung |
|---|---|
| ruhig, mehrfarbig | bereit |
| blau | Der Trainer arbeitet gerade (z. B. an einem Plan) |
| gelb | Eine Aktion ist nötig, z. B. ein Planvorschlag wartet, der Trainer ist ausgeschaltet oder das Tageskontingent ist aufgebraucht |
| rot | Fehler bei der letzten Anfrage |

**Lang drücken** startet direkt die Spracheingabe an den Trainer. Auf dem Desktop steht der Zustand als Text unter dem Eintrag „KI-Trainer“ (z. B. „Aktion nötig: Planvorschlag“).

### 1.4 Statuszeile und Offline-Betrieb

Direkt unter der Kopfzeile erscheint bei Bedarf eine schmale Statuszeile. Sie zeigt:

- „Offline – alles außer KI verfügbar“, wenn keine Verbindung besteht,
- wie viele Änderungen noch nicht übertragen sind,
- offene Konflikte, wenn dieselbe Sache auf zwei Geräten unterschiedlich geändert wurde (Antippen zeigt beide Fassungen, du wählst eine),
- den Hinweis „Neue Version verfügbar – Jetzt aktualisieren“. Nach dem Antippen lädt die App neu; nicht übertragene Trainingsdaten bleiben erhalten.

Antippen der Statuszeile zeigt Details. Fast alles funktioniert ohne Internet. Was nicht geht, ist an der jeweiligen Schaltfläche erklärt und in Anhang B zusammengefasst.

### 1.5 Wiederkehrende Bedienelemente

| Element | So bedienst du es |
|---|---|
| Große Zahleneingabe | Plus und Minus links und rechts ändern den Wert in festen Schritten. Antippen des Werts öffnet die Zifferntastatur. Auf dem Desktop ändern auch Pfeiltasten und Mausrad den Wert. |
| Chip | Kleine, runde Auswahlfläche. Antippen wählt aus oder ab, z. B. Tags, Filter, Zeiträume. |
| Bottom Sheet | Gleitet von unten herein. Mit dem Griff oben nach unten wischen oder die Zurück-Geste schließt es. |
| Wischen auf einer Zeile | Abkürzung für Aktionen wie Löschen oder „Defekt“. Jede Wischaktion gibt es zusätzlich im Menü der Zeile. |
| Ziehgriff | Ändert die Reihenfolge. Auf dem Desktop geht das auch mit den Pfeiltasten. |
| Rückgängig | Nach vielen Aktionen erscheint kurz „Rückgängig“ in einem Band oder Toast. |
| Leerzustand | Ist ein Bereich noch leer, steht dort ein kurzer Satz und genau eine Schaltfläche, mit der es losgeht. |
| Ladezustand | Graue Platzhalter in Form der Inhalte; die App blockiert nie den ganzen Bildschirm. |

**Zurück:** Die Zurück-Geste des Systems schließt zuerst ein offenes Blatt, dann den Detailbereich, dann den Bildschirm. Im aktiven Training fragt die App nach, statt das Training unbemerkt zu verlassen.

### 1.6 Darstellung und Barrierefreiheit

- **Design:** Hell, dunkel oder wie das System (Einstellungen → Design). Beide Designs sind gleichwertig.
- **Bewegung reduzieren:** Schaltet alle Lichteffekte und Übergänge ab (umlaufende Lichtringe, fließender Glanz, pulsierendes Mikrofon). Stattdessen zeigen feste Markierungen und Text den Zustand. Gymprint folgt außerdem der Systemeinstellung.
- **Zustände nie nur über Farbe:** Erledigt, ungeprüft, defekt, verschoben und Ähnliches steht immer auch als Text oder Symbol da.
- **Screenreader:** Alle Symbolschaltflächen haben eine Beschriftung. Satzabschluss, Pausenstart und -ende sowie eintreffende KI-Antworten werden angesagt.
- **Textgröße:** Bis 200 % Vergrößerung bleibt alles bedienbar; die Ansicht bricht dann auf eine Spalte um.
- **Touch:** Alle Ziele sind mindestens 48 × 48 Pixel groß, im aktiven Training mindestens 56 × 56 Pixel.

---

# Teil II – Bildschirme für Sportler

## 2 Erste Schritte

### 2.1 Willkommen und Anmeldung

**Wozu:** Startseite für alle, die nicht angemeldet sind.

**So kommst du hin:** Beim Aufruf von Gymprint ohne Anmeldung und nach dem Abmelden.

**Was du siehst und tun kannst:**

- Oben das Logo, in der Mitte der Satz „Dein Training hinterlässt Spuren.“ und eine kurze Erklärung der drei Kernfunktionen: Pläne, die zum Gym passen, Sätze per Tippen oder Stimme erfassen, ein Trainer, der erklärt, was er ändert.
- **Anmelden:** Die große Schaltfläche unten öffnet die Anmeldeseite (2.2).
- **„Gymprint ist nur auf Einladung nutzbar.“** Einen Registrieren-Knopf gibt es nicht. Wer eingeladen ist, folgt dem Link aus der Einladungs-E-Mail.
- **Datenschutzhinweise:** Der Textlink zeigt die Hinweise zum Lesen, ohne dass man angemeldet sein muss.

**Tablet und Desktop:** Zweispaltig, die Bedienung bleibt gleich.

**Ohne Internet:** Anmelden ist nicht möglich. Wer schon angemeldet war, landet direkt im Dashboard.

### 2.2 Anmeldung (Keycloak-Anmeldeseite)

**Wozu:** Anmelden mit dem Gymprint-Konto, Passwort setzen nach einer Einladung, Passwort zurücksetzen. Die Seite gehört zum zentralen Anmeldedienst (Keycloak), sieht aber aus wie Gymprint.

**So kommst du hin:** Über „Anmelden“ auf der Willkommensseite oder über den Link in der Einladungs-E-Mail.

**Was du siehst und tun kannst:**

- **E-Mail** und **Passwort** eingeben, dann **„Anmelden“**.
- **Angemeldet bleiben:** Ist es gesetzt, musst du im Studio nicht erneut ein Passwort eingeben.
- **Passwort vergessen?** Schickt eine E-Mail mit einem Link zum Zurücksetzen.
- **Erstes Passwort setzen:** Der Einladungslink führt direkt hierher. Du legst dein Passwort fest und bestätigst deine E-Mail-Adresse. Der Link gilt 7 Tage und nur einmal. Ist er abgelaufen, bittest du die einladende Stelle um eine neue Einladung.
- **Datenschutzhinweise:** Textlink zum Nachlesen.

Hat der Betreiber einen zweiten Faktor aktiviert, fragt die Seite nach dem Passwort zusätzlich danach. Name, Passwort und zweiter Faktor lassen sich später unter Einstellungen → Konto ändern.

### 2.3 Datenschutzhinweise

**Wozu:** Bevor du Gymprint nutzt, bestätigst du, dass du weißt, wo deine Daten liegen und was mit ihnen geschieht.

**So kommst du hin:** Automatisch nach der ersten Anmeldung und jedes Mal, wenn der Betreiber die Hinweise ändert. Jederzeit nachlesen über Einstellungen → Hilfe & Rechtliches → Datenschutzhinweise.

**Was du siehst und tun kannst:**

- Überschrift „Deine Daten bei Gymprint“ und vier Punkte:
  - **Speicherung auf dem Server:** Pläne, Trainings und Profil liegen auf einem Server in Deutschland.
  - **KI-Verarbeitung auf dem Server:** Der Trainer arbeitet auf dem Server; an das Sprachmodell gehen nur anonymisierte Angaben.
  - **Keine Weitergabe an Dritte:** Andere Mitglieder sehen dich nicht. Geteilt wird nur, was du selbst per Link teilst (und im Kontrahenten-Modus, wenn du ihn einschaltest, siehe Kapitel 11).
  - **Erinnerungen sind optional:** Du entscheidest später, ob und wann Gymprint dich erinnert.
- **Kontrollkästchen** „Ich habe die Datenschutzhinweise gelesen und stimme zu.“ Der Link darin öffnet den vollständigen Text.
- **Bestätigen & fortfahren:** Wird erst nach dem Häkchen aktiv. Danach geht es beim ersten Mal weiter zum Erstgespräch (2.4).
- **Ablehnen:** Ohne Zustimmung kann Gymprint nicht genutzt werden. Du wirst abgemeldet und kannst später erneut zustimmen.

### 2.4 Erstgespräch mit dem Agenten

**Wozu:** In wenigen Minuten zum ersten Trainingsprogramm. Der KI-Trainer fragt, was er für einen passenden Plan wissen muss, und speichert deine Antworten als änderbare Angaben im Fitnessprofil.

**So kommst du hin:** Automatisch nach der ersten Bestätigung der Datenschutzhinweise. Später erneut über Fitnessprofil → „Gespräch erneut führen“ oder Mein Programm → „Neues Gespräch“. Ein unterbrochenes Gespräch lässt sich später fortsetzen, auch auf einem anderen Gerät.

**Was du siehst und tun kannst:**

- **Kopfzeile „Dein erster Plan“** mit einer Fortschrittsanzeige in Worten („Noch etwa 3 Fragen“). Die Zahl hängt von deinen Antworten ab. Rechts der Textlink **„Formular“** für alle, die lieber ein Formular ausfüllen.
- **Gesprächsverlauf:** Fragen des Trainers stehen links über die ganze Breite, deine Antworten rechts. Der Trainer fragt immer nur eine Sache und nichts doppelt. Typische Themen: Ziel, Erfahrung, Häufigkeit und Dauer, Gym oder Anbieter, automatische Gym-Erkennung, Beschwerden, Lieblingsübungen und Übungen, die du nicht machen willst.
- **Antwortvorschläge:** Unter manchen Fragen stehen große Chips (z. B. „2 Tage“, „3 Tage“, „4 Tage“, „Mehr“). Ein Tippen beantwortet die Frage.
- **„Verstanden: …“:** Nach jeder Antwort zeigt eine dezente Zeile, was der Trainer mitgenommen hat (z. B. „Verstanden: Muskelaufbau · Rücken, Schultern“). Antippen öffnet die Korrektur.
- **Eingabebereich** unten:
  - **Textfeld** links, **Senden** rechts.
  - **Mikrofon** in der Mitte, gleichwertig zum Tippen. Antippen startet die Aufnahme; die Schaltfläche wird zur Stopp-Taste, ein Pegelbalken und „HÖRT ZU · 0:07“ zeigen, dass zugehört wird. Der erkannte Text erscheint im Feld. Nach dem Stopp kannst du ihn korrigieren und dann senden. Tippen und Sprechen lassen sich beliebig abwechseln.
- **Einwilligungskarte:** Sprichst du über Beschwerden, Verletzungen oder Körperdaten, fragt der Trainer zuerst: „Darf ich Angaben zu Beschwerden und Verletzungen speichern …?“ **„Ja, verwenden“** speichert sie für die Planung. **„Nein, nicht speichern“** verwirft sie. Die Entscheidung lässt sich im Fitnessprofil jederzeit ändern.
- **Abkürzen:** „Reicht so, erstell den Plan“ (schreiben oder sagen) beendet die Fragen. Der Trainer nennt dann seine Annahmen.
- **Zusammenfassung:** Vor dem Plan zeigt eine Karte alle Angaben nach Gruppen (Ziel, Verfügbarkeit, Gym, Einschränkungen, Vorlieben, Notizen). Was der Trainer nur vermutet, ist als **„Annahme“** gekennzeichnet. **„Ändern“** neben jeder Zeile öffnet ein Blatt mit dem passenden Eingabefeld. **„Stimmt so, Plan erstellen“** startet die Planung.
- **Arbeitsstatus:** Im Verlauf steht „Plan wird erstellt …“. Du kannst die App solange verlassen; wenn der Vorschlag fertig ist, kommt ein Hinweis bzw. eine Benachrichtigung. Der Vorschlag erscheint als Karte, die „Planvorschlag prüfen“ (5.6) öffnet.

**Formular als Alternative:** Ein Schritt pro Bildschirm: große Auswahlkarten für Ziel und Erfahrung, Zahlenwähler für Tage pro Woche und Dauer, Gym-Auswahl (Karten „Festes Gym“ und „Anbieter“, Suche, „In der Nähe“, „Gym anlegen“, „Homegym anlegen“) und die Frage, ob das Gym automatisch erkannt werden soll. Unten **„Weiter“** und klein **„Überspringen“**.

**Tablet und Desktop:** Rechts neben dem Gespräch steht dauerhaft die Spalte **„Was ich bisher weiß“** mit allen erkannten Angaben. Du kannst sie dort direkt bearbeiten, ohne das Blatt zu öffnen. Auf dem Desktop sendet die Eingabetaste die Nachricht, ein Kürzel startet die Aufnahme (Anhang C).

**Ohne Internet:** Das Gespräch braucht den KI-Trainer und ist offline nicht verfügbar. Das Formular funktioniert auch ohne Verbindung und speichert deine Angaben im Fitnessprofil. Den Planvorschlag erstellt der Trainer, sobald du wieder online bist und ihn anforderst (Mein Programm, 5.5).

## 3 Startseite und Auswertung

### 3.1 Dashboard (Home)

**Wozu:** Der Überblick über heute: was fällig ist, wie die Woche läuft, und der schnellste Weg ins Training.

**So kommst du hin:** „Home“ in der Navigation. Nach der Anmeldung startet Gymprint hier.

**Was du siehst und tun kannst** (von oben nach unten):

1. **Kopfzeile:** Logo und rechts das Glockensymbol für Hinweise der App.
2. **Begrüßung** mit Datum und dem Status **„BEREIT“**.
3. **Gym-Chip** mit Ortssymbol und dem aktuellen Gym (z. B. „Studio Mitte“) bzw. „Ohne Gym“. Antippen öffnet die **Gym-Auswahl** als Blatt:
   - oben Gyms in der Nähe bzw. dein festes Gym, die Standorte deines Anbieters und deine Favoriten,
   - darunter **„Ohne Gym trainieren“** und **„Gym anlegen“**.
   - Läuft gerade die Standortbestimmung, zeigt der Chip einen dezenten Ladezustand; der Bildschirm bleibt bedienbar.
   - Hat Gymprint das Gym automatisch erkannt, erscheint einmalig der Toast **„Erkannt: Studio Mitte · Ändern“**. „Ändern“ öffnet die Auswahl.
4. **„Heute fällig: Tag B Pull“** bzw. „Nächster Trainingstag: …“ und der Link **„Statistik“** (3.2).
5. **Karte „Neuer Plan vorgeschlagen“** (nur wenn ein Vorschlag offen ist, und dann ganz oben, weil sie eine Entscheidung verlangt): ein Satz aus der Begründung, die Zahl der Änderungen, wie lange der Vorschlag noch gilt, und **„Ansehen“** (öffnet 5.6). Ohne Vorschlag steht an dieser Stelle kompakt dein aktives Programm mit dem nächsten Trainingstag.
6. **Kennzahlen:** Volumen in großer Schrift, darunter Trainingszeit und Satzanzahl. Daneben die **Streak** und ein **Wochenbalken** der letzten 7 Tage (gefüllt: trainiert, gestrichelt: heute fällig).
7. **Karte „Aktives Training“** (nur wenn eines läuft): Planname, verstrichene Zeit und **„Fortsetzen“**. Damit kannst du ein Training auch auf einem anderen Gerät weiterführen, sobald der letzte Stand übertragen ist.
8. **Kontrahenten-Karte** (nur bei eingeschaltetem Kontrahenten-Modus):
   - oben die neueste Mitteilung, z. B. „Sam trainiert gerade · Tag A Push“, mit Uhrzeit und **„Reagieren“** (öffnet das Reaktionsblatt, 11.14),
   - darunter deine Kontrahenten als Initialen-Kreise; ein Punkt heißt „heute trainiert“, ein gedämpfter Kreis „pausiert“,
   - Antippen der Karte öffnet die Kontrahenten-Übersicht (11.1).
   - Gab es 7 Tage keine Mitteilung, zeigt die Karte nur „Kontrahenten“ mit Pfeil. Ohne Kontrahenten heißt sie „Kontrahenten verbinden“.
9. **Schnellstart:** der vorgeschlagene Trainingstag mit Übungsanzahl, geschätzter Dauer und „letzte Gewichte vorgeladen“.
   - **„WORKOUT STARTEN“** startet das Training sofort (4.1).
   - **„Anderen Plan starten“** öffnet die Planauswahl.
   - Vorgeschlagen wird immer der nächste fällige Trainingstag. Wer am Montag nicht konnte, bekommt am Dienstag den Montagstag.
10. **Meine Pläne:** wischbare Kartenreihe mit Startknopf; „Alle anzeigen“ öffnet die Planübersicht (5.1).
11. **Letzte Einheiten:** die drei letzten Trainings. Antippen öffnet die Details, „Verlauf“ die ganze Historie (3.3).

**Leerzustand:** Ohne Plan steht statt der Kennzahlen ein Willkommensblock mit **„Ersten Plan erstellen“** und dem Hinweis, dass der KI-Trainer einen Plan vorschlagen kann.

**Tablet und Desktop:** Auf dem Desktop kommt eine kompakte Ernährungsübersicht des Tages hinzu (Kalorien übrig, Protein). Die Kontrahenten-Karte hat dort „Alle ansehen“; Kontrahenten erreichst du zusätzlich direkt über die Seitenleiste. Ansonsten ist nur die Anordnung anders (zwei bzw. drei Spalten).

### 3.2 Statistik

**Wozu:** Wie oft, wie lange und mit welchem Fortschritt du trainierst.

**So kommst du hin:** Link „Statistik“ im Dashboard; auf dem Desktop auch über die Seitenleiste.

**Was du siehst und tun kannst:**

- **Zeitraum** als wischbare Chip-Reihe: 4 W, 3 M, 6 M, 1 J, Gesamt. Alle Werte darunter beziehen sich auf den gewählten Zeitraum.
- **Kennzahlen** als Kacheln: Trainings, Trainingszeit, Volumen, Bestleistungen, außerdem Ø-Dauer, Trainingstreue und längste Streak. Jede Kachel zeigt die Veränderung zum vorherigen Zeitraum als Pfeil mit Text („↑ +12 %“, „→ gleich“).
- **Diagrammkarten**, eine pro Diagramm. Jede Karte hat eine Überschrift, die Kernaussage in einem Satz (z. B. „3,2 Trainings pro Woche, Ziel 3“), das Diagramm und **„Als Tabelle“**:

| Karte | Was sie zeigt | Bedienung |
|---|---|---|
| Häufigkeit | Trainings je Woche als Säulen, das Wochenziel als gestrichelte Linie; Wochen unter dem Ziel sind gedämpft | – |
| Trainingszeit | Zeit je Woche, gestapelt nach Kraft, Intervall und Ausdauer | Legende-Chips blenden einzelne Anteile ein und aus |
| Volumen | Volumen je Woche | Umschalter „Gesamt“ oder „Nach Muskelgruppe“ |
| Muskelgruppen | Sätze je Muskelgruppe als Rangliste; vernachlässigte Gruppen haben einen Hinweistext | – |
| Fortschritt je Übung | Verlauf einer Übung mit Punkten je Training; Bestleistungen hervorgehoben, Programmwechsel als senkrechte Linie | Übung über Suchfeld oder Liste der zuletzt trainierten wählen; bei Kraftübungen Umschalter „Bestes Gewicht“ oder „Geschätztes Maximum“ |
| Kalender | Trainingstage als Quadrate in vier Abstufungen nach Trainingszeit | Antippen eines Tages zeigt das Training |
| Planerfüllung | Verlauf je Woche | – |
| Körperdaten | Körpergewicht und Körperfett (nur mit Einwilligung im Fitnessprofil) | – |
| Bestleistungen | Liste aller Bestwerte mit Datum | Filter über Muskelgruppen-Chips |

- **Werte ablesen:** Antippen einer Säule oder eines Punkts zeigt den genauen Wert über dem Diagramm, nicht unter dem Finger. Waagerecht wischen verschiebt die Auswahl.
- **„Als Tabelle“** zeigt dieselben Daten als Tabelle, auch für Screenreader.
- **Leerzustand:** Bei weniger als zwei Wochen Daten erklärt ein Hinweis, ab wann die Diagramme aussagekräftig sind, und listet die bisherigen Werte.

**Tablet und Desktop:** Der Kalender zeigt ab Tablet das ganze Jahr statt eines Monats. Auf dem Desktop steht die Übungsliste für „Fortschritt je Übung“ dauerhaft als Seitenspalte; ein Klick wechselt die Übung.

**Ohne Internet:** Es erscheint der zuletzt geladene Stand. Fragen zur Statistik kannst du auch dem KI-Trainer stellen („Wie hat sich mein Bankdrücken entwickelt?“), wenn du online bist.

### 3.3 Trainingshistorie

**Wozu:** Alle abgeschlossenen Trainings nachschlagen und korrigieren.

**So kommst du hin:** „Verlauf“ unter „Letzte Einheiten“ im Dashboard oder Antippen einer Einheit dort.

**Was du siehst und tun kannst:**

- **Liste** nach Monaten gruppiert. Jeder Eintrag zeigt Datum und Wochentag, Planname, Dauer, Volumen, Satzanzahl und gegebenenfalls „ohne Gym“.
- **Antippen** eines Eintrags klappt eine Vorschau auf: je Übung alle Sätze als Zahlenreihe (z. B. „75 × 8 · 80 × 6 · 80 × 5“), das beste Set bzw. das Volumen. **„Ganze Einheit ansehen“** öffnet die Detailansicht mit den Kennzahlen der Einheit und allen Übungen.
- **Menü der Einheit:**
  - **Korrigieren**, etwa ein falsch erfasstes Gewicht. Korrigierte Trainings lösen keine Mitteilungen an Kontrahenten aus.
  - **Löschen** mit Bestätigung.
- **Fortschritt:** In der Übungsansicht zeigt ein Verlauf das beste Gewicht und das Volumen über die Zeit.

**Tablet und Desktop:** Liste links, Detail rechts; Antippen wechselt nur das Detail. Auf dem Desktop kommt eine dritte Spalte mit dem Fortschritt der gewählten Übung hinzu.

---

## 4 Trainieren

### 4.1 Aktives Training

**Wozu:** Der wichtigste Bildschirm. Hier erfasst du jeden Satz, mit möglichst wenig Aufwand: Lief der Satz wie geplant, reicht ein Tippen oder ein Wort.

**So kommst du hin:** „WORKOUT STARTEN“ im Dashboard, der Startknopf einer Plankarte oder eines Trainingstags, „Fortsetzen“ auf der Karte „Aktives Training“. Läuft schon ein Training, fragt die App, ob du es fortsetzen oder verwerfen willst.

Das Training läuft im **Vollbild ohne Navigation**. Der Bildschirm bleibt eingeschaltet, solange das Gerät es erlaubt.

**Vor dem ersten Satz** prüft Gymprint die Übungen gegen das aktuelle Gym. Bei Bedarf erscheint oben ein Hinweis:

- **„2 Übungen sind in diesem Gym nicht möglich“** mit **„Ersatz ansehen“**. Für jede Übung bietet die App eine Ersatzübung an: **„Ersetzen“** oder **„Trotzdem behalten“**. Ersetzte Übungen tragen „nur heute ersetzt“; dein Plan bleibt unverändert.
- **„Ohne Gym: Ausführbarkeit nicht geprüft“** mit **„Gym wählen“** und **„Verstanden“**.

**Was du siehst und tun kannst:**

1. **Kopfzeile:** Planname, darunter das aktuelle Gym und der Übertragungsstatus („gesichert“ bzw. „alles übertragen“ oder die Zahl offline gespeicherter Änderungen), die laufende Gesamtzeit und **„Beenden“**. Darunter der Fortschrittsbalken des Trainings. Ein kleines Mikrofonsymbol zeigt, ob die App zuhört.
2. **Übungen als Akkordeon:** Zugeklappte Übungen zeigen Name und „2 von 4 Sätzen“, erledigte ein Häkchen. Die aktuelle Übung ist aufgeklappt. Jede andere Übung lässt sich jederzeit antippen und aufklappen.
3. **Geräteeinstellungen:** Unter dem Übungsnamen steht, was du an diesem Gerät in diesem Gym eingestellt hast (z. B. „Sitz 4 · Polster 2“). Antippen ändert die Einstellung; geänderte Werte tragen bis zum Ende „geändert“. Sprachbefehl: „Sitzhöhe fünf“.
4. **Sätze:** Erledigte Sätze sind gedämpft mit „✓ erledigt“, offene stehen darunter. Antippen eines erledigten Satzes öffnet ihn zum Korrigieren oder Löschen.
5. **Aktiver Satz** in großer Schrift (aus etwa 1,5 m lesbar), darüber klein das Ziel (z. B. „ZIEL 62,5 KG × 8–10“):
   - **Gewicht** mit großen Minus- und Plus-Flächen. Die Beschriftung zeigt den Gewichtsschritt des Geräts in diesem Gym (z. B. „−2,5“, „+2,5“).
   - **Wiederholungen** mit Minus und Plus.
   - **Schnellchips** „−2 Wdh.“, „−1 Wdh.“, „+1 Wdh.“ für typische Abweichungen.
   - Antippen einer Zahl öffnet die Zifferntastatur.
   - Über das Menü des Satzes: Satzart (Aufwärmen, Drop, bis Versagen), und, falls in den Einstellungen eingeschaltet, Anstrengung und Notiz.
6. **„Satz abschließen“** (breite Schaltfläche unten): speichert den Satz mit den angezeigten Werten und startet die Pause (4.2).
7. **Mikrofonfläche** rechts daneben: Im Training hört die App bei geöffneter App von selbst zu. Die Fläche zeigt dauerhaft **„hört zu“**; erkannter Text erscheint darüber groß (z. B. „zweiundsechzig fünf, neun“). Antippen schaltet auf **„pausiert“** (durchgestrichenes Mikrofon). Gespräche und Geräusche, die kein Befehl sind, verwirft die App still auf dem Gerät. Ohne Internet steht darunter **„Nur Grundbefehle“**.
8. **Fragezeichen** neben dem Mikrofon: öffnet die Übersicht der Sprachbefehle (Anhang A).
9. **Bestätigungsband:** Nach jeder Erfassung, ob getippt oder gesprochen, zeigt ein breites Band für 5 Sekunden das Ergebnis (z. B. „Satz 3 · 62,5 kg × 9“) mit **„Rückgängig“**. Klingt ein Wert unplausibel, fragt das Band nach („80 Kilo?“) und zeigt **„Ja“** und **„Nein“** als große Flächen.
10. **Übung wechseln:** Sind alle Sätze erledigt, klappt die Übung zu und die nächste auf; eine kurze Vibration bestätigt.
11. **Übung überspringen** (Menü der Übung oder „Übung überspringen“): Ein kleines Blatt fragt nach dem Grund: **„Gerät belegt“**, **„Gerät defekt“**, **„Nicht vorhanden“**, **„Einfach überspringen“**. „Defekt“ und „Nicht vorhanden“ werden als Hinweis zum Gerät gespeichert (Kapitel 9.6), auch offline.
12. **Übung hinzufügen:** Spontan eine weitere Übung ins heutige Training aufnehmen.

**Eingabe je Erfassungsart:** Der Aufbau bleibt gleich, nur der aktive Satz sieht anders aus.

| Erfassungsart | So erfasst du |
|---|---|
| Wiederholungen mit Gewicht | Gewicht und Wiederholungen sind vorbelegt; „Satz abschließen“ |
| Körpergewicht | Nur Wiederholungen; „+ Zusatzgewicht“ klappt das Gewichtsfeld auf |
| Unterstützung (z. B. unterstützte Klimmzüge) | Wiederholungen und Unterstützungsgewicht |
| Einseitig | Zwei Blöcke „Links“ und „Rechts“, die aktive Seite ist hervorgehoben. „Seite abschließen“ wechselt zur anderen Seite; der Satz ist fertig, wenn beide erfasst sind |
| Halten auf Zeit | Zielzeit groß, darunter **„Start“**. Während des Haltens läuft die Zeit groß mit, die Fläche wird zu **„Stopp“** |
| Intervall | Phase groß („ARBEIT“ oder „PAUSE“, zusätzlich durch deutlichen Flächenwechsel), verbleibende Phasenzeit, „Runde 3 von 8“, Intensität mit Plus und Minus, unten „Pause“ und „Beenden“. Jeder Phasenwechsel wird mit Ton, Vibration und optional Ansage angekündigt; Runden zählt die App selbst. Ein vorzeitiges Ende speichert die absolvierten Runden |
| Ausdauer | Laufende Dauer groß, darunter Distanz und Intensität (Stufe, Steigung, Kalorien, Herzfrequenz vom Geräte-Display), „Beenden“ unten |
| Gewicht und Strecke | Gewicht wählen, Strecke oder Zeit erfassen |
| Supersatz oder Zirkel | Eine schmale Leiste über dem Satz zeigt die Übungen der Gruppe als Chips mit Fortschritt; nach jedem Satz springt die Anzeige zur nächsten Übung der Gruppe |

**Kontrahenten-Modus** (nur wenn eingeschaltet):

- Beim Start erscheint einmal der Toast **„Deine Kontrahenten wissen Bescheid“** (offline: „wird nachgemeldet“).
- Reaktionen deiner Kontrahenten erscheinen als kurzer, lautloser Toast am oberen Rand und blockieren nichts. Du findest sie danach im Verlauf (11.1).
- Bei einer neuen Bestleistung zeigt das Bestätigungsband zusätzlich „wird deinen Kontrahenten mitgeteilt“. Machst du den Satz rückgängig, bevor die Mitteilung verschickt ist, entfällt sie.

**Beenden:** „Beenden“ oben rechts öffnet ein Blatt mit einer Zusammenfassung (Sätze, Dauer) und drei Schaltflächen:

- **„Training speichern“** legt die Einheit in der Historie ab und öffnet das Ergebnis (4.3).
- **„Weitertrainieren“** schließt das Blatt.
- **„Training abbrechen“** öffnet ein zweites Blatt mit der Warnung, dass alles verloren geht. Erst **„Ja, abbrechen“** verwirft das Training.
- Der Sprachbefehl „Training beenden“ fragt zur Sicherheit nach.
- Hast du vergessen zu beenden, schlägt die App als Ende den Zeitpunkt der letzten Eingabe vor.

**Querformat auf dem Smartphone:** Links das Akkordeon, rechts Satzwerte, „Satz abschließen“ und Mikrofon.

**Tablet und Desktop:** Drei Bereiche nebeneinander: links die Übungsliste als Navigation (antippen springt zur Übung), in der Mitte der aktive Satz, rechts „Dieses Training“, „Letztes Mal“ mit den Werten vom letzten Training und die Ausführungsbeschreibung. Auf dem Desktop steuerst du Plus und Minus, „Satz abschließen“ und „Pause überspringen“ mit der Tastatur (Anhang C).

**Ohne Internet:** Das Training funktioniert vollständig. Jeder Satz wird sofort auf dem Gerät gesichert, die Kopfzeile zeigt, wie viele Änderungen noch nicht übertragen sind. Du kannst die App sogar schließen; beim nächsten Öffnen wird übertragen. Sprachbefehle funktionieren mit den Grundbefehlen weiter.

**Spracherkennung:** Sie läuft auf dem Gerät mit einem kleinen Sprachmodell. Beim ersten Einschalten fragt die App, ob das Modell geladen werden soll, zeigt die Größe und lädt auf Wunsch nur im WLAN. Aufnahmen verlassen das Gerät nicht und werden nicht gespeichert. Liegt die App im Hintergrund oder ist der Bildschirm gesperrt, hört sie nicht zu. Ist ein Gerät zu schwach, zeigt die App das an; alles bleibt per Tippen bedienbar.

### 4.2 Training: Pause

**Wozu:** Die Pause zwischen zwei Sätzen, mit Blick auf den nächsten Satz.

**So kommst du hin:** Automatisch nach „Satz abschließen“.

**Was du siehst und tun kannst:**

- Oben bleibt die Kopfzeile des Trainings mit Gesamtzeit und „Beenden“.
- **Nächster Satz** in einer Karte, z. B. „Satz 4 · 62,5 kg × 8–10“. So kannst du in der Pause schon das Gewicht stecken.
- **Countdown** in sehr großer Schrift mit Fortschrittsring („1:12 von 2:00“).
- **„Überspringen“** beendet die Pause sofort, **„+30 s“** verlängert sie. Sprachbefehle: „Pause überspringen“, „Dreißig Sekunden mehr“.
- Das **Bestätigungsband** des gerade erfassten Satzes mit „Rückgängig“ steht weiter unten.
- „Satz abschließen“ ist während der Pause gedämpft; die Mikrofonfläche bleibt aktiv.
- Zum Pausenende vibriert das Gerät (wenn Vibration eingeschaltet ist) und auf Wunsch kommt eine Ansage.

**Sperrbildschirm und Benachrichtigung:** Während der Pause zeigt eine Benachrichtigung die Restzeit, den nächsten Satz mit Werten und die Aktion **„Satz abschließen“**. Wo das Gerät es unterstützt, schließt du den nächsten Satz direkt dort ab, ohne die App zu öffnen. Das ist die einzige Erfassung außerhalb der App.

### 4.3 Ergebnis nach dem Training

**Wozu:** Zeigt nach dem Speichern, was du geleistet hast, und sammelt die letzten Rückmeldungen.

**So kommst du hin:** Automatisch nach „Training speichern“. Gleichzeitig kommt eine Benachrichtigung mit Planname, Dauer und Satzanzahl.

**Was du siehst und tun kannst:**

- **Kopf:** „TAG B · PULL · GESPEICHERT“ und die Gesamtdauer groß, darunter aktive Zeit und Pausenzeit.
- **Kacheln:** Sätze, Volumen (bei Intervall und Ausdauer Arbeitszeit und Distanz) und **Plan erfüllt** in Prozent mit Balken. Übersprungene und ersetzte Übungen zählen dabei mit.
- **Neue Bestleistung:** je Bestwert eine hervorgehobene Karte mit Übung, Art (z. B. „Bestes Gewicht“) und Wert.
- **„Im Vergleich zum letzten Mal“:** je Übung eine Zeile mit Pfeil und Text („↑ +2,5 kg“, „→ gleich“, „↓ −1 Wdh.“), verglichen mit dem letzten Mal an diesem Trainingstag.
- **Bewertung** (freiwillig): fünf große Flächen für dein Gefühl von 1 bis 5 und ein Notizfeld.
- **„Stimmt das noch?“** (höchstens eine Karte, nur manchmal): fragt nach einem Gerät, dessen Angaben lange nicht bestätigt wurden oder das gemeldet ist. Die Schaltflächen passen zum Zustand, z. B. **„Ja“**, **„Defekt“**, **„Nicht mehr da“**, bei einem als defekt gemeldeten Gerät **„Läuft wieder“** statt „Defekt“. **„Überspringen“** schließt die Karte. Die Frage lässt sich in den Einstellungen abschalten.
- **„Auch im Plan übernehmen?“** (nur wenn du im Training Zielwerte geändert hast): **„Ja“** schreibt die neuen Werte in den Plan, **„Nur für mich merken“** speichert sie nur als deine Übungseinstellung für das nächste Mal.
- **„Fertig“** unten führt zurück zum Dashboard.

**Gespeichert wird immer:** Alles, was du an einer Übung eingestellt hast (Erfassungsart, Intervalllängen, Runden, Zielzeit, Pause, Geräteeinstellungen), verwendet Gymprint beim nächsten Training automatisch wieder.

**Tablet und Desktop:** Zweispaltig, die Bedienung bleibt gleich.

---

## 5 Pläne und Programm

**Begriffe:** Ein **Plan** ist eine Liste von Übungen mit Sätzen, die du an einem Tag trainierst. Ein **Programm** ist ein Wochenaufbau aus mehreren Trainingstagen (z. B. Tag A Push, Tag B Pull, Tag C Beine), den der KI-Trainer für dich erstellt und mit deiner Zustimmung weiterentwickelt. Die Trainingstage eines Programms erscheinen als Pläne mit der Kennzeichnung „KI Plan“.

### 5.1 Planübersicht

**Wozu:** Alle deine Pläne finden, starten und verwalten.

**So kommst du hin:** „Pläne“ in der Navigation, „Alle anzeigen“ unter „Meine Pläne“ im Dashboard.

**Was du siehst und tun kannst:**

- **Titel „PLÄNE“** mit Untertitel (z. B. „4 Pläne · 3 aus deinem Programm“).
- **Suchfeld** filtert nach Namen.
- **Plankarten** untereinander: Name, Tags als Chips (z. B. Brust, Schultern, „ohne Gym“), Übungsanzahl und geschätzte Dauer, „KI PLAN“ bei Plänen des Trainers, „HEUTE FÄLLIG“ beim fälligen Trainingstag.
- **Startknopf** rechts auf jeder Karte startet das Training (4.1).
- **Menü der Karte** öffnet ein Blatt mit:
  - **Bearbeiten** (5.2),
  - **Duplizieren**: legt eine Kopie mit dem Zusatz „(Kopie)“ an,
  - **Teilen**: erzeugt einen Link und öffnet das Teilen-Menü des Geräts. Wer den Link angemeldet öffnet, sieht eine Vorschau (5.4) und kann eine Kopie übernehmen; eigene Übungen des Plans werden mitkopiert. Unter „Geteilte Links“ widerrufst du einen Link jederzeit. Offline erzeugte Links funktionieren für andere, sobald dein Gerät wieder online war.
  - **Exportieren**: speichert den Plan als Datei,
  - **Löschen** mit Bestätigung. Absolvierte Trainings bleiben in der Historie.
- **„Neuer Plan“** (schwebende Schaltfläche) öffnet einen leeren Plan (5.2).
- **„Importieren“** im Menü der Kopfzeile: eine Gymprint- oder LOCALlift-Plandatei auswählen. Auf dem Smartphone kannst du eine Plandatei auch aus einer anderen App über „Teilen“ direkt an Gymprint schicken. Ungültige Dateien lehnt die App mit „Ungültige Datei“ ab.

**Tablet und Desktop:** Liste links, rechts das Plandetail mit allen Übungen, Sätzen und denselben Aktionen. Auf dem Desktop wählst du zwischen Kartenraster und Liste mit Detail.

### 5.2 Plan anlegen und bearbeiten

**Wozu:** Einen eigenen Plan zusammenstellen oder einen vorhandenen ändern.

**So kommst du hin:** „Neuer Plan“ oder „Bearbeiten“ in der Planübersicht.

**Was du siehst und tun kannst:**

- **Schritt 1 · Plan-Info:**
  - **Name** (Pflicht) in großer Schrift,
  - **Beschreibung** (freiwillig),
  - **Tags** zum Antippen: Kraft, Hypertrophie, Ausdauer, Mobilität, Ganzkörper, Oberkörper, Unterkörper, Push, Pull, Beine. Pläne, die ohne Geräte auskommen, tragen zusätzlich das Kennzeichen „ohne Gym“.
- **Schritt 2 · Übungen:** Bleibt abgedunkelt mit einem Hinweis, bis ein Name eingetragen ist. Danach:
  - Jede Übung steht als Zeile mit **Ziehgriff** links, Name und Kurzinfo der Sätze (z. B. „3 × 12 · Körpergewicht“, „3 × 45 s · Halten auf Zeit“, „8 Runden · 20 s Arbeit, 10 s Pause“).
  - **Reihenfolge ändern:** am Ziehgriff ziehen, auf dem Desktop auch mit den Pfeiltasten.
  - **Antippen** einer Übung öffnet den Übungs-Konfigurator (5.3).
  - **Entfernen** über das Menü bzw. Wischen auf der Zeile.
  - **„Übung hinzufügen“** am Ende öffnet die **Übungsauswahl** als Blatt über die volle Höhe: Suchfeld oben, Filter-Chips (Muskelgruppe, Equipment, „In meinem Gym ausführbar“), darunter die Treffer. Du kannst mehrere Übungen nacheinander antippen; gewählte sind markiert, ein Zähler zeigt „3 Übungen hinzugefügt“. Findest du nichts, helfen „Trainer fragen“ und „Selbst anlegen“ wie in der Bibliothek (6).
- **„PLAN SPEICHERN“** unten speichert; kurz erscheint „✓ GESPEICHERT“. Die geschätzte Dauer berechnet sich selbst.

Haben zwei Geräte gleichzeitig denselben Plan geändert, weist die App darauf hin und zeigt beide Fassungen zur Auswahl.

**Tablet und Desktop:** Die Übungsauswahl steht dauerhaft rechts neben der Übungsliste. Übungen wandern per Antippen oder **Ziehen** in den Plan; ein Blatt öffnet sich nicht.

### 5.3 Übungs-Konfigurator

**Wozu:** Festlegen, wie eine Übung in einem Plan trainiert wird: Erfassungsart, Sätze, Werte und Pausen.

**So kommst du hin:** Antippen einer Übung in „Plan bearbeiten“.

**Was du siehst und tun kannst:**

- **Kopf:** Übungsname, Muskelgruppen und Equipment als Chips. **„Info“** zeigt die Übungsbeschreibung.
- **Erfassungsart** (erste Zeile, z. B. „Wiederholungen mit Gewicht“): Antippen öffnet ein Blatt mit den Arten, die für diese Übung erlaubt sind, je mit einem Satz Erklärung. Die Satzkarten darunter passen sich der gewählten Art an:
  - bei Wiederholungen **Gewicht** (bei Körpergewicht „Zusatzgewicht“, bei Maschinen mit Unterstützung „Unterstützung“), **Wiederholungen** und **Pause**,
  - bei Halten auf Zeit die **Zielzeit**,
  - bei Intervall **Arbeitszeit**, **Pausenzeit** und **Runden** als drei große Zahlen, optional **Intensität**, dazu Vorlagen als Chips (z. B. „20/10 × 8“),
  - bei Ausdauer **Dauer** und/oder **Distanz**, optional Intensität,
  - bei einseitigen Übungen die Werte **je Seite**.
- **„LETZTES TRAINING“:** zuletzt verwendetes Gewicht, bestes Set und ein Trend in Worten (steigend, gleich, fallend), aus deiner eigenen Historie.
- **Satzkarten:** je Satz große Werte mit Plus und Minus. Antippen eines Werts öffnet die Zifferntastatur. Ein Satz lässt sich über sein Menü entfernen.
- **„Satz hinzufügen“** kopiert die Werte des letzten Satzes.
- **Supersatz oder Zirkel:** Übungen lassen sich zu einer Gruppe zusammenfassen, die im Training abwechselnd abläuft.
- **„MEINE EINSTELLUNGEN · STUDIO MITTE“:** deine gespeicherten Einstellungen für diese Übung, auch die Geräteeinstellungen je Gym (z. B. „Sitz 4 · Polster 2“). Sie gelten für alle Pläne mit dieser Übung. **„Zurücksetzen“** löscht sie.
- **„KONFIGURATION SPEICHERN“** übernimmt die Werte in den Plan.

**Tablet und Desktop:** Die Sätze stehen als **Tabelle mit direkt änderbaren Zellen**; „Letztes Training“ und Beschreibung stehen in einer Seitenspalte.

### 5.4 Geteilter Plan

**Wozu:** Einen Plan ansehen und übernehmen, den dir jemand per Link geschickt hat.

**So kommst du hin:** Über einen Teilen-Link.

**Was du siehst und tun kannst:**

- „MIT DIR GETEILTER PLAN“, Name, Beschreibung, Tags, Übungsanzahl und Dauer.
- Alle Übungen mit Erfassungsart, Sätzen, Wiederholungen bzw. Zeiten und Pausen.
- Den Namen der teilenden Person siehst du nicht; Mitglieder sehen sich in Gymprint grundsätzlich nicht.
- **„PLAN ÜBERNEHMEN“** legt eine eigene Kopie bei dir an. Eigene Übungen des Plans werden mitkopiert. Änderungen an deiner Kopie wirken nicht auf das Original.
- **Ohne Anmeldung** heißt die Schaltfläche „Anmelden, um den Plan zu übernehmen“.

**Ohne Internet:** Einen fremden Plan übernehmen geht nur online.

### 5.5 Mein Programm

**Wozu:** Dein persönliches Programm vom KI-Trainer: Wochenplan, Trainingstage und wie es weiterentwickelt wird.

**So kommst du hin:** Über die Programmkarte im Dashboard oder über „Pläne“.

**Was du siehst und tun kannst:**

- **Kopf:** Programmname (z. B. „Push Pull Beine“), Version und „gültig seit“. Darunter die **Erklärung** des Trainers, zugeklappt; **„Mehr lesen“** zeigt sie ganz (Aufbau der Woche, Gründe für Aufteilung, Sätze, Wiederholungen und Steigerung, berücksichtigte Angaben, fehlende Angaben, die helfen würden).
- **Wochenleiste** Montag bis Sonntag: jeder Tag mit Kürzel des Trainingstags („A“, „B“) oder leer. Der Zustand steht als Form und Text, nicht nur als Farbe:
  - Häkchen: erledigt,
  - Rahmen: heute,
  - Pfeil: verschoben,
  - gedämpft und durchgestrichen: ausgelassen.
  - Trainings außerhalb des Plans erscheinen ebenfalls.
- **Tag verschieben:** Einen Tag gedrückt halten und auf einen anderen ziehen, oder über das Menü des Tags „Verschieben“ wählen und den neuen Tag antippen. Danach fragt ein Blatt **„Nur diese Woche“** oder **„Dauerhaft“**. Im selben Menü: **„Tauschen“** tauscht zwei Tage, **„Auslassen“** markiert einen Tag als ausgelassen.
  - Verschieben ist nie Pflicht: Das Dashboard schlägt immer den nächsten fälligen Tag vor. Es zählt, ob die geplante Zahl Trainings in der Woche erreicht wird.
- **Trainingstage** als Karten mit Wochentag, Übungsanzahl, Dauer und **Startknopf**. Der nächste fällige Tag steht oben und ist als „HEUTE FÄLLIG“ hervorgehoben. Antippen zeigt die Übungen.
- **Karte „Aktualisierung“:**
  - Schalter **„Automatisch nach Leistung“**: Ist er an, prüft der Trainer jede Nacht deine Trainingsdaten und schlägt etwas vor, wenn sie es nahelegen (mehrere Übungen stagnieren, du übertriffst die Ziele mehrfach deutlich, Übungen werden oft übersprungen, die Trainingstreue sinkt). Einen festen Abstand gibt es nicht, und solange ein Vorschlag offen ist, kommt kein weiterer.
  - darunter der **letzte Anlass** (z. B. „Stagnation beim Rudern“) bzw. „Keine Veränderung nötig“,
  - **„Jetzt aktualisieren“** fordert sofort einen Vorschlag an, mit dem Zusatz „noch 7 von 10 heute“. Höchstens 10 Anfragen pro Tag. Offline ist die Schaltfläche gesperrt und erklärt warum.
  - Ein Vorschlag entsteht außerdem, wenn sich Ziel, Trainingstage, Einschränkungen oder dein festes Gym ändern oder ein Gerät ausfällt, das im Programm vorkommt.
- **„Programm erstellen lassen“** (solange es noch kein Programm gibt): Gym bestätigen, dann arbeitet der Trainer im Hintergrund. Wenn der Vorschlag fertig ist, kommt ein Hinweis bzw. eine Benachrichtigung.
- **„Neues Gespräch“** führt das Erstgespräch erneut (2.4), etwa bei einem neuen Ziel. Der Trainer fragt dann nur nach Änderungen.
- **„Verlauf“:** alle angenommenen Versionen mit Datum, Erklärung und Änderungen. **„Zu dieser Version zurückkehren“** stellt eine frühere Fassung wieder her. Deine eigenen Änderungen an den Plänen bleiben erhalten und werden vom Trainer respektiert.

**Tablet und Desktop:** Trainingstage links, Erklärung und Aktualisierung rechts; auf dem Desktop zeigt eine mittlere Spalte den Inhalt des gewählten Tags. Antippen eines Tags wechselt nur diese Spalte.

### 5.6 Planvorschlag prüfen

**Wozu:** Entscheiden, ob du die Änderungen des Trainers übernimmst, ganz, teilweise oder gar nicht. **Ohne deine Zustimmung ändert sich nichts.**

**So kommst du hin:** „Ansehen“ auf der Karte „Neuer Plan vorgeschlagen“ im Dashboard, über die Vorschlagskarte im KI-Chat oder über die Benachrichtigung „Neuer Planvorschlag“.

**Was du siehst und tun kannst:**

1. **Kopfzeile** mit der Art des Vorschlags und der Gültigkeit („noch 12 Tage“; Standard 14 Tage):
   - **„Intensität angepasst“**: gleiche Übungen, nur mehr oder weniger Belastung. Jede Karte zeigt dieselbe Übung mit alter und neuer Belastung und „erhöht“ bzw. „reduziert“.
   - **„Programm überarbeitet“**: auch ausgetauschte Übungen.
2. **Zusammenfassung** in zwei bis vier Sätzen, darunter die Zähler (z. B. „2 ersetzt · 1 angepasst · 9 unverändert“). **„Ganze Erklärung“** öffnet die vollständige Begründung in einem Blatt.
3. **Reiter je Trainingstag** (Tag A, Tag B, Tag C). Ein Punkt zeigt, welche Tage Änderungen enthalten.
4. **Änderungskarten** des gewählten Tags, geänderte oben:
   - Kennzeichen der Art: **ersetzt**, **angepasst** (mit „erhöht“ oder „reduziert“), **neu**, **entfernt**,
   - **BISHER** (gedämpft, durchgestrichen) und **NEU** (hervorgehoben), jeweils mit Sätzen, Wiederholungen und Gewicht,
   - **Grund** als Chip, z. B. „Stagnation“, „Fortschritt“, „Gerät nicht verfügbar“, „neue Einschränkung“, „Abwechslung“, „häufig übersprungen“, „Zieländerung“, „dein Wunsch“,
   - **Erklärung** mit konkreten Zahlen („Seit drei Wochen 55 kg × 10 ohne Steigerung …“),
   - **„Übernehmen“** (vorausgewählt) oder **„Behalten“** (die bisherige Übung bleibt).
   - Unveränderte Übungen sind zugeklappt: **„4 unveränderte Übungen anzeigen“**.
5. **Entscheidungsleiste** unten:
   - **„Annehmen“** übernimmt alle Änderungen mit „Übernehmen“. Hast du einzelne auf „Behalten“ gesetzt, heißt die Schaltfläche z. B. „2 von 3 Änderungen annehmen“.
   - Menü daneben: **„Ablehnen“** öffnet ein Blatt mit Gründen als Chips und Freitext (beides freiwillig); das bisherige Programm bleibt. **„Rückfrage stellen“** öffnet ein Eingabefeld mit Mikrofon, etwa „Bitte keine Beinpresse“; daraus entsteht ein überarbeiteter Vorschlag.
6. Nach der Entscheidung kurze Bestätigung und zurück zu „Mein Programm“.

**Was danach gilt:** Die neue Version gilt ab dem nächsten Training; ein laufendes Training ändert sich nicht. Entscheidest du nichts, verfällt der Vorschlag nach Ablauf der Gültigkeit und das bisherige Programm bleibt. Lehnst du oft ab, schlägt der Trainer künftig weniger und seltener etwas vor; abgelehnte Austausche schlägt er nicht erneut vor, solange sich nichts Wesentliches ändert.

**Tablet und Desktop:** Bisherige und neue Fassung des Tags stehen **nebeneinander**, geänderte Zeilen auf gleicher Höhe, die Begründung unter der neuen Zeile. Auf dem Desktop zusätzlich links alle Trainingstage mit ihren Änderungszählern und rechts dauerhaft die ganze Erklärung. Tastatur: Pfeiltasten wechseln zwischen Änderungen, eine Taste schaltet zwischen „Übernehmen“ und „Behalten“ (Anhang C).

**Ohne Internet:** Planvorschläge gehören zum KI-Trainer und brauchen eine Verbindung. Einen bereits geladenen Vorschlag kannst du ansehen; entscheiden und Rückfragen stellen geht, sobald du wieder online bist.

---

## 6 Übungsbibliothek

### 6.1 Übungsbibliothek

**Wozu:** Alle Übungen nachschlagen, eigene anlegen und fehlende Übungen ergänzen lassen. Die Bibliothek startet mit einem geprüften Grundbestand von rund 1.500 Übungen und wächst durch Mitglieder und den Trainer.

**So kommst du hin:** Einstellungen → „Übungen“ oder über die Übungsauswahl beim Planen.

**Was du siehst und tun kannst:**

- **Suchfeld** nach Namen.
- **Filter-Chips** in einer wischbaren Reihe: Muskelgruppe, Equipment, Schwierigkeit und „In meinem Gym ausführbar“.
- **Trefferliste:** Name, Muskelgruppen und ein **Herkunftskennzeichen**:

| Kennzeichen | Bedeutung |
|---|---|
| geprüft | Vom Betreiber gepflegt, nicht veränderbar |
| eigen | Von dir angelegt, nur für dich sichtbar, bis du sie vorschlägst |
| Mitglieder, ungeprüft | Von einem Mitglied für alle vorgeschlagen, noch nicht geprüft |
| Trainer, ungeprüft | Vom KI-Trainer per Websuche ergänzt, noch nicht geprüft |

- **Antippen** öffnet die Details als Blatt: Beschreibung, Muskelgruppen, Equipment, bei Übungen des Trainers die **Quellenlinks**.
  - **Geprüfte Übungen:** „Als eigene Variante kopieren“ legt eine bearbeitbare Kopie an.
  - **Eigene Übungen:** direkt bearbeitbar. Im Menü **„Für alle vorschlagen“**: Die Übung ist dann sofort für alle auffindbar und trägt „Mitglieder, ungeprüft“, bis ein Administrator sie prüft.
  - **Löschen** geht nur bei eigenen Übungen, die in keinem Plan stecken. Sonst erscheint „Diese Übung wird in einem Plan verwendet.“
- **Kein Treffer:** Die leere Liste zeigt zwei große Schaltflächen:
  - **„Trainer fragen“** (offline gesperrt mit Hinweis): Der Trainer sucht im Web. Findet er verlässliche Angaben, erscheint eine **Vorschau-Karte** „VORSCHLAG DES TRAINERS“ mit Name, Muskelgruppen, Kurzbeschreibung und Zahl der Quellen. **„Übernehmen“** legt die Übung an, sie ist sofort nutzbar. **„Verwerfen“** schließt die Karte. Findet er nichts Verlässliches, sagt er das und bietet an, die Übung selbst anzulegen. Gesendet wird nur der Name der Übung. Dieselbe Karte erscheint auch im KI-Chat.
  - **„Selbst anlegen“** öffnet das Formular.
- **„Neue Übung“** (schwebend) öffnet das **Formular:** Name, Kategorie, Equipment und Muskelgruppen als Auswahl-Chips, Tags, Beschreibung. **„Beschreibung generieren“** lässt den Trainer einen Text vorschlagen (nur online und mit eingeschaltetem Trainer).

**Tablet und Desktop:** Filter dauerhaft als Seitenspalte links, Liste in der Mitte, Detail und Formular rechts statt im Blatt.

---

## 7 KI-Trainer

### 7.1 KI-Trainer (Chat)

**Wozu:** Fragen stellen, Pläne erstellen lassen, Training auswerten. Der Trainer arbeitet auf dem Server und kennt deine Pläne, Trainings und dein Fitnessprofil.

**So kommst du hin:** Runde Schaltfläche in der Mitte der Navigation; lang drücken startet direkt die Spracheingabe. Auf dem Desktop auch als rechtes Seitenpanel neben jedem Bildschirm.

**Was du siehst und tun kannst:**

- **Kopfzeile** „KI-Trainer“ mit Status: „Bereit“, „Schreibt …“ oder „Wartet, Position 2“ (bei hoher Auslastung). Im Menü **„Chat leeren“** löscht die Unterhaltung.
- **Verlauf:** Deine Nachrichten stehen rechts, die Antworten des Trainers links über die volle Breite, damit Pläne gut lesbar sind. Antworten erscheinen Wort für Wort, sobald sie entstehen.
- **Aktions-Chips** unter einer Antwort zeigen, was der Trainer getan hat, jeweils mit Erfolg oder Fehler: z. B. „Trainingsplan erstellt“, „Kurzes Training für heute erstellt“, „Trainingsverlauf gelesen“, „Übung hinzugefügt“. Ein Chip zu einem Plan ist antippbar und öffnet ihn.
- **Leerer Verlauf:** kurzer Willkommenstext und vier Schnellaktionen als große Kacheln: **„Plan analysieren“**, **„Trainingstipp“**, **„Regeneration“**, **„Neuer Plan“**.
- **Eingabebereich** unten über der Tastatur: mehrzeiliges Textfeld („Frag deinen Trainer“), **Mikrofon** (antippen, sprechen, Text prüfen) und **Senden**.

**Was der Trainer kann:**

- Fragen zu Technik, Häufigkeit, Sätzen und Wiederholungen, Regeneration, Ernährung und Motivation beantworten.
- Pläne erstellen und speichern, z. B. „Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln“. Für „Push/Pull/Beine“ entstehen drei Pläne.
- Dein Training von heute anpassen („Ich habe heute nur 30 Minuten“), ohne deinen Plan zu ändern.
- Deine Historie und Statistik auswerten und Rückmeldung geben.
- Einem Plan eine Übung hinzufügen.
- Fehlende Übungen im Web recherchieren und nach deiner Bestätigung anlegen (6.1).
- Deine Ernährung der letzten Tage zusammenfassen.

Der Trainer stellt keine Diagnosen, erfindet keine Daten und nutzt nur Übungen aus der Bibliothek. Daten aus dem Kontrahenten-Modus bekommt er nie.

**Im Hintergrund:** Du kannst den Chat verlassen oder die App schließen. Ist die Antwort fertig, erscheint „KI hat geantwortet“ mit „Chat öffnen“ bzw. eine Benachrichtigung. Der Verlauf ist auf allen Geräten gleich.

**Grenzen:**

- Es läuft immer nur eine Anfrage gleichzeitig.
- Ein Tageskontingent begrenzt die Anfragen. Ist es aufgebraucht, leuchtet die KI-Schaltfläche gelb, und ein Hinweis nennt den Zeitpunkt, ab dem es wieder geht.
- **Offline oder ausgeschaltet:** Der Eingabebereich wird durch einen Hinweis ersetzt: „Keine Verbindung“ bzw. „In den Einstellungen aktivieren“ mit direktem Weg dorthin. Ist der Trainer ausgeschaltet, gehen keine Daten an das Sprachmodell.

**Tablet und Desktop:** Auf dem Desktop kann der Chat als **rechtes Seitenpanel** neben jedem Bildschirm offen bleiben, z. B. neben der Planbearbeitung: Du gibst dem Trainer eine Anweisung und siehst das Ergebnis sofort im Plan.

---

## 8 Ernährung

### 8.1 Ernährung

**Wozu:** Kalorien, Makronährstoffe und Wasser des Tages festhalten.

**So kommst du hin:** „Ernährung“ in der Navigation.

**Was du siehst und tun kannst:**

- **Datumswahl** oben mit Pfeilen für den vorherigen und nächsten Tag („Heute · Do, 12. Nov“). So siehst du auch vergangene Tage.
- **„NOCH ÜBRIG“** in großer Schrift, darunter **Ziel**, **Gegessen** und **Übrig**.
- **Fortschrittsbalken** für Protein, Kohlenhydrate und Fett („112 von 160 g“).
- **Wasser-Karte** mit Stand und Schnelltasten **„+250 ml“** und **„+500 ml“**.
- **Tages-Timeline** nach Mahlzeiten (Frühstück, Mittag, Abend, Snack) mit Uhrzeit, Bezeichnung und Kalorien. **Antippen** bearbeitet einen Eintrag, **Wischen** oder Menü löscht ihn.
- **„Eintrag hinzufügen“** öffnet ein Blatt mit Formular: Bezeichnung (z. B. „Hähnchenbrust“), Kalorien (öffnet die Zifferntastatur), Protein, Kohlenhydrate, Fett und Mahlzeit. Speichern.
- **Ziele anpassen:** Tagesziele für Kalorien, Makronährstoffe und Wasser festlegen.

**Tablet und Desktop:** Kennzahlen und Wasser links, Timeline rechts; auf dem Desktop zusätzlich eine Spalte mit dem Verlauf der letzten Tage zum direkten Anklicken.

**Ohne Internet:** Alles funktioniert offline.

---

## 9 Gym und Geräte

Gymprint weiß, in welchem Gym du trainierst und welche Geräte dort stehen. Daraus prüft es, welche Übungen ausführbar sind, und der Trainer baut nur Programme, die in deinem Gym gehen. Gyms und Geräte pflegen **alle Mitglieder gemeinsam**; jede Änderung hilft allen, die dort trainieren. Wer etwas geändert hat, sieht niemand.

### 9.1 Mein Gym und Gym-Suche

**Wozu:** Festlegen, wo du trainierst, und Gyms finden. (Dieser Bildschirm hat im Designentwurf keine eigene Ansicht; er folgt dem Aufbau in docs/04, Abschnitt 5.18.)

**So kommst du hin:** Einstellungen → „Mein Gym“, der Gym-Chip im Dashboard, die Gym-Auswahl im Erstgespräch.

**Was du siehst und tun kannst:**

- **Suchfeld** nach Name, Anbieter oder Ort, daneben **„In der Nähe“** (fragt nach der Standortfreigabe).
- **Trefferliste:** Name, Anbieter, Entfernung (nur mit Standort) und das Kennzeichen „festes Gym“.
- Einen Treffer antippen öffnet die Gym-Seite (9.2). Dort hinterlegst du ein **festes Gym** oder einen **Anbieter** (eine Kette, wenn du in mehreren ihrer Standorte trainierst). Weitere Gyms kannst du als **Favoriten** ergänzen.
- **„Gym hinzufügen“** am Listenende startet „Gym einrichten“ (9.3).
- **„Homegym anlegen“** für das Training zu Hause (9.6).
- **„Gym automatisch erkennen“** (Schalter, gilt je Gerät): Beim Öffnen der App bestimmt Gymprint den Standort und setzt das Gym, in dem du bist. Beim festen Gym oder einem Standort deines Anbieters geschieht das ohne Rückfrage; bei mehreren Gyms in der Nähe erscheint eine kurze Auswahl. Ist kein bekanntes Gym in der Nähe, bleibt das feste Gym gesetzt und die App bietet „Gym hier anlegen“ mit vorbelegter Adresse an. Gespeichert wird nur das erkannte Gym, nie der Standort.
- **Ohne automatische Erkennung** steht im Dashboard das feste Gym bzw. der zuletzt genutzte Standort des Anbieters; der Gym-Chip ändert es.
- **„Ohne Gym trainieren“** (in der Gym-Auswahl): Pläne laufen normal, aber Gymprint prüft nicht, ob alle Übungen ausführbar sind.

**Ohne Internet:** Gyms, die schon auf dem Gerät gespeichert sind, sind auffindbar. Die Suche nach anderen Gyms braucht eine Verbindung.

### 9.2 Gym-Seite

**Wozu:** Alles über ein Gym: Geräte, ihr Zustand und welche Übungen dort gehen.

**So kommst du hin:** Antippen eines Gyms in der Suche oder in der Gym-Auswahl, über Einstellungen → „Mein Gym“.

**Was du siehst und tun kannst:**

- **Kopf:** Name, Anbieter und Adresse, „zuletzt aktualisiert vor 3 Tagen“, Zähler „64 Geräte“ und „212 Übungen ausführbar“.
- **„Als festes Gym hinterlegen“** (bzw. das Kennzeichen „Festes Gym“, wenn es das schon ist) und, wenn ein Anbieter bekannt ist, **„Anbieter hinterlegen“**.
- **Menü der Kopfzeile:** **„Verlauf“** (9.5) und **„Melden“** (falsche oder mutwillige Angaben an die Administratoren geben).
- **Reiter „Geräte“:** Geräte nach Bereichen gruppiert (z. B. „KABEL UND ZÜGE · 6“, „BEINE · 9“). Jede Zeile zeigt Name, Anzahl, Gewichtsbereich und Schrittweite, Status (in Betrieb, defekt, nicht mehr da) und die Herkunft („Herstellerdaten“ oder „von Mitgliedern erfasst“).
  - **„ungeprüft“** steht bei Angaben, die über 90 Tage niemand bestätigt hat. Die Schaltfläche **„Stimmt“** daneben bestätigt sie mit einem Tippen.
  - **Wischen** auf einer Zeile bietet **„Defekt“** und **„Nicht mehr da“**; dasselbe gibt es im Menü der Zeile.
  - **Antippen** öffnet das Gerät zum Bearbeiten (9.4).
- **Reiter „Ausführbare Übungen“:** alle Übungen, die mit den Geräten dieses Gyms gehen.
- **„Gerät hinzufügen“** (schwebend) öffnet das Blatt aus 9.3.

**Wann wirkt eine Meldung?** Meldest du ein Gerät als defekt oder nicht mehr da, gilt das für dich sofort (dein Programm berücksichtigt es). Für alle anderen gilt es, sobald eine zweite Person es bestätigt oder 48 Stunden niemand widerspricht. „Wieder verfügbar“ gilt sofort für alle. Erfolgreich trainierte Übungen bestätigen die verwendeten Geräte automatisch.

**Tablet und Desktop:** Geräte und Übungen nebeneinander, auf dem Desktop der Verlauf als dritte Spalte. Die Geräteliste ist eine Tabelle, deren Zellen du direkt änderst.

### 9.3 Gym einrichten: Gerät hinzufügen

**Wozu:** Ein Gym anlegen, das es in Gymprint noch nicht gibt, und seine Geräte erfassen. Im MVP erfasst ihr Geräte selbst; einmal Erfasstes ist für alle wählbar.

**So kommst du hin:** „Gym hinzufügen“ am Ende der Gym-Suche, „Gym anlegen“ in der Gym-Auswahl.

**Was du siehst und tun kannst:**

1. **Name und Ort** eingeben. Darunter erscheinen sofort ähnliche Gyms mit **„Das ist es“**, damit keine Dubletten entstehen.
2. **Geräteliste** („Schritt 2 von 2“): oben der Zähler „3 Geräte erfasst · 41 Übungen ausführbar“, der sich mit jedem Gerät aktualisiert, darunter die erfassten Geräte mit Anzahl und Gewichtsbereich.
   - **„Als Kopie eines anderen Gyms starten“**: Gibt es ein ähnlich ausgestattetes Gym (z. B. derselben Kette), übernimmst du dessen Geräte und hakst nur noch ab, was fehlt.
   - **„Gerät hinzufügen“** öffnet ein Blatt mit **„Gerät suchen“**. Unter „BEREITS IN ANDEREN GYMS ERFASST“ stehen Treffer mit Gewichtsbereich und Zahl der Übungen. Ein Treffer wird mit allen Angaben übernommen; du bestätigst nur Anzahl und Bereich, alle anderen Werte liegen unter „Details“. **„Speichern“** unten.
   - Ohne passenden Treffer: die letzte Zeile **„‚Kabel‘ als neues Gerät erfassen“** startet 9.4.
3. **„Fertig“.** Das Gym steht sofort allen zur Verfügung. Geräte ohne zugeordnete Übungen tragen „Übungen fehlen“ und lassen sich später ergänzen.

**Ab Ausbaustufe 2** kommen zwei Schritte hinzu: **Hersteller** (Suchfeld mit Vorschlägen, häufige Hersteller als Chips, „Hersteller unbekannt“) und eine **Abhakliste** mit den Modellen der gewählten Hersteller bzw. ohne Hersteller einer **Vorlage** („Typisches Fitnessstudio“, „Kleines Studio“, „Homegym“, „Leer“, „Kopie von …“). Im MVP gibt es diese Schritte nicht.

**Tablet und Desktop:** Die Schritte stehen als Abschnitte in einem Dialog untereinander; die Geräteliste ist eine Tabelle mit direkt änderbaren Zellen, rechts eine Vorschau der ausführbaren Übungen, die sich live aktualisiert.

### 9.4 Neues Gerät erfassen (mit „Übungen zuordnen“)

**Wozu:** Ein Gerät beschreiben, das noch niemand erfasst hat. Das machst du nur einmal; danach findet jedes Mitglied das Gerät in der Suche.

**So kommst du hin:** „… als neues Gerät erfassen“ im Blatt „Gerät hinzufügen“.

**Was du siehst und tun kannst** (drei kurze Schritte, je einer pro Bildschirm):

1. **Bezeichnung und Art** als große Auswahlkarten (z. B. Kabelzug, Maschine, Freihantel).
2. **Gewichtsbereich und Schrittweite** mit großen Zahleneingaben (überspringbar), optional Hersteller und Modell als Text.
3. **Übungen zuordnen** („Schritt 3 von 3“):
   - oben das Gerät in einer Zeile (z. B. „Kabelturm · Kabelzug · 2,5–80 kg“) und die gewählten Übungen als Chips (antippen entfernt),
   - **„Übung suchen“**,
   - darunter eine nach der Art vorsortierte Liste („PASSEND ZU ‚KABELZUG‘“) mit Muskelgruppen und Mehrfachauswahl,
   - unten der Zähler „3 Übungen gewählt · sofort für alle im Studio Mitte nutzbar“ und **„SPEICHERN“**.

Das neue Gerät gilt als „Mitglieder, ungeprüft“, bis ein Administrator es geprüft hat; nutzbar ist es sofort.

### 9.5 Gerät bearbeiten und Verlauf

**Gerät bearbeiten** (Antippen eines Geräts auf der Gym-Seite; im Designentwurf ohne eigene Ansicht):

- große Zahleneingaben für Gewicht von, bis und Schrittweite,
- **Status** als drei Chips: in Betrieb, defekt, nicht mehr da,
- Herkunft und Stand der Herstellerdaten als kleine Zeile. Weicht dein Wert ab (z. B. Kurzhanteln nur bis 30 kg), trägt er „weicht vom Hersteller ab“ mit der Möglichkeit, den Herstellerwert wiederherzustellen. Dein Wert bleibt auch bei Aktualisierungen der Herstellerdaten erhalten.
- **Übungen an diesem Gerät** mit **„Ergänzen“** und **„Ausschließen“** (gilt für dieses Gym).

**Verlauf** (Menü der Gym-Seite): alle Änderungen mit Datum, Art, altem und neuem Wert, ohne Namen. **„Rückgängig“** in jeder Zeile nimmt eine Änderung zurück.

### 9.6 Homegym

**Wozu:** Deine Geräte zu Hause, damit Plan und Programm dazu passen.

**So kommst du hin:** „Homegym anlegen“ in Mein Gym, im Erstgespräch-Formular oder in der Gym-Auswahl.

**Was du siehst und tun kannst:**

- Ein Homegym braucht keine Adresse, erscheint **nicht in der Suche** und Änderungen gelten sofort. Die Seite trägt das Kennzeichen „Homegym“ statt Adresse und Anbieter.
- Geräte erfasst du wie in 9.3 und 9.4.
- **„Teilen“** in der Kopfzeile (nur für dich als Eigentümer) öffnet ein Blatt:
  - **„Nur ansehen“** oder **„Mitpflegen“**,
  - optional ein **Ablaufdatum**,
  - **„Link teilen“** öffnet das Teilen-Menü des Geräts,
  - die Zeile „3 Personen nutzen mit“ (ohne Namen),
  - **„Zugriff für alle beenden“** hebt das Teilen ganz auf. Einzelne Links lassen sich widerrufen.
- **Einen Teilen-Link öffnen:** Du siehst eine Vorschau mit dem Gerätebestand nach Bereichen und unten **„Mitnutzen“**. Danach steht das Homegym bei deinen Gyms mit „Homegym, geteilt mit dir“; du kannst es als festes Gym und für dein Programm nutzen und jederzeit bei dir entfernen.

---

## 10 Einstellungen und Fitnessprofil

### 10.1 Einstellungen

**Wozu:** Alles, was du an Gymprint einstellen kannst, und die Wege zu Profil, Gym, Kontrahenten, Übungen und Konto.

**So kommst du hin:** „Einstellungen“ in der Navigation.

**Was du siehst und tun kannst:** Eine gruppierte Liste. Schalter stehen rechts in der Zeile, Auswahlen öffnen ein Blatt.

| Gruppe | Einstellung | Wirkung |
|---|---|---|
| Statistik | drei Kennzahlen nebeneinander | Trainings, Stunden und Streak; zusätzlich Anzahl Einheiten, Pläne und eigene Übungen |
| Erinnerungen | **An Trainingstage erinnern** | Schalter. Beim ersten Mal „Benachrichtigungen aktivieren“ und die Abfrage des Browsers erlauben |
| | Wochentage | Sieben runde Chips Mo bis So |
| | Uhrzeit | Zeitauswahl des Systems. Die Erinnerung kommt auch bei geschlossener App, in deiner Zeitzone, und nennt den Trainingstag („Heute: Tag B Pull“) |
| | Test senden | Prüft, ob Benachrichtigungen ankommen |
| | Weitere Benachrichtigungen | Einzeln an oder aus: neuer Planvorschlag, Vorschlag läuft bald ab, KI-Antwort fertig |
| | Geräte | Alle Geräte mit Benachrichtigungen und Offline-Daten, einzeln entfernbar |
| Kontrahenten | Kontrahenten-Modus | Schalter. Beim ersten Einschalten führt die App durch die Einwilligung (11.4 bis 11.6). Ausschalten pausiert den Modus |
| | Wert bei Bestleistungen mitteilen | Mit Wert („85 kg × 5“) oder nur die Übung |
| | Ruhezeiten | Von-bis-Auswahl, z. B. 22 bis 7 Uhr: Mitteilungen kommen dann ohne Ton bzw. nur in der Übersicht |
| | Details verbergen | Benachrichtigungen zeigen nur „Neues von einem Kontrahenten“; empfohlen, wenn andere deinen Sperrbildschirm sehen |
| | Kontrahenten und blockierte Personen | Liste; blockierte Personen lassen sich hier freigeben |
| KI-Trainer | **KI-Trainer verwenden** | An oder aus. Aus: keine Daten an das Sprachmodell. Mit Erklärung der Fähigkeiten und der Statusfarben |
| | Fitnessprofil | Öffnet 10.2 |
| | Programm-Aktualisierung | Automatisch nach Leistung an oder aus (wie in 5.5) |
| Training | **Freisprechmodus im Training** (Zuhören im Training) | An: Die App hört im Training von selbst zu. Aus: Im Training sprichst du nur nach Antippen des Mikrofons |
| | Sprachbefehle | Ein oder aus, Ansagen (Pausenende, nächster Satz, Bestätigung), Sprache der Befehle, Sprachmodell laden oder löschen (gilt je Gerät) |
| | Erfassung | Anstrengung und Notiz je Satz ein- oder ausblenden, Dauer von „Rückgängig“ |
| | Vibration | An oder aus (gilt je Gerät) |
| Gym | Mein Gym | Festes Gym oder Anbieter, Favoriten, eigene und mitgenutzte Homegyms (9.1, 9.6) |
| | Gym automatisch erkennen | An oder aus (gilt je Gerät) |
| | Gym-Fragen nach dem Training | „Stimmt das noch?“ an oder aus |
| | Meine Mitwirkung | Wie viele Geräte du gepflegt und bestätigt hast; nur für dich sichtbar |
| | Übungen | Öffnet die Übungsbibliothek (6.1) |
| App und Daten | Design | Dunkel, Hell oder Wie System |
| | **Bewegung reduzieren** | Lichteffekte stehen still, Übergänge entfallen |
| | Gewichtseinheit | kg oder lbs für alle Anzeigen |
| | Sprache | Deutsch oder Englisch |
| | Daten exportieren | Lädt alle deine Daten als Datei herunter |
| | Daten importieren | Gymprint- oder LOCALlift-Sicherung wählen. Eine Vorschau zeigt, was übernommen wird; mehrfaches Importieren erzeugt keine Doppelten |
| Konto | Konto | Name, Passwort und zweiter Faktor beim Anmeldedienst ändern. Dein Name erscheint im Kontrahenten-Modus |
| | Abmelden | |
| Hilfe und Rechtliches | Feedback & Probleme | Öffnet die Seite für Rückmeldungen. „Nicht mehr anzeigen“ springt künftig direkt dorthin |
| | Datenschutzhinweise | Erneut lesen |
| | Administration | Nur für Administratoren sichtbar (Teil IV) |
| Gefahrenbereich | **Konto löschen** | Farblich abgesetzt am Ende. Löscht nach doppelter Bestätigung alle Daten und das Konto unwiderruflich. Alle Kontrahenten-Verbindungen enden, deine Mitteilungen verschwinden auch bei ihnen. Nur online möglich |

**Umzug von LOCALlift:** In LOCALlift unter Einstellungen „Daten exportieren“ wählen und die Datei speichern. In Gymprint Einstellungen → „Daten importieren“, Datei wählen, Vorschau prüfen und „Importieren“ bestätigen. Übungen werden der Bibliothek zugeordnet, unbekannte als eigene Übungen angelegt. Sicherungen aus einer aktuellen LOCALlift-Version (Fassung 2) bringen auch Einstellungen und Ernährung mit; bei älteren Sicherungen (Fassung 1) sagt die Vorschau, dass beides fehlt. Nennt die Datei Pfund, fragt die Vorschau, in welcher Einheit die Gewichte ohne Angabe sind; Gymprint rechnet alles in kg um.

**Tablet und Desktop:** Links die Gruppen als Navigation, rechts der Inhalt der gewählten Gruppe.

### 10.2 Fitnessprofil

**Wozu:** Alles, was der Trainer über dich weiß, an einem Ort, zum Prüfen, Ändern und Löschen. Alle Angaben sind freiwillig.

**So kommst du hin:** Einstellungen → „Fitnessprofil“.

**Was du siehst und tun kannst:**

- **„Gespräch erneut führen“** ganz oben startet das Erstgespräch (2.4).
- **Abschnitte**, jeder mit dem aktuellen Stand in einer Zeile. Antippen öffnet ein Blatt zum Bearbeiten; der neue Wert gilt sofort.

| Abschnitt | Inhalt |
|---|---|
| Ziel | Hauptziel, optional Nebenziel (Kraft, Muskelaufbau, Fettabbau, Ausdauer, allgemeine Fitness, Beweglichkeit) |
| Erfahrung | Stufe und Trainingsjahre |
| Verfügbarkeit | Tage pro Woche, bevorzugte Wochentage, Dauer je Einheit |
| Körperdaten | Geburtsjahr, Größe, Körpergewicht mit Verlauf, optional Körperfett, optional Geschlecht |
| Leistungswerte | bekannte Bestwerte, ergänzt aus deiner Historie |
| Einschränkungen | betroffene Körperbereiche als Chips (z. B. Schulter links, Knie, unterer Rücken, Handgelenk, „Mehr“), zu meidende Bewegungen, Freitext |
| Vorlieben | Lieblingsübungen, ungeliebte und ausgeschlossene Übungen |
| Notizen zum Training | Aussagen aus dem Gespräch, die in kein Feld passen (z. B. „Hindernislauf im Mai“) |

- **„aus dem Gespräch“:** Angaben aus dem Erstgespräch tragen dieses Kennzeichen. Antippen zeigt Datum und den Satz, aus dem sie stammen.
- **„keine Angabe“** steht neutral bei allem, was fehlt, ohne Warnfarbe.
- **„Gesundheitsangaben verwenden“** (Schalter über Körperdaten und Einschränkungen) mit Datum der Einwilligung. Ohne diese Einwilligung nutzt der Trainer Körperdaten und Einschränkungen nicht. Ausschalten widerruft sie jederzeit.
- **Geschlecht** dient zusätzlich dazu, Reaktionen im Kontrahenten-Modus in der passenden Form zu zeigen (neutral, weiblich, männlich). Es wird nie als Wert an Kontrahenten übertragen.

Gymprint stellt keine Diagnosen; bei Beschwerden bitte ärztlichen Rat einholen.

**Tablet und Desktop:** Links die Abschnitte als Navigation, rechts das Formular des gewählten Abschnitts statt eines Blatts.

---

# Teil III – Kontrahenten

## 11 Kontrahenten-Modus

Der Kontrahenten-Modus hilft, am Ball zu bleiben. Du verbindest dich mit Menschen, die du **persönlich kennst**. Ihr erfahrt gegenseitig, wann ihr ein Training startet und wann ihr eine neue Bestleistung schafft, und könnt mit vorgefertigten Reaktionen antworten. Der Modus ist freiwillig und standardmäßig aus.

**Das Wichtigste vorab:**

- Ihr tretet mit eurem **echten Namen** aus dem Konto auf; Spitznamen gibt es nicht. Ändern lässt sich der Name nur im Konto.
- **Verbinden geht nur persönlich** per QR-Code, mit Internetverbindung. Es gibt keine Suche, keine Vorschläge und kein Einladen aus der Ferne.
- **Jeder Trainingsstart** wird mitgeteilt; ein einzelnes Training lässt sich nicht ausnehmen. Du kannst aber den ganzen Modus jederzeit pausieren.
- **Nie geteilt** werden E-Mail, Gym und Standort, Körperdaten, Einschränkungen, Ernährung, Trainingsdauer, Pläne, vollständige Trainings und deine Gespräche mit dem KI-Trainer.
- Höchstens **100 Kontrahenten**. Eine Verbindung gilt immer in beide Richtungen.
- Mitteilungen werden nach **90 Tagen** gelöscht.

**Was als Bestleistung zählt:** bestes Gewicht, geschätztes Maximum, meiste Wiederholungen, längste Haltezeit, größte Distanz bzw. bestes Tempo und meiste Runden, sobald du eine Übung mindestens in zwei Trainings gemacht hast. Körpergewicht und Körperfett lösen nie etwas aus, ebenso wenig nachgetragene, importierte oder korrigierte Trainings. Mehrere Bestleistungen kurz hintereinander kommen gebündelt, höchstens drei Mitteilungen je Training.

**Die 15 Ansichten im Überblick:**

| Nr. | Ansicht | Abschnitt |
|---|---|---|
| 1 | Kontrahenten: Übersicht | 11.1 |
| 2 | Kontrahenten: leer | 11.2 |
| 3 | Kontrahent: Detail | 11.3 |
| 4 | Einwilligung 1/3: Was geteilt wird | 11.4 |
| 5 | Einwilligung 2/3: So sehen dich andere | 11.5 |
| 6 | Einwilligung 3/3: Reaktionen an dich | 11.6 |
| 7 | Verbinden: Code zeigen | 11.7 |
| 8 | Verbinden: bestätigen | 11.8 |
| 9 | Verbinden: warten | 11.9 |
| 10 | Verbinden: Fehler | 11.10 |
| 11 | Verbinden: Code scannen | 11.11 |
| 12 | Verbinden: Kamerabild | 11.12 |
| 13 | Verbinden: Zahlencode | 11.13 |
| 14 | Reaktion wählen | 11.14 |
| 15 | Benachrichtigungen Kontrahenten | 11.15 |

Dazu kommen die Kontrahenten-Karte im Dashboard (3.1) und der Bereich „Kontrahenten“ in den Einstellungen (10.1).

### 11.1 Kontrahenten: Übersicht

**Wozu:** Wer gerade trainiert, was es Neues gibt, und alle Mitteilungen der letzten 90 Tage, auch die, deren Benachrichtigung du verpasst hast.

**So kommst du hin:** Kontrahenten-Karte im Dashboard, Einstellungen → Kontrahenten, Antippen einer Kontrahenten-Benachrichtigung; auf dem Desktop „Kontrahenten“ in der Seitenleiste (mit Zähler ungelesener Mitteilungen).

**Was du siehst und tun kannst:**

- **Kopfzeile „KONTRAHENTEN“**, rechts **„Verbinden“** (QR-Symbol mit Plus) öffnet „Kontrahent hinzufügen“ (11.7).
- **Reihe der Kontrahenten** als runde Initialen-Kreise mit Vornamen, sortiert nach letzter Aktivität, seitlich wischbar:

| Darstellung | Bedeutung |
|---|---|
| Ring in der Akzentfarbe, „trainiert“ | trainiert gerade |
| kleiner Punkt | hat heute trainiert |
| gedämpfter Kreis, „pausiert“ | hat den Modus pausiert |
| durchgestrichene Glocke | von dir stummgeschaltet |

  - **Antippen eines Kreises** filtert den Verlauf auf diese Person; erneutes Antippen hebt den Filter auf.
  - Ab etwa 10 Kontrahenten steht am Ende **„Alle“** und öffnet eine durchsuchbare Liste.
- **Verlauf**, neueste oben, nach Tagen gruppiert („HEUTE“, „GESTERN“, Datum). Jede Zeile:
  - Symbol des Anlasses (Startflagge für Trainingsstart, Pokal für Bestleistung), Text und Uhrzeit, z. B. „Sam trainiert gerade · Tag A Push“, „Noah: neue Bestleistung Bankdrücken · 85 kg × 5“,
  - nachgemeldete Starts heißen „hat um 18:05 trainiert“,
  - darunter die Reaktionen als kleine Zeile („Du: Respekt! · Mia: Maschine!“),
  - **„Reagieren“** rechts, solange du noch nicht reagiert hast (öffnet 11.14).
- **Eigene Mitteilungen** stehen rechtsbündig und schwächer getönt („Du hast ein Training gestartet · Tag B Pull“), darunter die Reaktionen deiner Kontrahenten. So siehst du, wer reagiert hat.
- **Antippen eines Namens** öffnet das Detail (11.3).

**Tablet und Desktop:** Liste der Kontrahenten links, Verlauf der gewählten Person bzw. aller rechts; Antippen wechselt nur den Verlauf. Auf dem Desktop lässt sich der Verlauf auch als rechtes Seitenpanel neben anderen Bildschirmen offen halten, wie der KI-Chat.

### 11.2 Kontrahenten: leer

**Wozu:** Erster Aufruf, solange du noch niemanden verbunden hast.

**Was du siehst und tun kannst:**

- „Noch keine Kontrahenten“ und die Erklärung: „Verbinde dich mit Menschen, die du kennst. Ihr erfahrt gegenseitig, wann ihr trainiert und wann ihr eine Bestleistung schafft.“
- Der Hinweis „Verbinden geht nur persönlich: Ihr scannt den Code auf dem Handy des anderen.“
- **„Kontrahenten verbinden“** führt bei ausgeschaltetem Modus zuerst durch die Einwilligung (11.4 bis 11.6), sonst direkt zu „Code zeigen“ (11.7).

### 11.3 Kontrahent: Detail

**Wozu:** Alles zu einer Person und die Aktionen, die nur sie betreffen.

**So kommst du hin:** Antippen eines Namens in der Übersicht.

**Was du siehst und tun kannst:**

- **Initialen-Kreis, voller Name** und „verbunden seit 3. Oktober 2026“, darunter der aktuelle Zustand (z. B. „trainiert gerade · Tag A Push“).
- **„DIESE WOCHE“:** Vergleich der Trainings („Du 3 · Sam 2“), ohne weitere Werte.
- **Verlauf nur mit dieser Person**, mit „Reagieren“ wie in der Übersicht.
- **Stummschalten** (Schalter, „Keine Benachrichtigungen von Sam“): keine Benachrichtigungen mehr von dieser Person, der Verlauf bleibt. Sam erfährt davon nichts.
- **Melden:** Missbrauch an die Administratoren melden. Die gemeldete Person erfährt nicht, wer gemeldet hat.
- **Gefahrenbereich** (farblich abgesetzt, jeweils mit Bestätigung im Blatt):
  - **„Verbindung beenden“:** Ihr verschwindet aus beiden Listen, der gemeinsame Verlauf wird bei beiden entfernt. Die andere Person wird nicht benachrichtigt.
  - **„Blockieren“** („Sam kann dich nicht mehr verbinden“): beendet die Verbindung und verhindert ein erneutes Verbinden. Freigeben kannst du unter Einstellungen → Kontrahenten → blockierte Personen.

### 11.4 Einwilligung 1/3: Was geteilt wird

**Wozu:** Bevor der Modus angeht, siehst du genau, was deine Kontrahenten erfahren. **Ohne diese Einwilligung erscheinen weder QR-Code noch Scanner.**

**So kommst du hin:** Einstellungen → Kontrahenten → Modus einschalten, „Kontrahenten verbinden“ bei ausgeschaltetem Modus.

**Was du siehst und tun kannst** („KONTRAHENTEN-MODUS · SCHRITT 1 VON 3“, Fortschrittspunkte oben):

- **„DAS ERFAHREN DEINE KONTRAHENTEN“** (mit Häkchen): dein Name, so wie er in deinem Konto steht; wann du ein Training startest und welchen Plan; wenn du eine neue Bestleistung schaffst; deine Reaktionen auf ihre Mitteilungen.
- **„DAS ERFAHREN SIE NIE“** (durchgestrichen): dein Gym und dein Standort; Gewicht, Maße, Ernährung und Gesundheitsangaben; deine Gespräche mit dem KI-Trainer.
- Der Satz: „Jeder Trainingsstart wird mitgeteilt. Einzelne Trainings lassen sich nicht ausnehmen, aber du kannst den Modus jederzeit pausieren.“
- **„Weiter“** zu Schritt 2, **„Abbrechen“** bzw. das Schließen-Symbol beendet ohne Änderung.

### 11.5 Einwilligung 2/3: So sehen dich andere

**Was du siehst und tun kannst:**

- **Vorschau einer Benachrichtigung**, wie dein Start bei anderen erscheint: „Alex hat ein Training gestartet: Tag B Pull · 6 Übungen“.
- Der Hinweis, dass der Name aus deinem Konto kommt und du im Modus immer mit dem echten Namen auftrittst.
- **Schalter „Wert bei Bestleistungen mitteilen“** (Standard: an). Mit Wert: „neue Bestleistung im Bankdrücken: 85 kg × 5“. Ohne: nur die Übung. Später änderbar in den Einstellungen.
- **„Weiter“** und **„Zurück“**.

### 11.6 Einwilligung 3/3: Reaktionen an dich

**Was du siehst und tun kannst:**

- Erklärung: Kontrahenten reagieren nur mit vorgefertigten Sätzen; sie kommen in der Form an, die zu deinem Fitnessprofil passt.
- **Beispiel** in deiner Form, z. B. „Sam reagiert: Heute bist du die Stärkere!“ mit der Zeile „Form: weiblich, aus deinem Fitnessprofil“ und dem Link **„im Fitnessprofil ändern“**. Ohne Angabe im Profil erhältst du die neutrale Form („Heute bist du vorn!“). Eine eigene Zustimmung dafür gibt es nicht; die Einwilligung in den Modus deckt das ab.
- **„Zustimmen und einschalten“** schaltet den Modus ein.
  - Kamst du über „Kontrahent hinzufügen“, geht es direkt weiter zu „Code zeigen“ (11.7).
  - Sind Benachrichtigungen noch nicht erlaubt, folgt sofort die Abfrage. Auf dem iPhone ohne installierte App erscheint stattdessen der Hinweis, Gymprint zum Home-Bildschirm hinzuzufügen; ohne das kommen keine Benachrichtigungen an, die Übersicht funktioniert aber.
- **„Zurück“** zu Schritt 2.

**Widerruf:** Den Modus ausschalten (Einstellungen → Kontrahenten) widerruft die Einwilligung. Es geht dann nichts mehr hinaus und nichts mehr herein, deine Kontrahenten sehen „pausiert“. Die Verbindungen bleiben und gelten wieder, wenn du den Modus einschaltest.

### 11.7 Verbinden: Code zeigen

**Wozu:** Dein Gegenüber scannt deinen Code. Das ist die Voreinstellung, weil meist die Person zeigt, die das Verbinden vorschlägt.

**So kommst du hin:** „Verbinden“ in der Übersicht, „Kontrahenten verbinden“ im Leerzustand oder in der Dashboard-Karte. Nur bei eingeschaltetem Modus mit Einwilligung, sonst zuerst 11.4.

**Was du siehst und tun kannst:**

- **Segmentschalter** oben: **„Meinen Code zeigen“** (aktiv) und **„Code scannen“** (11.11).
- **„DEIN CODE“** mit deinem Namen, darunter der große **QR-Code** (dunkel auf hell, auch im dunklen Design).
- Darunter der **sechsstellige Zahlencode** in großer Schrift (z. B. „482 913“) für den Fall, dass das Gegenüber nicht scannen kann.
- Ein schmaler Ring um den QR-Code läuft ab und zeigt **„wechselt alle 10 Sekunden“**. Der Wechsel geschieht ohne Zutun und ohne Flackern. Bei „Bewegung reduzieren“ steht nur der Text „wechselt laufend“.
- Hinweis: **„Nur persönlich: Lass dein Gegenüber den Code scannen.“**
- Solange der Code sichtbar ist, bleibt der Bildschirm wach und wird, wo möglich, heller.
- **Code ausgeblendet:** Wechselst du die App oder wird der Bildschirm verdeckt, ersetzt eine neutrale Fläche „Code ausgeblendet · Antippen zum Anzeigen“ den Code.

**Warum ein Screenshot nichts bringt:** Der Code gilt nur wenige Sekunden und nur einmal, erscheint nur im Vordergrund, und du musst den Namen deines Gegenübers selbst bestätigen (11.8). Mit einer fremden Person entsteht also keine Verbindung, ohne dass du es merkst.

**Tablet und Desktop:** QR-Code und Zahlencode stehen nebeneinander in einer zentrierten Karte.

**Ohne Internet:** Verbinden braucht bei beiden eine Verbindung. Fehlt sie, erscheint „Keine Internetverbindung“ (11.10).

### 11.8 Verbinden: bestätigen

**Wozu:** Beide sehen, mit wem sie sich verbinden, und stimmen zu. Erst dann besteht die Verbindung.

**So kommst du hin:** Automatisch nach dem Scannen, bei beiden Personen. Bei der zeigenden Person erscheint das Blatt über dem (jetzt ausgeblendeten) Code.

**Was du siehst und tun kannst:**

- **„MIT DIR VERBINDEN MÖCHTE“**, Initialen-Kreis und Name des Gegenübers (z. B. „Sam Becker“).
- Ein Satz, was ab jetzt geteilt wird: „Ab jetzt erfahrt ihr gegenseitig, wann ihr ein Training startet und wann ihr eine Bestleistung schafft.“
- **„Verbinden“** bestätigt. **„Abbrechen“** lehnt ab; es entsteht keine Verbindung.
- Prüfe den Namen. Kennst du die Person nicht, tippe „Abbrechen“.
- **Erfolg:** kurzer Bestätigungszustand mit Häkchen und Vibration, danach zurück zur Übersicht (11.1).

### 11.9 Verbinden: warten

**Wozu:** Du hast bestätigt, dein Gegenüber noch nicht.

**Was du siehst und tun kannst:** Das Blatt aus 11.8 zeigt statt der Schaltflächen **„Warte auf Sam …“**. **„Abbrechen“** zieht deine Zustimmung zurück. Sobald die andere Seite bestätigt, folgt der Erfolgszustand.

### 11.10 Verbinden: Fehler

**Wozu:** Wenn etwas nicht klappt, steht der Grund direkt im Blatt, zusammen mit dem nächsten Schritt.

| Meldung | Bedeutung und was du tust |
|---|---|
| **Code abgelaufen** | Der gescannte Code gilt nicht mehr. **„Neu scannen“** und den aktuellen Code scannen, solange ihr beieinander seid. |
| **Höchstens 100 Kontrahenten** | Eine von euch beiden hat die Höchstzahl erreicht. Erst eine Verbindung beenden. |
| **Verbinden ist gerade nicht möglich** | Aus Datenschutzgründen ohne Angabe eines Grundes (etwa bei einer Blockierung). |
| **Keine Internetverbindung** | Beide brauchen Internet. Verbindung herstellen und erneut versuchen. |

### 11.11 Verbinden: Code scannen

**Wozu:** Du scannst den Code deines Gegenübers.

**So kommst du hin:** Segmentschalter „Code scannen“ auf dem Verbinden-Bildschirm.

**Was du siehst und tun kannst:**

- „Code deines Gegenübers scannen“ und die Erklärung, dass die Kamera erst startet, wenn du es willst.
- **„Kamera öffnen“** fragt beim ersten Mal nach der Kamerafreigabe und öffnet das Kamerabild (11.12). Die Kamera startet nie von selbst.
- **„Zahlencode eingeben“** öffnet die Eingabe (11.13), etwa wenn die Kamera nicht geht oder du sie nicht freigeben willst.

**Tablet und Desktop:** Ohne rückseitige Kamera scannst du mit der Frontkamera oder gibst den Zahlencode ein.

### 11.12 Verbinden: Kamerabild

**Was du siehst und tun kannst:**

- Kamerabild über den ganzen Bildschirm mit einem Rahmen in der Mitte: „Code im Rahmen halten“, darunter „Suche nach einem Gymprint-Code …“.
- Sobald der Code erkannt ist, schließt die Kamera und das Bestätigungsblatt (11.8) erscheint.
- **„Abbrechen“** oben schließt die Kamera.
- **„Zahlencode eingeben“** unten wechselt zur Eingabe (11.13).

### 11.13 Verbinden: Zahlencode

**Was du siehst und tun kannst:**

- „Gib den sechsstelligen Code ein, der auf dem Handy deines Gegenübers unter dem QR-Code steht.“
- **Sechs große Felder** und eine eigene Zifferntastatur 0 bis 9. Nach der sechsten Ziffer prüft die App den Code sofort.
- Hinweis: Der Code wechselt laufend mit dem QR-Code; ein gerade abgelöster Code gilt noch kurz. Ist er abgelaufen, erscheint „Code abgelaufen“ (11.10).
- Danach geht es weiter wie nach dem Scannen (11.8).

### 11.14 Reaktion wählen

**Wozu:** Auf eine Mitteilung antworten, mit genau einem vorgefertigten Satz. Freie Texte gibt es bewusst nicht.

**So kommst du hin:** „Reagieren“ in der Übersicht, im Detail oder in der Dashboard-Karte; Antippen einer Benachrichtigung bzw. „Mehr …“ darin.

**Was du siehst und tun kannst:**

- **Blatt über dem aktuellen Bildschirm.** Oben die Mitteilung, auf die du reagierst („Sam trainiert gerade · Tag A Push · heute, 18:42“).
- **„DEINE REAKTION · SO KOMMT SIE BEI SAM AN“:** die Reaktionen zu diesem Anlass als große Schaltflächen über die volle Breite, teils mit Emoji. Der Text ist genau der, den Sam bekommt, bereits in Sams Form (neutral, weiblich oder männlich).
  - zum Trainingsstart z. B. „Viel Erfolg!“, „Ich komme auch!“, „Heute gewinnst du“,
  - zur Bestleistung z. B. „Respekt!“, „Das hole ich mir zurück!“, „Maschine!“.
- **Ein Tippen sendet sofort**, ohne zweiten Schritt. Der Toast **„Gesendet · Rückgängig“** erlaubt kurz, es zurückzunehmen.
- Eine schon gewählte Reaktion ist als **„gewählt“** markiert. Tippen auf eine andere ändert sie. **„Zurücknehmen“** darunter löscht sie.
- Je Mitteilung ist eine Reaktion möglich. Auf eine Reaktion kann man nicht erneut reagieren.
- **Ohne Internet:** Der Toast zeigt „Wird gesendet, sobald du online bist“.

### 11.15 Benachrichtigungen Kontrahenten

**Wozu:** Mitteilungen deiner Kontrahenten erreichen dich als Systembenachrichtigung, auch wenn Gymprint geschlossen ist.

**Was du siehst und tun kannst:**

| Anlass | Titel | Text | Schaltflächen |
|---|---|---|---|
| Trainingsstart | Name (z. B. „Sam“) | „hat ein Training gestartet: Tag A Push · 6 Übungen“ | zwei Reaktionen (z. B. „Viel Erfolg!“, „Ich komme auch!“) und „Mehr …“ |
| Bestleistung | Name | „neue Bestleistung im Bankdrücken: 85 kg × 5“ (ohne Wert, wenn der Absender das so eingestellt hat) | zwei Reaktionen und „Mehr …“ |
| Reaktion | Name | „reagiert: Respekt!“ | keine |
| bei „Details verbergen“ | „Gymprint“ | „Neues von einem Kontrahenten“ | keine; Inhalte erst in der App |

- **Reaktion antippen** sendet sie direkt, ohne die App zu öffnen (wo das Gerät Schaltflächen in Benachrichtigungen kann).
- **„Mehr …“** bzw. Antippen der Benachrichtigung öffnet Gymprint mit dem Reaktionsblatt (11.14). Auf Geräten ohne Schaltflächen in Benachrichtigungen (z. B. iPhone) öffnet das Antippen direkt das Reaktionsblatt.
- Mehrere Mitteilungen derselben Person **ersetzen sich**, statt sich zu stapeln.
- **Ruhezeiten:** In dieser Zeit kommen Mitteilungen ohne Ton bzw. nur in der Übersicht.
- **Stummgeschaltete** Kontrahenten senden dir keine Benachrichtigungen; ihre Mitteilungen stehen weiter in der Übersicht.
- **Nachgemeldet:** Startet jemand offline, wird der Start nachgemeldet. Kommt er mehr als 15 Minuten nach dem Start an, erscheint er nur in der Übersicht („hat um 18:05 trainiert“), ohne Benachrichtigung. Bestleistungen kommen bis 24 Stunden später noch als Benachrichtigung.

---

# Teil IV – Administration

## 12 Administration

Dieser Teil richtet sich an Personen mit der Rolle Administrator. Alle anderen sehen die Administration nicht.

**So kommst du hin:** Einstellungen → Hilfe & Rechtliches → „Administration“.

**Grundsätze:**

- Die Administration ist für **Tablet und Desktop** gestaltet. Auf dem Smartphone bleibt sie nutzbar: Tabellen werden zu Kartenlisten, jede Zeile ist eine Karte mit den wichtigsten Feldern.
- Links stehen die **Bereiche** als Navigation, jeweils mit der Zahl offener Einträge (z. B. „Prüfliste · 3“, „Moderation · 1“, „Kontrahenten-Meldungen · 2“).
- Administratoren sehen **keine Trainings-, Ernährungs- oder Kontrahenten-Verläufe** anderer Personen. Kennzahlen sind immer ohne Personenbezug.
- Formulare (z. B. KI-Konfiguration, Datenschutzhinweise) sind einspaltig mit einer festen Speicherleiste unten.
- Konten sperren, Rollen vergeben und Passwörter zurücksetzen geschieht im zentralen Anmeldedienst (Keycloak); die Administration verlinkt dorthin.

Im Designentwurf gibt es zwei Ansichten: **Prüfliste** (mit Moderation und Herstellerquellen auf derselben Seite) und **Reaktionsvorlagen** (mit Kontrahenten-Meldungen). Die übrigen Bereiche folgen dem Aufbau aus docs/03, Abschnitt A13.

### 12.1 Administration: Prüfliste

**Wozu:** Neue Übungen und Geräte, die Mitglieder oder der Trainer ergänzt haben, prüfen und freigeben. Bis dahin sind sie nutzbar, tragen aber „ungeprüft“.

**Was du siehst und tun kannst:**

- **Liste der Einträge**, neueste oben. Jeder Eintrag zeigt:
  - Name und Herkunft („Trainer, ungeprüft“ bzw. „Mitglieder, ungeprüft“),
  - Art und Zeitpunkt („Neue Übung · vor 2 Stunden“, „Für alle vorgeschlagen · gestern“, „Neues Gerät · Studio Mitte · vor 3 Tagen“),
  - den **Vorschlag** (z. B. Muskelgruppen und Equipment einer Übung, Art, Gewichtsbereich und zugeordnete Übungen eines Geräts),
  - die **Begründung** (z. B. „von einem Mitglied gesucht, keine Übung gefunden, zwei Quellen stimmen überein“, „ähnelt ‚Kabelzug doppelt‘, Gewichtsbereich weicht ab“),
  - bei Übungen des Trainers die Quellenlinks.
- **„Freigeben“** macht den Eintrag zu „geprüft“. **„Verwerfen“** lehnt ihn ab.
- Über das Menü eines Eintrags: **korrigieren** (Angaben vor der Freigabe ändern) und **mit einer vorhandenen Übung zusammenführen**, wenn es die Übung schon unter anderem Namen gibt.

### 12.2 Moderation

**Wozu:** Gemeldete Gyms und Änderungen an der Gym-Pflege prüfen.

**Was du siehst und tun kannst:**

- **„MODERATION · GEMELDETE ÄNDERUNG“:** Gerät und Gym, **Vorher** und **Nachher** nebeneinander (z. B. „bis 300 kg“ → „bis 30 kg“).
- **„Rückgängig machen“** stellt den vorherigen Wert wieder her, **„So lassen“** schließt die Meldung.
- Weitere Möglichkeiten: Gyms **zusammenführen** (Dubletten) oder **sperren**, Personen **befristet oder dauerhaft von der Gym-Pflege ausschließen**. Hinweise auf auffällige Änderungsmuster erscheinen hier ebenfalls.

### 12.3 Herstellerquellen und Gerätekatalog

- **Herstellerquellen** (Ausbaustufe 2, nicht im MVP; im Entwurf als Platzhalter): Liste der Quellen mit dem Status der letzten Abfrage als Text und Farbpunkt („aktuell“, „12 Änderungen offen“, „Abfrage fehlgeschlagen“). Eine Quelle anlegen (Hersteller, Art: Schnittstelle, Datenfeed oder Datei; Adresse, Zugangsdaten-Referenz, Abfrageintervall, Lizenzhinweis), aktivieren, pausieren, „Jetzt abfragen“. Das Detail zeigt je Abfrage neue, geänderte und eingestellte Modelle, Prüfpunkte und Fehler. Für Hersteller ohne Schnittstelle eine Datei hochladen.
- **Gerätekatalog:** Gerätetypen anlegen und pflegen (Name, Equipment-Klasse, Gewichtsart, Standardbereich) und die Übungen global zuordnen. Import einer versionierten Katalogdatei mit Vorschau. Gym-Vorlagen pflegen.

### 12.4 Administration: Reaktionsvorlagen

**Wozu:** Die vorgefertigten Reaktionen des Kontrahenten-Modus pflegen. Jeder Text geht genau so an den Empfänger, in der Form, die zu dessen Fitnessprofil passt.

**Was du siehst und tun kannst:**

- **Liste je Anlass** links: **TRAININGSSTART** (z. B. „Viel Erfolg!“, „Ich komme auch!“, „Heute gewinnst du“) und **BESTLEISTUNG** (z. B. „Respekt!“, „Das hole ich mir zurück!“, „Maschine!“). Deaktivierte Vorlagen tragen „aus“.
  - **Ziehgriff** ändert die Reihenfolge. Die **ersten beiden aktiven** Vorlagen eines Anlasses erscheinen als Schaltflächen in der Benachrichtigung, alle aktiven im Reaktionsblatt.
  - **„+ Reaktion hinzufügen“** legt eine neue Vorlage an.
- **Bearbeiten** einer Vorlage (rechts):
  - Anlass und Schalter **„Aktiv“**,
  - eine **Tabelle**: Zeilen Deutsch und Englisch, Spalten **neutral**, **weiblich**, **männlich**. Alle sechs Felder sind Pflicht, auch wenn die Fassungen gleich lauten.
  - eine Beispielzeile zeigt, wie sich Formen unterscheiden können („Heute bist du vorn!“, „Heute bist du die Stärkere!“, „Heute bist du der Stärkere!“),
  - **„Speichern“** und **„Verwerfen“**.
- **„VORSCHAU DER BENACHRICHTIGUNG“:** zeigt die Systembenachrichtigung („Sam · reagiert: Das hole ich mir zurück!“). Über die Chips neutral, weiblich, männlich und EN wechselst du die Fassung.

### 12.5 Kontrahenten-Meldungen

**Wozu:** Missbrauch im Kontrahenten-Modus prüfen.

**Was du siehst und tun kannst:**

- **„KONTRAHENTEN-MELDUNGEN · 2 OFFEN“:** je Meldung Art, Herkunft und Zeitpunkt, z. B. „Unerwünschte Verbindung · gemeldet von Mitglied 4 812 · vor 3 Stunden“ oder automatisch erkannt „Auffällig viele Verbindungen · 96 von 100 in 2 Tagen“. Gemeldete wie meldende Person erscheinen nur als Nummer.
- **„Ansehen“** öffnet die Meldung. Du kannst eine Person **befristet oder dauerhaft vom Kontrahenten-Modus ausschließen** oder die Meldung schließen. Verläufe der Personen siehst du dabei nicht.
- **Kennzahlen** ohne Personenbezug: aktive Personen im Modus, Verbindungen, Mitteilungen und Reaktionen pro Tag. Hier stellst du auch die Höchstzahl an Kontrahenten je Person ein (Standard 100).

### 12.6 Weitere Bereiche

| Bereich | Was du dort tust |
|---|---|
| Übungsbibliothek | Geprüfte Übungen anlegen, ändern, deaktivieren. Import einer versionierten Übungsdatei mit Vorschau (neu, geändert, deaktiviert). |
| KI-Konfiguration | Anbieter, Modellname, Region, Schlüssel-Referenz, Kontextgröße, Temperatur, maximale Iterationen, Tageskontingent, Parallelität, Debug-Freigabe. **„Verbindung testen“** prüft Erreichbarkeit, Werkzeugaufrufe, Unterstützung strukturierter Antworten und die Anonymisierung. Erst danach lässt sich der Trainer aktivieren. |
| Debug-Ansicht | Bei Freigabe zeigt der Chat für Administratoren die anonymisierte Anfrage, rohe Modellausgaben, Werkzeugaufrufe und Ergebnisse. |
| Datenschutzhinweise | Neue Version anlegen (Deutsch und Englisch). Mit der Aktivierung müssen alle Personen erneut zustimmen (2.3). |
| Planaktualisierung | Signale der nächtlichen Einzelfallentscheidung, Höchstzahl manueller Auslösungen pro Tag (10), Gültigkeit von Vorschlägen (14 Tage), maximaler Anteil auszutauschender Übungen (ein Drittel), Schwelle der Akzeptanzquote, Zeitfenster für die nächtlichen Läufe. |
| Kennzahlen | Aktive Konten, KI-Anfragen pro Tag, Fehlerquote, Push-Zustellquote. Für Programme: Zahl der Vorschläge, Annahme-, Teilannahme- und Ablehnungsquote, häufigste Austauschgründe, fehlgeschlagene Vorschläge. Alles ohne Personenbezug. |
| Einladungen | Personen per E-Mail einladen, Status sehen (offen, angenommen, abgelaufen, widerrufen), erneut senden, widerrufen. Kontingent für Einladungen durch Mitglieder festlegen (Standard 0). |
| Betrieb | Gesundheit, Metriken, Konfiguration und Log-Level zur Laufzeit. |
| Benutzer | Link in den zentralen Anmeldedienst zum Sperren, Rollen vergeben und Passwort zurücksetzen. |

---

# Anhang

## A Sprachbefehle im Training

Im Training hört die App bei geöffneter App von selbst zu (abschaltbar über „Freisprechmodus im Training“). Mit Internet versteht sie auch frei formulierte Befehle, z. B. „das waren nur sieben, nicht acht“ oder „die nächsten zwei Sätze mit fünf Kilo mehr“. Ohne Internet gelten die festen Grundbefehle; die App zeigt dann „Nur Grundbefehle“. Jeder Befehl wird groß angezeigt und mit Ton oder Ansage und Vibration bestätigt; „Rückgängig“ bleibt einige Sekunden verfügbar.

| Was du sagst (Beispiele) | Was passiert |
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
| „Start“, „Stopp“, „Runde fertig“ | Timer bei Halten auf Zeit, Intervall und Ausdauer |
| „Links zwölf“, „Rechts zehn“ | Werte je Seite bei einseitigen Übungen |
| „Distanz fünfhundert Meter“, „Stufe acht“ | Ausdauer- und Intervallwerte setzen |
| „Sitzhöhe fünf“ | Geräteeinstellung speichern |
| „Training beenden“ | Fragt zur Sicherheit nach |

## B Was ohne Internet geht

**Geht offline:** trainieren (vollständig, inklusive Beenden), Pläne anlegen und bearbeiten, Historie und Statistik (zuletzt geladener Stand), Ernährung, Gyms und Geräte pflegen, Einstellungen und Fitnessprofil ändern, das Erstgespräch-Formular, Teilen-Links erzeugen (sie funktionieren, sobald dein Gerät wieder online war), Reaktionen wählen (werden nachgesendet), Sprachbefehle (Grundbefehle).

**Braucht Internet:** KI-Trainer (Chat, Erstgespräch, Planvorschläge, „Jetzt aktualisieren“, „Trainer fragen“, „Beschreibung generieren“), Anmelden, Konto löschen, einen fremden geteilten Plan übernehmen, Kontrahenten verbinden, die Suche nach Gyms, die noch nicht auf dem Gerät liegen.

Die Statuszeile zeigt, wie viele Änderungen noch nicht übertragen sind. Beim nächsten Empfang überträgt die App alles von selbst. Wurde dieselbe Sache auf zwei Geräten unterschiedlich geändert, zeigt sie beide Fassungen und du wählst.

## C Tastaturkürzel auf dem Desktop

<!-- Aus frontend/tools/shortcuts-doc.mjs (#127); Quelle docs/qualitaet/tastaturkuerzel.md -->

Belegung nach Klärung #23 Punkt 8 (ADR 0011, ADR 0100). Die Übersicht in der App öffnet `?` oder
„Einstellungen › Darstellung › Tastaturkürzel anzeigen“. Mit ⌘ auf dem Mac gilt alles, was hier Strg heißt.

Kürzel aus einer einzelnen Taste (Spalte „Einzeltaste“) lassen sich unter „Einstellungen › Darstellung ›
Einzeltasten-Kürzel“ ausschalten, z. B. für Screenreader im Lesemodus oder Spracheingabe (WCAG 2.1.4).
Dann gelten nur Kürzel mit Strg bzw. ⌘ und die Tasten im fokussierten Bedienelement.

### Überall

| Taste | Aktion | Einzeltaste |
|---|---|---|
| <kbd>/</kbd> | Suchen | ja |
| <kbd>?</kbd> | Übersicht der Tastaturkürzel | ja |

### Training

| Taste | Aktion | Einzeltaste |
|---|---|---|
| <kbd>Enter</kbd> | Satz abschließen | – |
| <kbd>Leertaste</kbd> | Satz abschließen | ja |
| <kbd>←</kbd> | Gewicht verringern | – |
| <kbd>→</kbd> | Gewicht erhöhen | – |
| <kbd>↑</kbd> | Mehr Wiederholungen | – |
| <kbd>↓</kbd> | Weniger Wiederholungen | – |
| <kbd>N</kbd> | Nächste Übung | ja |
| <kbd>P</kbd> | Pause überspringen | ja |
| <kbd>U</kbd> | Rückgängig | ja |
| <kbd>Strg/⌘</kbd> + <kbd>Z</kbd> | Rückgängig | – |

### KI-Trainer

| Taste | Aktion | Einzeltaste |
|---|---|---|
| <kbd>M</kbd> | Spracheingabe starten oder beenden | ja |
| <kbd>Strg/⌘</kbd> + <kbd>M</kbd> | Spracheingabe starten oder beenden | – |

### Erstgespräch

| Taste | Aktion | Einzeltaste |
|---|---|---|
| <kbd>M</kbd> | Spracheingabe starten oder beenden | ja |
| <kbd>Strg/⌘</kbd> + <kbd>M</kbd> | Spracheingabe starten oder beenden | – |

### Nachricht schreiben

Gilt im fokussierten Bedienelement.

| Taste | Aktion | Einzeltaste |
|---|---|---|
| <kbd>Enter</kbd> | Nachricht senden | – |
| <kbd>Umschalt</kbd> + <kbd>Enter</kbd> | Neue Zeile | – |

### Planvorschlag prüfen

Gilt im fokussierten Bedienelement.

| Taste | Aktion | Einzeltaste |
|---|---|---|
| <kbd>←</kbd> | Vorherige Änderung | – |
| <kbd>→</kbd> | Nächste Änderung | – |
| <kbd>Leertaste</kbd> | Zwischen „Übernehmen“ und „Behalten“ wechseln | – |

### Plan bearbeiten

Gilt im fokussierten Bedienelement.

| Taste | Aktion | Einzeltaste |
|---|---|---|
| <kbd>Alt</kbd> + <kbd>↑</kbd> | Übung nach oben verschieben | – |
| <kbd>Alt</kbd> + <kbd>↓</kbd> | Übung nach unten verschieben | – |

### Große Zahleneingabe

Gilt im fokussierten Bedienelement.

| Taste | Aktion | Einzeltaste |
|---|---|---|
| <kbd>↑</kbd> | Wert erhöhen | – |
| <kbd>↓</kbd> | Wert verringern | – |
| <kbd>Bild ↑</kbd> | Wert in Fünferschritten erhöhen | – |
| <kbd>Bild ↓</kbd> | Wert in Fünferschritten verringern | – |

### Blatt und Dialog

Gilt im fokussierten Bedienelement.

| Taste | Aktion | Einzeltaste |
|---|---|---|
| <kbd>Esc</kbd> | Schließen, der Fokus kehrt zum Auslöser zurück | – |

### Außerdem

- `Tab` und `Umschalt + Tab` führen durch alle Bedienelemente; der erste Tab zeigt „Zum Inhalt springen“.
- Große Zahleneingaben ändern den Wert auch mit dem Mausrad.
- Ziehgriffe lassen sich mit den Pfeiltasten verschieben; jede Wischaktion gibt es auch im Menü der Zeile.

## D Benachrichtigungen im Überblick

| Benachrichtigung | Wann | Einstellbar unter |
|---|---|---|
| Trainingserinnerung („Heute: Tag B Pull“) | an geplanten Tagen zur gewählten Uhrzeit | Einstellungen → Erinnerungen |
| Pause läuft | während der Pause im Training, mit „Satz abschließen“ | – |
| Training gespeichert | nach jedem Training, mit Planname, Dauer, Sätzen | – |
| KI hat geantwortet | wenn eine Antwort fertig ist und du nicht im Chat bist | Einstellungen → Erinnerungen → weitere Benachrichtigungen |
| Neuer Planvorschlag, Vorschlag läuft bald ab | wenn der Trainer etwas vorschlägt bzw. kurz vor Ablauf | ebenda |
| Kontrahenten: Trainingsstart, Bestleistung, Reaktion | siehe 11.15 | Einstellungen → Kontrahenten (Ruhezeiten, Details verbergen) und Detail des Kontrahenten (Stummschalten) |

Auf dem iPhone kommen Benachrichtigungen nur, wenn Gymprint auf dem Home-Bildschirm installiert ist. Ist die Erlaubnis blockiert, zeigt die App, wo du sie in den Browser- bzw. Systemeinstellungen freigibst.

## E Verzeichnis der Bildschirme

Die Spalte „Design-Canvas“ nennt die Ansicht im Designentwurf. Jede Smartphone-Ansicht gibt es dort auch als Tablet- und Desktop-Fassung, jeweils dunkel und hell; die Administration als Desktop-Seite in dunkel und hell.

| Handbuch | Bildschirm | Design-Canvas | docs/04 |
|---|---|---|---|
| 2.1 | Willkommen und Anmeldung | Willkommen und Anmeldung | 5.1 |
| 2.2 | Anmeldung | Keycloak-Anmeldung | 5.1 |
| 2.3 | Datenschutzhinweise | Datenschutzhinweise | 5.2 |
| 2.4 | Erstgespräch | Erstgespräch mit dem Agenten | 5.14 |
| 3.1 | Dashboard mit Kontrahenten-Karte | Dashboard | 5.3 |
| 3.2 | Statistik | Statistik | 5.8b |
| 3.3 | Trainingshistorie | Trainingshistorie | 5.8 |
| 4.1 | Aktives Training | Aktives Training | 5.7 |
| 4.2 | Pause | Training: Pause | 5.7 |
| 4.3 | Ergebnis nach dem Training | Ergebnis nach dem Training | 5.8a |
| 5.1 | Planübersicht | Planübersicht | 5.4 |
| 5.2 | Plan anlegen und bearbeiten | Plan bearbeiten | 5.5 |
| 5.3 | Übungs-Konfigurator | Übungs-Konfigurator | 5.6 |
| 5.4 | Geteilter Plan | Geteilter Plan | 5.13 |
| 5.5 | Mein Programm | Mein Programm | 5.15 |
| 5.6 | Planvorschlag prüfen | Planvorschlag prüfen | 5.16 |
| 6.1 | Übungsbibliothek | Übungsbibliothek | 5.9 |
| 7.1 | KI-Trainer | KI-Trainer | 5.11 |
| 8.1 | Ernährung | Ernährung | 5.10 |
| 9.1 | Mein Gym und Gym-Suche | – (keine eigene Ansicht) | 5.18 |
| 9.2 | Gym-Seite | Gym-Seite | 5.18 |
| 9.3 | Gym einrichten: Gerät hinzufügen | Gym einrichten: Gerät hinzufügen | 5.19 |
| 9.4 | Neues Gerät erfassen | Gerät erfassen: Übungen zuordnen | 5.19 |
| 9.5 | Gerät bearbeiten, Verlauf | – (keine eigene Ansicht) | 5.19 |
| 9.6 | Homegym | – (keine eigene Ansicht) | 5.18 |
| 10.1 | Einstellungen | Einstellungen | 5.12 |
| 10.2 | Fitnessprofil | Fitnessprofil | 5.17 |
| 11.1 | Kontrahenten: Übersicht | Kontrahenten: Übersicht | 5.21 |
| 11.2 | Kontrahenten: leer | Kontrahenten: leer | 5.21 |
| 11.3 | Kontrahent: Detail | Kontrahent: Detail | 5.21 |
| 11.4 | Einwilligung 1/3 | Einwilligung 1/3: Was geteilt wird | 5.23 |
| 11.5 | Einwilligung 2/3 | Einwilligung 2/3: So sehen dich andere | 5.23 |
| 11.6 | Einwilligung 3/3 | Einwilligung 3/3: Reaktionen an dich | 5.23 |
| 11.7 | Verbinden: Code zeigen | Verbinden: Code zeigen | 5.22 |
| 11.8 | Verbinden: bestätigen | Verbinden: bestätigen | 5.22 |
| 11.9 | Verbinden: warten | Verbinden: warten | 5.22 |
| 11.10 | Verbinden: Fehler | Verbinden: Fehler | 5.22 |
| 11.11 | Verbinden: Code scannen | Verbinden: Code scannen | 5.22 |
| 11.12 | Verbinden: Kamerabild | Verbinden: Kamerabild | 5.22 |
| 11.13 | Verbinden: Zahlencode | Verbinden: Zahlencode | 5.22 |
| 11.14 | Reaktion wählen | Reaktion wählen | 5.24 |
| 11.15 | Benachrichtigungen Kontrahenten | Benachrichtigungen Kontrahenten | 5.25 |
| 12.1 bis 12.3 | Administration: Prüfliste, Moderation, Herstellerquellen | Administration: Prüfliste | 5.20 |
| 12.4 und 12.5 | Administration: Reaktionsvorlagen, Kontrahenten-Meldungen | Administration: Reaktionsvorlagen | 5.20 |

## F Hinweise für die Überarbeitung

Beim Abgleich von Designentwurf, docs/03 und docs/04 sind folgende Stellen aufgefallen. Das Handbuch beschreibt jeweils die genannte Lösung; vor der Umsetzung sollte sie bestätigt und in den Quelldokumenten angeglichen werden.

| Nr. | Stelle | Abweichung | Im Handbuch beschrieben |
|---|---|---|---|
| 1 | Zahlencode beim Verbinden | docs/03 (A9b.2): Zahlencode wechselt jede Minute. Design (Zahlencode-Ansicht): wechselt alle 10 Sekunden, ein älterer gilt noch kurz. FA-RIVAL-07: „gilt genauso kurz“ wie der QR-Code. | Wechsel zusammen mit dem QR-Code, kurze Nachgültigkeit (11.13) |
| 2 | „Stimmt das noch?“ im Ergebnis | docs/04 (5.19): „Ja“, „Defekt“, „Nicht mehr da“. Design: bei einem als defekt gemeldeten Gerät „Ja“, „Läuft wieder“, „Nicht mehr da“. | Schaltflächen passen sich dem Gerätezustand an (4.3) |
| 3 | Glockensymbol im Dashboard | Das Design zeigt rechts oben eine Glocke „Benachrichtigungen“; docs/04 beschreibt sie nicht. | Als Zugang zu Hinweisen der App genannt, Inhalt offen (3.1) |
| 4 | Bezeichnung „Freisprechmodus im Training“ | Design (Einstellungen) nennt den Schalter so, docs/03 (A11) „Zuhören im Training“. | Beide Namen genannt (10.1) |
| 5 | Planvorschlag ohne Internet | Nicht geregelt, ob Annehmen und Ablehnen offline möglich sind. | Nur ansehen offline, entscheiden online (5.6) |
| 6 | Statistik in der Navigation | Desktop-Seitenleiste im Design enthält „Statistik“, die Bottom-Navigation nicht (Zugang über Dashboard). | So beschrieben (1.2, 3.2) |
| 7 | Bildschirme ohne Entwurf | Gym-Suche, Gerät bearbeiten, Gym-Verlauf, Homegym teilen, Erstgespräch-Formular, Detail der Trainingshistorie und die übrigen Administrationsbereiche haben keine eigene Ansicht im Design-Canvas. | Nach docs/04 und docs/03 beschrieben |
| 8 | Tastaturkürzel | Belegung ist nirgends festgelegt. | Nur die Aktionen genannt (Anhang C) |
