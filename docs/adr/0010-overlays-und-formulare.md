# ADR 0010: Sheets, Dialoge, Aktionsleiste und Formulare

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #35 (Schritt 12 von 115), Epic #4 Designsystem
- Anforderungen: NFA-01, NFA-07 · TNFA-10
- Bezug: ADR 0009 (Basisbausteine), docs/04 §4.1, §4.2, §6, §7 · Artboards `PlanMenue`, `TrainingBeenden`, `ErnaehrungEintrag`, `Main`

## Kontext

Für Rückfragen, Menüs, Erfassungsmasken und Einstellungen fehlten Bausteine mit Fokusfalle, Esc, Rückgabe des Fokus und Zurück-Geste. Diese Dinge selbst zu bauen ist fehleranfällig; Angular Material passt optisch nicht zu „Neon Flow“.

## Entscheidung

### Angular CDK statt eigener Overlay-Logik

`@angular/cdk` **22.2.7** (MIT, Angular-Team, ohne Laufzeitabhängigkeiten außer `tslib`/`parse5`). Genutzt werden nur `dialog`, `overlay`, `portal`, `menu` und `a11y`; der Rest fällt beim Tree-Shaking weg. 22.3.0 ist jünger als die Wartezeit von 7 Tagen (ADR 0002), der Peer-Bereich `^22` passt; Dependabot hebt an. Material bleibt draußen. `overlay-prebuilt.css` (rund 3 kB) steht in `angular.json` vor den eigenen Stilen.

### Sheet und Dialog sind ein Baustein

`SheetService.open(Komponente, { label, data })` liefert `{ result, close }`. Unter 900 px (Stufe L) ist es ein Bottom Sheet am unteren Rand, ab 900 px ein zentrierter Dialog bis 560 px Breite; beim Drehen oder Verbreitern wechselt die Position ohne neues Öffnen. Die Hülle `SheetContainer` erweitert `CdkDialogContainer` (Fokusfalle, `aria-modal`, Fokus zurück, Esc) und ergänzt oben einen Griff: Antippen schließt, Ziehen ab 96 px nach unten schließt. Der Griff ist eine Schaltfläche mit Namen, das Wischen also nur Abkürzung. Seit #258 (ADR 0113) lädt `SheetService` den CDK-Dialog erst beim ersten Öffnen; Inhalte nehmen `SheetRef` und `SHEET_DATA` (`shared/ui/sheet/sheet-ref.ts`) statt `DialogRef` und `DIALOG_DATA`.

`ConfirmService.confirm()` baut darauf auf und liefert nur bei ausdrücklicher Bestätigung `true`. Gefahraktionen bekommen `danger`; `requireText` verlangt die Eingabe eines Worts (Kontolöschung, FA-ADM).

### Zurück-Geste

`BackStackService` (core/navigation) legt für jedes offene Sheet einen Historieneintrag mit derselben URL an. Die Zurück-Geste schließt das oberste Sheet statt die Seite zu wechseln (docs/04 §7). Schließt sich das Sheet anders, nimmt `history.back()` den Eintrag wieder heraus; der Router sieht dieselbe URL und navigiert nicht. Startet eine Navigation im Router, schließen offene Sheets ohne Eingriff in die Historie. Weil `history.back()` erst verzögert wirkt, legt der Stapel einen neuen Eintrag erst an, wenn das eigene Zurückspringen angekommen ist; sonst ginge die Zurück-Geste nach „Sheet schließt, Rückfrage öffnet“ (Training abbrechen, docs/04 §5) an der Rückfrage vorbei aus der Seite. #36 nutzt denselben Stapel für Detailbereich und Training.

### Aktionsleiste, Menü, Tooltip

- `gp-action-bar`: auf dem Smartphone eine Glas-Pille 20 px über der Navigation, ab Stufe L statisch und rechtsbündig.
- `[gpMenuTriggerFor]`, `[gpMenu]`, `[gpMenuItem]` umhüllen CDK Menu (Rollen, Pfeiltasten, Esc). Lange Aktionslisten auf dem Smartphone sind ein Sheet (Artboard `PlanMenue`), das Menü ist für kurze Listen und große Bildschirme.
- `[gpTooltip]` erfüllt WCAG 1.4.13: erscheint nach 300 ms oder sofort beim Fokus, bleibt beim Darüberfahren, schließt mit Esc auch dann, wenn der Fokus woanders liegt (ein Esc schließt nur den Hinweis, nicht ein Sheet darunter), `aria-describedby` nur solange sichtbar. Tooltips ergänzen nur, sie tragen nie die einzige Information.

### Formulare

- `gp-field` mit `input|textarea|select[gpInput]`: Beschriftung oben, „(Pflichtfeld)“ als Text, Hinweis und Fehler unter dem Feld und per `aria-describedby` verknüpft, Fehler in einem Live-Bereich, `aria-invalid`. Uhrzeit über `<input type="time">`, damit die Systemauswahl erscheint. Schrift 16 px, sonst zoomt iOS.
- `gp-switch` (Checkbox mit `role="switch"`, Zustand zusätzlich als „An“/„Aus“), `gp-segmented` (Radiogruppe mit beweglichem Tab-Stopp und Häkchen), `gp-weekdays` (sieben Umschalter mit `aria-pressed`, ISO 1 bis 7, Namen aus `Intl` in der gewählten Sprache), `gp-tabs` mit `[gpTabPanel]` (WAI-ARIA Tabs).
- Alle Eingaben sind über `model()` bindbar und zugleich `ControlValueAccessor` (`ModelValueAccessor`), also auch mit Reactive Forms nutzbar.
- Stile gemeinsamer Klassen (`.gp-input`, Overlay-Klassen) liegen in `styles/_forms.scss` und `styles/_overlay.scss`, weil CDK die Overlays außerhalb der Komponenten anhängt.

### Prüfung

Komponententests mit Testing Library und axe für Sheet (Esc, Griff, Wischen, Zurück, Fokus zurück), Rückfrage (Wortbestätigung), Feld, Schalter, Segmente, Wochentage, Reiter, Menü und Tooltip. Die Musterseite `/dev/ui` zeigt die Artboards `PlanMenue`, `ErnaehrungEintrag` und `TrainingBeenden` (Rückfrage) als Nachbau, dazu die Kontolöschung mit Wortbestätigung, alle Formularelemente, Menü und Tooltip. Sichtprüfung bei 360 und 1280 px.

## Folgen

- Bei 320 px Breite sind die Wochentagsschaltflächen rund 45 px breit, also knapp unter 48 px; Höhe 48 px, Abstand 4 px. Das gilt nach WCAG 2.5.8 (24 px) als ausreichend; Einstellungen (#51) nutzen die Auswahl nicht im Training.
- Das Startpaket wächst durch CDK auf rund 300 kB (Warnschwelle 250 kB, Fehler bei 1 MB). Die Fachseiten werden ab #36 nachgeladen; spätestens dann prüfen wir das Budget neu.
