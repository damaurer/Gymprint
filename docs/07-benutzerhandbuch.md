# Gymprint – Benutzerhandbuch

| Feld | Inhalt |
|---|---|
| Dokument | Benutzerhandbuch für Sportler und Administratoren, gegliedert nach Bildschirmen |
| Stand | 03.12.2026, Fassung 1.0 (gebauter Stand nach #128, abgeglichen mit #129) |
| Grundlage | Die gebaute App (Übersetzungsdateien `frontend/public/i18n`, Routen, E2E-Tests), [Screenliste](design/screens.md) mit 88 Screen-IDs, [Aufbau der Oberfläche](04-aufbau-responsive-mobile-first.md), [Betriebshandbuch Teil A](03-betriebshandbuch.md), [Fachliche Anforderungen](01-fachliche-anforderungen.md), [Entscheidungen](05-offene-entscheidungen.md) E-01 bis E-84 |
| Zielgruppen | Teil I bis III: Sportler. Teil IV: Administratoren. |
| Prüfung | `node frontend/tools/handbook-check.mjs` (alle Screen-IDs abgedeckt, Bezeichnungen in „…“ gegen die Übersetzungen, Anhang C gleich der Kürzelreferenz) |

Dieses Handbuch erklärt jeden Bildschirm von Gymprint und jede Funktion darauf. Bezeichnungen in „…“ sind die Texte der App (deutsche Fassung). Namen in Beispielen („Tag B Pull“, „Studio Mitte“, „Sam“) sind erfunden.

Das [Betriebshandbuch](03-betriebshandbuch.md) bleibt das Dokument für Betreiber (Installation, Konfiguration, Sicherung). Dieses Handbuch ist für die Menschen geschrieben, die mit Gymprint trainieren. Was mit deinen Daten geschieht, steht in den [Datenschutzhinweisen](datenschutz/datenschutzhinweise.de.md).

**So ist das Handbuch aufgebaut:** Jeder Bildschirm hat einen eigenen Abschnitt mit denselben Teilen: die Screen-IDs aus dem Designentwurf und die Route in der App, wozu er dient, wie man hinkommt, was man dort sieht und tun kann, und, wo nötig, was auf Tablet oder Desktop anders bedient wird und was ohne Internet gilt. Unterschiede zwischen Smartphone, Tablet und Desktop stehen nur dort, wo sie die Bedienung ändern. Was überall gleich ist (helles und dunkles Design, größere Abstände, mehr Spalten), steht einmal in Kapitel 1.

---

## Inhalt

- **Teil I – Grundlagen**
  - 1 Bedienung allgemein
- **Teil II – Bildschirme für Sportler**
  - 2 Erste Schritte (Willkommen, Anmeldung, Datenschutzhinweise, Erstgespräch)
  - 3 Startseite und Auswertung (Dashboard, Statistik, Trainingshistorie)
  - 4 Trainieren (Aktives Training, Pause, Ergebnis)
  - 5 Pläne und Programm (Planübersicht, Plan bearbeiten, Übungs-Konfigurator, Geteilter Plan, Mein Programm mit Versionsverlauf, Planvorschlag prüfen)
  - 6 Übungsbibliothek
  - 7 KI-Trainer
  - 8 Ernährung
  - 9 Gym und Geräte (Gym-Suche, Gym-Seite und Verlauf, Gym einrichten, Gerät erfassen, Gerät bearbeiten, Homegym)
  - 10 Einstellungen und Fitnessprofil
- **Teil III – Kontrahenten**
  - 11 Kontrahenten-Modus (Übersicht, Detail, Einwilligung, Verbinden, Reaktionen, Benachrichtigungen, Einstellungen)
- **Teil IV – Administration**
  - 12 Administration
- **Anhang**
  - A Sprachbefehle im Training
  - B Was ohne Internet geht
  - C Tastaturkürzel auf dem Desktop
  - D Benachrichtigungen im Überblick
  - E Verzeichnis der Bildschirme

---

# Teil I – Grundlagen

## 1 Bedienung allgemein

### 1.1 Gymprint aufrufen und installieren

**Screen-IDs:** `Stil`, `Logo`, `Tokens` (Gestaltung, keine eigenen Bildschirme; die Musterseite `/design` zeigt die Bausteine)

Gymprint ist eine Web-App (PWA). Sie läuft im Browser und lässt sich wie eine App auf dem Gerät installieren.

1. Gymprint im Browser unter der Adresse des Betreibers öffnen.
2. **Android (Chrome, Edge) und Desktop:** Der Hinweis **„App installieren“** („Gymprint startet dann wie eine App vom Home-Bildschirm, auch ohne Netz.“) hat die Schaltfläche **„Installieren“**. Bietet der Browser das nicht direkt an, erklärt der Hinweis den Weg über das Browsermenü („App installieren“ oder „Zum Startbildschirm hinzufügen“).
3. **iPhone und iPad (Safari):** Der Hinweis zeigt drei Schritte: „Tippe in Safari unten auf „Teilen““, „Wähle „Zum Home-Bildschirm“.“ und „Tippe auf „Hinzufügen“.“ Erst nach der Installation kann Gymprint auf dem iPhone Benachrichtigungen senden. Das betrifft Erinnerungen, die Antworten des KI-Trainers und den Kontrahenten-Modus.

Der Hinweis steht auf der Willkommensseite (2.1), in den Einstellungen unter „App und Daten“, bei den Benachrichtigungen (Einstellungen → Geräte) und in der Einwilligung des Kontrahenten-Modus. Ist Gymprint schon installiert, steht dort „Gymprint ist auf diesem Gerät installiert.“

### 1.2 Der App-Rahmen je Gerät

Gymprint ist zuerst für das Smartphone in der Hand im Studio gebaut. Auf größeren Bildschirmen kommen Spalten dazu, die Abläufe bleiben gleich.

| | Smartphone | Tablet | Desktop |
|---|---|---|---|
| Navigation | Leiste unten mit Home, Pläne, der runden KI-Schaltfläche in der Mitte, Ernährung und Einstellungen | Schiene am linken Rand mit Logo, KI-Schaltfläche, Home, Pläne, Kontrahenten (nur bei eingeschaltetem Modus), Ernährung, Einstellungen | Ausgeklappte Seitenleiste links mit Logo, Home, Pläne, Statistik, Kontrahenten (nur bei eingeschaltetem Modus, mit Zähler neuer Mitteilungen), Ernährung, Einstellungen, darunter der KI-Trainer mit Zustand, ganz unten Konto und „Abmelden“ |
| Kopfzeile | Oben, bleibt beim Scrollen stehen: Zurück-Pfeil oder Logo, Titel, rechts höchstens eine Aktion (z. B. Suche oder Menü) | Titel als Überschrift im Inhalt | wie Tablet |
| Listen | Antippen öffnet einen neuen Bildschirm | Liste links, Detail rechts. Antippen öffnet das Detail rechts, der Bildschirm wechselt nicht | wie Tablet, teils mit dritter Spalte |
| Dialoge | Blatt, das von unten hereingleitet (Bottom Sheet), mit Griff zum Herunterwischen | Zentriertes Fenster (ab 900 px Breite) | Zentriertes Fenster |
| Hauptaktion | Schwebende, pillenförmige Leiste über der Navigation (z. B. „Plan speichern“) | Schaltfläche am unteren Rand des Bereichs | wie Tablet |
| Kurze Meldungen (Toasts) | Über der Navigation | Unten rechts | Unten rechts |
| Zusatz | – | – | KI-Trainer als rechtes Seitenpanel neben jedem Bildschirm, Tastaturkürzel (Anhang C) |

Ganz oben auf jeder Seite gibt es für Tastatur und Screenreader den Sprunglink **„Zum Inhalt springen“**.

Im **aktiven Training** und im **Ergebnis** gibt es keine Navigation: Beides läuft im Vollbild, damit keine Fehlberührung den Bildschirm wechselt.

Der Bereich **Kontrahenten** hat auf dem Smartphone keinen eigenen Platz in der Navigation (E-61). Er ist über die Kontrahenten-Karte im Dashboard, über die Einstellungen und über das Antippen einer Benachrichtigung erreichbar. Gibt es ungelesene Mitteilungen, zeigt das Home-Symbol einen kleinen Punkt. Die **Statistik** steht nur in der Seitenleiste des Desktops; sonst führt der Link „Statistik“ im Dashboard dorthin (E-78).

### 1.3 Die KI-Schaltfläche

Die runde Schaltfläche in der Mitte der Navigation öffnet den KI-Trainer (Kapitel 7). Ihr Leuchten zeigt den Zustand, zusätzlich als Text für Screenreader:

| Leuchten | Zustand (Text) | Bedeutung |
|---|---|---|
| ruhig, mehrfarbig | bereit | Der Trainer wartet auf eine Nachricht |
| blau | arbeitet | Der Trainer arbeitet gerade, z. B. an einem Plan |
| gelb | Aktion nötig | Eine Entscheidung wartet, z. B. ein Planvorschlag oder eine vorgeschlagene Übung |
| rot | Fehler | Die letzte Anfrage ist fehlgeschlagen |

**Lang drücken** startet direkt die Spracheingabe an den Trainer (Diktat, 7.1). Auf dem Desktop steht der Zustand als Text unter dem Eintrag „KI-Trainer“; das Kürzel `M` bzw. Strg+M startet das Diktat. Ist der KI-Trainer ausgeschaltet oder das Tageskontingent aufgebraucht, sagt das der Chat selbst (7.1).

### 1.4 Statuszeile und Offline-Betrieb

Direkt unter der Kopfzeile erscheint bei Bedarf eine schmale Statuszeile. Sie zeigt:

- **„Offline – alles außer KI verfügbar“**, wenn keine Verbindung besteht,
- wie viele Änderungen noch nicht übertragen sind („3 Änderungen nicht übertragen“),
- offene Konflikte („1 Konflikt“), wenn dieselbe Sache auf zwei Geräten unterschiedlich geändert wurde,
- **„Neue Version verfügbar“** mit **„Neu laden“**. Die neue Version startet erst, wenn alle Änderungen gesichert sind; nicht übertragene Trainingsdaten bleiben erhalten. Einmal je App-Start bietet zusätzlich eine kurze Meldung „Jetzt aktualisieren“ an; ohne Tippen startet die neue Version, wenn du die App ganz schließt und wieder öffnest,
- **„Sitzung abgelaufen – deine Daten bleiben auf dem Gerät“** mit **„Erneut anmelden“**. Eine abgelaufene Sitzung löscht nie Daten auf dem Gerät.

Antippen der Statuszeile öffnet das Blatt **„Abgleich“**: wann zuletzt abgeglichen wurde, wie viele Änderungen noch warten, **„Jetzt abgleichen“** (nur online) und unter **„Braucht deine Entscheidung“** die Konflikte. **„Fassung wählen“** zeigt beide Fassungen nebeneinander, du wählst eine. Verworfene oder vom Server abgelehnte Änderungen stehen dort mit Grund und lassen sich mit „Verstanden“ quittieren.

Fast alles funktioniert ohne Internet. Was nicht geht, ist an der jeweiligen Schaltfläche erklärt und in Anhang B zusammengefasst.

Wurde der Server aus einer Sicherung wiederhergestellt, sendet die App beim nächsten Abgleich von selbst die Trainings der letzten 24 Stunden und ein laufendes Training erneut und lädt danach neu. Du musst nichts tun.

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

**Screen-IDs:** `Willkommen` · Route `/welcome`

**Wozu:** Startseite für alle, die nicht angemeldet sind.

**So kommst du hin:** Beim Aufruf von Gymprint ohne Anmeldung und nach dem Abmelden.

**Was du siehst und tun kannst:**

- Das Logo, der Titel „Gymprint“ und der Satz „Dein Training, deine Pläne, dein KI-Trainer. Melde dich an, um loszulegen.“
- **„Anmelden“** öffnet die Anmeldeseite (2.2).
- **„Konten gibt es nur auf Einladung.“** Einen Registrieren-Knopf gibt es nicht. Wer eingeladen ist, folgt dem Link aus der Einladungs-E-Mail.
- Darunter der Installationshinweis **„App installieren“** (1.1).

**Ohne Internet:** Anmelden ist nicht möglich. Wer schon angemeldet war und die App installiert hat, landet direkt im Dashboard.

### 2.2 Anmeldung (Keycloak-Anmeldeseite)

**Screen-IDs:** `Keycloak` · Anmeldedienst unter eigener Adresse des Betreibers

**Wozu:** Anmelden mit dem Gymprint-Konto, Passwort setzen nach einer Einladung, Passwort zurücksetzen. Die Seite gehört zum zentralen Anmeldedienst (Keycloak), sieht aber aus wie Gymprint.

**So kommst du hin:** Über „Anmelden“ auf der Willkommensseite oder über den Link in der Einladungs-E-Mail.

**Was du siehst und tun kannst:**

- Überschrift **„Bei Gymprint anmelden“**, Felder **„E-Mail oder Benutzername“** und Passwort, dann **„Anmelden“**.
- **„Angemeldet bleiben“:** Ist es gesetzt, musst du im Studio nicht erneut ein Passwort eingeben.
- **„Passwort vergessen?“** fragt nach deiner E-Mail-Adresse und schickt einen Link, mit dem du ein neues Passwort setzt. Aus Datenschutzgründen sagt die Seite nicht, ob es zu der Adresse ein Konto gibt („Wenn ein Konto zu dieser Adresse gehört, ist die E-Mail unterwegs.“).
- **Erstes Passwort setzen:** Der Einladungslink führt auf **„Passwort setzen“** („Lege ein neues Passwort fest, um dein Konto zu aktivieren.“). Danach bestätigst du deine E-Mail-Adresse. Der Link gilt 7 Tage und nur einmal. Ist er abgelaufen („Der Link ist abgelaufen. …“), bittest du die einladende Person um eine neue Einladung.
- **Zweiter Faktor:** Verlangt der Betreiber ihn (für Administratoren immer), richtest du ihn beim ersten Anmelden unter **„Zweiten Faktor einrichten“** mit einer Authenticator-App ein und gibst danach bei jeder Anmeldung den **„Einmalcode“** ein.

- **„Mit Passkey anmelden“:** Hast du einen Passkey eingerichtet (Einstellungen → Konto → **„Passkey einrichten“**), tippst du auf diese Schaltfläche oder wählst den Passkey direkt im Feld **„E-Mail oder Benutzername“**. Dein Gerät fragt nach Fingerabdruck, Face ID oder der Displaysperre; ein Passwort brauchst du dann nicht. Als Administrator entfällt damit auch der Einmalcode.

Name, Passwort, zweiter Faktor und Passkeys lassen sich später unter Einstellungen → Konto → **„Konto bei der Anmeldung verwalten“** ändern.

### 2.3 Datenschutzhinweise

**Screen-IDs:** `Datenschutz` · Routen `/consent` (Bestätigung) und `/settings/privacy` (nachlesen)

**Wozu:** Bevor du Gymprint nutzt, bestätigst du, dass du weißt, wo deine Daten liegen und was mit ihnen geschieht. Den vollständigen Text pflegt der Betreiber (Entwurf in `docs/datenschutz/`).

**So kommst du hin:** Automatisch nach der ersten Anmeldung und jedes Mal, wenn der Betreiber eine neue Fassung veröffentlicht. Dann heißt die Seite **„Neue Datenschutzhinweise“** und nennt die Version. Jederzeit nachlesen über Einstellungen → „Hilfe und Rechtliches“ → „Datenschutzhinweise“; dort steht auch „Zugestimmt am … (Version …)“.

**Was du siehst und tun kannst:**

- Überschrift **„Deine Daten bei Gymprint“** und vier Punkte:
  - **„Speicherung auf dem Server“:** Pläne, Trainings und Profil liegen auf einem Server in Deutschland.
  - **„KI-Verarbeitung auf dem Server“:** Der Trainer arbeitet auf dem Server. An das Sprachmodell gehen nur anonymisierte Angaben.
  - **„Keine Weitergabe an Dritte“:** Andere Mitglieder sehen dich nicht. Geteilt wird nur, was du per Link teilst (und im Kontrahenten-Modus, wenn du ihn einschaltest, Kapitel 11).
  - **„Erinnerungen sind optional“:** Du entscheidest später, ob und wann Gymprint dich erinnert.
- **„Datenschutzhinweise lesen“** zeigt den vollständigen Text mit Version und Gültigkeitsdatum; **„Zurück zur Bestätigung“** führt zurück.
- **Kontrollkästchen** „Ich habe die Datenschutzhinweise gelesen und stimme zu.“
- **„Bestätigen & fortfahren“:** Wird erst nach dem Häkchen aktiv. Danach geht es beim ersten Mal weiter zum Erstgespräch (2.4).
- **„Ablehnen“** fragt „Ohne Zustimmung abmelden?“. Ohne Zustimmung kann Gymprint nicht genutzt werden; du kannst dich jederzeit wieder anmelden und zustimmen.

**Ohne Internet:** Bestätigen braucht eine Verbindung. Nachlesen geht offline mit der zuletzt auf dem Gerät gespeicherten Fassung.

### 2.4 Erstgespräch mit dem Agenten

**Screen-IDs:** `Erstgespraech`, `ErstgespraechZusammenfassung`, `ErstgespraechFormular` · Routen `/onboarding`, `/onboarding/form`

**Wozu:** In wenigen Minuten zum ersten Trainingsprogramm. Der KI-Trainer fragt, was er für einen passenden Plan wissen muss, und speichert deine Antworten erst nach deiner Bestätigung als änderbare Angaben im Fitnessprofil.

**So kommst du hin:** Automatisch nach der ersten Bestätigung der Datenschutzhinweise. Später erneut über Fitnessprofil → **„Gespräch erneut führen“** oder Mein Programm → **„Neues Gespräch“**. Ein unterbrochenes Gespräch lässt sich später fortsetzen, auch auf einem anderen Gerät.

**Was du siehst und tun kannst:**

- **Kopfzeile „Dein erster Plan“** mit einer Fortschrittsanzeige in Worten („Noch etwa 3 Fragen“, „Gleich geschafft“). Die Zahl hängt von deinen Antworten ab. Rechts **„Formular“** für alle, die lieber ein Formular ausfüllen, und das Menü mit **„Gespräch abbrechen“** (nichts aus diesem Gespräch wird gespeichert).
- **Gesprächsverlauf:** Fragen des Trainers stehen links über die ganze Breite, deine Antworten rechts. Der Trainer fragt immer nur eine Sache und nichts doppelt. Typische Themen: Ziel, Erfahrung, Häufigkeit und Dauer, Gym oder Anbieter, automatische Gym-Erkennung, Beschwerden, Lieblingsübungen und Übungen, die du nicht machen willst, „Automatisch nach Leistung“.
- **Antwortvorschläge:** Unter manchen Fragen stehen große Chips. Ein Tippen beantwortet die Frage.
- **„Verstanden: …“:** Nach jeder Antwort zeigt eine dezente Zeile, was der Trainer mitgenommen hat. Unsichere Werte sind als „unsicher“ markiert.
- **Eingabebereich** unten: Feld **„Antwort schreiben …“**, **„Senden“** und das Mikrofon **„Spracheingabe starten“**. Vor der ersten Aufnahme erklärt „Mikrofon verwenden?“, dass die Sprache auf dem Gerät in Text umgewandelt und die Aufnahme sofort verworfen wird. Während der Aufnahme steht „Hört zu · 0:07“; der erkannte Text erscheint im Feld, du kannst ihn korrigieren und dann senden. Fehlt das Sprachmodell, bietet die Schaltfläche den Download an. Tippen und Sprechen lassen sich beliebig abwechseln; nichts wird automatisch gesendet.
- **Einwilligungskarte „Darf ich das speichern?“:** Erwähnst du Beschwerden, Verletzungen oder Körperdaten, fragt der Trainer zuerst. **„Ja, verwenden“** erteilt die Einwilligung in Gesundheitsangaben (wie im Fitnessprofil). **„Nein, nicht speichern“** verwirft sie; die Stelle in deiner Nachricht wird geschwärzt und geht nie an das Sprachmodell. Die Entscheidung lässt sich im Fitnessprofil jederzeit ändern.
- **Abkürzen:** **„Reicht so, erstell den Plan“** (Chip, schreiben oder sagen) beendet die Fragen. Der Trainer nennt dann seine Annahmen.
- **Zusammenfassung** (`ErstgespraechZusammenfassung`): Vor dem Plan zeigt eine Karte alle Angaben nach Gruppen (Ziel, Verfügbarkeit, Gym, Einschränkungen, Vorlieben, Notizen). Was der Trainer nur vermutet, ist als **„Annahme“** gekennzeichnet. **„Ändern“** neben jeder Zeile öffnet ein Blatt mit dem passenden Eingabefeld („Übernehmen“, „Entfernen“). **„Stimmt so, Plan erstellen“** speichert die Angaben und startet die Planung.
- **Arbeitsstatus:** Im Verlauf steht „Plan wird erstellt …“ und „Du kannst die App verlassen. Der fertige Vorschlag erscheint hier und unter Programm.“ Ist er fertig, folgt „Dein Planvorschlag ist fertig.“ mit **„Vorschlag ansehen“** (5.6).

**Formular als Alternative** (`ErstgespraechFormular`, Titel „Formular für den ersten Plan“): Ein Schritt pro Bildschirm mit „Schritt 1 von 6“: Ziel, Erfahrung (z. B. „Neu dabei oder lange Pause“), Tage pro Woche und Minuten, Gym („Gym suchen“, „Festes Gym“ oder „Alle Standorte von …“) und die Frage „Soll die App dein Gym beim Start eines Trainings erkennen?“ („Ja, Gym erkennen“, „Nein, ich wähle selbst“). Unten **„Weiter“**, **„Zurück“** und klein **„Überspringen“**. Am Ende **„Plan erstellen lassen“** oder **„Zum Fitnessprofil“**.

**Tablet und Desktop:** Rechts neben dem Gespräch steht dauerhaft die Spalte **„Was ich bisher weiß“** mit allen erkannten Angaben; du kannst sie dort direkt ändern. Auf dem Desktop sendet die Eingabetaste die Nachricht (Anhang C).

**Ohne Internet oder ohne KI-Trainer:** Das Gespräch zeigt „Gespräch gerade nicht möglich“ und **„Formular öffnen“**. Das Formular funktioniert auch ohne Verbindung und speichert deine Angaben im Fitnessprofil. Den Planvorschlag forderst du an, sobald du wieder online bist (Mein Programm, 5.5).

## 3 Startseite und Auswertung

### 3.1 Dashboard (Home)

**Screen-IDs:** `Main`, `DashboardLeer`, `GymAuswahl` · Route `/`

**Wozu:** Der Überblick über heute: was fällig ist, wie die Woche läuft, und der schnellste Weg ins Training.

**So kommst du hin:** „Home“ in der Navigation. Nach der Anmeldung startet Gymprint hier.

**Was du siehst und tun kannst** (von oben nach unten):

1. **Datum und Begrüßung** („Guten Morgen“, „Hallo“, „Guten Abend“) mit dem Status **„Bereit“** bzw. **„Offline“**. Eine Glocke gibt es nicht (E-75); Hinweise kommen als Karte, Toast oder Benachrichtigung.
2. **Gym-Chip** mit Ortssymbol und dem aktuellen Gym bzw. „Ohne Gym“. Antippen öffnet die **Gym-Auswahl** (`GymAuswahl`, Blatt „Gym wählen“):
   - „Gym suchen“, darunter „In der Nähe“, dein „Festes Gym“ bzw. die „Standorte von …“ deines Anbieters und deine „Favoriten“,
   - darunter **„Ohne Gym trainieren“** und **„Gym anlegen“**.
   - Läuft gerade die Standortbestimmung, zeigt der Chip einen dezenten Ladezustand; der Bildschirm bleibt bedienbar.
   - Hat Gymprint das Gym automatisch erkannt, erscheint einmalig der Toast **„Erkannt: Studio Mitte“** mit **„Ändern“**. Bei mehreren Treffern steht „Mehrere Gyms in der Nähe.“ mit „Auswählen“, ohne Treffer „Kein bekanntes Gym in der Nähe.“ mit „Gym hier anlegen“, aber nur, wenn du kein festes Gym eingetragen hast, und höchstens einmal je App-Start.
3. Der Link **„Statistik“** (3.2).
4. **Karte „Neuer Plan vorgeschlagen“** (nur wenn ein Vorschlag offen ist, und dann weit oben, weil sie eine Entscheidung verlangt): ein Satz aus der Begründung, die Zahl der Änderungen und Trainingstage, wie lange der Vorschlag noch gilt, und **„Ansehen“** (öffnet 5.6).
5. **„Volumen · Woche“:** das Volumen der laufenden Woche in großer Schrift, darunter Trainingszeit, Sätze und Einheiten, bei Ausdauer zusätzlich Zeit und Distanz (E-81).
6. **„Streak“** in Wochen („3 Wochen“, E-82) mit den Tagen dieser Woche als Balken: gefüllt heißt trainiert, sonst steht dort, ob ein Trainingstag geplant, verschoben oder ausgelassen ist. Darunter die Regel („Eine Woche zählt ab 3 Einheiten.“).
7. **Karte „Aktives Training“** (nur wenn eines läuft): Planname, „seit 23 Min.“ und **„Fortsetzen“**. Damit kannst du ein Training auch auf einem anderen Gerät weiterführen, sobald der letzte Stand übertragen ist.
8. **Hinweis zum anderen Gym**, wenn du regelmäßig in einem anderen Gym trainierst als dem, für das dein Programm geplant ist (5.5).
9. **Kontrahenten-Karte** (nur bei eingeschaltetem Kontrahenten-Modus):
   - oben die neueste Mitteilung, z. B. „Sam hat ein Training gestartet · Tag A Push“, mit Uhrzeit und **„Reagieren“** (öffnet das Reaktionsblatt, 11.14),
   - darunter deine Kontrahenten als Initialen-Kreise mit Zustand („gestartet“ in der letzten Stunde, „heute trainiert“, „pausiert“, „stumm“),
   - Antippen der Karte öffnet die Kontrahenten-Übersicht (11.1). Ohne Kontrahenten heißt sie **„Kontrahent hinzufügen“**.
10. **Schnellstart:** **„Heute fällig“**, **„Nächster Trainingstag“** oder **„Als Nächstes dran“** mit dem Trainingstag, Übungsanzahl, geschätzter Dauer und „letzte Gewichte vorgeladen“.
    - **„Workout starten“** startet das Training sofort (4.1).
    - Hat der Trainer heute eine kürzere Fassung angelegt, steht **„Kurze Fassung für heute · 30 Min.“** dabei (7.1).
    - **„Programm ansehen“** öffnet Mein Programm, ohne Programm führt **„Anderen Plan starten“** zur Planübersicht.
    - Vorgeschlagen wird immer der nächste fällige Trainingstag. Wer am Montag nicht konnte, bekommt am Dienstag den Montagstag.
    - Sind alle Trainingstage der Woche erledigt, steht dort **„Woche geschafft“**; ein Extra-Training zählt trotzdem.
11. **„Meine Pläne“:** wischbare Kartenreihe mit Startknopf; **„Alle anzeigen“** öffnet die Planübersicht (5.1).
12. **„Letzte Einheiten“:** die letzten Trainings. Antippen öffnet die Einheit, **„Verlauf“** die ganze Historie (3.3).

**Leerzustand** (`DashboardLeer`): Ohne Plan und Training steht dort „Willkommen, …“, die Karte **„Noch kein Plan. Das ändern wir.“** mit **„Ersten Plan erstellen“** und **„KI-Trainer schlägt einen Plan vor“** sowie der Satz „Kennzahlen, Streak und Statistik erscheinen nach deinem ersten Training.“

**Tablet und Desktop:** Auf dem Desktop kommt die Karte **„Ernährung heute“** hinzu (kcal übrig, Wasser, „Öffnen“). Kontrahenten erreichst du dort zusätzlich direkt über die Seitenleiste. Ansonsten ist nur die Anordnung anders (zwei bzw. drei Spalten).

### 3.2 Statistik

**Screen-IDs:** `Statistik` · Route `/statistics`

**Wozu:** Wie oft, wie lange und mit welchem Fortschritt du trainierst.

**So kommst du hin:** Link „Statistik“ im Dashboard; auf dem Desktop auch über die Seitenleiste (E-78).

**Was du siehst und tun kannst:**

- **„Zeitraum“** als Chip-Reihe: 4 W, 3 M, 6 M, 1 J, Gesamt. Alle Werte darunter beziehen sich auf den gewählten Zeitraum.
- **„Kennzahlen“** als Kacheln: Trainings, Trainingszeit, Ø Dauer, Volumen, Trainingstreue, Streak, Längste Streak und Bestleistungen. Jede Kachel zeigt die Veränderung zum vorherigen Zeitraum als Text („+12 %“, „gleich“, „kein Vergleich“).
- **Diagrammkarten**, eine pro Diagramm. Jede Karte hat eine Überschrift, die Kernaussage in einem Satz (z. B. „3,2 Trainings pro Woche, Ziel 3“), das Diagramm und **„Als Tabelle“**:

| Karte | Was sie zeigt | Bedienung |
|---|---|---|
| Häufigkeit | Trainings je Woche als Säulen, das Wochenziel als gestrichelte Linie; Wochen unter dem Ziel sind gedämpft | – |
| Trainingszeit | Zeit je Woche, aufgeteilt nach Kraft, Intervall und Ausdauer | Legende blendet einzelne Anteile ein und aus |
| Volumen | Volumen je Woche | „Darstellung“: „Gesamt“ oder „Nach Muskelgruppe“ |
| Muskelgruppen | Sätze je Muskelgruppe als Rangliste; „Vernachlässigt“ markiert Gruppen mit deutlich weniger Sätzen | – |
| Fortschritt | Verlauf einer Übung mit Punkten je Training; Bestleistungen hervorgehoben | Übung über „Übung suchen“ oder „Zuletzt trainiert“ wählen; „Kennzahl“ je nach Erfassungsart (bei Kraft z. B. bestes Gewicht oder geschätztes Maximum) |
| Kalender | Trainingstage als Quadrate in Abstufungen nach Trainingszeit | „Vorheriger Monat“, „Nächster Monat“; Antippen eines Tages zeigt das Training |
| Körperdaten | Körpergewicht und weitere Messwerte (nur mit Einwilligung in Gesundheitsangaben, 10.2) | – |
| Ernährung | Kalorien und Protein je Tag gegen dein Ziel | – |
| Bestleistungen | Liste aller aktuellen Bestwerte mit Datum | „Nach Muskelgruppe filtern“ |

- **Werte ablesen:** Antippen einer Säule oder eines Punkts zeigt den genauen Wert über dem Diagramm, nicht unter dem Finger. Pfeiltasten verschieben die Auswahl.
- **„Als Tabelle“** zeigt dieselben Daten als Tabelle, auch für Screenreader.
- **Leerzustand:** Ohne Training „Noch keine Statistik“ mit „Zu den Plänen“. Bei weniger als zwei Wochen Daten erklärt ein Hinweis, ab wann die Diagramme aussagekräftig sind, und listet die bisherigen Werte.

**Tablet und Desktop:** Der Kalender zeigt ab Tablet mehr Monate. Ansonsten nur mehr Spalten.

**Ohne Internet:** Oben steht „Offline · Stand vom …“ mit dem zuletzt geladenen Stand. Was noch nie geladen wurde (etwa ein Kalendermonat), ist als offline nicht geladen markiert. Fragen zur Statistik kannst du auch dem KI-Trainer stellen („Wie hat sich mein Bankdrücken entwickelt?“), wenn du online bist.

### 3.3 Trainingshistorie

**Screen-IDs:** `Historie`, `HistorieDetail` · Routen `/history`, `/history/:id`

**Wozu:** Alle abgeschlossenen Trainings nachschlagen und korrigieren.

**So kommst du hin:** „Verlauf“ unter „Letzte Einheiten“ im Dashboard oder Antippen einer Einheit dort.

**Was du siehst und tun kannst:**

- **Liste** nach Monaten gruppiert. Jeder Eintrag zeigt Datum, Planname, Dauer, Volumen bzw. Arbeitszeit und Satzanzahl. Am Ende **„Ältere Einheiten laden (… weitere)“**.
- **„Vorschau“** klappt je Übung alle Sätze als Zahlenreihe auf (z. B. „75 × 8 · 80 × 6 · 80 × 5“) mit bestem Set bzw. Volumen. **„Ganze Einheit ansehen“** öffnet die Detailansicht.
- **Detail** (`HistorieDetail`, Titel „Einheit“): Datum mit Start und Ende, Dauer, Volumen, Arbeitszeit, Distanz, Sätze, „Neue Bestleistungen“ und alle Übungen. Übersprungene, ersetzte („Statt …“) und hinzugefügte Übungen sind gekennzeichnet, Bewertung und Notiz stehen am Ende.
  - **Satz korrigieren:** Antippen eines Satzes öffnet ihn zur Korrektur, **„Satz hinzufügen“** ergänzt einen vergessenen. Korrekturen lösen keine Mitteilungen an Kontrahenten aus; Bestleistungen und Statistik rechnet Gymprint danach neu.
  - **„Ende korrigieren“**, wenn das Training zu spät beendet wurde, z. B. „Nach dem letzten Satz (18:42)“. Die Einheit zeigt danach „Ende nachträglich korrigiert“.
  - **„Fortschritt“** neben einer Übung öffnet ihren Verlauf.
  - **„Einheit löschen“** mit Bestätigung; Bestleistungen und Statistik werden danach neu berechnet.
- **Leerzustand:** „Noch keine Einheiten“ mit „Erstes Training starten“.

**Tablet und Desktop:** Liste links, Detail rechts („Wähle links eine Einheit, um alle Sätze zu sehen.“); Antippen wechselt nur das Detail.

---

## 4 Trainieren

### 4.1 Aktives Training

**Screen-IDs:** `Training`, `TrainingHinweis`, `TrainingRueckfrage`, `TrainingEinseitig`, `TrainingHalten`, `TrainingIntervall`, `TrainingAusdauer`, `TrainingUeberspringen`, `TrainingBeenden` · Route `/workout`

**Wozu:** Der wichtigste Bildschirm. Hier erfasst du jeden Satz, mit möglichst wenig Aufwand: Lief der Satz wie geplant, reicht ein Tippen oder ein Wort.

**So kommst du hin:** „Workout starten“ im Dashboard, der Startknopf einer Plankarte oder eines Trainingstags, „Freies Training“ ohne Plan, „Fortsetzen“ auf der Karte „Aktives Training“. Läuft schon ein Training, fragt die App „Es läuft schon ein Training“ mit **„Laufendes fortsetzen“** oder **„Verwerfen und neu starten“**.

Das Training läuft im **Vollbild ohne Navigation**. Der Bildschirm bleibt eingeschaltet, solange das Gerät es erlaubt. Die Zurück-Geste fragt „Training verlassen?“; das Training bleibt gespeichert und läuft weiter.

**Vor dem ersten Satz** (`TrainingHinweis`) prüft Gymprint die Übungen gegen das aktuelle Gym. Bei Bedarf erscheint oben ein Hinweis:

- **„2 Übungen sind in diesem Gym nicht möglich“** mit **„Ersatz ansehen“** und „Später“. Das Blatt „Nicht möglich in diesem Gym“ bietet je Übung einen Vorschlag an: **„Ersetzen“** oder **„Trotzdem behalten“**. Ersetzte Übungen tragen „nur heute ersetzt“; dein Plan bleibt unverändert.
- **„Ohne Gym: Ausführbarkeit nicht geprüft“** mit **„Gym wählen“** und **„Verstanden“**.
- Ist dein Programm für ein anderes Gym geplant, steht dort „Dein Programm ist für … geplant. Übungen, die hier fehlen, sind markiert.“

**Was du siehst und tun kannst:**

1. **Kopfzeile:** Planname, das aktuelle Gym, der Übertragungsstatus („Alles übertragen“, „Gesichert, wird übertragen“ oder „Offline gesichert“), die „Gesamtzeit“ und **„Beenden“**. Darunter der Fortschritt („12 von 20 Sätzen“). Ein kleines Mikrofonsymbol zeigt, ob die App zuhört.
2. **Übungen als Akkordeon:** Zugeklappte Übungen zeigen Name und „2 von 4 Sätzen“, erledigte ein Häkchen, übersprungene „Übersprungen“, ersetzte „nur heute ersetzt“, neue „hinzugefügt“. Die aktuelle Übung ist aufgeklappt; jede andere lässt sich jederzeit antippen. „Zur nächsten offenen Übung“ springt weiter.
3. **Geräteeinstellungen:** Unter dem Übungsnamen steht, was du an diesem Gerät in diesem Gym eingestellt hast (z. B. „Sitz 4 · Polster 2“), sonst **„Geräteeinstellungen hinzufügen“**. Antippen ändert sie; geänderte Werte tragen „geändert“ und werden beim Abschluss gespeichert. Sprachbefehl: „Sitzhöhe fünf“.
4. **Sätze:** Erledigte Sätze sind gedämpft mit „erledigt“, offene stehen darunter. Antippen eines erledigten Satzes öffnet „Satz 2 korrigieren“ mit **„Speichern“** und **„Satz löschen“**.
5. **Aktiver Satz** in großer Schrift (aus etwa 1,5 m lesbar), darüber klein das Ziel („Ziel 62,5 kg × 8–10“, ohne Plan „Kein Ziel im Plan“):
   - **Gewicht** mit großen Minus- und Plus-Flächen. Darunter steht der Gewichtsschritt des Geräts in diesem Gym („2,5-kg-Schritte · Latzug“).
   - **Wiederholungen** mit Minus und Plus.
   - **Schnellchips** „−2 Wdh.“, „−1 Wdh.“, „+1 Wdh.“ für typische Abweichungen.
   - Antippen einer Zahl öffnet die Zifferntastatur.
   - **Satzart:** „Satzart: Normal. Tippen ändert sie.“ wechselt zwischen Normal, Aufwärmen, Drop-Satz und Bis Versagen. Aufwärmsätze zählen nicht als Zielsatz.
   - Falls in den Einstellungen eingeschaltet: **„Anstrengung (RPE)“** mit einem Tippen auf der Skala und **„Notiz zum Satz“**.
   - **„Erfassungsart ändern“** wechselt etwa von Wiederholungen zu Halten auf Zeit; die Wahl gilt ab sofort und wird als deine Übungseinstellung gespeichert.
6. **„Satz abschließen“** (breite Schaltfläche unten): speichert den Satz mit den angezeigten Werten und startet die Pause (4.2).
7. **Mikrofonfläche** rechts daneben: Mit „Zuhören im Training“ (10.1) hört die App bei geöffneter App von selbst zu und zeigt **„hört zu“**; erkannter Text erscheint darüber groß. Antippen schaltet auf **„pausiert“**. Ist „Zuhören im Training“ aus, heißt die Fläche **„Sprechen“**: antippen, sprechen, **„Fertig“**. Gespräche und Geräusche, die kein Befehl sind, verwirft die App still auf dem Gerät. Ohne Internet steht darunter **„Nur Grundbefehle“**. Fehlt das Sprachmodell, steht dort „kein Modell“ und der Hinweis, es unter „Einstellungen“ zu laden.
8. **Fragezeichen** neben dem Mikrofon: öffnet die Übersicht der Sprachbefehle (Anhang A).
9. **Bestätigungsband:** Nach jeder Erfassung, ob getippt oder gesprochen, zeigt ein breites Band einige Sekunden das Ergebnis („Satz 3 · 62,5 kg × 9“) mit **„Rückgängig“**. Die Dauer stellst du in den Einstellungen ein.
10. **Rückfrage per Sprache** (`TrainingRueckfrage`): Klingt ein gesprochener Wert unplausibel oder ist der Befehl unsicher, fragt das Band nach („80 kg?“, „Satz abschließen?“) und zeigt **„Ja“** und **„Nein“** als große Flächen. „Nicht verstanden“ heißt: nichts wurde erfasst.
11. **Übung wechseln:** Sind alle Sätze erledigt, klappt die Übung zu und die nächste auf; eine kurze Vibration bestätigt.
12. **Übung überspringen** (`TrainingUeberspringen`, „Überspringen“ an der Übung): Das Blatt „Übung überspringen“ fragt „Warum überspringst du …?“: **„Gerät belegt“**, **„Gerät defekt“**, **„Nicht vorhanden“**, **„Schmerzen“**, **„Keine Zeit“**, **„Keine Lust“**, **„Einfach überspringen“**, dazu eine freiwillige Notiz. „Gerät defekt“ und „Nicht vorhanden“ werden als Meldung zum Gerät gespeichert (9.5), auch offline. **„Doch trainieren“** nimmt das Überspringen zurück.
13. **Übung ersetzen** („Ersetzen“): Ersatz nur für heute, mit Vorschlägen („gleiches Bewegungsmuster“, „gleiche Muskelgruppe“) und „Andere Übung suchen“.
14. **„Übung hinzufügen“** nimmt spontan weitere Übungen ins heutige Training auf, **„Satz hinzufügen“** einen weiteren Satz.
15. **Frage an den Trainer:** Sagst du im Training eine Frage („Ist das Gewicht zu schwer?“), fragt das Band „Frage an den Trainer senden?“. Die Antwort erscheint als Karte „Antwort des Trainers“ mit „Im Chat öffnen“ (nur online).

**Eingabe je Erfassungsart:** Der Aufbau bleibt gleich, nur der aktive Satz sieht anders aus.

| Erfassungsart | So erfasst du |
|---|---|
| Wiederholungen und Gewicht | Gewicht und Wiederholungen sind vorbelegt; „Satz abschließen“ |
| Körpergewicht | Nur Wiederholungen; „+ Zusatzgewicht“ klappt das Gewichtsfeld auf |
| Unterstützung (z. B. unterstützte Klimmzüge) | Wiederholungen und „Unterstützung“ |
| Einseitig (`TrainingEinseitig`) | Zwei Blöcke „Links“ und „Rechts“, die aktive Seite trägt „jetzt“. **„Seite abschließen“** wechselt zur anderen Seite; der Satz ist fertig, wenn beide erfasst sind |
| Halten auf Zeit (`TrainingHalten`) | Zielzeit groß, „Zeitmessung“ als „Countdown“ oder „Stoppuhr“, darunter **„Start“**. Während des Haltens läuft die Zeit groß mit, die Fläche wird zu **„Stopp“**. „Ohne Timer erfassen“ trägt die Zeit von Hand ein |
| Intervall (`TrainingIntervall`) | Phase groß („Arbeit“ oder „Pause“, zusätzlich durch deutlichen Flächenwechsel), Restzeit der Phase, „Runde 3 von 8“, „Als Nächstes: Pause 0:30“, „Intensität Arbeit“ und „Intensität Pause“, unten „Pause“/„Weiter“ und „Satz beenden“. Jeder Phasenwechsel wird mit Ton, Vibration und optional Ansage angekündigt; Runden zählt die App selbst. Ein vorzeitiges Ende speichert die absolvierten Runden |
| Ausdauer (`TrainingAusdauer`) | Laufende Dauer groß, darunter Distanz und Intensität (Stufe, km/h oder Watt), Steigung, Kalorien und Herzfrequenz vom Geräte-Display, „Satz beenden“ |
| Gewicht und Strecke | Gewicht wählen, Strecke oder Zeit erfassen |
| Supersatz oder Zirkel | Eine schmale Leiste über dem Satz zeigt die „Übungen der Gruppe“ mit Fortschritt („Supersatz · Runde 2 von 3“); nach jedem Satz springt die Anzeige zur nächsten Übung der Gruppe |
| AMRAP | „So viele Runden wie möglich in 12:00“: „Start“, je Runde „Runde fertig“; bei „Zeit vorbei“ trägst du die Wiederholungen der angefangenen Runde ein und tippst „Ergebnis speichern“ |
| EMOM | „Jede Minute eine Aufgabe“: je Minute „Minute geschafft“, dann Pause bis zur nächsten Minute; „Vorzeitig beenden“ jederzeit |

**Auf zwei Geräten:** Läuft das Training auf einem anderen Gerät, zeigt dieses „Läuft auf einem anderen Gerät“ mit dem zuletzt übertragenen Stand und **„Hier fortsetzen“**. Kamen Sätze gleichzeitig von zwei Geräten, markiert die App sie mit „Doppelt?“; „Beide behalten“ oder den doppelten löschen.

**Kontrahenten-Modus** (nur wenn eingeschaltet):

- Beim Start erscheint einmal der Toast **„Deine Kontrahenten wissen Bescheid“** (offline: „Dein Trainingsstart wird deinen Kontrahenten nachgemeldet“).
- Reaktionen deiner Kontrahenten erscheinen als kurzer, lautloser Toast am oberen Rand und blockieren nichts. Du findest sie danach im Verlauf (11.1).
- Bei einer neuen Bestleistung zeigt das Bestätigungsband zusätzlich „Wird deinen Kontrahenten mitgeteilt“. Machst du den Satz rückgängig, bevor die Mitteilung verschickt ist, entfällt sie.

**Beenden** (`TrainingBeenden`): „Beenden“ oben rechts öffnet das Blatt **„Training beenden?“** mit Zeit, Sätzen und Volumen, „Aktiv … · Pause …“ und gegebenenfalls „Noch offen: 2 Übungen mit 6 Sätzen.“:

- **„Training speichern“** legt die Einheit in der Historie ab und öffnet das Ergebnis (4.3).
- **„Weitertrainieren“** schließt das Blatt.
- **„Training abbrechen“** fragt „Training abbrechen?“ mit der Zahl der erfassten Sätze. Erst **„Abbrechen und verwerfen“** verwirft das Training, „Zurück zum Training“ kehrt zurück.
- Der Sprachbefehl „Training beenden“ fragt zur Sicherheit nach.
- Gab es über 30 Minuten keine Eingabe, schlägt das Blatt das Ende nach der letzten Eingabe vor (**„Ende nach der letzten Eingabe setzen“**). Nachträglich geht das in der Historie (3.3).

**Querformat auf dem Smartphone:** Links das Akkordeon, rechts Satzwerte, „Satz abschließen“ und Mikrofon.

**Tablet und Desktop:** Drei Bereiche nebeneinander: links die „Übungen“ als Navigation, in der Mitte der aktive Satz, rechts „Verlauf und Ausführung“ mit „Dieses Training“, „Letztes Mal“ und der „Ausführung“. Auf dem Desktop steuerst du Plus und Minus, „Satz abschließen“ und „Pause überspringen“ mit der Tastatur (Anhang C).

**Ohne Internet:** Das Training funktioniert vollständig. Jeder Satz wird sofort auf dem Gerät gesichert, die Kopfzeile zeigt „Offline gesichert“. Du kannst die App sogar schließen; beim nächsten Öffnen wird übertragen. Sprachbefehle funktionieren mit den Grundbefehlen weiter.

**Spracherkennung:** Sie läuft auf dem Gerät mit einem kleinen Sprachmodell. Beim ersten Einschalten fragt die App „Sprachmodell laden?“, zeigt die Größe und lädt auf Wunsch nur im WLAN (10.1). Aufnahmen verlassen das Gerät nicht und werden nicht gespeichert. Liegt die App im Hintergrund oder ist der Bildschirm gesperrt, hört sie nicht zu. Ist ein Gerät zu schwach, steht „zu langsam“; alles bleibt per Tippen bedienbar. Online wertet der Server unsichere Befehle zusätzlich mit dem Sprachmodell aus (nur der erkannte Text, kein Ton); antwortet er nicht schnell genug, gelten die Grundbefehle.

### 4.2 Training: Pause

**Screen-IDs:** `Pause`, `PauseBenachrichtigung` · Route `/workout`

**Wozu:** Die Pause zwischen zwei Sätzen, mit Blick auf den nächsten Satz.

**So kommst du hin:** Automatisch nach „Satz abschließen“.

**Was du siehst und tun kannst:**

- Oben bleibt die Kopfzeile des Trainings mit Gesamtzeit und „Beenden“.
- **„Nächster Satz“** in einer Karte, z. B. „Satz 4 · 62,5 kg × 8–10“. So kannst du in der Pause schon das Gewicht stecken.
- **Countdown** in sehr großer Schrift mit Fortschrittsring („1:12 von 2:00“).
- **„Überspringen“** beendet die Pause sofort, **„+30 s“** verlängert sie. Sprachbefehle: „Pause überspringen“, „Dreißig Sekunden mehr“.
- **Auf- und zuschieben:** Die Pause fährt nach dem Satz von unten aus. Wische sie nach unten, dann bleibt nur eine schmale Leiste mit der Restzeit stehen und du siehst wieder deine Übungen. Wische die Leiste nach oben oder tippe darauf, um die Pause wieder zu öffnen. Jede neue Pause beginnt offen.
- Das **Bestätigungsband** des gerade erfassten Satzes mit „Rückgängig“ steht darunter.
- Die Mikrofonfläche bleibt aktiv.
- Zum Pausenende vibriert das Gerät (wenn Vibration eingeschaltet ist), auf Wunsch ertönt ein Ton und eine Ansage („Noch 10 Sekunden“, „Los geht's“, nächster Satz; 10.1).

**Sperrbildschirm und Benachrichtigung** (`PauseBenachrichtigung`): Beim ersten Mal fragt die App „Pause auch auf dem Sperrbildschirm anzeigen?“ mit **„Benachrichtigungen erlauben“** oder **„Nicht jetzt“**. Danach zeigt während der Pause eine Benachrichtigung „Pause bis 18:42“, den nächsten Satz mit Werten („Nächster Satz: Latzug · Satz 4 · 62,5 kg × 8“) und die Aktion **„Satz abschließen“**. Wo das Gerät es unterstützt, schließt du den nächsten Satz direkt dort ab, ohne die App zu öffnen („Satz 4 erfasst · …“). Das ist die einzige Erfassung außerhalb der App. Sind alle Sätze erfasst, erinnert sie daran, das Training in der App zu speichern.

### 4.3 Ergebnis nach dem Training

**Screen-IDs:** `Ergebnis` · Route `/result/:id`

**Wozu:** Zeigt nach dem Speichern, was du geleistet hast, und sammelt die letzten Rückmeldungen.

**So kommst du hin:** Automatisch nach „Training speichern“ (Toast „Training gespeichert“).

**Was du siehst und tun kannst:**

- **Kopf:** „Tag B Pull · gespeichert“ und die „Gesamtdauer“ groß, darunter aktive Zeit und Pausen.
- **Kacheln:** Sätze, Volumen (bei Intervall und Ausdauer Arbeitszeit und Distanz) und **„Plan erfüllt“** in Prozent mit Balken (ohne Plan „ohne Plan“). Darunter „Übersprungen: …“ und „Ersetzt: …“.
- **„Trainierte Muskeln“:** eine Figur von vorn und hinten, auf der die Muskeln, die du trainiert hast, farbig gefüllt sind: hauptsächlich trainierte kräftig, mitbeteiligte schwächer. Daneben (auf dem Smartphone darunter) stehen dieselben Muskeln als Liste mit der Zahl der Sätze. Grundlage sind die Muskelgruppen jeder Übung, bei der du mindestens einen Arbeitssatz erfasst hast.
- **„Neue Bestleistung“:** je Bestwert eine hervorgehobene Karte mit Übung, Art (z. B. „Schwerstes Gewicht“, „Längste Haltezeit“) und Wert.
- **„Im Vergleich zum letzten Mal“:** je Übung eine Zeile mit Pfeil und Text („besser“, „gleich“, „schlechter“ mit dem Unterschied), verglichen mit dem letzten Mal an diesem Plan. Beim ersten Mal steht dort, dass der Vergleich beim nächsten Mal kommt.
- **„Übungen“:** je Übung Sätze, Volumen, bestes Set, bei AMRAP und EMOM „Runden je Zeitfenster“.
- **„Wie war das Training?“** (freiwillig): fünf große Flächen von „Sehr schwer“ bis „Sehr gut“ und eine Notiz („Wie lief es? (optional)“).
- **„Stimmt das noch?“** (höchstens eine Karte, nur manchmal, E-74): „Hilf allen in diesem Gym mit einem Tippen.“ fragt nach einem Gerät, dessen Angaben lange nicht bestätigt wurden oder das gemeldet ist. Die Antworten passen zum Zustand: bei einem Gerät „zuletzt als in Betrieb bekannt“ **„Ja“**, **„Defekt“**, **„Nicht mehr da“**; bei einem „als defekt gemeldet“en Gerät **„Ja, noch defekt“**, **„Läuft wieder“**, **„Nicht mehr da“**. **„Überspringen“** schließt die Karte. Hast du eine Übung wegen eines defekten oder fehlenden Geräts übersprungen und passen mehrere Geräte, fragt die Karte „Welches Gerät war defekt?“ bzw. „Welches Gerät fehlte?“. Die Frage lässt sich in den Einstellungen abschalten („Gym-Fragen nach dem Training“).
- **„Auch im Plan übernehmen?“** (nur wenn du im Training Zielwerte geändert hast): **„Ja“** schreibt die neuen Werte in den Plan, **„Nur für mich merken“** speichert sie nur als deine Übungseinstellung für das nächste Mal.
- **„Fertig“** unten führt zurück zum Dashboard.

**Gespeichert wird immer:** Alles, was du an einer Übung eingestellt hast (Erfassungsart, Intervalllängen, Runden, Zielzeit, Pause, Geräteeinstellungen), verwendet Gymprint beim nächsten Training automatisch wieder.

**Ohne Internet:** Kennzahlen und Bestleistungen rechnet das Gerät selbst („Im Gerät berechnet; der Server prüft beim Abgleich nach.“).

**Tablet und Desktop:** Zweispaltig, die Bedienung bleibt gleich.

---

## 5 Pläne und Programm

**Begriffe:** Ein **Plan** ist eine Liste von Übungen mit Sätzen, die du an einem Tag trainierst. Ein **Programm** ist ein Wochenaufbau aus mehreren Trainingstagen (z. B. Tag A Push, Tag B Pull, Tag C Beine), den der KI-Trainer für dich erstellt und mit deiner Zustimmung weiterentwickelt. Die Trainingstage eines Programms erscheinen als Pläne mit der Kennzeichnung „KI Plan“.

### 5.1 Planübersicht

**Screen-IDs:** `Plaene`, `PlanMenue` · Route `/plans`

**Wozu:** Alle deine Pläne finden, starten und verwalten.

**So kommst du hin:** „Pläne“ in der Navigation, „Alle anzeigen“ unter „Meine Pläne“ im Dashboard.

**Was du siehst und tun kannst:**

- **Titel** mit der Zahl der Pläne („4 Pläne“).
- **Suchfeld „Plan suchen“** filtert nach Namen; „Suche zurücksetzen“, wenn nichts passt.
- **Plankarten** untereinander: Name, Tags als Chips, Übungsanzahl und geschätzte Dauer („ca. 45 Min“), die Herkunft („KI Plan“, „KI-Programm“, „Geteilt“, „Importiert“) und beim fälligen Trainingstag „Heute fällig“.
- **Startknopf** rechts auf jeder Karte startet das Training (4.1).
- **Menü der Karte** (`PlanMenue`, „Aktionen für …“) öffnet ein Blatt mit:
  - **„Bearbeiten“** (5.2),
  - **„Duplizieren“**: legt eine Kopie „… (Kopie)“ an,
  - **„Teilen“**: öffnet „Plan teilen“ mit „Gültig“ (z. B. „30 Tage“ oder „Unbegrenzt“) und einem freiwilligen „Hinweis“ für die Vorschau. **„Link erstellen“** zeigt den Link genau einmal mit **„Teilen …“** und **„Link kopieren“**. Unter „Deine Links für diesen Plan“ stehen alle Links mit Zustand („Wartet auf Abgleich“, „Aktiv“, „Abgelaufen“, „Widerrufen“); **„Widerrufen“** sperrt einen Link sofort. Wer den Link angemeldet öffnet, sieht eine Vorschau (5.4) und kann eine Kopie übernehmen. Offline erzeugte Links funktionieren für andere, sobald dein Gerät abgeglichen hat.
  - **„Als Datei exportieren“**: speichert den Plan als Datei,
  - **„Löschen“** mit Bestätigung „Plan löschen?“. Abgeschlossene Trainings bleiben in der Historie.
- **„Neuer Plan“** (schwebende Schaltfläche) öffnet einen leeren Plan (5.2).
- **„Importieren“** in der Kopfzeile: eine Gymprint- oder LOCALlift-Plandatei auswählen. Auf dem Smartphone kannst du eine Plandatei auch aus einer anderen App über „Teilen“ direkt an Gymprint schicken. Das Blatt „Plan importieren“ zeigt vorher, welche Übungen vorhandenen zugeordnet und welche als eigene Übungen angelegt werden. Ungültige Dateien lehnt die App mit einem Grund ab, z. B. „Die Datei ist keine Plandatei von Gymprint oder LOCALlift.“
- **Leerzustand:** „Noch keine Pläne“ mit „Ersten Plan erstellen“.

**Tablet und Desktop:** Liste links, rechts das Plandetail mit allen Übungen, Sätzen und denselben Aktionen.

### 5.2 Plan anlegen und bearbeiten

**Screen-IDs:** `PlanBearbeiten`, `UebungAuswahl` · Routen `/plans/new`, `/plans/:id`

**Wozu:** Einen eigenen Plan zusammenstellen oder einen vorhandenen ändern.

**So kommst du hin:** „Neuer Plan“ oder „Bearbeiten“ in der Planübersicht.

**Was du siehst und tun kannst:**

- **„Schritt 1 · Plan-Info“:**
  - **Name** (Pflicht, z. B. „Ganzkörper kurz“),
  - **Beschreibung** (freiwillig),
  - **Tags** zum Antippen: Kraft, Hypertrophie, Ausdauer, Mobilität, Ganzkörper, Oberkörper, Unterkörper, Push, Pull, Beine.
  - **„Weiter zu den Übungen“**.
- **„Schritt 2 · Übungen“:** Bleibt gesperrt („Gib zuerst einen Namen ein. Danach kannst du Übungen hinzufügen.“), bis ein Name eingetragen ist. Danach:
  - Jede Übung steht als Zeile mit **Ziehgriff** links, Name und Kurzinfo der Sätze (z. B. „3 × 12“, „3 × 0:45“, „8 Runden · 0:20“, „1:30 Pause“, „je Seite“).
  - **Reihenfolge ändern:** am Ziehgriff ziehen, auf dem Desktop mit Pfeil hoch und runter (auch Alt+Pfeil).
  - **Antippen** („einstellen“) öffnet den Übungs-Konfigurator (5.3).
  - **Entfernen** über das Menü der Zeile, kurz mit „Rückgängig“.
  - **Gruppen:** **„Auswählen“**, mehrere Übungen markieren, **„Gruppieren“**. Das Blatt „Gruppe“ bietet **Supersatz** („Zwei oder mehr Übungen im Wechsel, Pause erst nach der Runde.“), **Zirkel**, **AMRAP** („So viele Runden wie möglich in fester Zeit.“) und **EMOM** („Jede Minute eine Aufgabe, der Rest der Minute ist Pause.“). Eine Gruppe steht als Block („Supersatz · 3 Runden“) mit **„Gruppe einstellen“** (Art, Runden bzw. Zeitfenster und Dauer, „Pause nach der Gruppe“, „Zielwerte einstellen“, „Gruppe speichern“) und „Gruppe auflösen“.
  - **„Übung hinzufügen“** öffnet die **Übungsauswahl** (`UebungAuswahl`) als Blatt über die volle Höhe: Suchfeld „Übung suchen“, Filter-Chips nach Muskelgruppe und Equipment sowie **„In meinem Gym ausführbar“**, darunter die Treffer. Du kannst mehrere Übungen nacheinander antippen; Übungen im Plan sind mit „im Plan“ markiert, ein Zähler zeigt „3 Übungen ausgewählt“, **„3 hinzufügen“** übernimmt sie. Ein Plan hat höchstens 50 Übungen.
- Unten **„Geschätzte Dauer: ca. 45 Min“** und **„Plan speichern“**; kurz erscheint „Plan gespeichert.“ Jede Änderung wird zusätzlich sofort auf dem Gerät gesichert und übertragen, sobald eine Verbindung besteht. **„Training starten“** startet den Plan direkt.

Haben zwei Geräte gleichzeitig denselben Plan geändert, führt Gymprint die Änderungen zusammen; nur wenn dieselbe Stelle verschieden geändert wurde, zeigt die Statuszeile einen Konflikt mit beiden Fassungen (1.4).

**Tablet und Desktop:** Die Übungsauswahl steht dauerhaft rechts neben der Übungsliste. Übungen wandern per Antippen in den Plan; ein Blatt öffnet sich nicht.

### 5.3 Übungs-Konfigurator

**Screen-IDs:** `Konfigurator`, `Erfassungsart` · Routen `/plans/:id/exercise/:planExerciseId`, `/plans/:id/group/:groupId` (Gruppe)

**Wozu:** Festlegen, wie eine Übung in einem Plan trainiert wird: Erfassungsart, Sätze, Werte und Pausen.

**So kommst du hin:** Antippen einer Übung in „Plan bearbeiten“ (Titel „Übung einstellen“).

**Was du siehst und tun kannst:**

- **Kopf:** Übungsname, „Muskelgruppen und Equipment“ als Chips.
- **„Erfassungsart:“** (erste Zeile, z. B. „Wiederholungen und Gewicht“): Antippen öffnet das Blatt **„Erfassungsart“** (`Erfassungsart`) mit den Arten, die für diese Übung erlaubt sind, je mit einem Satz Erklärung, dazu **„Einseitig“** („Links und rechts getrennt, die Seite wechselt automatisch.“) und **„Als meine Übungseinstellung merken“** (gilt dann auch in anderen Plänen). Die Satzkarten darunter passen sich der gewählten Art an:
  - bei Wiederholungen **Gewicht** (bei Körpergewicht „Zusatzgewicht“, bei Maschinen mit Gegengewicht „Unterstützung“), **Wiederholungen** und **Pause**,
  - bei Halten auf Zeit die **Zielzeit**,
  - bei Intervall **Arbeitszeit**, **Pausenzeit** und **Runden**, optional **Intensität** („Intensität in“ Stufe, Watt oder km/h, auch „Intensität in der Pause“), dazu **„Vorlagen“** als Chips („20/10 × 8“, „40/20 × 10“, „1 Min an / 1 Min aus × 10“),
  - bei Ausdauer das **„Ziel“** als Dauer, Distanz oder beides, optional Intensität,
  - bei einseitigen Übungen die Werte je **Seite** (Links, Rechts).
- **„Letztes Training“:** zuletzt verwendetes Gewicht, „Bestes Set: …“ und ein Trend in Worten (steigend, gleich, fallend), aus deiner eigenen Historie.
- **„Sätze“:** je Satz große Werte mit Plus und Minus. Antippen eines Werts öffnet die Zifferntastatur. Über die Aktionen eines Satzes: „Satz 2 kopieren“ oder „Satz 2 entfernen“. Höchstens 30 Sätze je Übung.
- **„Satz hinzufügen“** kopiert die Werte des letzten Satzes.
- **„Meine Einstellungen“:** deine gespeicherten Einstellungen für diese Übung, auch die Geräteeinstellungen je Gym (z. B. „Sitz 4 · Polster 2“). Sie gelten für alle Pläne mit dieser Übung. **„Zurücksetzen“** löscht sie.
- **„Ausführung“** zeigt die Übungsbeschreibung.
- Unten die „Geschätzte Plandauer“ und **„Konfiguration speichern“**.

**Tablet und Desktop:** Die Sätze stehen als **Tabelle mit direkt änderbaren Zellen**; „Letztes Training und Ausführung“ stehen in einer Seitenspalte.

### 5.4 Geteilter Plan

**Screen-IDs:** `GeteilterPlan` · Route `/share/:token`

**Wozu:** Einen Plan ansehen und übernehmen, den dir jemand per Link geschickt hat.

**So kommst du hin:** Über einen Teilen-Link.

**Was du siehst und tun kannst:**

- „Geteilter Plan“, Name, Beschreibung, Tags, Übungsanzahl und Dauer, gegebenenfalls der „Hinweis der teilenden Person“.
- Alle „Übungen“ mit Erfassungsart, Sätzen, Wiederholungen bzw. Zeiten und Pausen; eigene Übungen der teilenden Person tragen „eigene Übung“.
- Den Namen der teilenden Person siehst du nicht; Mitglieder sehen sich in Gymprint grundsätzlich nicht.
- **„Plan übernehmen“** legt eine eigene, unabhängige Kopie bei dir an. Eigene Übungen des Plans werden mitkopiert. Änderungen an deiner Kopie wirken nicht auf das Original und umgekehrt.
- **Ohne Anmeldung:** „Ein Trainingsplan wurde mit dir geteilt“ und **„Anmelden, um den Plan zu übernehmen“**; danach geht es zurück zur Vorschau.
- **Ungültiger Link:** „Dieser Link ist nicht gültig“ (abgelaufen, widerrufen oder falsch) mit „Zu meinen Plänen“.

**Ohne Internet:** „Keine Verbindung. Geteilte Pläne lassen sich nur mit Verbindung öffnen und übernehmen.“

### 5.5 Mein Programm

**Screen-IDs:** `Programm` · Routen `/program`, `/program/history` (Versionsverlauf, ohne eigenen Entwurf, 5.5a)

**Wozu:** Dein persönliches Programm vom KI-Trainer: Wochenplan, Trainingstage und wie es weiterentwickelt wird.

**So kommst du hin:** „Programm ansehen“ im Dashboard, über Pläne oder nach dem Erstgespräch über „Zum Programm“.

**Was du siehst und tun kannst:**

- **Kopf:** „Mein Programm“, Programmname, „Version 3 · gültig seit 12.11.2026“. Darunter die **Erklärung** des Trainers, zugeklappt; **„Mehr lesen“** zeigt sie ganz. Rechts **„Verlauf“** und **„Neues Gespräch“**.
- **„Diese Woche“** Montag bis Sonntag mit „2 von 3 Einheiten“. Der Zustand steht als Form und Text, nicht nur als Farbe („Häkchen: erledigt · Pfeil: verschoben · Rahmen: heute. Gedrückt halten zum Verschieben.“): erledigt, geplant, verschoben, ausgelassen und „Training außerhalb des Plans“.
- **Tag verschieben:** Einen Tag gedrückt halten und auf einen anderen ziehen oder **„Verschieben“** am Trainingstag. Das Blatt „… verschieben“ zeigt „Neuer Tag“ und „Gilt für“ **„Nur diese Woche“** oder **„Dauerhaft“** (dauerhafte Änderungen stehen im Verlauf deines Programms). Liegt dort schon ein Tag, steht „Tauscht mit …“. Im selben Blatt: **„Diese Woche auslassen“**, „Auslassen zurücknehmen“ und „Zurück auf den geplanten Tag“.
  - Verschieben ist nie Pflicht: Das Dashboard schlägt immer den nächsten fälligen Tag vor. Es zählt, ob die geplante Zahl Trainings in der Woche erreicht wird.
- **Trainingstage** als Karten mit Wochentag (oder „ohne festen Tag“), Übungsanzahl, Dauer und **„Starten“**. Der nächste fällige Tag ist als „Heute fällig“ bzw. „Als Nächstes“ hervorgehoben.
- **Karte „Aktualisierung“:**
  - Schalter **„Automatisch nach Leistung“** (zu Beginn aus): Ist er an, prüft der Trainer jede Nacht deine Trainingsdaten und schlägt nur dann etwas vor, wenn sie es nahelegen (etwa „Stagnation bei mehreren Übungen“, „Zielwerte deutlich übertroffen“, „Übungen oft übersprungen“, „Weniger Einheiten als geplant“). Einen festen Abstand gibt es nicht, und solange ein Vorschlag offen ist, kommt kein weiterer. Ist der Schalter aus, kommen auch keine Vorschläge nach Profil-, Gym- oder Geräteänderungen.
  - darunter der **„Letzter Anlass“** mit Datum bzw. „Keine Veränderung nötig“,
  - **„Jetzt aktualisieren“** fordert sofort einen Vorschlag an, mit dem Zusatz „noch 7 von 10 heute“. Ist die Grenze erreicht, erklärt die Karte, ab wann es wieder geht; fehlgeschlagene Anfragen zählen nicht. Offline ist die Schaltfläche gesperrt und erklärt warum.
  - Mit eingeschaltetem Schalter entsteht ein Vorschlag außerdem, wenn sich Ziel, Trainingstage, Einschränkungen oder dein festes Gym ändern oder du ein Gerät als defekt meldest, das im Programm vorkommt.
- **Noch kein Programm:** „Noch kein Programm“ mit **„Programm erstellen lassen“**. Das Blatt fragt nach dem „Gym des Programms“ (festes Gym, Standort deines Anbieters, Homegym oder „Ohne Gym“ mit verbreiteten Geräten); **„Erstellen lassen“** startet den Trainer im Hintergrund („Wird erstellt … Das dauert meist unter zwei Minuten.“). Wenn der Vorschlag fertig ist, kommt ein Hinweis bzw. die Benachrichtigung „Neuer Planvorschlag“.
- **„Neues Gespräch“** führt das Erstgespräch erneut (2.4), etwa bei einem neuen Ziel.
- **Anderes Gym:** Trainierst du zuletzt meist in einem anderen Gym, fragt eine Karte „Neues Stamm-Gym?“ mit **„Festes Gym wechseln“** (der Trainer erstellt dann einen passenden Vorschlag) oder „Nicht jetzt“.

**Tablet und Desktop:** Trainingstage links, Erklärung und Aktualisierung rechts.

#### 5.5a Versionsverlauf

**Wozu:** Alle Versionen deines Programms nachvollziehen und bei Bedarf zu einer früheren zurückkehren.

**So kommst du hin:** „Verlauf“ in Mein Programm (Titel „Versionsverlauf“).

**Was du siehst und tun kannst:**

- **„Versionen“** mit Nummer, Zeitraum („seit 12.11.2026“), „Aktiv“ bei der geltenden, Herkunft („Trainer“, „Manuell“, „Rückkehr zu Version 2“) und Anlass (z. B. „Erstes Programm“, „Nach Leistung“, „Profil geändert“, „Dein Wunsch“).
- Je Version die Erklärung, die „Änderungen“ (übernommen oder behalten) und die „Trainingstage zu Beginn“.
- **„Zu dieser Version zurückkehren“** fragt „Zu Version 2 zurückkehren?“ mit der Zahl der Übungen, die sich ändern, und wie viele deiner eigenen Änderungen erhalten bleiben. Was nicht mehr passt, steht danach im Verlauf („Nicht mehr passend: …“). Ein laufendes Training bleibt, wie es ist.

**Ohne Internet:** Ansehen geht, Zurückkehren nur online.

### 5.6 Planvorschlag prüfen

**Screen-IDs:** `Planvorschlag`, `PlanAblehnen` · Route `/program/proposal`

**Wozu:** Entscheiden, ob du die Änderungen des Trainers übernimmst, ganz, teilweise oder gar nicht. **Ohne deine Zustimmung ändert sich nichts.**

**So kommst du hin:** „Ansehen“ auf der Karte „Neuer Plan vorgeschlagen“ im Dashboard oder in Mein Programm, über die Vorschlagskarte im KI-Chat oder über die Benachrichtigung „Neuer Planvorschlag“.

**Was du siehst und tun kannst:**

1. **Kopfzeile** „Planvorschlag“ mit der Art und der Gültigkeit („Noch 12 Tage gültig“; Standard 14 Tage):
   - **„Intensität angepasst“**: gleiche Übungen, nur mehr oder weniger Belastung,
   - **„Programm überarbeitet“**: auch ausgetauschte Übungen,
   - **„Neues Programm“**: der erste Vorschlag nach dem Erstgespräch („3 Trainingstage · 18 Übungen“).
2. **Zusammenfassung** in zwei bis vier Sätzen, darunter die Zähler (z. B. „2 ersetzt · 1 angepasst · 9 unverändert“). **„Ganze Erklärung“** öffnet die „Erklärung des Trainers“ in einem Blatt.
3. **„Trainingstage“** als Reiter (Tag A, Tag B, Tag C) mit der Zahl der Änderungen je Tag.
4. **Änderungskarten** des gewählten Tags, geänderte oben:
   - Art: **„Ersetzt“**, **„Angepasst: erhöht“** bzw. **„Angepasst: reduziert“**, **„Entfernt“**, **„Neuer Trainingstag“**,
   - **„Bisher“** (gedämpft, durchgestrichen) und **„Neu“** (hervorgehoben), jeweils mit Sätzen, Wiederholungen und Gewicht,
   - **Grund** als Chip: „Stagnation“, „Gerät nicht verfügbar“, „Neue Einschränkung“, „Passt zum Ziel“, „Abwechslung“, „Oft übersprungen“, „Dein Wunsch“, „Neues Programm“,
   - **Erklärung** mit konkreten Zahlen („Seit drei Wochen 55 kg × 10 ohne Steigerung …“),
   - **„Übernehmen“** (vorausgewählt) oder **„Behalten“** (die bisherige Übung bleibt). Würde eine Auswahl eine Übung doppelt an einen Tag stellen oder einen Tag leeren, sagt die Karte das.
   - Unveränderte Übungen sind zugeklappt: **„9 unverändert anzeigen“**.
5. **Entscheidungsleiste** unten:
   - **„Annehmen“** übernimmt alle Änderungen mit „Übernehmen“. Hast du einzelne auf „Behalten“ gesetzt, heißt die Schaltfläche „2 von 3 Änderungen annehmen“.
   - **„Weitere Entscheidungen“** daneben: **„Ablehnen“** öffnet das Blatt **„Vorschlag ablehnen“** (`PlanAblehnen`) mit „Gründe“ als Chips („Zu viele Änderungen“, „Übungen gefallen mir nicht“, „Zu schwer“, „Zu leicht“, „Passt nicht in meine Woche“, „Geräte passen nicht“, „Anderer Grund“) und „Was sollen wir anders machen? (freiwillig)“; das bisherige Programm bleibt. **„Rückfrage stellen“** öffnet „Dein Wunsch“ („z. B. Bitte keine Beinpresse“); daraus entsteht ein überarbeiteter Vorschlag, der diesen ersetzt.
   - Hast du seit dem Vorschlag selbst etwas am Programm geändert, fragt die App „Du hast dein Programm geändert“ mit „Trotzdem annehmen“; deine Änderungen bleiben, wo der Vorschlag sie nicht ersetzt.
6. Nach der Entscheidung kurze Bestätigung („Angenommen. Die neue Fassung gilt ab dem nächsten Training.“) und zurück zu „Mein Programm“.

**Was danach gilt:** Die neue Version gilt ab dem nächsten Training; ein laufendes Training ändert sich nicht. Zwei Tage vor Ablauf erinnert einmal die Benachrichtigung „Dein Planvorschlag läuft bald ab“. Entscheidest du nichts, verfällt der Vorschlag und das bisherige Programm bleibt. Lehnst du oft ab, schlägt der Trainer künftig weniger und seltener etwas vor; abgelehnte Austausche schlägt er nicht erneut vor, solange sich das Ziel nicht ändert.

**Tablet und Desktop:** Bisherige und neue Fassung des Tags stehen **nebeneinander**, geänderte Zeilen auf gleicher Höhe, die Begründung unter der neuen Zeile. Tastatur: Pfeiltasten wechseln zwischen Änderungen, eine Taste schaltet zwischen „Übernehmen“ und „Behalten“ (Anhang C).

**Ohne Internet:** Einen bereits geladenen Vorschlag kannst du ansehen; entscheiden und Rückfragen stellen geht erst online, weil der Vorschlag gegen deinen aktuellen Stand geprüft wird (E-77).

---

## 6 Übungsbibliothek

### 6.1 Übungsbibliothek

**Screen-IDs:** `Bibliothek`, `BibliothekLeer`, `UebungDetail`, `UebungNeu` · Routen `/exercises`, `/exercises/new`

**Wozu:** Alle Übungen nachschlagen, eigene anlegen und fehlende Übungen ergänzen lassen. Die Bibliothek startet mit einem Grundbestand von rund 1.500 Übungen und wächst durch Mitglieder und den Trainer. Sie liegt auch offline auf dem Gerät.

**So kommst du hin:** Über Links aus dem KI-Trainer (etwa „Übung ansehen“ auf einem Übungsvorschlag), über „Fortschritt“ und Übungsnamen in Historie und Statistik oder auf dem Desktop mit der Taste `/`, wenn die Seite kein eigenes Suchfeld hat. Einen eigenen Eintrag in der Navigation hat die Bibliothek derzeit nicht; beim Planen wählst du Übungen in der Übungsauswahl (5.2).

**Was du siehst und tun kannst:**

- **Suchfeld** („Name, auch Englisch“).
- **„Filter“** öffnet Muskelgruppe, Equipment, Schwierigkeit und Kategorie; gesetzte Filter stehen als Chips darüber und lassen sich einzeln entfernen („Alle zurücksetzen“).
- **Trefferliste** („1.512 Übungen“): Name, Muskelgruppen und ein **Herkunftskennzeichen**:

| Kennzeichen | Bedeutung |
|---|---|
| geprüft | Vom Betreiber fachlich geprüft, nicht veränderbar |
| ungeprüft | Aus dem Grundbestand, noch nicht fachlich geprüft |
| eigen | Von dir angelegt, nur für dich sichtbar, bis du sie vorschlägst |
| Mitglieder, ungeprüft | Von einem Mitglied für alle vorgeschlagen, noch nicht geprüft |
| vom Trainer ergänzt, ungeprüft | Vom KI-Trainer per Websuche gefunden und von dir übernommen, noch nicht geprüft |

- **Antippen** öffnet die Details (`UebungDetail`): Hauptmuskel und Muskelgruppen, „Angaben“ (Equipment, Bewegungsmuster, Kategorie, Schwierigkeit, Erfassungsart, Einseitig), „Ausführung“ (mit Hinweis, wenn automatisch übersetzt oder vom Trainer verfasst), „Auch bekannt als“, „Herkunft und Prüfung“ mit Quelle und Lizenz, bei Übungen des Trainers „Gefunden bei“ mit den Quellenlinks. Darunter **„Meine Einstellungen“** (5.3).
  - **Fremde Übungen:** **„Als eigene Variante kopieren“** legt eine bearbeitbare Kopie an.
  - **Eigene Übungen:** **„Bearbeiten“**, **„Für alle vorschlagen“** (vorher prüft Gymprint auf ähnliche Übungen und fragt „Meinst du …?“; danach ist die Übung sofort für alle auffindbar und trägt „Mitglieder, ungeprüft“, bis die Administration sie prüft) und **„Löschen“**. Löschen geht nur, solange die Übung nirgends verwendet wird („Diese Übung wird verwendet und lässt sich nicht löschen (2 Pläne).“). Vorgeschlagene Übungen lassen sich nicht mehr ändern oder löschen; bei einer Kontolöschung bleiben sie ohne Bezug zu dir erhalten (E-83).
- **Kein Treffer** (`BibliothekLeer`): „Kein Treffer“ mit „Suche und Filter zurücksetzen“ und zwei großen Schaltflächen:
  - **„Trainer fragen“** (offline und bei ausgeschaltetem Trainer gesperrt, mit Hinweis): Der Trainer sucht im Web. Findet er verlässliche Angaben, erscheint im Chat die Karte **„Vorschlag des Trainers“** mit Name, Muskelgruppen, Kurzbeschreibung, „3 Quellen“ und „Gültig bis …“. **„Übernehmen“** legt die Übung an, sie ist sofort nutzbar; **„Verwerfen“** schließt die Karte. Findet er nichts Verlässliches, sagt er das („Keine verlässliche Quelle“). Gesendet wird nur der Name der Übung.
  - **„Selbst anlegen“** öffnet das Formular.
- **„Neue Übung“** öffnet das **Formular** (`UebungNeu`): Name, „Name auf Englisch“ (optional), Kategorie, Bewegungsmuster, Muskelgruppen (die zuerst gewählte ist der Hauptmuskel), Equipment, Schwierigkeit, „Standard-Erfassungsart“, „Einseitig“ und Beschreibung. **„Beschreibung generieren“** lässt den Trainer einen Text vorschlagen (nur online und mit eingeschaltetem Trainer; „Übernehmen“ oder „Verwerfen“). **„Übung speichern“** legt sie an.

**Tablet und Desktop:** Liste links, Detail und Formular rechts statt als eigener Bildschirm.

**Ohne Internet:** Suchen, ansehen, eigene Übungen anlegen und bearbeiten geht offline. Vorschlagen und „Trainer fragen“ brauchen eine Verbindung.

---

## 7 KI-Trainer

### 7.1 KI-Trainer (Chat)

**Screen-IDs:** `KiTrainer`, `KiTrainerLeer`, `KiTrainerOffline` · Route `/coach`

**Wozu:** Fragen stellen, Pläne erstellen lassen, Training auswerten. Der Trainer arbeitet auf dem Server und kennt deine Pläne, Trainings, dein Gym und dein Fitnessprofil.

**So kommst du hin:** Runde Schaltfläche in der Mitte der Navigation; lang drücken startet direkt die Spracheingabe. Auf dem Desktop auch als rechtes Seitenpanel neben jedem Bildschirm.

**Was du siehst und tun kannst:**

- **Kopfzeile** „KI-Trainer“ mit Status: „Bereit“, „Schreibt …“, „Wartet, Position 2“ (bei hoher Auslastung), „Offline“ oder „Ausgeschaltet“. Beim Öffnen der App beginnt ein neuer, leerer Chat; frühere Chats bleiben gespeichert. **„Chat-Verlauf“** listet sie mit Datum: antippen öffnet einen Chat, du kannst ihn dort weiterführen. Dort löschst du einzelne Chats oder mit **„Gesamten Verlauf löschen“** alle, jeweils auf allen deinen Geräten (nur mit Verbindung). **„Neuer Chat“** beginnt sofort von vorn, im „Chat-Menü“ löscht **„Diesen Chat löschen“** den offenen Chat. Im Training öffnet die Schaltfläche **„KI-Trainer öffnen“** oben neben „Beenden“ den Chat über dem Training; das Training läuft dabei weiter.
- **Verlauf:** Deine Nachrichten stehen rechts, die Antworten des Trainers links über die volle Breite, damit Pläne gut lesbar sind. Antworten erscheinen Wort für Wort, sobald sie entstehen; **„Stopp“** hält eine Antwort an. Links in Antworten führen direkt zu Plänen, Übungen oder Bildschirmen der App.
- **Aktions-Chips** unter einer Antwort zeigen, was der Trainer getan hat, jeweils mit „läuft“ oder „fehlgeschlagen“: z. B. „Trainingsplan erstellt“, „Kurzes Training für heute erstellt“, „Trainingsverlauf gelesen“, „Übung zum Plan hinzugefügt“, „Programmvorschlag angefordert“. Ein Chip zu einem Plan ist antippbar und öffnet ihn.
- **Fehler:** Scheitert eine Antwort, steht der Grund dabei („Der Trainer konnte nicht antworten. …“) mit **„Erneut senden“**.
- **Leerer Verlauf** (`KiTrainerLeer`): „Woran arbeiten wir heute?“ und vier Schnellaktionen als große Kacheln: **„Plan analysieren“**, **„Trainingstipp“**, **„Regeneration“**, **„Neuer Plan“**.
- **Eingabebereich** unten über der Tastatur: mehrzeiliges Textfeld („Frag deinen Trainer“), Mikrofon **„Spracheingabe starten“** (wie im Erstgespräch: der Text landet im Feld, nichts wird automatisch gesendet) und **„Senden“**. **„Antworten vorlesen“** liest neue Antworten vor.

**Was der Trainer kann:**

- Fragen zu Technik, Häufigkeit, Sätzen und Wiederholungen, Regeneration, Ernährung und Motivation beantworten.
- Pläne erstellen und speichern, z. B. „Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln“. Für „Push/Pull/Beine“ entstehen drei Pläne.
- **Dein Training von heute anpassen** („Ich habe heute nur 30 Minuten“): Er legt eine kürzere Fassung des heute fälligen Trainingstags an, die nur heute gilt. Das Dashboard zeigt sie als „Kurze Fassung für heute · 30 Min.“; dein Plan und dein Programm bleiben unverändert (FA-AI-18).
- Einen Programmvorschlag anfordern („Mach mir das Programm leichter“); der Vorschlag kommt wie in 5.6.
- Deine Historie, Statistik und Geräte im Gym auswerten und Rückmeldung geben.
- Einem Plan eine Übung hinzufügen.
- Fehlende Übungen im Web recherchieren und nach deiner Bestätigung anlegen (6.1).
- Deine Ernährung der letzten Tage zusammenfassen.

Der Trainer stellt keine Diagnosen, erfindet keine Daten und nutzt nur Übungen aus der Bibliothek. An das Sprachmodell gehen nur anonymisierte Angaben; Gesundheitsangaben nur mit deiner Einwilligung (10.2). Daten aus dem Kontrahenten-Modus bekommt er nie.

**Im Hintergrund:** Du kannst den Chat verlassen oder die App schließen. Ist die Antwort fertig, erscheint „KI hat geantwortet“ mit „Chat öffnen“ bzw. die Benachrichtigung „Antwort ist fertig“. Der Verlauf ist auf allen Geräten gleich.

**Grenzen:**

- Es läuft immer nur eine Anfrage gleichzeitig („Der Trainer arbeitet noch. Warte, bis die Antwort fertig ist.“).
- Ein Tageskontingent begrenzt die Anfragen. Ist es aufgebraucht, sagt ein Hinweis „Dein Tageskontingent für den KI-Trainer ist aufgebraucht.“ und „Wieder verfügbar ab …“.
- **Offline** (`KiTrainerOffline`): Statt des Eingabebereichs steht „Keine Verbindung. Der KI-Trainer antwortet, sobald du online bist. Training und Erfassung gehen weiter.“ Den Verlauf kannst du lesen.
- **Abrechnung:** Werden die KI-Kosten an dich weitergegeben und fehlt ein Zahlungsmittel oder ist eine Rechnung offen, ist nur der KI-Trainer gesperrt; der Hinweis führt mit **„Zur Abrechnung“** zu Einstellungen → „Verbrauch“ (10.1). Nach der Zahlung geht es sofort weiter.
- **Ausgeschaltet:** „Der KI-Trainer ist ausgeschaltet“ mit **„In den Einstellungen aktivieren“**. Solange er aus ist, gehen keine Daten an das Sprachmodell.

**Für Administratoren:** Ist die Debug-Ansicht in der KI-Konfiguration freigegeben, zeigt jede eigene Antwort **„Debug anzeigen“** mit der anonymisierten Anfrage, den Werkzeugaufrufen und den Tokens je Durchlauf (12.6).

**Tablet und Desktop:** Auf dem Desktop kann der Chat als **rechtes Seitenpanel** neben jedem Bildschirm offen bleiben, z. B. neben der Planbearbeitung: Du gibst dem Trainer eine Anweisung und siehst das Ergebnis sofort im Plan. „Seitenpanel schließen“ blendet es aus.

---

## 8 Ernährung

### 8.1 Ernährung

**Screen-IDs:** `Ernaehrung`, `ErnaehrungEintrag` · Route `/nutrition`

**Wozu:** Kalorien, Makronährstoffe und Wasser des Tages festhalten.

**So kommst du hin:** „Ernährung“ in der Navigation.

**Was du siehst und tun kannst:**

- **Tag wählen** oben mit „Vorheriger Tag“ und „Nächster Tag“ („Heute · Do., 12. Nov.“, „Gestern · …“). So siehst du auch vergangene Tage.
- **„Noch übrig“** (bzw. „Über dem Ziel“) in großer Schrift, darunter **Ziel**, **Gegessen** und **Übrig**.
- **„Makronährstoffe“** als Balken für Protein, Kohlenhydrate und Fett („112 von 160 g“).
- **„Wasser“** mit Stand („1,5 l von 2,5 l“) und Schnelltasten zum Hinzufügen; kurz danach lässt sich die Menge zurücknehmen.
- **„Tag“:** die Einträge nach Mahlzeiten (Frühstück, Mittag, Abend, Snack) mit Bezeichnung und Kalorien. **Antippen** bearbeitet einen Eintrag.
- **„Häufig“:** deine häufigsten Einträge zum erneuten Eintragen mit einem Tippen.
- **„Eintrag hinzufügen“** öffnet ein Blatt (`ErnaehrungEintrag`): Mahlzeit, „Was?“ (z. B. „Hähnchenbrust“), „Kalorien (kcal)“, „Protein (g)“, „Kohlenhydrate (g)“, „Fett (g)“, dann **„Hinzufügen“**. Beim Bearbeiten **„Speichern“** oder **„Löschen“**.
- **„Foto“** öffnet „Essen per Foto eintragen“: Mit „Foto aufnehmen“ oder „Aus Galerie wählen“ erkennt Gymprint die Lebensmittel, schätzt die Mengen und sucht die Nährwerte im Internet. Prüfe Name und **„Menge (g)“** und wähle bei Bedarf andere **„Nährwerte je 100 g“**; darunter steht die Quelle, ohne Treffer „Geschätzt, ohne Quelle“. Haken weg heißt nicht eintragen. **„Eintragen“** legt je Lebensmittel einen Eintrag an. Die Schaltfläche siehst du nur mit „KI-Trainer verwenden“.
- **„Tagesziele“** für Kalorien, Protein, Kohlenhydrate, Fett und Wasser. Neue Ziele gelten ab heute; vergangene Tage behalten ihre Ziele.
- **Leerzustand:** „Noch nichts eingetragen. Füge deine erste Mahlzeit hinzu.“

**Tablet und Desktop:** Kennzahlen und Wasser links, die Einträge rechts; auf dem Desktop zusätzlich „Letzte Tage“ zum direkten Anklicken.

**Ohne Internet:** Alles funktioniert offline, nur das Erkennen per Foto braucht eine Verbindung. Wasser aus zwei Geräten wird addiert, nicht überschrieben.

---

## 9 Gym und Geräte

Gymprint weiß, in welchem Gym du trainierst und welche Geräte dort stehen. Daraus prüft es, welche Übungen ausführbar sind, und der Trainer baut nur Programme, die in deinem Gym gehen. Gyms und Geräte pflegen **alle Mitglieder gemeinsam**; jede Änderung hilft allen, die dort trainieren. Wer etwas geändert hat, sieht niemand.

### 9.1 Mein Gym und Gym-Suche

**Screen-IDs:** `GymSuche` · Route `/gyms`

**Wozu:** Festlegen, wo du trainierst, und Gyms finden.

**So kommst du hin:** Einstellungen → Gruppe „Gym“, der Gym-Chip im Dashboard („Gym suchen“), die Gym-Auswahl im Erstgespräch.

**Was du siehst und tun kannst:**

- **„Gyms suchen“** mit dem Feld „Gym oder Ort“, daneben **„In der Nähe“** (fragt einmal nach der Standortfreigabe; ohne Freigabe erklärt ein Hinweis, dass nur die Suche nach Name oder Ort geht).
- **„Deine Gyms“:** festes Gym, Standorte deines Anbieters, Favoriten und Homegyms.
- **„Treffer“:** Name, Anbieter (oder „unabhängig“), Ort und Kennzeichen wie „festes Gym“, „Anbieter hinterlegt“ oder „Favorit“.
- Einen Treffer antippen öffnet die Gym-Seite (9.2). Dort hinterlegst du ein **festes Gym** oder einen **Anbieter** (eine Kette, wenn du in mehreren ihrer Standorte trainierst; beides zugleich geht nicht). Weitere Gyms merkst du dir als **Favoriten** (höchstens 50).
- **„Gym hinzufügen“** am Listenende startet „Gym einrichten“ (9.3), **„Homegym anlegen“** ein Homegym (9.6).

**In den Einstellungen (Gruppe „Gym“):**

- **„Mein Gym“**: „Festes Gym oder Anbieter“ mit „Wechseln“ und „Entfernen“ sowie die „Favoriten“. Das feste Gym und alle Standorte des Anbieters stehen dir auch offline zur Verfügung.
- **„Gym automatisch erkennen“** (gilt nur auf diesem Gerät): Beim ersten Einschalten erklärt „Gym automatisch erkennen?“, dass Gymprint beim Öffnen und nach längerer Pause einmal den Standort abfragt; „Zustimmen“ oder „Abbrechen“. Beim festen Gym oder einem Standort deines Anbieters setzt Gymprint das Gym ohne Rückfrage; bei mehreren Gyms in der Nähe erscheint eine kurze Auswahl. Ist kein bekanntes Gym in der Nähe, bleibt das feste Gym gesetzt und die App bietet „Gym hier anlegen“ an. Der Standort wird nie gespeichert und nur gerundet zur Suche verwendet.
- **Ohne automatische Erkennung** steht im Dashboard das feste Gym bzw. das zuletzt gewählte; der Gym-Chip ändert es.
- **„Gym-Fragen nach dem Training“** schaltet „Stimmt das noch?“ (4.3) auf diesem Gerät ab.
- **„Meine Mitwirkung“:** „12 Geräte bestätigt · 3 Geräte gepflegt“. Nur du siehst diese Zahlen.

**Ohne Internet:** „Ohne Verbindung durchsucht Gymprint nur deine Gyms auf diesem Gerät“. Die Suche nach anderen Gyms braucht eine Verbindung.

### 9.2 Gym-Seite

**Screen-IDs:** `Gym`, `GymVerlauf` · Routen `/gyms/:id`, `/gyms/:id/history`

**Wozu:** Alles über ein Gym: Geräte, ihr Zustand und welche Übungen dort gehen.

**So kommst du hin:** Antippen eines Gyms in der Suche oder in der Gym-Auswahl.

**Was du siehst und tun kannst:**

- **Kopf:** Name, Anbieter und Adresse, „zuletzt aktualisiert vor 3 Tagen“, die Zähler „Geräte“ und „Übungen ausführbar“.
- **„Als festes Gym hinterlegen“** (bzw. das Kennzeichen „Festes Gym“), wenn ein Anbieter bekannt ist **„Anbieter hinterlegen“**, und **„Favorit“**.
- **„Weitere Aktionen“** in der Kopfzeile: **„Verlauf“**, **„Angaben ändern“** (Name, Adresse; jede Änderung steht im Verlauf) und **„Melden“** (Gründe „Falsche Angaben“, „Absichtlich verfälscht“, „Gibt es nicht“, „Doppelt angelegt“, „Anderes“; „Niemand außer der Moderation sieht, wer gemeldet hat.“). Bei Homegyms zusätzlich „Teilen“, „Homegym löschen“ bzw. „Nicht mehr mitnutzen“ (9.6).
- **Reiter „Geräte“:** Geräte nach Bereichen gruppiert (z. B. „Kabel und Züge“). Jede Zeile zeigt links ein Bild des Gerätetyps (z. B. Kurzhantel, Maschine, Kabelzug, Laufband), daneben Name, Anzahl („2×“), Gewichtsbereich und Schrittweite („2,5–80 kg · Schritt 2,5“), Status (In Betrieb, Defekt, Nicht mehr da) und die Zahl der Übungen; Geräte ohne Übungen tragen „Übungen fehlen“.
  - **„ungeprüft“** steht bei Angaben, die lange niemand bestätigt hat. Die Schaltfläche **„Stimmt“** daneben bestätigt sie mit einem Tippen.
  - **Wischen** auf einer Zeile bietet **„Defekt“** und **„Nicht mehr da“**; dasselbe gibt es im Menü der Zeile („Aktionen für …“), dazu **„Aus dem Gym nehmen“** für Geräte, die du selbst hinzugefügt hast, sonst **„Falsch zugeordnet“**.
  - **Antippen** öffnet das Gerät zum Bearbeiten (9.5).
- **Reiter „Ausführbare Übungen“:** alle Übungen, die mit den Geräten dieses Gyms gehen, mit Suche, Muskelgruppen-Filter und „über Kabelturm“ bzw. „ohne Gerät“. **„Hier nicht möglich“** schließt eine Übung für dieses Gym aus; unter „Ausgeschlossen“ lässt sie sich **„Wieder zulassen“**.
- **„Gerät hinzufügen“** öffnet das Blatt aus 9.3.

**Wann wirkt eine Meldung?** Meldest du ein Gerät als defekt oder nicht mehr da, gilt das für dich sofort (dein Programm berücksichtigt es). „Defekt“ gilt für alle anderen, sobald eine zweite Person es bestätigt oder nach einer Frist niemand widerspricht („Gemeldet: defekt · wirksam für alle ab …“). Im eigenen Homegym gilt es sofort für alle. „Wieder in Betrieb“ gilt sofort. Erfolgreich trainierte Übungen bestätigen die verwendeten Geräte automatisch.

**Falsch zugeordnete Geräte entfernen:** Ein Gerät, das du selbst hinzugefügt hast, nimmst du mit „Aus dem Gym nehmen“ sofort für alle heraus. Hat es jemand anderes hinzugefügt, stimmst du mit „Falsch zugeordnet“ (oder „Nicht mehr da“) für das Entfernen. Für dich ist es dann sofort weg; für alle verschwindet es, sobald zwei Personen zugestimmt haben, die dieses Gym als festes Gym oder Favorit haben („Gemeldet: nicht da oder falsch zugeordnet · 1 von 2 Stimmen“). Eine Frist gibt es dabei nicht, und „Stimmt“ von jemand anderem hebt die Stimmen auf. Die Administration kann jedes Gerät sofort entfernen. Entfernte Geräte lassen sich im Änderungsverlauf wiederherstellen.

**Verlauf** (`GymVerlauf`, Titel „Änderungsverlauf“): alle Änderungen nach Tagen („Heute“, „Gestern“) mit Feld, altem und neuem Wert („Gewicht bis 50 kg → 40 kg“), „von einem Mitglied“ bzw. „von der Administration“, nie mit Namen. Filter „Gerät“. **„Rückgängig“** nimmt eine Änderung zurück; wurde der Wert inzwischen erneut geändert, fragt „Inzwischen geändert“ nach („Trotzdem rückgängig“, „Nicht rückgängig“). **„Melden“** je Zeile meldet eine einzelne Änderung.

**Tablet und Desktop:** Geräte und Übungen nebeneinander, auf dem Desktop der Verlauf als dritte Spalte. Die Geräteliste ist eine Tabelle (Gerät, Anzahl, Gewicht, Status, Aktionen).

**Ohne Internet:** „Ohne Verbindung: Stand vom letzten Abgleich.“ Meldungen und Bestätigungen gehen über die Warteschlange.

### 9.3 Gym einrichten: Gerät hinzufügen

**Screen-IDs:** `GymNameOrt`, `GymHersteller`, `GymAbhakliste`, `GymEinrichten` · Routen `/gyms/new`, `/gyms/:id/manufacturers`, `/gyms/:id/template`, `/gyms/:id/stock`, `/gyms/:id/setup`, `/gyms/:id/copy/:sourceId`

**Wozu:** Ein Gym anlegen, das es in Gymprint noch nicht gibt, und es in wenigen Minuten bestücken: über die Hersteller des Gyms oder über eine Vorlage. Einmal Erfasstes ist für alle wählbar.

**So kommst du hin:** „Gym hinzufügen“ am Ende der Gym-Suche, „Gym anlegen“ in der Gym-Auswahl.

**Was du siehst und tun kannst:**

1. **„Gym anlegen · Schritt 1 von 4“** (`GymNameOrt`, „Wie heißt das Gym?“): Name, „Straße und Hausnummer“, Postleitzahl, Ort und Land, alles von Hand. Wer gerade im Gym ist, tippt **„Meinen Standort verwenden“**: Der Standort wird zur Lage des Gyms, damit andere es unter „In der Nähe“ finden und es erkannt wird („Standort nicht verwenden“ nimmt ihn wieder heraus). Darunter erscheinen sofort „Ähnliche Gyms · schon angelegt“ mit Grund („ähnlicher Name“, „im selben Ort“, „300 m entfernt“) und **„Das ist es“**, damit keine Dubletten entstehen; sonst „Weiter“ bzw. „Trotzdem neu anlegen“.
2. **„Gym anlegen · Schritt 2 von 4“** (`GymHersteller`, „Welche Hersteller stehen im Gym?“): Suchfeld **„Hersteller suchen“** mit Vorschlägen beim Tippen (auch über andere Schreibweisen eines Herstellernamens), darunter **„Häufige Hersteller“** als große Chips; gehört das Gym zu einem Anbieter, stehen die Hersteller seiner anderen Standorte vorn („an anderen Standorten“). Gewählte stehen oben unter „Ausgewählt“. **„Weiter“** speichert die Auswahl (nur mit Verbindung) und öffnet die Abhakliste; **„Hersteller unbekannt“** führt zur Vorlage.
3. **„Gym anlegen · Schritt 3 von 4“** (nur ohne Hersteller, „Womit startest du?“): große Karten für die Vorlagen typisches Fitnessstudio, kleines Studio und Homegym, je mit der Zahl der Gerätearten. Dazu **„Als Kopie eines anderen Gyms starten“** (Blatt „Vorlage wählen“, die Abhakliste zeigt dann den Bestand des anderen Gyms; bei „Fertig“ fragt „Nicht abgehakte Geräte“, ob sie **„Wegfallen lassen“** oder **„Als „ungeprüft“ behalten“** sollen) und **„Ohne Vorlage“** (Geräteliste wie unten). Ein neues Homegym beginnt direkt hier.
4. **„Gym anlegen · Schritt 4 von 4“** (`GymAbhakliste`, „Was steht im Gym?“): oben „Vorlage: …“ bzw. „Hersteller: …“ und der Zähler **„18 Geräte ausgewählt · 142 Übungen ausführbar“**, der sich mit jedem Haken aktualisiert. Mit Herstellern filtern Chips nach Hersteller, die Bereiche (nach Art des Geräts) lassen sich zuklappen, jede Zeile zeigt Modellname, Gerätetyp und Gewichtsbereich; eingestellte Modelle stehen hinten mit „eingestellt“ und bleiben wählbar. Mit Vorlage ist jede Geräteart eine Zeile nach Bereich (Freihantelbereich, Maschinen, Kabelzüge, Cardio, Funktionsbereich). Ein großes Kontrollkästchen hakt ab; erst danach erscheint der Zahlenwähler für die Anzahl. Am Ende jedes Bereichs **„Anderes Gerät hinzufügen“**, unten fest **„Fertig“**. Gewichtsbereiche und Übungen kommen aus den Modelldaten bzw. dem Gerätetyp; abgehakte Geräte gelten als bestätigt.
5. **„Fertig“** fragt „Wie nutzt du das Gym?“: **„Als festes Gym hinterlegen“**, **„Zu Favoriten“** oder „Nicht jetzt“. Das Gym steht sofort allen zur Verfügung.

**Geräteliste ohne Vorlage** (`/gyms/:id/setup`): oben der Zähler „3 Geräte erfasst · 41 Übungen ausführbar“, darunter die erfassten Geräte.

- **„Gerät hinzufügen“** (`GymEinrichten`) öffnet ein Blatt mit **„Gerät suchen“**. Gefunden werden Gerätetypen, Herstellermodelle und Geräte aus anderen Gyms, Modelle der Hersteller dieses Gyms zuerst; jeder Treffer zeigt Gewichtsbereich und Zahl der Übungen. Ein Treffer wird mit allen Angaben übernommen; du bestätigst nur Anzahl und Bereich, alles andere liegt unter „Details“ („Weichen die Werte hier vom Gerätedatensatz ab, gelten sie nur in diesem Gym.“). **„Speichern“** unten.
- Ohne passenden Treffer: die letzte Zeile **„„Kabel“ als neues Gerät erfassen“** startet 9.4.

**Hersteller später ändern:** Auf der Gym-Seite steht „Hersteller: …“ mit **„Hersteller ändern“**. Geräte anderer Hersteller und ohne Hersteller lassen sich immer ergänzen.

**Tablet und Desktop:** Abhakliste und Geräteliste sind Tabellen mit direkt änderbaren Zellen (Anzahl, Gewichtsbereich); rechts daneben die live aktualisierte Liste der ausführbaren Übungen.

**Ohne Internet:** Anlegen und Vorlagen gehen offline, die abgehakten Geräte überträgt Gymprint beim nächsten Abgleich; Hersteller zuweisen geht nur mit Verbindung. Ob es das Gym schon gibt, prüft Gymprint bei der Übertragung („Gym gibt es schon“: „Vorhandenes Gym übernehmen“ oder „Trotzdem anlegen“). Pro Tag ist die Zahl der Änderungen an Gyms begrenzt; darüber wartet die Änderung („wartet“) und geht am nächsten Tag hinaus.

### 9.4 Neues Gerät erfassen (mit „Übungen zuordnen“)

**Screen-IDs:** `GeraetNeu` · Route `/gyms/:id/equipment/new`

**Wozu:** Ein Gerät beschreiben, das noch niemand erfasst hat. Das machst du nur einmal; danach findet jedes Mitglied das Gerät in der Suche.

**So kommst du hin:** „… als neues Gerät erfassen“ oder „Neues Gerät erfassen“ im Blatt „Gerät hinzufügen“.

**Was du siehst und tun kannst** („Neues Gerät · Schritt 1 von 3“, auf dem Smartphone je ein Bildschirm, ab Tablet alles auf einer Seite):

1. **„Was für ein Gerät?“:** Bezeichnung und Art als große Auswahlkarten (Freihantel, Maschine, Kabelzug, Cardio, Sonstiges, je mit Beispielen).
2. **„Gewichte und Einstellungen“** (freiwillig, „Überspringen“): Gewichtsart (Scheiben, Steckgewicht, Hantelsatz, Körpergewicht), Gewicht von, bis und Schrittweite, „Verstellbare Punkte“ (z. B. „Sitzhöhe“, „1–8“), Hersteller und Modell (optional).
3. **„Übungen zuordnen“:**
   - oben die „Gewählten Übungen“ als Chips (antippen entfernt),
   - **„Übung suchen“**,
   - darunter eine nach der Art vorsortierte Liste („Passend zu „Kabelzug““) mit Mehrfachauswahl,
   - fehlt eine Übung: **„Eigene Übung anlegen“** (Name, Hauptmuskel, Bewegungsmuster, Kategorie, „Anlegen und wählen“). Eigene Übungen an Geräten schlägt Gymprint für alle vor.
   - unten der Zähler „3 Übungen gewählt · sofort für alle im Studio Mitte nutzbar“ und **„Speichern“**.

Das neue Gerät ist sofort nutzbar. Die Administration prüft neue Gerätedatensätze später in ihrer Prüfliste (12.1).

### 9.5 Gerät bearbeiten und Verlauf

**Screen-IDs:** `GeraetBearbeiten` · Route `/gyms/:id/equipment/:equipmentId`

**Gerät bearbeiten** (Antippen eines Geräts auf der Gym-Seite):

- Herkunft und Stand als kleine Zeile („von Mitgliedern erfasst · Stand 12.11.2026“).
- **„Gewichte“:** große Zahleneingaben für Gewicht von, bis und Schrittweite. Weicht ein Wert vom Gerätedatensatz ab (z. B. Kurzhanteln hier nur bis 30 kg), trägt er „weicht vom Gerätedatensatz ab (50 kg)“ und **„Wert des Datensatzes wiederherstellen“**. Dein Wert bleibt erhalten, wenn sich der Datensatz ändert.
- **„Status“** als drei Chips: In Betrieb, Defekt, Nicht mehr da. „Deine Meldung gilt für dich sofort, für alle ab …, wenn niemand widerspricht.“
- **„Falsch zugeordnet?“** erklärt, wie du das Gerät loswirst: „Aus dem Gym nehmen“, wenn du es hinzugefügt hast, sonst „Falsch zugeordnet“ als Stimme mit dem Stand der Stimmen; die Administration sieht zusätzlich „Als Administration entfernen“.
- **„Übungen an diesem Gerät · 6“** mit **„Übungen ergänzen“**. Beim Ergänzen wählst du „Wo die Übungen gelten“: **„Für dieses Gerät überall“** (Standard) oder **„Nur in diesem Gym“**. Je Übung **„Ausschließen“** (nur hier, „hier ausgeschlossen“) oder „Entfernen“.
- **„Speichern“**.

**Verlauf:** siehe 9.2.

**Gerät per Foto erkennen** (mit KI-Trainer und Verbindung): Unter „Gerät hinzufügen“ tippst du auf **„Per Foto erkennen“**, dann auf **„Foto aufnehmen“** oder **„Aus Galerie wählen“**. So erfasst du auch ein ganzes Studio: Sammle bis zu 20 Fotos und tippe dann auf **„Fotos auswerten“**. Alle Fotos gehen zusammen in eine Auswertung; ein Gerät, das auf mehreren Fotos zu sehen ist, erscheint nur einmal. Gewichte und Abstufung liest Gymprint ab, wenn die Zahlen auf dem Foto lesbar sind; fotografiere dafür nah am Steckgewicht oder an der Hantelablage. Prüfe die Werte, bevor du sie übernimmst. Fotografiere nur Geräte, keine Personen, Gesichter oder Namensschilder. Während der Auswertung läuft ein Lichtstreifen über die Fotos. Gymprint erkennt auch mehrere Geräte auf einem Foto und zeigt je Gerät bis zu drei passende Gerätetypen mit „wahrscheinlich“, „möglich“ oder „unsicher“, den erkannten Hersteller und die Übungen dazu. Jeder Typ steht mit seinem Bild da wie später in der Geräteliste. Sichere Treffer sind schon ausgewählt; bei jedem Gerät kannst du einen anderen Typ oder **„Nicht übernehmen“** wählen. Bei einem Gerät landest du mit **„Gerät übernehmen“** bei Anzahl und Bereich, erst **„Speichern“** legt es an; mehrere Geräte übernimmt Gymprint auf einmal mit der erkannten Anzahl und den Gewichten (ändern kannst du beides danach am Gerät). Weitere Fotos hängst du unter dem Ergebnis an. Passt nichts, hilft **„Von Hand suchen“**. Im Training findest du unter „Übung ersetzen“ **„An diesem Gerät (Foto)“** und wählst direkt eine Übung. Jedes Foto wird verkleinert, ohne Ort und Kameradaten an das Sprachmodell geschickt und nirgends gespeichert. Am Tag gehen bis zu 10 Auswertungen mit mehreren Fotos und 100 mit einem einzelnen Foto.

### 9.6 Homegym

**Screen-IDs:** `HomegymTeilen` · Route `/share/gym/:token` (Vorschau eines geteilten Homegyms)

**Wozu:** Deine Geräte zu Hause, damit Plan und Programm dazu passen.

**So kommst du hin:** „Homegym anlegen“ in der Gym-Suche, im Erstgespräch-Formular oder in der Gym-Auswahl.

**Was du siehst und tun kannst:**

- **„Homegym anlegen“:** nur ein Name, keine Adresse. Ein Homegym erscheint **in keiner Suche**, und Änderungen gelten sofort. **„Anlegen und Geräte erfassen“** führt zur Geräteliste wie in 9.3.
- Die Seite trägt das Kennzeichen „Homegym“ statt Adresse und Anbieter.
- **„Teilen“** (nur für dich als Eigentümer) öffnet das Blatt **„Homegym teilen“** (`HomegymTeilen`):
  - „Berechtigung“: **„Nur ansehen“** (andere können nur „Defekt“ melden) oder **„Mitpflegen“**,
  - „Gültig“: Tage oder „Unbegrenzt“,
  - **„Link teilen“** zeigt den Link einmal mit „Teilen“ und „Link kopieren“,
  - „Mitnutzende“: „3 Personen nutzen mit“ (ohne Namen),
  - „Deine Links“ mit „Widerrufen“; **„Zugriff für alle beenden“** widerruft alle Links und beendet alle Mitnutzungen.
- **„Homegym löschen“**: Wer mitnutzt, verliert den Zugriff; Pläne und Trainings bleiben.
- **Einen Teilen-Link öffnen** („Geteiltes Homegym“): Du siehst den Gerätebestand und unten **„Mitnutzen“**. Danach steht das Homegym bei deinen Gyms mit „Homegym, geteilt mit dir“; du kannst es als festes Gym und für dein Programm nutzen und jederzeit über **„Nicht mehr mitnutzen“** entfernen.
- **Endet eine Mitnutzung**, zeigt Gymprint „… nutzt du nicht mehr mit“ und bietet **„Eigenes Homegym als Kopie anlegen“** an.

**Ohne Internet:** Ein geteiltes Homegym öffnet sich nur mit Verbindung.

---

## 10 Einstellungen und Fitnessprofil

### 10.1 Einstellungen

**Screen-IDs:** `Einstellungen` · Routen `/settings`, `/settings/devices` (Geräte), `/settings/privacy`, `/settings/about`

**Wozu:** Alles, was du an Gymprint einstellen kannst, und die Wege zu Profil, Gym, Kontrahenten und Konto.

**So kommst du hin:** „Einstellungen“ in der Navigation.

**Was du siehst und tun kannst:** Eine gruppierte Liste. Schalter stehen rechts in der Zeile, Auswahlen öffnen ein Blatt.

| Gruppe | Einstellung | Wirkung |
|---|---|---|
| Statistik | drei Kennzahlen nebeneinander | Einheiten, Pläne und Eigene Übungen |
| Erinnerungen | **An Trainingstage erinnern** | Schalter. Die Erinnerung „Zeit fürs Training“ kommt auch bei geschlossener App, in deiner Zeitzone, und nennt den Trainingstag („Heute: Tag B Pull. Tippe für den Schnellstart.“) |
| | Wochentage | Sieben runde Chips Mo bis So |
| | Uhrzeit, Zeitzone | Ortszeit in der gewählten Zeitzone. Wechselt dein Gerät die Zeitzone, stellt Gymprint sie mit einem Hinweis um |
| | Weitere Benachrichtigungen | Einzeln an oder aus: „Neuer Planvorschlag“, „Vorschlag läuft bald ab“, „KI-Antwort fertig“ |
| | Geräte | Öffnet „Geräte“: „Benachrichtigungen aktivieren“ auf diesem Gerät, „Test senden“, Anleitung bei blockierten Benachrichtigungen je Browser, „Geräte mit Benachrichtigungen“ (einzeln entfernbar) und die Offline-Daten dieses Geräts |
| KI-Trainer | Fitnessprofil | Öffnet 10.2 |
| | **KI-Trainer verwenden** | An oder aus. „Aus: Es gehen keine Daten an das Sprachmodell.“ |
| | Programm automatisch nach Leistung aktualisieren | Wie „Automatisch nach Leistung“ in 5.5, zu Beginn aus |
| | **„Verbrauch“** | KI-Kosten des laufenden Monats, der letzten sechs Monate und nach Art. Ist die Abrechnung eingeschaltet, steht darunter „Abrechnung“: nach Bestätigung der Kostenumlage öffnet **„Zahlungsmittel hinterlegen“** die Seite von Stripe (Karte, SEPA-Lastschrift oder PayPal), danach **„Zahlungen verwalten“** für Zahlungsmittel und Quittungen. Abgebucht werden monatlich die KI-Kosten ohne Aufschlag plus die Zahlungsgebühr; kleine Beträge werden in den nächsten Monat übertragen. Trägt der Betreiber deine Kosten, steht das dort, und du musst nichts hinterlegen |
| Training | Anstrengung je Satz, Notiz je Satz | Im Training ein- oder ausblenden |
| | „Rückgängig“ anbieten | Dauer des Bestätigungsbands in Sekunden |
| | Vibration, Töne bei Pausenende und Timern | Gelten nur auf diesem Gerät |
| | **Sprachbefehle** | An oder aus. Die Erkennung läuft auf diesem Gerät; Aufnahmen verlassen es nie |
| | **Zuhören im Training** | An: Die App hört im Training bei geöffneter App von selbst zu; ein Tippen auf das Mikrofon pausiert. Aus: Mikrofon antippen und sprechen (E-76) |
| | Sprachmodell | Zustand („Nicht geladen · 40 MB“, „Wird geladen …“, „Geladen“) mit „Laden“, „Pausieren“, „Aktualisieren“, „Löschen“; „Nur im WLAN laden“ |
| | Ansagen | „Pausenende ansagen“, „Nächsten Satz ansagen“, „Bestätigungen ansagen“ |
| | Sprache der Befehle | „Wie die App“, Deutsch oder Englisch (gilt auf diesem Gerät) |
| Gym | Mein Gym, Gym automatisch erkennen, Gym-Fragen nach dem Training, Meine Mitwirkung | Siehe 9.1 |
| Kontrahenten | Kontrahenten-Modus | Zustand (An, Pausiert, Aus, „Neue Einwilligung nötig“); öffnet „Einstellungen: Kontrahenten“ (11.16) |
| App und Daten | Design | „Wie System“, Hell oder Dunkel |
| | **Bewegung reduzieren** | Lichteffekte stehen still, Übergänge entfallen |
| | Einzeltasten-Kürzel | Tasten wie `/ ? N P U M` lösen Aktionen aus; ausschalten bei Screenreader oder Spracheingabe des Systems. „Tastaturkürzel anzeigen“ öffnet die Übersicht (Anhang C) |
| | Gewichtseinheit, Sprache, Wochenbeginn | Kilogramm oder Pfund, Deutsch oder Englisch; ein Beispiel zeigt die Wirkung |
| | App installieren | Siehe 1.1 |
| | Speicher auf diesem Gerät | Belegung, „Dauerhaft speichern“ und „Offline-Daten löschen“ (nur online) |
| | Daten exportieren | Lädt alle deine Daten als JSON-Datei herunter (Datenauskunft); offline aus den Daten des Geräts |
| | Daten importieren | Gymprint- oder LOCALlift-Sicherung wählen. Eine Vorschau zeigt „Übernommen werden“, „Schon vorhanden“, „Abweichend, dein Stand bleibt“ und „Nicht übernommen“ (Kontrahenten-Verbindungen, Einwilligungen); mehrfaches Importieren erzeugt keine Doppelten. Nur online |
| Konto | „Angemeldet als …“ | **„Konto bei der Anmeldung verwalten“** (Name, Passwort, zweiter Faktor, Passkeys). Dein Name erscheint im Kontrahenten-Modus |
| Konto | **„Mit Fingerabdruck oder Face ID anmelden“** | **„Passkey einrichten“** (nur online) führt zur Anmeldeseite: Namen für den Passkey eingeben, dann Fingerabdruck, Face ID oder Displaysperre bestätigen. Danach zeigt die Karte „Passkey eingerichtet.“ bzw. „Einrichtung abgebrochen.“. Kann der Browser keine Passkeys, steht dort ein Hinweis statt der Schaltfläche |
| | Lokale Daten beim Abmelden löschen | Sinnvoll auf fremden Geräten; geht erst, wenn alle Änderungen übertragen sind |
| | **Abmelden** | Beendet die Sitzung auf diesem Gerät und beim Anmeldedienst |
| | Administration | Nur für Administratoren sichtbar (Teil IV) |
| | Einladungen | „Person einladen“, „2 von 5 Einladungen verwendet“, erneut senden oder widerrufen (nur wenn der Betreiber Einladungen durch Mitglieder freigibt) |
| Hilfe und Rechtliches | Feedback und Fehler melden | Öffnet die Rückmeldungen zu Gymprint auf GitHub (neues Fenster) |
| | Datenschutzhinweise | Erneut lesen, mit „Zugestimmt am … (Version …)“ |
| | Über Gymprint | Quellen und Lizenzen der Übungen, Adressdaten, Schriften und Symbole; App-Version |
| Gefahrenbereich | **Konto löschen** | Farblich abgesetzt am Ende. Löscht nach doppelter Bestätigung (Wort „LÖSCHEN“, „Endgültig löschen“) alle Daten und das Konto beim Anmeldedienst unwiderruflich. Alle Kontrahenten-Verbindungen enden. Gym-Beiträge und für alle vorgeschlagene Übungen bleiben ohne Bezug zu dir. Nur online |

**Umzug von LOCALlift:** In LOCALlift unter Einstellungen „Daten exportieren“ wählen und die Datei speichern. In Gymprint Einstellungen → „Daten importieren“ → „Datei wählen“, Vorschau prüfen und „Importieren“ bestätigen. Übungen werden der Bibliothek zugeordnet, unbekannte als eigene Übungen angelegt. Sicherungen aus einer aktuellen LOCALlift-Version bringen auch Einstellungen und Ernährung mit; bei älteren sagt die Vorschau unter „Nicht in dieser Sicherung“, was fehlt. Nennt die Datei Pfund, fragt die Vorschau, in welcher Einheit die Gewichte ohne Angabe sind; Gymprint rechnet alles in kg um.

**Tablet und Desktop:** Mehr Spalten, die Gruppen bleiben gleich.

### 10.2 Fitnessprofil

**Screen-IDs:** `Profil`, `ProfilBearbeiten` · Route `/profile`

**Wozu:** Alles, was der Trainer über dich weiß, an einem Ort, zum Prüfen, Ändern und Löschen. „Alles ist freiwillig; „keine Angabe“ ist völlig in Ordnung.“

**So kommst du hin:** Einstellungen → „Fitnessprofil“.

**Was du siehst und tun kannst:**

- **„Gespräch erneut führen“** ganz oben startet das Erstgespräch (2.4).
- **„Gesundheitsangaben“** mit dem Schalter **„Gesundheitsangaben verwenden“** („Eingewilligt am … · gilt für Körperdaten und Einschränkungen“). Ohne diese Einwilligung sind Körperdaten und Einschränkungen gesperrt („Gesperrt, solange du der Verwendung von Gesundheitsangaben nicht zugestimmt hast.“) und gehen nie an den Trainer. Zustimmen geht nur online. Ausschalten fragt „Zustimmung widerrufen?“ mit **„Widerrufen, Angaben behalten“** oder **„Widerrufen und Angaben löschen“**; widerrufen geht auch offline.
- **Abschnitte**, jeder mit dem aktuellen Stand in einer Zeile. Antippen öffnet ein Blatt zum Bearbeiten (`ProfilBearbeiten`, „… bearbeiten“, „Speichern“); der neue Wert gilt sofort.

| Abschnitt | Inhalt |
|---|---|
| Ziel | Hauptziel, optional Nebenziel (Kraft, Muskelaufbau, Fett verlieren, Ausdauer, Allgemeine Fitness, Beweglichkeit) |
| Erfahrung | Einsteiger, Fortgeschritten, Erfahren oder Sehr erfahren, dazu Trainingsjahre |
| Verfügbarkeit | Trainingstage pro Woche, bevorzugte Tage, Minuten je Einheit |
| Körperdaten (mit Einwilligung) | Geburtsjahr, Größe, Geschlecht, Messungen von Gewicht und Körperfett mit Datum („Messung eintragen“) und Verlauf „Gewicht und Körperfett“ |
| Leistungswerte | bekanntes Maximum für eine Wiederholung je Übung; sonst schätzt der Trainer aus deinen Einheiten |
| Einschränkungen (mit Einwilligung) | „Betroffene Bereiche“ als Chips (z. B. Schulter links, Knie rechts, Unterer Rücken, Herz und Kreislauf), „Bewegungen vermeiden“ (Über Kopf, Springen, Tiefe Kniebeuge, …) und eine Beschreibung |
| Vorlieben | Übungen als „Mag ich“, „Lieber nicht“ oder „Nie“ (nie vorschlagen) |
| Notizen | Aussagen, die in kein Feld passen (z. B. „Hindernislauf im Mai“), je mit „Für den Trainer verwenden“ oder pausiert |

- **„aus dem Gespräch“** bzw. „Aus dem Formular am …“: Herkunft der Angaben aus dem Erstgespräch oder dem Formular.
- **„keine Angabe“** steht neutral bei allem, was fehlt, ohne Warnfarbe.
- **Geschlecht** (weiblich, männlich, divers oder keine Angabe): „Nur für die Anrede in Texten; geht nicht an den Trainer.“ Im Kontrahenten-Modus bestimmt es die Form der Reaktionen, die du bekommst; es wird nie an Kontrahenten übertragen.

„Gymprint stellt keine Diagnosen.“ Bei Beschwerden bitte ärztlichen Rat einholen.

**Tablet und Desktop:** Links die Abschnitte, rechts das Formular des gewählten Abschnitts statt eines Blatts.

---

# Teil III – Kontrahenten

## 11 Kontrahenten-Modus

Der Kontrahenten-Modus hilft, am Ball zu bleiben. Du verbindest dich mit Menschen, die du **persönlich kennst**. Ihr erfahrt gegenseitig, wann ihr ein Training startet und wann ihr eine neue Bestleistung schafft, und könnt mit vorgefertigten Reaktionen antworten. Der Modus ist freiwillig und standardmäßig aus.

**Das Wichtigste vorab:**

- Ihr tretet mit eurem **echten Namen** aus dem Konto auf; Spitznamen gibt es nicht. Ändern lässt sich der Name nur im Konto.
- **Verbinden geht nur persönlich** per QR-Code oder Zahlencode, mit Internetverbindung. Es gibt keine Suche, keine Vorschläge und kein Einladen aus der Ferne.
- **Jeder Trainingsstart** wird mitgeteilt; ein einzelnes Training lässt sich nicht ausnehmen. Du kannst aber den ganzen Modus jederzeit pausieren.
- **Nie geteilt** werden E-Mail, Gym und Standort, Körperdaten, Einschränkungen, Ernährung, wann du dein Training beendest und wie lange es dauert, Pläne im Detail, vollständige Trainings und deine Gespräche mit dem KI-Trainer.
- Höchstens **100 Kontrahenten** (die Administration kann die Zahl ändern). Eine Verbindung gilt immer in beide Richtungen.
- Mitteilungen und Reaktionen werden nach **90 Tagen** gelöscht.

**Was als Bestleistung zählt:** schwerstes Gewicht, geschätztes Maximum, meiste Wiederholungen, längste Haltezeit, größte Distanz bzw. schnellstes Tempo und meiste Runden, sobald du eine Übung mindestens in zwei Trainings gemacht hast. Körpergewicht und Körperfett lösen nie etwas aus, ebenso wenig nachgetragene, importierte oder korrigierte Trainings. Mehrere Bestleistungen kurz hintereinander kommen gebündelt („2 neue Bestleistungen: …“), höchstens drei Mitteilungen je Training.

**Die Ansichten im Überblick:**

| Ansicht | Screen-IDs | Abschnitt |
|---|---|---|
| Übersicht, pausiert, alle Kontrahenten | `Kontrahenten`, `KontrahentenPausiert`, `KontrahentenAlle` | 11.1 |
| Leer | `KontrahentenLeer` | 11.2 |
| Detail, beenden, blockieren, melden | `KontrahentDetail`, `KontrahentBeenden`, `KontrahentBlockieren`, `KontrahentMelden` | 11.3 |
| Einwilligung in drei Schritten | `KontrahentenEinwilligung`, `KontrahentenEinwilligung2`, `KontrahentenEinwilligung3` | 11.4 bis 11.6 |
| Code zeigen, pausiert | `Verbinden`, `VerbindenPausiert` | 11.7 |
| Bestätigen, verbunden | `VerbindenBestaetigen`, `VerbindenErfolg` | 11.8 |
| Warten | `VerbindenWarten` | 11.9 |
| Fehler | `VerbindenFehler` | 11.10 |
| Code scannen, Kamerabild, Zahlencode | `ScannenStart`, `Scannen`, `Zahlencode` | 11.11 bis 11.13 |
| Reaktion wählen | `Reaktion` | 11.14 |
| Benachrichtigungen | `Benachrichtigung` | 11.15 |
| Einstellungen, Widerruf, blockierte Personen | `EinstellungenKontrahenten`, `EinwilligungWiderrufen` | 11.16 |

Dazu kommen die Kontrahenten-Karte im Dashboard (3.1) und die Zeile „Kontrahenten-Modus“ in den Einstellungen (10.1).

### 11.1 Kontrahenten: Übersicht

**Screen-IDs:** `Kontrahenten`, `KontrahentenPausiert`, `KontrahentenAlle` · Routen `/rivals`, `/rivals/all`

**Wozu:** Wer gerade trainiert, was es Neues gibt, und alle Mitteilungen der letzten 90 Tage, auch die, deren Benachrichtigung du verpasst hast.

**So kommst du hin:** Kontrahenten-Karte im Dashboard, Antippen einer Kontrahenten-Benachrichtigung; auf Tablet und Desktop „Kontrahenten“ in der Navigation (auf dem Desktop mit Zähler neuer Mitteilungen).

**Was du siehst und tun kannst:**

- **Kopfzeile „Kontrahenten“**, rechts **„Kontrahent hinzufügen“** (11.7).
- **„Deine Kontrahenten · 5 von 100“** als runde Initialen-Kreise mit Vornamen, sortiert nach letzter Aktivität, seitlich wischbar. Der Zustand steht als Text unter dem Kreis:

| Darstellung | Text | Bedeutung |
|---|---|---|
| Ring in der Akzentfarbe | „gestartet“ | hat in der letzten Stunde ein Training gestartet (ob es noch läuft, erfährt niemand) |
| kleiner Punkt | „heute trainiert“ | hat heute trainiert |
| gedämpfter Kreis | „pausiert“ | hat den Modus pausiert |
| durchgestrichene Glocke | „stumm“ | von dir stummgeschaltet |

  - **Antippen eines Kreises** filtert den Verlauf („Nur mit Sam“); **„Alle zeigen“** hebt den Filter auf, „Details“ öffnet die Person (11.3).
  - Bei vielen Kontrahenten steht am Ende **„Alle“** und öffnet **„Alle Kontrahenten“** (`KontrahentenAlle`) mit „Kontrahenten suchen“ und „zuletzt …“ je Person.
- **„Verlauf“**, neueste oben, nach Tagen gruppiert („Heute“, „Gestern“, Datum). Jede Zeile:
  - Symbol des Anlasses (Startflagge für Trainingsstart, Pokal für Bestleistung), Text und Uhrzeit, z. B. „Sam hat ein Training gestartet: Tag A Push · 6 Übungen“, „Noah · Neue Bestleistung: Bankdrücken, 85 kg × 5“,
  - nachgemeldete Starts heißen „hat um 18:05 trainiert“,
  - darunter die Reaktionen als kleine Zeile,
  - **„Reagieren“** rechts, solange du noch nicht reagiert hast, sonst „Reagiert“ (öffnet 11.14).
  - „Ältere laden“ am Ende.
- **Eigene Mitteilungen** stehen rechtsbündig und schwächer getönt („Du hast ein Training gestartet: Tag B Pull · 6 Übungen“), darunter die Reaktionen deiner Kontrahenten. So siehst du, wer reagiert hat.
- **Pausiert** (`KontrahentenPausiert`): Oben steht „Modus pausiert. Kontrahenten sehen dich als pausiert.“ mit **„Einschalten“**; der Verlauf bleibt lesbar, Reagieren ist gesperrt.
- Öffnest du die Übersicht, gelten die Mitteilungen auf allen deinen Geräten als gelesen; der Punkt am Home-Symbol verschwindet.

**Tablet und Desktop:** Liste der Kontrahenten links, Verlauf rechts.

**Ohne Internet:** „Offline: Stand vom letzten Laden.“ Reaktionen gehen über die Warteschlange.

### 11.2 Kontrahenten: leer

**Screen-IDs:** `KontrahentenLeer` · Route `/rivals`

**Wozu:** Erster Aufruf, solange du noch niemanden verbunden hast.

**Was du siehst und tun kannst:**

- „Noch keine Kontrahenten“ und die Erklärung: „Verbinde dich mit Freundinnen und Freunden aus dem Gym. Ihr seht, wann der andere ein Training startet oder eine Bestleistung aufstellt, …“
- Der Hinweis „Verbinden geht nur persönlich: Ihr scannt den Code auf dem Handy des anderen.“
- **„Kontrahent hinzufügen“** führt bei ausgeschaltetem Modus zuerst durch die Einwilligung (11.4 bis 11.6), sonst direkt zu „Code zeigen“ (11.7).

### 11.3 Kontrahent: Detail

**Screen-IDs:** `KontrahentDetail`, `KontrahentBeenden`, `KontrahentBlockieren`, `KontrahentMelden` · Route `/rivals/:id`

**Wozu:** Alles zu einer Person und die Aktionen, die nur sie betreffen.

**So kommst du hin:** „Details“ bzw. Antippen eines Namens in der Übersicht.

**Was du siehst und tun kannst:**

- **Initialen-Kreis, voller Name** und „verbunden seit 3. Oktober 2026“, darunter der aktuelle Zustand (z. B. „18:42 gestartet“).
- **„Diese Woche“:** Vergleich der Trainings und Bestleistungen („Diese Woche: du 3 Trainings, Sam 2“), ohne weitere Werte.
- **„Euer Verlauf“** nur mit dieser Person, mit „Reagieren“ wie in der Übersicht.
- **„Stummschalten“** (Schalter, „Keine Benachrichtigungen von Sam. Sam erfährt davon nichts.“): keine Benachrichtigungen mehr von dieser Person, der Verlauf bleibt.
- **„Melden“** (`KontrahentMelden`): „Was ist passiert?“ mit „Anlass“ (**„Unerwünschte Verbindung“**, **„Belästigung über Reaktionen“**, **„Falscher Name“**, **„Anderes“**), optional kurz beschreiben und **„Verbindung danach beenden“**, dann **„Meldung senden“**. Die Meldung geht an die Administration; Sam erfährt nicht, wer gemeldet hat.
- **Gefahrenbereich** (farblich abgesetzt, jeweils mit Bestätigung im Blatt):
  - **„Verbindung beenden“** (`KontrahentBeenden`): „Ihr erfahrt danach nichts mehr voneinander.“ Euer gemeinsamer Verlauf wird bei beiden gelöscht; neu verbinden geht nur wieder persönlich per Code. Sam bekommt keine Nachricht darüber.
  - **„Blockieren“** (`KontrahentBlockieren`, „Sam kann dich nicht mehr verbinden“): beendet die Verbindung und verhindert ein erneutes Verbinden; Sam sieht dabei nur „Verbinden ist gerade nicht möglich“. Aufheben kannst du das unter Einstellungen · Blockierte Personen (11.16).

**Ohne Internet:** Stummschalten geht offline, Melden, Beenden und Blockieren nur online.

### 11.4 Einwilligung 1/3: Was geteilt wird

**Screen-IDs:** `KontrahentenEinwilligung` · Route `/rivals/consent`

**Wozu:** Bevor der Modus angeht, siehst du genau, was deine Kontrahenten erfahren. **Ohne diese Einwilligung erscheinen weder QR-Code noch Scanner.**

**So kommst du hin:** Einstellungen → Kontrahenten → Modus einschalten, „Kontrahent hinzufügen“ bei ausgeschaltetem Modus.

**Was du siehst und tun kannst** („Kontrahenten-Modus · Schritt 1 von 3“, Fortschrittspunkte oben):

- **„Das erfahren deine Kontrahenten“** (mit Häkchen): dein Name, so wie er in deinem Konto steht; wann du ein Training startest und welchen Plan; wenn du eine neue Bestleistung schaffst; deine Reaktionen auf ihre Mitteilungen.
- **„Das erfahren sie nie“** (durchgestrichen): dein Gym und deinen Standort; wann du dein Training beendest; Gewicht, Maße, Ernährung und Gesundheitsangaben; deine Gespräche mit dem KI-Trainer.
- Der Satz: „Jeder Trainingsstart wird mitgeteilt. Einzelne Trainings lassen sich nicht ausnehmen. Ausschalten pausiert den Modus, …“
- **„Weiter“** zu Schritt 2, **„Abbrechen“** bzw. „Schließen“ beendet ohne Änderung.

**Ohne Internet:** „Zum Einschalten brauchst du eine Verbindung.“

### 11.5 Einwilligung 2/3: So sehen dich andere

**Screen-IDs:** `KontrahentenEinwilligung2` · Route `/rivals/consent` (Schritt 2)

**Was du siehst und tun kannst:**

- **Vorschau einer Benachrichtigung**, wie dein Start bei anderen erscheint: dein Name und „hat ein Training gestartet: Tag B Pull · 6 Übungen“.
- „Der Name kommt aus deinem Konto. Im Kontrahenten-Modus trittst du immer mit deinem echten Namen auf.“
- **Schalter „Wert bei Bestleistungen mitteilen“** (Standard: an). Mit Wert: „neue Bestleistung im Bankdrücken: 85 kg × 5“. Ohne: nur die Übung. Später änderbar in den Einstellungen.
- **„Weiter“** und **„Zurück“**.

### 11.6 Einwilligung 3/3: Reaktionen an dich

**Screen-IDs:** `KontrahentenEinwilligung3` · Route `/rivals/consent` (Schritt 3)

**Was du siehst und tun kannst:**

- „Kontrahenten reagieren nur mit vorgefertigten Sätzen. Sie kommen in der Form an, die zu deinem Fitnessprofil passt.“
- **„Beispiel“** in deiner Form, z. B. „Sam reagiert: Heute bist du die Stärkere!“ mit der Zeile „Form: weiblich, aus deinem Fitnessprofil“ und dem Link **„im Fitnessprofil ändern“**. Ohne Angabe im Profil erhältst du die neutrale Form („Heute bist du vorn!“). Eine eigene Zustimmung dafür gibt es nicht; die Einwilligung in den Modus deckt das ab.
- **„Zustimmen und einschalten“** schaltet den Modus ein („Der Kontrahenten-Modus ist an.“).
  - Kamst du über „Kontrahent hinzufügen“, geht es direkt weiter zu „Code zeigen“ (11.7).
  - Danach fragt Gymprint, ob es dir Benachrichtigungen senden darf. Auf dem iPhone ohne installierte App erscheint stattdessen der Hinweis, Gymprint zum Home-Bildschirm hinzuzufügen. „Ohne Benachrichtigungen siehst du Neues nur in der Übersicht.“
- **„Zurück“** zu Schritt 2.

**Ausschalten und Widerruf sind zwei verschiedene Dinge** (E-71, 11.16):

- **Ausschalten** (Schalter „Kontrahenten-Modus“) **pausiert** nur: Es geht nichts mehr hinaus und nichts mehr herein, deine Kontrahenten sehen „pausiert“. Die Verbindungen bleiben und gelten wieder, wenn du den Modus einschaltest.
- **„Einwilligung widerrufen“** (nur online) **beendet** alle Verbindungen und löscht deine Mitteilungen und Reaktionen, auch bei deinen Kontrahenten. Blockierungen bleiben. Für neue Verbindungen brauchst du eine neue Einwilligung.

### 11.7 Verbinden: Code zeigen

**Screen-IDs:** `Verbinden`, `VerbindenPausiert` · Route `/rivals/connect`

**Wozu:** Dein Gegenüber scannt deinen Code. Das ist die Voreinstellung, weil meist die Person zeigt, die das Verbinden vorschlägt.

**So kommst du hin:** „Kontrahent hinzufügen“ in der Übersicht, im Leerzustand, in der Dashboard-Karte oder in den Einstellungen (Titel „Kontrahent hinzufügen“). Nur bei eingeschaltetem Modus mit Einwilligung, sonst zuerst 11.4.

**Was du siehst und tun kannst:**

- **Umschalter** oben: **„Meinen Code zeigen“** (aktiv) und **„Code scannen“** (11.11).
- **„Dein Code“** mit deinem Namen, darunter der große **QR-Code** (dunkel auf hell, auch im dunklen Design).
- Darunter der **sechsstellige Zahlencode** in großer Schrift (z. B. „482 913“) für den Fall, dass das Gegenüber nicht scannen kann, mit **„Zahlencode gültig noch 0:42“**.
- Ein schmaler Ring um den QR-Code läuft ab: **„QR-Code wechselt alle 10 Sekunden“**. Der Wechsel geschieht ohne Zutun. Bei „Bewegung reduzieren“ steht nur „QR-Code wechselt laufend“.
- Hinweis: **„Nur persönlich: Lass dein Gegenüber den Code scannen.“**
- Solange der Code sichtbar ist, bleibt der Bildschirm wach. Die Helligkeit regelt Gymprint nicht; der Hinweis „Bildschirm hell stellen, dann scannt es sich leichter“ erinnert daran.
- **Code ausgeblendet:** Wechselst du die App oder wird der Bildschirm verdeckt, ersetzt eine neutrale Fläche „Code ausgeblendet · Antippen zum Anzeigen“ den Code.
- **Pausiert** (`VerbindenPausiert`): Nach 5 Minuten ohne Scan steht „Anzeige pausiert · Antippen zum Fortsetzen“. Wurde der Code sehr oft neu angezeigt, steht „Gerade zu oft angezeigt“ mit der Wartezeit.

**Warum ein Screenshot nichts bringt:** Der QR-Code gilt nur wenige Sekunden und nur einmal, erscheint nur im Vordergrund, und du musst den Namen deines Gegenübers selbst bestätigen (11.8). Mit einer fremden Person entsteht also keine Verbindung, ohne dass du es merkst.

**Tablet und Desktop:** QR-Code und Zahlencode stehen nebeneinander in einer zentrierten Karte.

**Ohne Internet:** „Verbinden geht nur online, bei euch beiden.“

### 11.8 Verbinden: bestätigen

**Screen-IDs:** `VerbindenBestaetigen`, `VerbindenErfolg` · Route `/rivals/connect`

**Wozu:** Beide sehen, mit wem sie sich verbinden, und stimmen zu. Erst dann besteht die Verbindung.

**So kommst du hin:** Automatisch nach dem Scannen bzw. der Eingabe des Zahlencodes, bei beiden Personen. Bei der zeigenden Person erscheint das Blatt über dem (jetzt ausgeblendeten) Code.

**Was du siehst und tun kannst:**

- **„Mit dir verbinden möchte“**, Initialen-Kreis und Name des Gegenübers (z. B. „Sam Becker“).
- „Ab jetzt erfahrt ihr gegenseitig, wann ihr ein Training startet und wann ihr eine Bestleistung schafft.“
- **„Verbinden“** bestätigt. **„Abbrechen“** lehnt ab; es entsteht keine Verbindung. Ihr habt dafür 2 Minuten („noch 1:45“).
- Prüfe den Namen. Kennst du die Person nicht, tippe „Abbrechen“.
- **Erfolg** (`VerbindenErfolg`): „Verbunden mit Sam“ mit Häkchen und Vibration, **„Weiter“** führt zur Übersicht (11.1).

### 11.9 Verbinden: warten

**Screen-IDs:** `VerbindenWarten` · Route `/rivals/connect`

**Wozu:** Du hast bestätigt, dein Gegenüber noch nicht.

**Was du siehst und tun kannst:** Das Blatt aus 11.8 zeigt statt der Schaltflächen **„Warte auf Sam …“** mit der Restzeit. **„Abbrechen“** zieht deine Zustimmung zurück. Sobald die andere Seite bestätigt, folgt der Erfolgszustand.

### 11.10 Verbinden: Fehler

**Screen-IDs:** `VerbindenFehler` · Route `/rivals/connect`

**Wozu:** Wenn etwas nicht klappt, steht der Grund direkt im Blatt, zusammen mit dem nächsten Schritt („Neu scannen“, „Neu eingeben“, „Noch einmal versuchen“ oder „Schließen“).

| Meldung | Bedeutung und was du tust |
|---|---|
| **Code abgelaufen** | „Der Code gilt nicht mehr. Nimm den aktuellen Code, solange ihr beieinander seid.“ |
| **Zeit abgelaufen** | „Ihr hattet 2 Minuten zum Bestätigen. Versucht es noch einmal.“ |
| **Nicht verbunden** | Die andere Seite hat abgebrochen. |
| **Höchstens 100 Kontrahenten** | Eine von euch beiden hat die Höchstzahl erreicht. Erst eine Verbindung beenden. |
| **Ihr seid schon verbunden** | Ihr seid bereits Kontrahenten. |
| **Verbinden ist gerade nicht möglich** | „Einen Grund nennt Gymprint aus Datenschutzgründen nicht.“ (etwa bei einer Blockierung, einer Pause oder einem Ausschluss der anderen Seite) |
| **Keine Internetverbindung** | Beide brauchen Internet. Verbindung herstellen und erneut versuchen. |
| **Zu viele Versuche** | Ein paar Minuten warten. |

### 11.11 Verbinden: Code scannen

**Screen-IDs:** `ScannenStart` · Route `/rivals/connect`

**Wozu:** Du scannst den Code deines Gegenübers.

**So kommst du hin:** „Code scannen“ auf dem Verbinden-Bildschirm.

**Was du siehst und tun kannst:**

- **„Code deines Gegenübers scannen“** und „Halte die Kamera auf den Code auf dem anderen Handy. Die Kamera startet erst, wenn du es willst.“
- **„Kamera öffnen“** fragt beim ersten Mal nach der Kamerafreigabe und öffnet das Kamerabild (11.12). Die Kamera startet nie von selbst. Ist sie nicht freigegeben oder fehlt sie, sagt ein Hinweis das und empfiehlt den Zahlencode.
- **„Zahlencode eingeben“** öffnet die Eingabe (11.13).

**Tablet und Desktop:** Ohne rückseitige Kamera scannst du mit der Frontkamera oder gibst den Zahlencode ein.

### 11.12 Verbinden: Kamerabild

**Screen-IDs:** `Scannen` · Route `/rivals/connect`

**Was du siehst und tun kannst:**

- Kamerabild über den ganzen Bildschirm mit einem Rahmen in der Mitte: „Code im Rahmen halten“, darunter „Suche nach einem Gymprint-Code …“. Andere QR-Codes erkennt die App als „Das ist kein Gymprint-Code.“
- Sobald der Code erkannt ist, schließt die Kamera und das Bestätigungsblatt (11.8) erscheint.
- **„Abbrechen“** schließt die Kamera.
- **„Zahlencode eingeben“** wechselt zur Eingabe (11.13).

### 11.13 Verbinden: Zahlencode

**Screen-IDs:** `Zahlencode` · Route `/rivals/connect`

**Was du siehst und tun kannst:**

- „Gib den sechsstelligen Code ein, der auf dem Handy deines Gegenübers unter dem QR-Code steht.“
- **Sechs große Felder** und eine eigene „Zifferntastatur“ 0 bis 9 mit „Ziffer löschen“. Nach der sechsten Ziffer prüft die App den Code sofort („Code wird geprüft …“).
- Hinweis: **„Der Code gilt 60 Sekunden und nur einmal.“** Anders als der QR-Code wechselt er nicht alle 10 Sekunden (E-73). Ist er abgelaufen, erscheint „Code abgelaufen“ (11.10).
- Danach geht es weiter wie nach dem Scannen (11.8).

### 11.14 Reaktion wählen

**Screen-IDs:** `Reaktion` · Blatt, auch über `/rivals?event=…`

**Wozu:** Auf eine Mitteilung antworten, mit genau einem vorgefertigten Satz. Freie Texte gibt es bewusst nicht.

**So kommst du hin:** „Reagieren“ in der Übersicht, im Detail oder in der Dashboard-Karte; Antippen einer Benachrichtigung bzw. „Mehr …“ darin.

**Was du siehst und tun kannst:**

- **Blatt „Reaktion wählen“** über dem aktuellen Bildschirm. Oben die Mitteilung, auf die du reagierst („Sam hat ein Training gestartet · Tag A Push · heute, 18:42“).
- **„Deine Reaktion · so kommt sie bei Sam an“:** die Reaktionen zu diesem Anlass als große Schaltflächen über die volle Breite, mit Emoji. Der Text ist genau der, den Sam bekommt, bereits in Sams Form (neutral, weiblich oder männlich).
  - zum Trainingsstart z. B. „🍀 Viel Erfolg!“, „🏃 Ich komme auch!“, „🔥 Heute gewinnst du!“,
  - zur Bestleistung z. B. „👏 Respekt!“, „😤 Das hole ich mir zurück!“, „🤖 Maschine!“.
- **Ein Tippen sendet sofort**, ohne zweiten Schritt. Der Toast **„Gesendet“** mit **„Rückgängig“** erlaubt kurz, es zurückzunehmen.
- Eine schon gewählte Reaktion ist als **„gewählt“** markiert. Tippen auf eine andere ändert sie. **„Zurücknehmen“** darunter löscht sie.
- Je Mitteilung ist eine Reaktion möglich. Auf eine Reaktion kann man nicht erneut reagieren. Höchstens 30 Reaktionen je Stunde.
- **Ohne Internet:** Der Toast zeigt „Wird gesendet, sobald du online bist“. War das Blatt für diese Mitteilung noch nie online offen, lädt die Auswahl erst mit Netz.

### 11.15 Benachrichtigungen Kontrahenten

**Screen-IDs:** `Benachrichtigung` · Systembenachrichtigung des Geräts

**Wozu:** Mitteilungen deiner Kontrahenten erreichen dich als Systembenachrichtigung, auch wenn Gymprint geschlossen ist.

**Was du siehst und tun kannst:**

| Anlass | Titel | Text | Schaltflächen |
|---|---|---|---|
| Trainingsstart | Name (z. B. „Sam“) | „hat ein Training gestartet: Tag A Push · 6 Übungen“ | zwei Reaktionen (z. B. „Viel Erfolg!“, „Ich komme auch!“) und „Mehr …“ |
| Bestleistung | Name | „Neue Bestleistung: Bankdrücken, 85 kg × 5“ (ohne Wert, wenn der Absender das so eingestellt hat) | zwei Reaktionen und „Mehr …“ |
| Reaktion | Name | „reagiert: 👏 Respekt!“ | keine |
| bei „Details verbergen“ | „Gymprint“ | „Neues von einem Kontrahenten“ | keine; Inhalte erst in der App |

- **Reaktion antippen** sendet sie direkt, ohne die App zu öffnen (wo das Gerät Schaltflächen in Benachrichtigungen kann), auch offline über die Warteschlange.
- **„Mehr …“** bzw. Antippen der Benachrichtigung öffnet Gymprint mit dem Reaktionsblatt (11.14). Auf Geräten ohne Schaltflächen in Benachrichtigungen (z. B. iPhone) öffnet das Antippen direkt das Reaktionsblatt.
- Mehrere Mitteilungen derselben Person **ersetzen sich**, statt sich zu stapeln; eine geänderte Reaktion ersetzt die vorige.
- **Im Training** zeigt Gymprint Reaktionen nicht als Systembenachrichtigung, sondern als kurzen, lautlosen Toast oben.
- **Ruhezeiten:** In dieser Zeit kommt **keine Benachrichtigung**; Mitteilungen stehen nur in der Übersicht.
- **Stummgeschaltete** Kontrahenten senden dir keine Benachrichtigungen; ihre Mitteilungen stehen weiter in der Übersicht.
- **Nachgemeldet:** Startet jemand offline, wird der Start nachgemeldet. Kommt er mehr als 15 Minuten nach dem Start an, erscheint er nur in der Übersicht („hat um 18:05 trainiert“), ohne Benachrichtigung. Bestleistungen kommen bis 24 Stunden später noch als Benachrichtigung.

### 11.16 Einstellungen: Kontrahenten

**Screen-IDs:** `EinstellungenKontrahenten`, `EinwilligungWiderrufen` · Routen `/settings/rivals`, `/rivals/blocked`

**Wozu:** Den Modus pausieren, einstellen oder die Einwilligung widerrufen.

**So kommst du hin:** Einstellungen → „Kontrahenten-Modus“.

**Was du siehst und tun kannst:**

- **„Kontrahenten-Modus“** (Schalter): „Ausschalten pausiert nur, Verbindungen bleiben“. Ist der Modus aus, steht dort „Der Modus ist aus. Beim Einschalten zeigt dir Gymprint zuerst, was geteilt wird.“ Gibt es eine neue Fassung der Einwilligung, ruht der Modus mit **„Neue Fassung ansehen“**. Hat dich die Administration ausgeschlossen, steht hier bis wann.
- **„Werte bei Bestleistungen mitteilen“** (z. B. „85 kg × 5“) oder nur die Übung.
- **„Details verbergen“**: Benachrichtigungen zeigen nur „Neues von einem Kontrahenten“; empfohlen, wenn andere deinen Sperrbildschirm sehen.
- **„Ruhezeiten“** mit „Von“ und „Bis“: „Keine Benachrichtigung, nur Übersicht“.
- **„Kontrahent hinzufügen“**, **„Alle Kontrahenten“** und **„Blockierte Personen“** (Liste mit „blockiert seit …“ und **„Freigeben“**; danach kann sich die Person wieder verbinden, aber nur persönlich per Code).
- „Deinen Namen änderst du im Konto, die Form der Reaktionen im Fitnessprofil.“
- **„Einwilligung widerrufen“** („Beendet alle Verbindungen und löscht deine Mitteilungen“) öffnet das Blatt **„Einwilligung widerrufen?“** (`EinwilligungWiderrufen`): „Das lässt sich nicht rückgängig machen. Wenn du nur eine Pause willst, schalte den Modus aus.“ Darunter: „Alle 5 Verbindungen werden beendet“, „Deine Mitteilungen und Reaktionen werden gelöscht, auch bei deinen Kontrahenten“, „Blockierungen bleiben bestehen“, „Für neue Verbindungen brauchst du eine neue Einwilligung“. **„Widerrufen und löschen“** oder **„Nur pausieren“**. Widerrufen geht nur online.

**Ohne Internet:** Pausieren und die Schalter gehen offline über die Warteschlange; Einschalten und Widerrufen nur online.

---

# Teil IV – Administration

## 12 Administration

Dieser Teil richtet sich an Personen mit der Rolle Administrator. Alle anderen sehen die Administration nicht.

**So kommst du hin:** Administratoren sehen **„Administration“** (Schild-Symbol) direkt in der Navigation: auf Tablet und Desktop als letzten Eintrag, auf dem Smartphone als Symbol oben rechts in der Kopfzeile. Außerdem über Einstellungen → Gruppe „Konto“ → **„Administration“** (Route `/admin`). Administratoren melden sich immer mit zweitem Faktor an.

**Grundsätze:**

- Die Administration ist für **Tablet und Desktop** gestaltet. Auf dem Smartphone bleibt sie nutzbar: Tabellen werden zu Kartenlisten, jede Zeile ist eine Karte mit den wichtigsten Feldern.
- Links stehen die **Bereiche** als Navigation, jeweils mit der Zahl offener Punkte: Prüfliste, Moderation, Übungen, Gerätekatalog, KI-Konfiguration, Reaktionsvorlagen, Kontrahenten-Meldungen, Planaktualisierung, Kennzahlen, Datenschutzhinweise, Einladungen, Benutzer sowie für den Betrieb Gesundheit, Metriken, Konfiguration und Log-Level.
- Administratoren sehen **keine Trainings-, Ernährungs-, Profil- oder Kontrahenten-Verläufe** anderer Personen. Personen erscheinen nur als Pseudonym bzw. Nummer („Mitglied 4 812“), Kennzahlen sind immer ohne Personenbezug.
- Jede Aktion der Administration wird mit Verweisen und Zählungen protokolliert, ohne Inhalte.
- Konten sperren, Rollen vergeben und Passwörter zurücksetzen geschieht im zentralen Anmeldedienst (Keycloak); der Bereich „Benutzer“ verlinkt dorthin.

Im Designentwurf gibt es Ansichten für **Prüfliste**, **Moderation**, **Herstellerquellen**, **KI-Konfiguration** und **Reaktionsvorlagen**. Die übrigen Bereiche sind aus den Bausteinen `gp-admin-page` und `gp-data-table` gebaut (E-79) und folgen docs/03, Abschnitt A13.

### 12.1 Administration: Prüfliste

**Screen-IDs:** `Admin` · Route `/admin/review`

**Wozu:** Neue Übungen, Gerätedatensätze und Beschreibungen, die Mitglieder oder der Trainer ergänzt haben, prüfen und freigeben. Bis dahin sind sie nutzbar, tragen aber „ungeprüft“.

**Was du siehst und tun kannst:**

- Filter **„Art“**: Alle Arten, Übungen, Geräte, Herstellerdaten, Beschreibungen.
- **Liste der Einträge**, häufig genutzte zuerst. Jeder Eintrag zeigt Name, Art („Für alle vorgeschlagen“, „Neue Übung vom Trainer“, „Übung des Grundbestands“, „Neues Gerät“), Zeitpunkt, den Vorschlag (Muskelgruppen und Equipment, bei Geräten Gewichtsbereich und zugeordnete Übungen, „In 3 Gyms · 6 Übungen“), bei Übungen des Trainers die Quellenlinks.
- **„Freigeben“** macht den Eintrag zu „geprüft“. **„Korrigieren“** öffnet das Formular („Korrigieren und freigeben“; Korrekturen überschreibt ein späterer Dateiimport nicht). **„Zusammenführen“** führt mit einer vorhandenen Übung bzw. einem Datensatz zusammen; alle Pläne, Geräte und Gyms zeigen danach darauf. **„Verwerfen“**: Eine vorgeschlagene Übung verschwindet für alle anderen und bleibt für die vorschlagende Person als eigene Übung.
- **Beschreibungen:** automatisch übersetzte oder vom Trainer verfasste Beschreibungstexte prüfen, die viel genutzte Übungen betreffen.
- **Herstellerdaten** (Ausbaustufe 2): Prüfpunkte aus der Herstellerabfrage, gefiltert nach Quelle, Abfrage („Alle Abfragen“ hebt den Filter auf) und Art. Jeder Eintrag zeigt Quelle, Alter („Seit über 14 Tagen offen“ ab zwei Wochen) und den Vorschlag mit Sicherheit in Prozent und Herkunft (Regel oder Sprachmodell). Bis zur Freigabe ändert sich nichts.
  - **Unbekannter Gerätetyp**: Der Hersteller nennt einen Typ, den Gymprint nicht kennt. Typ wählen und **„Typ zuweisen“** oder **„Modell ignorieren“**.
  - **Unsichere Übungszuordnung**: **„Freigeben“** übernimmt den Vorschlag, oder über **„Andere Übung wählen“** eine Übung suchen.
  - **Dublette eines Mitgliederdatensatzes**: „Von Mitgliedern erfasst“ und „Herstellermodell“ nebeneinander mit Gewichten. **„Zusammenführen“** fragt nach und hängt alle Gym-Geräte auf das Herstellermodell um; Werte, die ein Gym bewusst anders gesetzt hat, bleiben.
  - **„Sichere Vorschläge freigeben (n)“** gibt nach einer Rückfrage mit Anzahl nur Vorschläge ab 90 % Sicherheit gesammelt frei; alle anderen bleiben offen.

### 12.2 Moderation

**Screen-IDs:** `AdminModeration` · Route `/admin/moderation`

**Wozu:** Gemeldete Gyms und Änderungen an der Gym-Pflege prüfen.

**Was du siehst und tun kannst:**

- **Gemeldete Änderungen** und automatisch erkannte Auffälligkeiten: Gerät und Gym, **Vorher** und **Nachher** nebeneinander (z. B. „bis 300 kg“ → „bis 30 kg“), die meldende Person nur als Pseudonym.
- **„Rückgängig machen“** stellt den vorherigen Wert wieder her (wurde danach erneut geändert: „Trotzdem zurücksetzen“), **„So lassen“** schließt die Meldung.
- **„Zusammenführen“** führt doppelt angelegte Gyms zusammen (Geräte, festes Gym, Favoriten, Einheiten und Geräteeinstellungen ziehen mit); **„Gym sperren“** hält ein Gym sichtbar, aber unveränderlich.
- **„Person ausschließen“** von der Gym-Pflege für 7, 30 oder 90 Tage oder dauerhaft, mit Grund nur für die Administration. Die Liste „Ausschlüsse“ zeigt alle laufenden.
- Aktionen der Administration stehen im Verlauf des Gyms als „von der Administration“.

### 12.3 Herstellerquellen und Gerätekatalog

**Screen-IDs:** `AdminHerstellerquellen` · Routen `/admin/manufacturer-sources` (Herstellerquellen, Ausbaustufe 2) und `/admin/catalog` (Gerätekatalog)

- **Herstellerquellen** (Ausbaustufe 2): Liste aller Quellen mit **Status** als Text und Farbpunkt („Aktuell“, „12 Änderungen offen“ für offene Prüfpunkte, „Abfrage fehlgeschlagen“, „Pausiert“, „Läuft“, „Nicht aktiv“, „Beendet“), Art, letzter und nächster Abfrage; auf dem Smartphone als Karten.
  - **Neue Quelle**: Hersteller wählen; Art ist vorerst immer „Datei“. Felder: Lizenzhinweis (Verweis auf den Abschnitt in den Herstellerquellen), Quellenangabe (nur wenn die Vereinbarung sie verlangt), Abfrageintervall in Tagen und Spaltenzuordnung. Zugangsdaten stehen nur als Name eines Geheimnisses, nie als Wert. Gespeichert wird über die feste Leiste unten.
  - **Datei hochladen**: CSV oder Excel (xlsx) bis 10 MB mit dem Stand der Liste. Andere Dateien weist die Seite vorher ab. Sofort folgt ein **Probelauf**: Zählungen (neu, geändert, eingestellt, zur Prüfung), Beispiele, Zeilenfehler, Wirkung auf Gyms und die Spaltenzuordnung mit den ersten Werten je Spalte; nicht zugeordnete Spalten stehen darunter.
  - **„Einschalten“** geht erst, wenn Lizenzhinweis, freigegebenes Ziel und ein Probelauf mit der anstehenden Datei vorliegen; sonst nennt die Seite, was fehlt. **„Pausieren“** und **„Fortsetzen“**; **„Jetzt abfragen“** ist gesperrt, solange eine Abfrage läuft.
  - **Abfragen**: Jede Abfrage lässt sich öffnen. Sie zeigt die neuen, geänderten und eingestellten Modelle mit Vorher und Nachher und der Zahl betroffener Gym-Geräte, ihre Prüfpunkte (mit Link in die Prüfliste, 12.1) und Fehler.
  - **„Quelle beenden“** fragt mit der Zahl betroffener Modelle und Gym-Geräte nach. Danach sind die Modelle „eingestellt“ und gelten als von Mitgliedern erfasst; Artikelnummer, externe ID, Produktlinie und Quellenangabe sind gelöscht. Die Werte an den Gym-Geräten bleiben. Eine beendete Quelle lässt sich nicht wieder einschalten.
- **Gerätekatalog** (MVP): Gerätedatensätze, die Mitglieder angelegt haben, mit Nutzung („In 3 Gyms · 6 Übungen“). **„Gerätedatensatz korrigieren“** (Name, Hersteller, Modell, Gewichtsart, kleinstes und größtes Gewicht, Schritt, zugeordnete Übungen; abgewählte Übungen gelten in allen Gyms nicht mehr), **„Speichern und freigeben“**, **„Zusammenführen mit …“** (Gym-Geräte folgen dem Ziel, abweichende Gewichte bleiben) und **„Verwerfen“**.

### 12.4 Administration: Reaktionsvorlagen

**Screen-IDs:** `AdminReaktionen` · Route `/admin/reactions`

**Wozu:** Die vorgefertigten Reaktionen des Kontrahenten-Modus pflegen. Jeder Text geht genau so an den Empfänger, in der Form, die zu dessen Fitnessprofil passt.

**Was du siehst und tun kannst:**

- **Liste je Anlass** links: **Trainingsstart** (z. B. „Viel Erfolg!“, „Ich komme auch!“, „Heute gewinnst du!“) und **Bestleistung** (z. B. „Respekt!“, „Das hole ich mir zurück!“, „Maschine!“). Deaktivierte Vorlagen tragen „aus“.
  - **Ziehgriff** ändert die Reihenfolge. Die **ersten beiden aktiven** Vorlagen eines Anlasses erscheinen als Schaltflächen in der Benachrichtigung, alle aktiven im Reaktionsblatt. Je Anlass muss mindestens eine aktiv bleiben.
  - **„+ Reaktion hinzufügen“** legt eine neue Vorlage an.
- **Bearbeiten** einer Vorlage (rechts):
  - „Anlass“, Emoji und Schalter **„Aktiv“**,
  - eine **Tabelle**: Zeilen Deutsch und Englisch, Spalten **neutral**, **weiblich**, **männlich**. Alle sechs Felder sind Pflicht, auch wenn die Fassungen gleich lauten.
  - Bereits verwendete Vorlagen lassen sich nur abschalten, nicht löschen; gesendete Reaktionen behalten ihren Text.
  - **„Speichern“** und **„Verwerfen“**.
- **„Vorschau der Benachrichtigung“:** zeigt die Systembenachrichtigung („Sam · reagiert: Das hole ich mir zurück!“). Über die Chips neutral, weiblich, männlich und EN wechselst du die Fassung.

### 12.5 Kontrahenten-Meldungen

**Screen-IDs:** – (im Designentwurf Teil von `AdminReaktionen`) · Route `/admin/rival-reports`

**Wozu:** Missbrauch im Kontrahenten-Modus prüfen.

**Was du siehst und tun kannst:**

- **Offene Meldungen:** je Meldung Anlass („Unerwünschte Verbindung“, „Belästigung über Reaktionen“, „Falscher Name“, „Anderes“ oder automatisch erkannt: auffällig viele Verbindungen bzw. Reaktionen mit Zahl, Grenze und Zeitraum), Herkunft und Zeitpunkt. Gemeldete wie meldende Person erscheinen nur als Nummer.
- **„Ansehen“** öffnet die Meldung. **„Vom Modus ausschließen“** (mit Grund und Dauer; Kontrahenten sehen die Person als „pausiert“) oder **„Meldung schließen“** mit kurzem „Ergebnis“. Verläufe der Personen siehst du dabei nicht. Löscht die gemeldete Person ihr Konto, schließt sich die Meldung von selbst.
- **„Kennzahlen und Höchstzahl“** ohne Personenbezug: aktive Personen im Modus, Verbindungen, Mitteilungen und Reaktionen pro Tag. Hier stellst du auch die Höchstzahl an Kontrahenten je Person ein (Standard 100).

### 12.6 Weitere Bereiche

**Screen-IDs:** `AdminKi` (KI-Konfiguration) · Routen `/admin/ai`, `/admin/exercises`, `/admin/plan-update`, `/admin/kpis`, `/admin/privacy`, `/admin/invitations`, `/admin/users`, `/admin/health`, `/admin/metrics`, `/admin/config`, `/admin/loggers`

| Bereich | Was du dort tust |
|---|---|
| Übungen | „Übungsbibliothek“: Übungen für alle anlegen, ändern, deaktivieren (nie löschen, weil Pläne und Historien sie zeigen). **„Neue Fassung der Übungsdatei“** hochladen; die Vorschau zeigt Neu, Geändert und Deaktiviert, geprüfte Korrekturen bleiben. |
| KI-Konfiguration | Je „Zweck“ (Trainer und Chat; Sprachbefehle) eine aktive Konfiguration: Anbieter, Region, Modell, Schlüssel-Referenz (nur der Name der Umgebungsvariable, nie der Schlüssel), Kontextgröße, Temperatur, maximale Schritte je Lauf, Anfragen je Person und Tag, gleichzeitige Anfragen, „Debug-Ansicht erlaubt“. **„Verbindung testen“** prüft Erreichbarkeit, Werkzeugaufrufe, strukturierte Antworten und die Anonymisierung. Erst nach bestandenem Test für genau diesen Stand lässt sich die Konfiguration **„Aktivieren“**; dabei nennt die Rückfrage einen Anbieterwechsel. Als Anbieter stehen „Anthropic Claude“ (Regionen „Weltweit“ und „USA“) und „Mistral AI“ zur Wahl; bei Claude hat die Temperatur keine Wirkung. Vor einem Wechsel des Modells den Ablauf in docs/03 B5 beachten. |
| Abrechnung der KI-Kosten | Unter der KI-Konfiguration: je Mitglied, ob die Kosten weitergegeben werden oder der Betreiber sie trägt, Zahlungsstand, letzter Einzug und offener Betrag (offene Rechnungen zuerst). **„Betreiber trägt“** bzw. **„Weitergeben“** ab einem Tag, beim Aussetzen optional ohne Abrechnung des Verbrauchs davor. Zahlungen selbst nur im Stripe-Dashboard (docs/03 A13). |
| Debug-Ansicht | Ist „Debug-Ansicht erlaubt“ gesetzt, zeigt der Chat für Administratoren unter eigenen Antworten „Debug anzeigen“: anonymisierte Anfrage, rohe Modellausgabe, Werkzeugaufrufe und gekürzte Ergebnisse je Iteration, mit „Kopieren“. Fremde Läufe sind nur mit technischen Angaben einsehbar. |
| Planaktualisierung | Zeitfenster der nächtlichen Läufe, Höchstzahl manueller Auslösungen pro Tag (10), Gültigkeit von Vorschlägen (14 Tage), maximaler Anteil auszutauschender Übungen (ein Drittel), Schwelle der Akzeptanzquote, Signale und Schwellen der Einzelfallentscheidung. Jede Änderung wird protokolliert. |
| Kennzahlen | Abschnitte Konten (aktive Konten), KI-Trainer (Anfragen heute, Fehlerquote, Kosten), Push-Benachrichtigungen (Zustellquote), Programme (Vorschläge, Annahme-, Teilannahme- und Ablehnungsquote, häufigste Gründe, fehlgeschlagene Vorschläge) und Kontrahenten. Alles ohne Personenbezug, alle fünf Minuten aktualisiert. |
| Datenschutzhinweise | **„Neue Fassung“** anlegen (Deutsch und Englisch, Gültigkeitsdatum). **„Aktivieren“**: „Alle müssen erneut zustimmen. Die Fassung lässt sich danach nicht mehr ändern.“ (2.3). Den Entwurf der Texte enthält `docs/datenschutz/`. |
| Einladungen | Personen per E-Mail einladen, Status sehen (offen, angenommen, abgelaufen, widerrufen), erneut senden, widerrufen. „Einladungen durch Mitglieder“: „Kontingent je Mitglied“ (0 schaltet sie ab). |
| Benutzer | „Gymprint verwaltet Benutzer nicht selbst.“ Hinweis, dass neue Personen nicht in Keycloak angelegt, sondern eingeladen werden, mit **„Zu den Einladungen“**. Link **„Keycloak-Konsole öffnen“** zum Sperren, Rollen vergeben, Passwort zurücksetzen und zweiten Faktor verwalten; dazu die Zahl verzögerter Kontolöschungen. |
| Gesundheit, Metriken, Konfiguration, Log-Level | Betrieb: Zustand der Dienste (Datenbank, Speicher, Anmeldedienst), Messwerte, alle Einstellungen mit Quelle (Geheimnisse ausgeblendet), Log-Level zur Laufzeit (gelten bis zum nächsten Neustart). |

---

# Anhang

## A Sprachbefehle im Training

Im Training hört die App bei geöffneter App von selbst zu (abschaltbar über „Zuhören im Training“, 10.1). Die Übersicht öffnet „Befehle“ bzw. das Fragezeichen neben dem Mikrofon. Mit Internet versteht sie auch frei formulierte Befehle, z. B. „das waren nur sieben, nicht acht“ oder „die nächsten zwei Sätze mit fünf Kilo mehr“. Ohne Internet gelten die festen Grundbefehle; die App zeigt dann „Nur Grundbefehle“. Jeder Befehl wird groß angezeigt und mit Ton oder Ansage und Vibration bestätigt; „Rückgängig“ bleibt einige Sekunden verfügbar.

| Was du sagst (Beispiele) | Was passiert |
|---|---|
| „Fertig“, „Satz fertig“, „Wie geplant“ | Satz mit den angezeigten Werten speichern |
| „Acht Wiederholungen mit achtzig Kilo“, „Acht mal achtzig“, „Satz fertig, 80 Kilo, 8“ | Satz mit diesen Werten speichern |
| „Zehn Wiederholungen“, „Zweiundachtzig fünf“, „Plus zweieinhalb“ | Nur diesen Wert ändern |
| „Gleich wie letztes Mal“ | Werte vom letzten Training übernehmen |
| „Pause überspringen“, „Dreißig Sekunden mehr“ | Pause beenden oder verlängern |
| „Nächste Übung“, „Zurück“ | Übung wechseln |
| „Übung überspringen, Gerät belegt“ bzw. „… defekt“ | Übung überspringen; „defekt“ wird zum Gerät gemeldet (9.2) |
| „Ersatz vorschlagen“ | Ausführbare Ersatzübung anzeigen |
| „Noch ein Satz“ | Satz hinzufügen |
| „Rückgängig“, „Letzten Satz korrigieren auf sieben“ | Letzte Erfassung zurücknehmen oder ändern |
| „Wie viele Sätze noch?“, „Was kommt als Nächstes?“ | Antwort als Anzeige und Ansage |
| eine Frage an den Trainer, z. B. „Ist das zu schwer für mich?“ | nach Rückfrage an den KI-Trainer senden, Antwort als Karte (nur online) |
| „Start“, „Stopp“, „Runde fertig“ | Timer und Runden steuern |
| „Links zwölf“, „Rechts zehn“ | Werte je Seite |
| „Distanz fünfhundert Meter“, „Stufe acht“ | Ausdauer- und Intervallwerte setzen |
| „Sitzhöhe fünf“ | Geräteeinstellung speichern |
| „Training beenden“ | Fragt zur Sicherheit nach |

## B Was ohne Internet geht

**Geht offline:** trainieren (vollständig, inklusive Beenden), Pläne anlegen und bearbeiten, Programmtage verschieben, Historie und Statistik (zuletzt geladener Stand), Ernährung, eigene Übungen, Gyms anlegen und Geräte pflegen (werden nachgesendet), Einstellungen und Fitnessprofil ändern (außer der Zustimmung zu Gesundheitsangaben), das Erstgespräch-Formular, Daten exportieren (aus den Daten des Geräts), Teilen-Links erzeugen (sie funktionieren, sobald dein Gerät abgeglichen hat), den Kontrahenten-Modus pausieren und Reaktionen wählen (werden nachgesendet), Sprachbefehle (Grundbefehle), Datenschutzhinweise nachlesen.

**Braucht Internet:** KI-Trainer (Chat, Erstgespräch, Planvorschläge anfordern und entscheiden, „Jetzt aktualisieren“, „Trainer fragen“, „Beschreibung generieren“), Anmelden, Datenschutzhinweise bestätigen, Zustimmung zu Gesundheitsangaben, Daten importieren, Konto löschen, Offline-Daten löschen, zu einer früheren Programmversion zurückkehren, einen fremden geteilten Plan oder ein Homegym übernehmen, Übungen für alle vorschlagen, Kontrahenten-Modus einschalten, verbinden, melden, beenden, blockieren und die Einwilligung widerrufen, die Suche nach Gyms, die noch nicht auf dem Gerät liegen.

Die Statuszeile zeigt, wie viele Änderungen noch nicht übertragen sind. Beim nächsten Empfang überträgt die App alles von selbst. Wurde dieselbe Stelle auf zwei Geräten unterschiedlich geändert, zeigt sie beide Fassungen und du wählst (1.4).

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
| Zeit fürs Training („Heute: Tag B Pull. Tippe für den Schnellstart.“) | an geplanten Tagen zur gewählten Uhrzeit | Einstellungen → Erinnerungen |
| Pause („Pause bis 18:42“) | während der Pause im Training, mit „Satz abschließen“ (4.2) | Abfrage beim ersten Training |
| Antwort ist fertig | wenn eine Antwort des KI-Trainers fertig ist und du nicht im Chat bist | Einstellungen → Erinnerungen → „KI-Antwort fertig“ |
| Neuer Planvorschlag | wenn der Trainer etwas vorschlägt | „Neuer Planvorschlag“ |
| Dein Planvorschlag läuft bald ab | einmal, zwei Tage vor Ablauf | „Vorschlag läuft bald ab“ |
| Gymprint-Test | nach „Test senden“ | Einstellungen → Erinnerungen → Geräte |
| Kontrahenten: Trainingsstart, Bestleistung, Reaktion | siehe 11.15 | Einstellungen → Kontrahenten-Modus (Ruhezeiten, Details verbergen) und Detail des Kontrahenten (Stummschalten) |

Auf dem iPhone kommen Benachrichtigungen nur, wenn Gymprint auf dem Home-Bildschirm installiert ist. Ist die Erlaubnis blockiert, zeigt die App, wo du sie in den Browser- bzw. Systemeinstellungen freigibst.

## E Verzeichnis der Bildschirme

Alle 88 Screen-IDs aus [design/screens.md](design/screens.md) mit dem Abschnitt dieses Handbuchs und dem Ort in der App. Die Tabelle erzeugt `node frontend/tools/handbook-check.mjs --write` aus `design/screens.md`, den Zeilen „**Screen-IDs:**“ der Abschnitte und `frontend/e2e/screens.ts`; die Prüfung ohne `--write` bricht ab, wenn eine Screen-ID fehlt, unbekannt ist oder die Tabelle veraltet ist.

<!-- handbook-check:screens:start -->
| Screen-ID | Titel | Abschnitt | Route oder Ort |
|---|---|---|---|
| Willkommen | Willkommen und Anmeldung | 2.1 | `/welcome` |
| Keycloak | Keycloak-Anmeldung | 2.2 | Anmeldedienst unter eigener Adresse des Betreibers |
| Datenschutz | Datenschutzhinweise | 2.3 | `/settings/privacy` |
| Erstgespraech | Erstgespräch mit dem Agenten | 2.4 | `/onboarding`, `/onboarding/form` |
| ErstgespraechZusammenfassung | Erstgespräch: Zusammenfassung | 2.4 | `/onboarding`, `/onboarding/form` |
| ErstgespraechFormular | Erstgespräch: Formular | 2.4 | `/onboarding/form` |
| Main | Dashboard | 3.1 | `/` |
| DashboardLeer | Dashboard: leer | 3.1 | `/` |
| GymAuswahl | Dashboard: Gym-Auswahl | 3.1 | `/` |
| Statistik | Statistik | 3.2 | `/statistics` |
| Historie | Trainingshistorie | 3.3 | `/history` |
| HistorieDetail | Historie: Detail | 3.3 | `/history`, `/history/:id` |
| Training | Aktives Training | 4.1 | `/workout` |
| TrainingHinweis | Training: Hinweis vor dem Start | 4.1 | `/workout` |
| TrainingRueckfrage | Training: Rückfrage per Sprache | 4.1 | `/workout` |
| TrainingEinseitig | Training: einseitig | 4.1 | `/workout` |
| TrainingHalten | Training: Halten auf Zeit | 4.1 | `/workout` |
| TrainingIntervall | Training: Intervall | 4.1 | `/workout` |
| TrainingAusdauer | Training: Ausdauer | 4.1 | `/workout` |
| TrainingUeberspringen | Training: Übung überspringen | 4.1 | `/workout` |
| Pause | Training: Pause | 4.2 | `/workout` |
| PauseBenachrichtigung | Pausen-Benachrichtigung | 4.2 | `/workout` |
| TrainingBeenden | Training beenden | 4.1 | `/workout` |
| Ergebnis | Ergebnis nach dem Training | 4.3 | `/result/:id` |
| Plaene | Planübersicht | 5.1 | `/plans` |
| PlanMenue | Pläne: Menü | 5.1 | `/plans` |
| Programm | Mein Programm | 5.5 | `/program` |
| Planvorschlag | Planvorschlag prüfen | 5.6 | `/program/proposal` |
| PlanAblehnen | Planvorschlag ablehnen | 5.6 | `/program/proposal` |
| PlanBearbeiten | Plan bearbeiten | 5.2 | `/plans/new` |
| UebungAuswahl | Plan: Übung auswählen | 5.2 | `/plans/new`, `/plans/:id` |
| Konfigurator | Übungs-Konfigurator | 5.3 | `/plans/:id/exercise/:planExerciseId`, `/plans/:id/group/:groupId` (Gruppe) |
| Erfassungsart | Konfigurator: Erfassungsart | 5.3 | `/plans/:id/exercise/:planExerciseId`, `/plans/:id/group/:groupId` (Gruppe) |
| Bibliothek | Übungsbibliothek | 6.1 | `/exercises` |
| BibliothekLeer | Bibliothek: kein Treffer | 6.1 | `/exercises`, `/exercises/new` |
| UebungDetail | Bibliothek: Übung | 6.1 | `/exercises`, `/exercises/new` |
| UebungNeu | Bibliothek: neue Übung | 6.1 | `/exercises/new` |
| GeteilterPlan | Geteilter Plan | 5.4 | `/share/:token` |
| KiTrainer | KI-Trainer | 7.1 | `/coach` |
| KiTrainerLeer | KI-Trainer: leer | 7.1 | `/coach` |
| KiTrainerOffline | KI-Trainer: offline | 7.1 | `/coach` |
| Ernaehrung | Ernährung | 8.1 | `/nutrition` |
| ErnaehrungEintrag | Ernährung: Eintrag | 8.1 | `/nutrition` |
| Einstellungen | Einstellungen | 10.1 | `/settings` |
| EinstellungenKontrahenten | Einstellungen: Kontrahenten | 11.16 | `/settings/rivals` |
| EinwilligungWiderrufen | Einwilligung widerrufen | 11.16 | `/settings/rivals`, `/rivals/blocked` |
| Profil | Fitnessprofil | 10.2 | `/profile` |
| ProfilBearbeiten | Fitnessprofil bearbeiten | 10.2 | `/profile` |
| GymSuche | Gym-Suche | 9.1 | `/gyms` |
| Gym | Gym-Seite | 9.2 | `/gyms/:id`, `/gyms/:id/history` |
| HomegymTeilen | Homegym teilen | 9.6 | `/share/gym/:token` (Vorschau eines geteilten Homegyms) |
| GymVerlauf | Gym: Verlauf | 9.2 | `/gyms/:id`, `/gyms/:id/history` |
| GymNameOrt | Gym einrichten 1: Name und Ort | 9.3 | `/gyms/new` |
| GymHersteller | Gym einrichten 2: Hersteller | 9.3 | `/gyms/new`, `/gyms/:id/manufacturers`, `/gyms/:id/template`, `/gyms/:id/stock`, `/gyms/:id/setup`, `/gyms/:id/copy/:sourceId` |
| GymAbhakliste | Gym einrichten 3: Abhakliste | 9.3 | `/gyms/new`, `/gyms/:id/manufacturers`, `/gyms/:id/template`, `/gyms/:id/stock`, `/gyms/:id/setup`, `/gyms/:id/copy/:sourceId` |
| GymEinrichten | Gym einrichten: Gerät hinzufügen | 9.3 | `/gyms/new`, `/gyms/:id/manufacturers`, `/gyms/:id/template`, `/gyms/:id/stock`, `/gyms/:id/setup`, `/gyms/:id/copy/:sourceId` |
| GeraetNeu | Gerät erfassen: Übungen zuordnen | 9.4 | `/gyms/:id/equipment/new` |
| GeraetBearbeiten | Gerät bearbeiten | 9.5 | `/gyms/:id/equipment/:equipmentId` |
| Kontrahenten | Kontrahenten: Übersicht | 11.1 | `/rivals`, `/rivals/all` |
| KontrahentenPausiert | Kontrahenten: pausiert | 11.1 | `/rivals`, `/rivals/all` |
| KontrahentenLeer | Kontrahenten: leer | 11.2 | `/rivals` |
| KontrahentenAlle | Kontrahenten: Alle | 11.1 | `/rivals`, `/rivals/all` |
| KontrahentDetail | Kontrahent: Detail | 11.3 | `/rivals/:id` |
| KontrahentBeenden | Kontrahent: Verbindung beenden | 11.3 | `/rivals/:id` |
| KontrahentBlockieren | Kontrahent: blockieren | 11.3 | `/rivals/:id` |
| KontrahentMelden | Kontrahent: melden | 11.3 | `/rivals/:id` |
| Reaktion | Reaktion wählen | 11.14 | Blatt, auch über `/rivals?event=…` |
| Benachrichtigung | Benachrichtigungen Kontrahenten | 11.15 | Systembenachrichtigung des Geräts |
| KontrahentenEinwilligung | Einwilligung 1/3: Was geteilt wird | 11.4 | `/rivals/consent` |
| KontrahentenEinwilligung2 | Einwilligung 2/3: So sehen dich andere | 11.5 | `/rivals/consent` (Schritt 2) |
| KontrahentenEinwilligung3 | Einwilligung 3/3: Reaktionen an dich | 11.6 | `/rivals/consent` (Schritt 3) |
| Verbinden | Hinzufügen: Code zeigen | 11.7 | `/rivals/connect` |
| VerbindenPausiert | Hinzufügen: Code pausiert | 11.7 | `/rivals/connect` |
| VerbindenBestaetigen | Verbinden: bestätigen | 11.8 | `/rivals/connect` |
| VerbindenWarten | Verbinden: warten | 11.9 | `/rivals/connect` |
| VerbindenErfolg | Hinzufügen: verbunden | 11.8 | `/rivals/connect` |
| VerbindenFehler | Verbinden: Fehler | 11.10 | `/rivals/connect` |
| ScannenStart | Verbinden: Code scannen | 11.11 | `/rivals/connect` |
| Scannen | Verbinden: Kamerabild | 11.12 | `/rivals/connect` |
| Zahlencode | Verbinden: Zahlencode | 11.13 | `/rivals/connect` |
| Admin | Administration: Prüfliste | 12.1 | `/admin/review` |
| AdminModeration | Administration: Moderation | 12.2 | `/admin/moderation` |
| AdminHerstellerquellen | Administration: Herstellerquellen | 12.3 | `/admin/manufacturer-sources` (Herstellerquellen, Ausbaustufe 2) und `/admin/catalog` (Gerätekatalog) |
| AdminKi | Administration: KI-Konfiguration | 12.6 | `/admin/ai`, `/admin/exercises`, `/admin/plan-update`, `/admin/kpis`, `/admin/privacy`, `/admin/invitations`, `/admin/users`, `/admin/health`, `/admin/metrics`, `/admin/config`, `/admin/loggers` |
| AdminReaktionen | Administration: Reaktionsvorlagen | 12.4 | `/admin/reactions` |
| Stil | Stil: Neon Flow | 1.1 | `/design` |
| Logo | Logo und App-Icons | 1.1 | `/design` |
| Tokens | Design-Tokens | 1.1 | `/design` |
<!-- handbook-check:screens:end -->
