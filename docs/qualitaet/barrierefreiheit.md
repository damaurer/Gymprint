# Barrierefreiheit, Tastatur und Studio-Test

Nachweis zu #127 (NFA-01, NFA-07, TNFA-10, Klärung #23 Punkt 8), Entscheidungen in ADR 0100. Ziel ist WCAG 2.2
Stufe AA in beiden Designs, vollständig per Tastatur und mit Screenreader, und eine App, die im Studio mit einer
Hand, mit verschwitzten Fingern, bei hellem Licht und im Flugmodus funktioniert.

## Was automatisch geprüft wird

| Prüfung | Wo | Wie oft |
|---|---|---|
| axe (WCAG 2.0 bis 2.2 A und AA) in hell und dunkel | jeder E2E-Test nach dem Ende (`fixtures.ts`), dazu `expectAccessible` mitten in Fachtests und je Route in `e2e/accessibility.e2e.ts` | jeder Lauf, alle Geräteklassen |
| Umbruch wie beim Vergrößern: 320 CSS-Pixel (1.4.10, 1280 px bei 400 %) und 200 % Text bei 640 CSS-Pixeln (1.4.4, 1280 px bei 200 %); kein waagerechter Bildlauf, kein abgeschnittener Text | `accessibility.e2e.ts` „320 px und 200 % Text“ (Schrift-Tokens verdoppelt) | jede Route, Desktop-Chromium |
| Breiten 320 bis 1440 px ohne waagerechten Bildlauf | `layout.e2e.ts` | Desktop-Chromium |
| Fokus nicht verdeckt (2.4.11): 40 Tab-Schritte, jedes fokussierte Element liegt sichtbar und nicht unter Kopfzeile, Aktionsleiste oder Navigation | `accessibility.e2e.ts` je Route | alle Geräteklassen |
| „Zum Inhalt springen“ als erster Tab-Halt; Escape schließt Sheet und Dialog, Fokus kehrt zum Auslöser zurück | `accessibility.e2e.ts` „Tastatur“, `shell.spec.ts`, Sheet-Tests | jeder Lauf |
| Kontraste aller Token-Paare in hell und dunkel: Text 4,5:1, Bedienelemente und Fokusring 3:1, Kennzahlen im Training 7:1; Leuchteffekte zählen nicht | `frontend/tools/contrast.test.mjs` (`pnpm test:tokens`) | `pnpm test:ci` |
| Keine endlos laufende Animation bei `prefers-reduced-motion` oder „Bewegung reduzieren“ | `accessibility.e2e.ts` „Bewegung reduzieren“ | jeder Lauf |
| Kürzel widerspruchsfrei (keine doppelte Taste je Bereich, keine Überschneidung mit globalen Kürzeln), Einzeltasten abschaltbar | `shortcut.service.spec.ts` (`findConflicts`), `accessibility.e2e.ts` „Einzeltasten-Kürzel“ | `pnpm test:ci`, E2E |
| Anhang C und diese Prüfliste entsprechen Katalog und Tests | `frontend/tools/a11y.test.mjs` (`pnpm test:a11y`) | `pnpm test:ci` |
| Komponenten: Rollen, Namen, axe | `expectNoA11yViolations()` in den Komponententests | `pnpm test:ci` |

Leuchteffekte und fließendes Licht hängen an `styles/_effects.scss`; unter `prefers-reduced-motion: reduce` und
`data-motion="reduce"` (Einstellung „Bewegung reduzieren“, #51) stehen sie still. Ohne diese Einstellung laufen
nur dekorative Lichteffekte länger als 5 Sekunden; die Einstellung hält sie an (WCAG 2.2.2, Mechanismus über
die Einstellungen).

## Prüfpunkte je Bildschirm

Für jede Screen-ID gelten die Punkte aus docs/04 §7 und §8. axe deckt Kontraste, Namen, Rollen, Landmarken,
Überschriftenfolge, Zielgrößen (2.5.8) und ARIA ab; was axe nicht sieht, prüfen die gezielten Tests oben und
die manuellen Durchläufe unten.

| Punkt | Kriterium | Umsetzung |
|---|---|---|
| Kontrast | 1.4.3, 1.4.11 | Token-Paare im Kontrasttest, axe je Bildschirm in beiden Designs |
| Fokus sichtbar, nicht verdeckt | 2.4.7, 2.4.11 | Fokusring `--gp-color-action-text` (3:1 im Kontrasttest), `scroll-padding` über Kopfzeile, Aktionsleiste und Bottom-Navigation, Prüfung je Route |
| Überschriften und Landmarken | 1.3.1, 2.4.6 | Seitentitel `h1` im Rahmen, Inhalt ab `h2` (ADR 0011), `header`, `nav`, `main`, `aside` |
| Symbolschaltflächen beschriftet | 4.1.2 | `aria-label` bzw. `label` Pflicht (ADR 0008), axe `button-name` |
| Live-Bereiche | 4.1.3 | Pause nur Start und Ende, Satzabschluss im Bestätigungsband, KI-Antwort satzweise bzw. nach Abschluss (ADR 0074) |
| Status der KI-Schaltfläche als Text | 1.4.1 | Zustandstext neben dem Leuchten (#36) |
| Text 200 %, Umbruch auf einspaltig | 1.4.4, 1.4.10 | Prüfung je Route bei 320 px und mit doppelter Schrift bei 640 px |
| Alternativen zum Ziehen | 2.5.7 | Pfeiltasten am Ziehgriff, Alt+↑/↓ in der Zeile, jede Wischaktion im Menü |
| Mindestgröße der Ziele | 2.5.8 | 48 × 48 px, im Training 56 × 56 px (`--gp-touch-min`), axe `target-size` |
| Gleichbleibende Hilfe | 3.2.6 | „Hilfe“ und „Über Gymprint“ an derselben Stelle in den Einstellungen |
| Keine doppelte Eingabe | 3.3.7 | Formulare übernehmen Bekanntes (Profil, Erstgespräch, Gym-Daten), letzte Gewichte vorgeladen |
| Barrierefreie Anmeldung | 3.3.8 | Keycloak-Theme (#47) mit `autocomplete="username"`/`current-password`, Einfügen erlaubt, `keycloak.e2e.ts` mit axe |
| Einzeltasten-Kürzel | 2.1.4 | Schalter in den Einstellungen, siehe unten |

### Prüfliste je Screen-ID

Erzeugt aus `frontend/e2e/screens.ts` mit `pnpm a11y:docs`; `pnpm test:a11y` bricht, wenn eine der 88 IDs aus
`design/screens.md` fehlt oder ein genannter Test nicht existiert.

<!-- prüfliste:start -->
| Screen-ID | Titel | Geprüft durch | Ergebnis |
|---|---|---|---|
| Willkommen | Willkommen und Anmeldung | Route `/welcome` in `accessibility.e2e.ts` | axe ohne Befund |
| Keycloak | Keycloak-Anmeldung | `keycloak.e2e.ts` | axe ohne Befund |
| Datenschutz | Datenschutzhinweise | Route `/settings/privacy` in `accessibility.e2e.ts`, `privacy.e2e.ts` | axe ohne Befund |
| Erstgespraech | Erstgespräch mit dem Agenten | `onboarding.e2e.ts` | axe ohne Befund |
| ErstgespraechZusammenfassung | Erstgespräch: Zusammenfassung | `onboarding.e2e.ts` | axe ohne Befund |
| ErstgespraechFormular | Erstgespräch: Formular | Route `/onboarding/form` in `accessibility.e2e.ts`, `onboarding.e2e.ts` | axe ohne Befund |
| Main | Dashboard | Route `/` in `accessibility.e2e.ts`, `home.e2e.ts` | axe ohne Befund |
| DashboardLeer | Dashboard: leer | `home.e2e.ts` | axe ohne Befund |
| GymAuswahl | Dashboard: Gym-Auswahl | `gym-detection.e2e.ts` | axe ohne Befund |
| Statistik | Statistik | Route `/statistics` in `accessibility.e2e.ts`, `statistics.e2e.ts` | axe ohne Befund |
| Historie | Trainingshistorie | Route `/history` in `accessibility.e2e.ts`, `history.e2e.ts` | axe ohne Befund |
| HistorieDetail | Historie: Detail | `history.e2e.ts` | axe ohne Befund |
| TrainingHinweis | Training: Hinweis vor dem Start | `gym-detection.e2e.ts` | axe ohne Befund |
| Training | Aktives Training | `workout.e2e.ts` | axe ohne Befund |
| TrainingRueckfrage | Training: Rückfrage per Sprache | `voice-model.e2e.ts` | axe ohne Befund |
| TrainingEinseitig | Training: einseitig | `workout.e2e.ts` | axe ohne Befund |
| TrainingHalten | Training: Halten auf Zeit | `workout.e2e.ts` | axe ohne Befund |
| TrainingIntervall | Training: Intervall | `workout.e2e.ts` | axe ohne Befund |
| TrainingAusdauer | Training: Ausdauer | `workout.e2e.ts` | axe ohne Befund |
| TrainingUeberspringen | Training: Übung überspringen | `workout.e2e.ts` | axe ohne Befund |
| Pause | Training: Pause | `workout.e2e.ts` | axe ohne Befund |
| PauseBenachrichtigung | Pausen-Benachrichtigung | – | Ausnahme: Systembenachrichtigung des Betriebssystems, kein DOM der App; Text und Aktionen prüft devices.e2e.ts bzw. workout.e2e.ts, Screenreader im Protokoll |
| TrainingBeenden | Training beenden | `workout.e2e.ts` | axe ohne Befund |
| Ergebnis | Ergebnis nach dem Training | `workout.e2e.ts` | axe ohne Befund |
| Plaene | Planübersicht | Route `/plans` in `accessibility.e2e.ts`, `plans.e2e.ts` | axe ohne Befund |
| PlanMenue | Pläne: Menü | `plan-file.e2e.ts` | axe ohne Befund |
| Programm | Mein Programm | Route `/program` in `accessibility.e2e.ts`, `program.e2e.ts` | axe ohne Befund |
| Planvorschlag | Planvorschlag prüfen | `program-proposal.e2e.ts` | axe ohne Befund |
| PlanAblehnen | Planvorschlag ablehnen | `program-proposal.e2e.ts` | axe ohne Befund |
| PlanBearbeiten | Plan bearbeiten | Route `/plans/new` in `accessibility.e2e.ts`, `plans.e2e.ts` | axe ohne Befund |
| UebungAuswahl | Plan: Übung auswählen | `plans.e2e.ts` | axe ohne Befund |
| Konfigurator | Übungs-Konfigurator | `plans.e2e.ts` | axe ohne Befund |
| Erfassungsart | Konfigurator: Erfassungsart | `plans.e2e.ts` | axe ohne Befund |
| Bibliothek | Übungsbibliothek | Route `/exercises` in `accessibility.e2e.ts`, `exercises.e2e.ts` | axe ohne Befund |
| BibliothekLeer | Bibliothek: kein Treffer | `exercises.e2e.ts` | axe ohne Befund |
| UebungDetail | Bibliothek: Übung | `exercises.e2e.ts` | axe ohne Befund |
| UebungNeu | Bibliothek: neue Übung | Route `/exercises/new` in `accessibility.e2e.ts`, `exercises.e2e.ts` | axe ohne Befund |
| GeteilterPlan | Geteilter Plan | `share.e2e.ts` | axe ohne Befund |
| KiTrainer | KI-Trainer | Route `/coach` in `accessibility.e2e.ts`, `coach.e2e.ts` | axe ohne Befund |
| KiTrainerLeer | KI-Trainer: leer | `coach.e2e.ts` | axe ohne Befund |
| KiTrainerOffline | KI-Trainer: offline | `coach.e2e.ts` | axe ohne Befund |
| Ernaehrung | Ernährung | Route `/nutrition` in `accessibility.e2e.ts`, `nutrition.e2e.ts` | axe ohne Befund |
| ErnaehrungEintrag | Ernährung: Eintrag | `nutrition.e2e.ts` | axe ohne Befund |
| Einstellungen | Einstellungen | Route `/settings` in `accessibility.e2e.ts`, `settings.e2e.ts` | axe ohne Befund |
| EinstellungenKontrahenten | Einstellungen: Kontrahenten | Route `/settings/rivals` in `accessibility.e2e.ts`, `rivals.e2e.ts` | axe ohne Befund |
| EinwilligungWiderrufen | Einwilligung widerrufen | `rivals.e2e.ts` | axe ohne Befund |
| Profil | Fitnessprofil | Route `/profile` in `accessibility.e2e.ts`, `profile.e2e.ts` | axe ohne Befund |
| ProfilBearbeiten | Fitnessprofil bearbeiten | `profile.e2e.ts` | axe ohne Befund |
| GymSuche | Gym-Suche | Route `/gyms` in `accessibility.e2e.ts`, `gyms.e2e.ts` | axe ohne Befund |
| Gym | Gym-Seite | `gyms.e2e.ts` | axe ohne Befund |
| HomegymTeilen | Homegym teilen | `gyms.e2e.ts` | axe ohne Befund |
| GymVerlauf | Gym: Verlauf | `gyms.e2e.ts` | axe ohne Befund |
| GymNameOrt | Gym einrichten 1: Name und Ort | Route `/gyms/new` in `accessibility.e2e.ts`, `gyms.e2e.ts` | axe ohne Befund |
| GymHersteller | Gym einrichten 2: Hersteller | `gyms.e2e.ts` | axe ohne Befund |
| GymAbhakliste | Gym einrichten 3: Abhakliste | `gyms.e2e.ts` | axe ohne Befund |
| GymEinrichten | Gym einrichten: Gerät hinzufügen | `gyms.e2e.ts` | axe ohne Befund |
| GeraetNeu | Gerät erfassen: Übungen zuordnen | `gyms.e2e.ts` | axe ohne Befund |
| GeraetBearbeiten | Gerät bearbeiten | `gyms.e2e.ts` | axe ohne Befund |
| Kontrahenten | Kontrahenten: Übersicht | `rivals-overview.e2e.ts` | axe ohne Befund |
| KontrahentenPausiert | Kontrahenten: pausiert | `rivals.e2e.ts` | axe ohne Befund |
| KontrahentenLeer | Kontrahenten: leer | `rivals.e2e.ts` | axe ohne Befund |
| KontrahentenAlle | Kontrahenten: Alle | `rivals-overview.e2e.ts` | axe ohne Befund |
| KontrahentDetail | Kontrahent: Detail | `rivals-overview.e2e.ts` | axe ohne Befund |
| KontrahentBeenden | Kontrahent: Verbindung beenden | `rivals-privacy.e2e.ts` | axe ohne Befund |
| KontrahentBlockieren | Kontrahent: blockieren | `rivals-overview.e2e.ts` | axe ohne Befund |
| KontrahentMelden | Kontrahent: melden | `rivals-overview.e2e.ts` | axe ohne Befund |
| Reaktion | Reaktion wählen | `rivals-reactions.e2e.ts` | axe ohne Befund |
| Benachrichtigung | Benachrichtigungen Kontrahenten | – | Ausnahme: Systembenachrichtigung des Betriebssystems, kein DOM der App; Text und Aktionen prüft devices.e2e.ts bzw. workout.e2e.ts, Screenreader im Protokoll |
| KontrahentenEinwilligung | Einwilligung 1/3: Was geteilt wird | `rivals.e2e.ts` | axe ohne Befund |
| KontrahentenEinwilligung2 | Einwilligung 2/3: So sehen dich andere | `rivals.e2e.ts` | axe ohne Befund |
| KontrahentenEinwilligung3 | Einwilligung 3/3: Reaktionen an dich | `rivals.e2e.ts` | axe ohne Befund |
| Verbinden | Hinzufügen: Code zeigen | `rivals-connect.e2e.ts` | axe ohne Befund |
| VerbindenPausiert | Hinzufügen: Code pausiert | `rivals-connect.e2e.ts` | axe ohne Befund |
| VerbindenBestaetigen | Verbinden: bestätigen | `rivals-connect.e2e.ts` | axe ohne Befund |
| VerbindenWarten | Verbinden: warten | `rivals-connect.e2e.ts` | axe ohne Befund |
| VerbindenErfolg | Hinzufügen: verbunden | `rivals-connect.e2e.ts` | axe ohne Befund |
| VerbindenFehler | Verbinden: Fehler | `rivals-connect.e2e.ts` | axe ohne Befund |
| ScannenStart | Verbinden: Code scannen | `rivals-connect.e2e.ts` | axe ohne Befund |
| Scannen | Verbinden: Kamerabild | `rivals-connect.e2e.ts` | axe ohne Befund |
| Zahlencode | Verbinden: Zahlencode | `rivals-connect.e2e.ts` | axe ohne Befund |
| Admin | Administration: Prüfliste | `admin.e2e.ts`, `admin-exercises.e2e.ts` | axe ohne Befund |
| AdminModeration | Administration: Moderation | `admin-moderation.e2e.ts` | axe ohne Befund |
| AdminHerstellerquellen | Administration: Herstellerquellen | – | Ausnahme: Noch nicht gebaut; entsteht mit Ausbaustufe 2 (#131 ff.) und bekommt dort seinen E2E-Test |
| AdminKi | Administration: KI-Konfiguration | `admin-ai.e2e.ts` | axe ohne Befund |
| AdminReaktionen | Administration: Reaktionsvorlagen | `admin-rivals.e2e.ts` | axe ohne Befund |
| Stil | Stil: Neon Flow | Route `/design` in `accessibility.e2e.ts` | axe ohne Befund |
| Logo | Logo und App-Icons | Route `/design` in `accessibility.e2e.ts` | axe ohne Befund |
| Tokens | Design-Tokens | Route `/design` in `accessibility.e2e.ts` | axe ohne Befund |
<!-- prüfliste:ende -->

## Tastatur

Die Belegung steht nur im Katalog `frontend/src/app/core/shortcuts/shortcut-catalog.ts`. Daraus entstehen das
Auslösen (`ShortcutService.register(bereich, aktionen)`), die Übersicht hinter `?` und Anhang C des
Benutzerhandbuchs ([tastaturkuerzel.md](tastaturkuerzel.md), erzeugt mit `pnpm a11y:docs`). Tasten in
fokussierten Bedienelementen (Zahleneingabe, Karten im Planvorschlag, Zeilen im Plan, Chat-Eingabe, Escape in
Sheet und Dialog) stehen dort als eigene Bereiche, damit die Übersicht vollständig ist.

**Einzeltasten-Kürzel** (WCAG 2.1.4): `/`, `?`, `N`, `P`, `U`, `M` und die Leertaste im Training stören
Screenreader im Lesemodus und Spracheingabe. Der Schalter „Einstellungen › Darstellung › Einzeltasten-Kürzel“
(Standard an, synchronisiert wie alle Einstellungen) schaltet sie ab. Dann gelten nur Kürzel mit Strg bzw. ⌘ und
die Tasten im fokussierten Bedienelement; die Übersicht bleibt über „Tastaturkürzel anzeigen“ erreichbar.

## Manuelle Prüfungen

Diese Punkte brauchen echte Hilfsmittel, Geräte und Menschen und sind in der Cloud-Umgebung nicht durchführbar.
Sie sind als #260 erfasst und werden dort mit Datum, Gerät, Version und Befund eingetragen.

### Screenreader-Durchläufe

| Ablauf | NVDA (Windows, Firefox) | VoiceOver (iOS, installierte PWA) | VoiceOver (macOS, Safari) | TalkBack (Android, Chrome) |
|---|---|---|---|---|
| Anmeldung | offen | offen | offen | offen |
| Erstgespräch | offen | offen | offen | offen |
| Plan anlegen | offen | offen | offen | offen |
| Aktives Training mit Satzabschluss, Pause und Rückgängig | offen | offen | offen | offen |
| Historie | offen | offen | offen | offen |
| KI-Chat (Ansage satzweise bzw. nach Abschluss) | offen | offen | offen | offen |
| Planvorschlag prüfen | offen | offen | offen | offen |
| Gym pflegen | offen | offen | offen | offen |
| Kontrahenten verbinden per Zahlencode | offen | offen | offen | offen |
| Einstellungen und Konto löschen | offen | offen | offen | offen |

### Studio-Test (docs/04 §10)

Mindestens drei Personen, aktuelles Android-Gerät, aktuelles iPhone, iPad und Desktop-Browser, echtes Studio.

| Prüfung | Ergebnis |
|---|---|
| Training mit einer Hand | offen |
| Im Flugmodus | offen |
| Bei hellem Licht | offen |
| Mit Handschuhen bzw. feuchten Fingern | offen |
| Bildschirm bleibt wach | offen |
| Sprachbefehle im Lärm | offen |
| Kontrahenten mit zwei Telefonen (Android, iPhone) bei schlechtem Licht und Spiegelung, Zahlencode als Ersatz | offen |
| Reaktion aus der Benachrichtigung bei gesperrtem Bildschirm, Benachrichtigung mit verborgenen Details | offen |
| Jeder Bildschirm bei 320, 360, 390, 414, 740 (quer), 768, 1024, 1280 und 1440 px | offen (automatisch: 320 bis 1440 px ohne Bildlauf) |

## Befunde

Jeder Befund mit Screen-ID, Kriterium, Schwere und Lösung. Kleines wird direkt behoben, Größeres als eigenes
Issue mit Bezug auf #127.

| Screen-ID | Kriterium | Schwere | Befund | Lösung |
|---|---|---|---|---|
| Bibliothek, UebungNeu, Ernaehrung, Einstellungen, Profil | 2.4.11 Fokus nicht verdeckt | mittel | Per Tab fokussierte Listeneinträge und Schalter lagen unter Bottom-Navigation bzw. schwebendem Knopf | behoben: `scroll-padding-block` am Dokument (`styles/_base.scss`) |
| Statistik | 2.5.3 Beschriftung im Namen | mittel | Zeitraum-Chips zeigen „3 M“, heißen aber „3 Monate“ | behoben: Beschriftung ist der Name, voller Zeitraum als Beschreibung |
| Training, TrainingPause | 2.5.3 Beschriftung im Namen | mittel | Erledigte Sätze zeigten „Erledigt“, Bestleistung und Satzart, der Name enthielt sie nicht; „+30 s“ hieß „Pause um 30 Sekunden verlängern“ | behoben: Name beginnt mit dem sichtbaren Text („Satz 1: 60 kg × 10 erledigt, korrigieren“, „+30 s: Pause verlängern“) |
| Einstellungen (Übersicht der Kürzel) | 2.1.1 Tastatur (axe `scrollable-region-focusable`) | gering | Die lange Liste im Sheet ließ sich nicht per Tastatur scrollen | behoben: Übersicht fokussierbar und als Region benannt |
| Profil, Ernaehrung, Einstellungen, Stil/Tokens | 1.4.4 Text 200 % | mittel | Lange Wörter in Schalterzeilen und Abschnittstiteln sowie große Kennzahlen verbreiterten die Seite | behoben: Umbruch in `gp-switch`, Profil, Ernährung und Musterseite |
| alle | 2.1.4 Einzeltasten-Kürzel | mittel | `/`, `?`, `N`, `P`, `U`, `M` und Leertaste ließen sich nicht abschalten | behoben: Schalter „Einzeltasten-Kürzel“ |
| AdminHerstellerquellen | – | – | Bildschirm noch nicht gebaut | kommt mit Ausbaustufe 2 (#131 ff.) |
| alle | Screenreader, Studio-Test, reale Geräte | – | Nicht in der Cloud-Umgebung durchführbar | #260 |
