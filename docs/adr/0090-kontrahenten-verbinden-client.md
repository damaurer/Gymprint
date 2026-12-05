# ADR 0090: Kontrahenten verbinden im Client (Code zeigen, scannen, Zahlencode, bestätigen)

- Status: angenommen
- Datum: 28.11.2026
- Aufgabe: #117, Epic Kontrahenten-Modus (#19)
- Anforderungen: FA-RIVAL-04, FA-RIVAL-05, FA-RIVAL-06, FA-RIVAL-07, FA-RIVAL-19 · E-68, E-70 · Abnahmekriterium 29 (Verbinden) · docs/04 §5.22 · docs/07 11.10 · Klärung #23 Punkt 1
- Bezug: ADR 0089 (Server des Verbindens) · ADR 0088 (Einwilligung, Guards) · ADR 0010 (Sheets) · ADR 0051 (keine Bibliothek für Grafiken)

## Kontext

Der Server aus #116 (ADR 0089) gibt Token, Zahlencode und Ereignisse vor. Der Client muss den QR-Code alle 10 Sekunden wechseln, ohne zu flackern, darf keinen Scan verpassen, zeigt den Code nur im Vordergrund, startet die Kamera nur auf ausdrücklichen Wunsch und muss auch ohne Kamera und ohne `BarcodeDetector` (Firefox, Safari auf dem Desktop, ältere Android-WebViews) funktionieren.

## Entscheidung

### Bausteine

- Regeln rein und testbar in `core/rivals/rival-pairing.ts` (Fehlerarten, Restzeiten, Link nur mit Token im Fragment, `tokenFromScan` nur für Links dieses Hosts auf `/rivals/connect`, `serverClockOffset`/`localDeadlines`), Aufrufe in `RivalPairingService` (`core/rivals/rival-pairing.service.ts`, Ereignisstrom über den `SseParser` des Trainers).
- Ablauf je Bildschirm in `ConnectFlow` (`features/rivals/connect-flow.ts`), Bildschirm `RivalConnect` unter `/rivals/connect` mit `RivalCodeDisplay`, `RivalScanner`, `RivalCodeEntry` und dem Sheet `RivalPairingSheet` (Bestätigen, Warten, Erfolg, Fehler; über `SheetService`, ab 900 px Dialog).
- Einstieg bis zur Übersicht (#120): „Kontrahent hinzufügen“ in Einstellungen → Kontrahenten, nur bei eingeschaltetem Modus. Nach dem Erfolg geht es nach `AFTER_CONNECT` (`/settings/rivals`); #120 stellt das auf die Übersicht um. Vor dem Navigieren schließt das Sheet seinen Verlaufseintrag (`BackStackService.beforeNavigation`), sonst nähme dessen `history.back()` die Navigation zurück.

### Code zeigen

- Der Code erscheint nur, solange der Ereignisstrom offen ist (erstes Ereignis `open` nach der Antwort 200). So kann kein Scan geschehen, dessen `scanned` niemand hört. Bricht der Strom ab, verbindet der Client neu (0,5 bis 10 Sekunden); ein 4xx beendet das. Zusätzlich fragt der Client während Bestätigen und Warten alle 4 Sekunden `GET /{id}` ab, falls ein Ereignis fehlt.
- Wechsel: 2 Sekunden vor dem Wechsel holt der Client das nächste Token und berechnet den QR-Pfad vorab; getauscht wird nach 10 Sekunden in einem Schritt. Ein neuer Zahlencode in dieser Antwort erscheint sofort, weil der Server den bisherigen schon beim Ausstellen verwirft. Ein Zähler je Anzeige verwirft verspätete Antworten. Der Ring läuft als CSS-Animation je Zyklus und entfällt bei reduzierter Bewegung (Text dann „wechselt laufend“).
- Uhren: Der Abstand zwischen Server- und Gerätezeit wird einmal je Anzeige aus der ersten Antwort bestimmt (Tokenende minus 15 Sekunden gegen den Empfangszeitpunkt). Alle späteren Zeiten (Code gültig noch, Ende der Anzeige) rechnet der Client mit diesem Abstand um. Jede Antwort einzeln umzurechnen geht nicht, weil der Server das Tokenende am Ende der Anzeige kürzt.
- Ausblenden: `visibilitychange` und `blur` blenden den Code aus und beenden die Anzeige auf dem Server (`DELETE`); Antippen beginnt eine neue. Nach 5 Minuten oder bei `rival-pairing-display-ended` „Anzeige pausiert“, nach 429 „Gerade zu oft angezeigt“ mit Wartezeit aus `Retry-After`. Offline sind Code und Kamera gesperrt. Solange der Code sichtbar ist, hält `WakeLockService` den Bildschirm an; im dunklen Design erinnert ein Hinweis an die Helligkeit.
- Ab Stufe M (Tablet, Desktop) stehen QR-Code und Zahlencode nebeneinander in einer zentrierten Karte.
- Der QR-Code liegt immer auf weißer Fläche mit fast schwarzen Modulen (neue Tokens `--gp-color-code-*`, in beiden Designs gleich, Paare im Kontrasttest), weil Kameras invertierte Codes schlechter lesen.

### Scannen und Zahlencode

- Die Kamera startet erst über „Kamera öffnen“ (`getUserMedia` mit Rückkamera) und stoppt beim Schließen, beim Wechsel in den Hintergrund und beim Verlassen. Verweigert oder fehlend: Hinweis mit Weg zum Zahlencode.
- Lesen über `BarcodeDetector`, wenn er `qr_code` kann, sonst über jsQR auf einem verkleinerten Bild (höchstens 640 px, alle 150 ms). Fremde Codes zeigen „Das ist kein Gymprint-Code.“
- Ein Link aus der Kamera-App öffnet `/rivals/connect#<token>`: Das Token wird sofort aus der Adresse entfernt (`history.replaceState`) und eingelöst. Ohne Einwilligung führt der Guard vorher zum Einschalten (`?next=connect`); das Token geht dabei verloren, die Person scannt nach dem Einschalten neu. Die Umleitung des Guards ersetzt dabei die Adresse; das Token bleibt nicht im Verlauf (E2E prüft Zurück).
- Meldet der Server `not-connected` am Ende der 2 Minuten (bis 2 Sekunden davor), zeigt das Sheet „Zeit abgelaufen“ statt „Nicht verbunden“. Verlässt die Person den Bildschirm mit offenem Vorgang, zieht der Client die Zustimmung zurück.
- Zahlencode: sechs Felder als eine Gruppe mit eigener Zifferntastatur (kein Systemtastaturwechsel, Einfügen erlaubt), geprüft direkt nach der sechsten Ziffer.

### Bibliotheken

- `uqr` 0.1.3 (MIT, ohne Abhängigkeiten, ESM, wenige KB gzip) erzeugt die Modulmatrix; gezeichnet wird ein einzelner SVG-Pfad ohne `innerHTML` (CSP).
- `jsqr` 1.4.0 (Apache-2.0, ohne Abhängigkeiten, etwa 45 KB gzip, CommonJS, daher in `allowedCommonJsDependencies`) nur als Rückfall ohne `BarcodeDetector`. Gepflegt wird es kaum noch, ist aber klein, ohne Installationsskript und gut erprobt; wird es ein Problem, ersetzt es `zxing-wasm`.
- Beide werden erst beim ersten Bedarf geladen (eigene Chunks); das initiale Budget bleibt unverändert (174,1 KB von 250 KB).

## Begründung

- Ein QR-Generator selbst geschrieben (Reed-Solomon, Masken) wäre mehr Code als `uqr` und schwerer zu prüfen; ein Decoder ohne Bibliothek ist nicht sinnvoll.
- Den Code an den offenen Strom zu binden ist einfacher und sicherer als nachträgliches Suchen nach Vorgängen, die die zeigende Person verpasst hat.

## Folgen

- Offen und nur von Hand prüfbar: Scannen mit echter Kamera auf Android (Chrome, `BarcodeDetector`) und iPhone (Safari, jsQR), Helligkeit im dunklen Design, Bildschirmsperre. Die E2E-Tests decken Zahlencode, Abbruch, Fehler, Ausblenden und den Link ohne Einwilligung mit drei Personen ab, die Kamera nur bis zur verweigerten Freigabe.
- „Anzeige pausiert“ prüft der E2E-Test über eine vorgespielte Antwort `rival-pairing-display-ended`, nicht über 5 echte Minuten.
- #118 bis #120 hängen Benachrichtigungen, Übersicht und Verwaltung an; `AFTER_CONNECT` zeigt dann auf die Übersicht.
