# ADR 0100: Barrierefreiheit über die ganze App, Tastaturkürzel und Studio-Test

- Status: angenommen
- Datum: 02.12.2026
- Aufgabe: #127 (Schritt 104 von 115), Epic #20 Qualität, Betrieb und Start
- Anforderungen: NFA-01, NFA-07 · TNFA-10 · Klärung #23 Punkt 8 · WCAG 2.2 Stufe AA
- Bezug: docs/qualitaet/barrierefreiheit.md (Nachweis, Prüfliste, Protokolle) · docs/qualitaet/tastaturkuerzel.md (Anhang C) · docs/04 §7, §8, §10 · ADR 0007 (Tokens) · ADR 0011 (Rahmen und Kürzel) · ADR 0014 (E2E und axe) · ADR 0026 (Einstellungen)

## Kontext

Bis #126 hat jede Aufgabe ihre eigenen Bildschirme mit axe geprüft. Offen war der Beleg über die ganze App: ob jede der 88 Screen-IDs geprüft ist, ob der Fokus irgendwo unter Kopfzeile oder Navigation verschwindet, ob bei 320 px und doppelter Schrift etwas abbricht und ob die Kürzel vollständig und widerspruchsfrei sind. Die Kürzel standen verteilt in den Komponenten; die Übersicht hinter `?` zeigte nur, was gerade angemeldet war, und Anhang C war ein Platzhalter. Einzeltasten wie `N` oder `/` ließen sich nicht abschalten (WCAG 2.1.4).

## Entscheidung

### Ein Katalog für alle Kürzel

- `frontend/src/app/core/shortcuts/shortcut-catalog.ts` ist die einzige Quelle der Belegung: Bereich, Taste, Aktion, Beschreibung (Übersetzungsschlüssel), `inInputs`, `notOnControls`. Die Datei hat keine Importe, damit Node sie für die Dokumentation lesen kann (Typen werden dabei nur entfernt).
- `ShortcutService.register(bereich, aktionen)` meldet die Aktionen eines Bereichs an; Tasten und Beschreibungen kommen aus dem Katalog. Ein Bereich kann nur einen Teil anmelden (der Rahmen `/`, die App `?`).
- Tasten, die nur im fokussierten Bedienelement gelten (Zahleneingabe, Karten im Planvorschlag, Zeilen im Plan, Chat-Eingabe, Escape in Sheet und Dialog), stehen als Bereiche der Art `element` im Katalog. Sie werden nicht über den Dienst ausgelöst, weil sie zum Verhalten des Bedienelements gehören (Radiogruppe, Spinbutton, CDK-Dialog), stehen aber in Übersicht und Anhang C. Die Regel „keine eigenen `keydown`-Listener am Dokument“ bleibt.
- Die Übersicht hinter `?` zeigt alle Bereiche, die gerade geltenden zuerst. Sie ist auch über „Einstellungen › Darstellung › Tastaturkürzel anzeigen“ erreichbar.
- `findConflicts` findet doppelte Tasten je Bereich und Tasten eines Dienst-Bereichs, die schon global belegt sind; der Komponententest verlangt eine leere Liste.
- `frontend/tools/shortcuts-doc.mjs` erzeugt daraus Anhang C (`docs/qualitaet/tastaturkuerzel.md`); `pnpm test:a11y` bricht, wenn die Datei nicht mehr passt. Die Kopie des Benutzerhandbuchs (docs/07, noch nicht im Repository) übernimmt diese Tabelle.

### Einzeltasten-Kürzel abschaltbar

- Neue Einstellung `singleKeyShortcuts` (synchronisiert wie alle Einstellungen der Person, Spalte `user_settings.single_key_shortcuts`, Standard an, im Export und Schema, LOCALlift-Umzug setzt sie nicht).
- Als Einzeltaste gilt jedes Kürzel aus einem Zeichen ohne Strg/⌘ oder Alt, die Leertaste eingeschlossen (`isSingleKey`). Ausgeschaltet gelten nur noch Kürzel mit Strg bzw. ⌘ und die Tasten im fokussierten Bedienelement; Enter und Pfeiltasten im Training bleiben, weil sie keine Zeichen sind.
- Der `ShortcutService` hält den Schalter als Signal und merkt sich den letzten Stand im Browser, damit er schon vor dem Öffnen der lokalen Datenbank gilt; der `SettingsService` setzt ihn aus dem gespeicherten Stand.

### Automatische Prüfung über die ganze App

- `frontend/e2e/screens.ts` ordnet jeder der 88 Screen-IDs eine Route, Fachtests oder eine begründete Ausnahme zu. `tools/a11y-checklist.mjs` prüft das gegen den Klickdummy und schreibt die Tabelle in `docs/qualitaet/barrierefreiheit.md`.
- `e2e/accessibility.e2e.ts` besucht jede Route: axe in beiden Designs, 40 Tab-Schritte mit der Prüfung „Fokus nicht verdeckt“ (Stufe AA: wenigstens ein Teil des Elements sichtbar), Umbruch bei 320 CSS-Pixeln und mit verdoppelten Schrift-Tokens bei 640 CSS-Pixeln, „Zum Inhalt springen“, Escape mit Fokus zurück, Schalter für Einzeltasten über zwei Geräte und keine endlos laufende Animation bei reduzierter Bewegung.
- Zustände ohne eigene Route (Training je Erfassungsart, Pause, Überspringen, Beenden) prüfen die Fachtests mit `expectAccessible` an der Stelle, an der sie entstehen.
- Der Kontrasttest prüft zusätzlich den Fokusring (3:1 auf allen Gründen und Bedienflächen) und farbigen Text auf Bedienflächen.

### Was „320 px und 200 %“ heißt

Gemessen wird, was Vergrößern im Browser tatsächlich ergibt: 1280 px bei 400 % sind 320 CSS-Pixel mit normaler Schrift (WCAG 1.4.10), 1280 px bei 200 % sind 640 CSS-Pixel mit doppelter Schrift (1.4.4). Die Schrift-Tokens stehen in px; die Prüfung verdoppelt deshalb alle `--gp-text-*` über das CSSOM (ein Stil-Element blockiert die CSP). 320 px mit zusätzlich doppelter Schrift entspräche 800 % und ist nicht verlangt. Waagerecht scrollende Leisten (Chips) sind erlaubt, solange die Seite selbst nicht scrollt.

### Befunde dieses Durchgangs, direkt behoben

- Fokus unter Bottom-Navigation und schwebenden Knöpfen (Bibliothek, Einstellungen, Ernährung, Profil): `scroll-padding-block` am Dokument um Kopfzeile, Navigation und einen Knopf.
- Zeitraum-Chips der Statistik: sichtbarer Text „3 M“, Name „3 Monate“ (2.5.3, Name enthält die Beschriftung nicht). Jetzt ist die Beschriftung der Name, der volle Zeitraum steht als Beschreibung (`title`).
- Erledigte Sätze und „+30 s“ in der Pause: Name enthielt den sichtbaren Text nicht (2.5.3); der Name beginnt jetzt damit.
- Übersicht der Kürzel im Sheet: scrollbarer Bereich ohne fokussierbares Element; die Übersicht ist selbst fokussierbar und als Region benannt.
- Umbruch bei 200 % Text: Schalterzeilen (`gp-switch`), Abschnittstitel im Profil, Kennzahl und Werte in der Ernährung, Musterseite.

### Manuelle Prüfungen

Screenreader-Durchläufe (NVDA, VoiceOver iOS und macOS, TalkBack), der Studio-Test mit drei Personen auf realen Geräten und die Sichtprüfung je Breite brauchen Menschen und Geräte. Vorlagen für die Protokolle stehen in `docs/qualitaet/barrierefreiheit.md`; die Durchführung ist #260.

## Folgen

- Neue Kürzel nur im Katalog, dann `pnpm a11y:docs`; neue Bildschirme bekommen einen Eintrag in `e2e/screens.ts`, sobald sie eine Screen-ID haben.
- Wer neue fest positionierte Leisten einführt, prüft, ob `scroll-padding-block` in `styles/_base.scss` noch reicht; die Fokusprüfung je Route zeigt es.
- Die Prüfung je Route läuft auf allen Geräteklassen, der Umbruch nur auf Desktop-Chromium; das verlängert die E2E-Suite um einige Minuten.
