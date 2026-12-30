# ADR 0011: App-Rahmen, Routen und Tastaturkürzel

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #36 (Schritt 13 von 115), Epic #4 Designsystem
- Anforderungen: FA-AI-13 · NFA-02, NFA-07
- Bezug: ADR 0010 (Sheets, Zurück-Stapel), docs/02 §4.1, §4.3 · docs/04 §3, §4, §7, §8, §9 · Klärung #23 Punkte 3, 6, 8 · Artboards `Main`, `MainTablet`, `Desktop`

## Entscheidung

### Rahmen (`src/app/layout`)

`Shell` enthält Sprunglink, Kopfzeile, Statuszeile, Inhalt (`<main>`, höchstens 1440 px) und die Hauptnavigation. Die Navigationsform wählt `BreakpointObserver`, weil sich dort die Struktur ändert. Alles andere regelt CSS.

| Stufe | Navigation | Kopfzeile |
|---|---|---|
| S, M (bis 899 px) | Bottom-Navigation: Home, Pläne, KI-Schaltfläche in der Mitte, Ernährung, Einstellungen; Abstand für den Home-Indikator | haftend, 56 px plus Sicherheitsbereich, links Zurück oder Logo, Titel in Großbuchstaben, rechts höchstens eine Aktion |
| L (ab 900 px) | Schiene: Logo, KI-Schaltfläche oben, Home, Pläne, Kontrahenten (bei eingeschaltetem Modus), Ernährung, Einstellungen | Bereichsüberschrift im Inhalt |
| XL (ab 1200 px) | Seitenleiste: Logo mit Schriftzug, Home, Pläne, Statistik, Kontrahenten mit Zähler, Ernährung, Einstellungen, KI-Trainer mit Zustand als Text, unten Konto und Abmelden; rechts Platz für das KI-Seitenpanel (#101) | wie L |

- Statistik steht nur in der Seitenleiste (Klärung #23 Punkt 6, in docs/04 §4.3 nachgetragen). Die Glocke entfällt (Punkt 3).
- Seiten beschreiben sich über `Route.data` (`PageData`): Titel als Übersetzungsschlüssel, Ziel des Zurück-Pfeils (auch als Funktion der Parameter), `brand` für die Startseite. Der Titel ist das `h1` der Seite; Fachseiten beginnen bei `h2`. Nach jedem Seitenwechsel liegt der Fokus auf dem `h1`, und der Fenstertitel lautet „Titel · Gymprint“ (`TranslatedTitleStrategy`).
- Die eine Aktion rechts in der Kopfzeile setzt eine Seite mit `*gpHeaderAction`.
- `ShellStateService` hält, was Fachbereiche später füllen: KI-Zustand (#101), Kontrahenten-Modus und ungelesene Mitteilungen (#115 ff.), Offline, ausstehende Änderungen, Konflikte (#50) und Update (#38).
- Abmelden verweist bis #42 auf `/logout` von Spring Security.

### Nur der Inhalt scrollt (29.12.2026)

Auf dem iPhone verschob das Scrollen des Dokuments die Bottom-Navigation: Die Leiste von Safari fährt ein und aus, und am Seitenende federt die ganze Seite nach. Deshalb steht der Rahmen mit Bottom-Navigation (S, M) fest im Fenster, und nur seine Spalte (`[data-gp-scroller]`) scrollt. Ab Stufe L scrollt weiter das Dokument.

- Den Scrollstand je Seite führt `keepPageScroll` (`layout/page-scroll.ts`): neue Seite oben, Zurück und Vor wie vorher. Wer den Scrollstand braucht, nimmt `[data-gp-scroller]`, nicht `window`.
- `viewport-fit=cover` in `index.html`: Erst damit reicht die Leiste bis an den unteren Rand und `env(safe-area-inset-…)` liefert auf dem iPhone Werte. Jede Seite ohne Rahmen hält ihren Abstand selbst ein, seitlich über `--gp-page-margin`.
- Folge: Das Neuladen durch Ziehen nach unten im Browser entfällt auf diesen Stufen.

### Zoom in der PWA (30.12.2026)

Lange Namen von Gym oder aktueller Übung und Sätze mit Bestleistung machten den Trainingsbildschirm breiter als das Display, vor allem auf einem zugeklappten Foldable (344 px). Der Browser lässt eine zu breite Seite herauszoomen, Timer, Karten und Daumenzone passten dann nicht mehr zueinander.

- `minimum-scale=1` in `index.html`: Keine Seite wird kleiner als das Display. Vergrößern bleibt möglich (WCAG 1.4.4), also kein `maximum-scale` und kein `user-scalable=no`.
- Im Training der installierten App (`display-mode: standalone`) ist das Zoomen mit zwei Fingern ganz aus (`touch-action` in `_reset.scss`), weil es dort nur versehentlich passiert. Wer vergrößern will, nutzt den Zoom des Systems oder öffnet das Training im Browser.
- Namen aus Daten (Gym, Übung) kürzen oder umbrechen, nie die Seite verbreitern; das Training beschneidet zusätzlich waagerecht (`overflow-x: clip`).

### KI-Schaltfläche

`gp-ai-button` ist ein Link zu `/coach` mit vier Zuständen: bereit (kreisender Verlauf der KI-Farben), arbeitet (blau), Aktion nötig (gelb), Fehler (rot). Der zugängliche Name nennt immer den Zustand („KI-Trainer, Aktion nötig: Planvorschlag“), in der Seitenleiste steht er zusätzlich sichtbar. Bei „Bewegung reduzieren“ steht der Ring still (Token `--gp-motion-ring`). Langes Drücken (500 ms) meldet `longPress` und navigiert nicht. Bis zur Spracheingabe (#114) öffnet es den Chat.

### Statuszeile

`gp-status-bar` hat Eingänge für Offline, ausstehende Änderungen, Konflikte und Update. Sie ist nur bei Bedarf sichtbar, ihr Live-Bereich steht aber immer im DOM, damit neue Hinweise angesagt werden. Antippen meldet `details`, „Neu laden“ meldet `update`.

### Routen und Nachladen

Alle Routen aus docs/02 §4.3 sowie `/statistics` existieren. Jeder Bereich hat eine eigene Routendatei unter `features/<bereich>/<bereich>.routes.ts` und wird per `loadChildren` erst beim Aufruf geladen. Bis zur Fachaufgabe zeigt er einen Platzhalter. Der Rahmen selbst gehört seit #258 zum main-Bundle (ADR 0113), weil jeder angemeldete Bildschirm außer `/workout` ihn braucht. Während ein Bereich lädt, zeigt der Rahmen ein Skeleton mit `aria-busy`. Guards ergänzen #42, #44, #45 und #115.

Gemessen in einem Produktionsbuild mit vierfach gedrosselter CPU und 40 ms Antwortzeit: Ein Bereichswechsel dauert beim ersten Aufruf rund 250 ms, danach 100 bis 150 ms (NFA-02: unter 300 ms). Das Startpaket hat 318 kB (85 kB übertragen); die Warnschwelle von 250 kB bleibt überschritten, bis #39 das Leistungsbudget festlegt.

### Liste und Detail

`gp-list-detail` zeigt ab Stufe L Liste und Detail im Verhältnis 1 : 2, darunter entweder Liste oder Detail. Das Detail ist eine Kindroute (`/history/:id`, `/gyms/:id`, `/rivals/:id`). Damit funktionieren Links und Neuladen, und die Zurück-Geste schließt den Detailbereich ohne eigenen Eintrag im Zurück-Stapel (docs/04 §7: Sheet, Detail, Bildschirm).

### Zurück-Geste im Training

`BackStackService.intercept(onBack)` fängt die Zurück-Geste ab, solange eine Seite steht. Das Training fragt mit `ConfirmService` nach, statt unbemerkt zu verlassen; `leave()` geht danach wirklich zurück. War die Seite der Einstieg in die App (Direktaufruf, Neuladen, PWA-Start), führt `leave()` zur Startseite, statt die App zu verlassen. Der Platzhalter von `/workout` nutzt das schon, #65 übernimmt es.

### Tastaturkürzel

`ShortcutService.register({ title, shortcuts })` meldet die Kürzel eines Bereichs an und gibt die Abmeldung zurück. Es gelten folgende Regeln:

- Später angemeldete Gruppen gewinnen bei gleicher Taste.
- In Eingabefeldern und hinter einem offenen Dialog lösen Kürzel nicht aus, außer mit `inInputs` (z. B. Enter im Chat).
- `Ctrl` steht für Strg und ⌘.

Global gelten `/` (Suche der Seite, sonst Übungsbibliothek; meldet der Rahmen an) und `?` (Übersicht als Sheet, erst beim ersten Aufruf geladen). `?` meldet die Wurzelkomponente an (`registerHelpShortcut`), damit die Übersicht auch im Training ohne Rahmen erreichbar ist; Gruppen mit gleichem Titel fasst die Übersicht zusammen. Die übrige Belegung aus Klärung #23 Punkt 8 melden die Bereiche selbst an: Training (#65), Chat (#101), Planvorschlag (#108), Plan bearbeiten (#59). Zahleneingaben haben ihre Tasten schon (ADR 0009).

## Folgen

- Bei 320 px stehen die Beschriftungen der Bottom-Navigation in 10 px, ab 360 px in 11 px, damit „Einstellungen“ in ein Fünftel passt.
- jsdom wertet keine Medienabfragen aus. Die Sichtbarkeit von Liste und Detail ab 900 px ist deshalb in der Sichtprüfung belegt (320, 390, 600, 900, 1200 und 1440 px), nicht im Komponententest.
