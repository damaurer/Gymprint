# ADR 0113: Erster Seitenaufbau angemeldet

- Status: angenommen (Ziel noch nicht erreicht, siehe Folgen)
- Datum: 05.12.2026
- Aufgabe: #258 (Engpass aus #126)
- Anforderungen: TNFA-01 · NFA-02
- Bezug: ADR 0010 (Overlays, `SheetService`) · ADR 0011 (App-Rahmen) · ADR 0014 (Leistungsbudget im Browser) · ADR 0055 (Übungsbibliothek im Client) · ADR 0099 (Leistung und Lasttests)

## Kontext

Der Leistungstest `frontend/e2e/performance.e2e.ts` misst gedrosselt wie Lighthouse „mobile“ (4× CPU, 150 ms, 1,6 Mbit/s) den ersten Besuch ohne Cache. Angemeldet lagen alle Bildschirme bei 3,8 bis 5,4 s statt unter 2,5 s. Die Zeitachse von `/` zeigte nacheinander: `main.js` mit Schriften, dann Grundtexte, `GET /api/account` und `GET /api/account/consent`, erst danach die Lazy-Chunks des Rahmens, danach die der Startseite und eine dritte Welle; parallel lud die Übungsbibliothek (315 KB) und die CDK-Module für Dialoge (rund 30 KB gzip), obwohl beim Start kein Sheet offen ist.

## Entscheidung

- **Route vorwärmen** (`core/performance/route-warmup.ts`): `main.ts` ruft vor dem Start der App `warmUpRoute(routes, location.pathname)`. Es geht die Routen wie der Router durch (`:param`, leerer Pfad, `pathMatch`) und ruft dieselben `loadComponent`/`loadChildren` sofort auf, Kindrouten gleich nach ihren Routendateien. Der Router findet danach die Module fertig vor. Bereichstexte (`withAreaTranslations`, erkannt über `areaOf`) lädt `provideRouteWarmup` beim Start der App parallel zu Sitzung und Einwilligung. Guards entscheiden weiter allein über den Zugang.
- **Merker „angemeldet“** (`core/auth/session-hint.ts`, `gymprint.signedIn` im `localStorage`): Gesetzt beim Laden des Kontos und beim Start der Anmeldung, gelöscht bei 401 und beim Abmelden. Ohne Merker wärmt `warmUpRoute` nichts hinter `signedInGuard` vor, damit Gäste den Rahmen nicht laden. Er ist kein Sicherheitsmerkmal.
- **Rahmen im main-Bundle:** `Shell` wird nicht mehr nachgeladen (Abweichung von ADR 0011, „Rahmen selbst nachgeladen“). Er braucht jeder angemeldete Bildschirm außer dem Training; nachgeladen kostete er rund 20 Anfragen. Initiales JavaScript steigt von 182 auf 209 KB gzip (Budget 250 KB), `/welcome` bleibt unter 2,5 s.
- **Sheets ohne CDK beim Start:** `SheetService` lädt Dialog, Overlay und Hülle (`sheet-opener.ts`) erst beim ersten `open()` und nach der ersten Seite im Leerlauf vor. Sheet-Inhalte nehmen `SheetRef` und `SHEET_DATA` aus `shared/ui/sheet/sheet-ref.ts` statt `DialogRef` und `DIALOG_DATA` (ein Import aus `@angular/cdk/dialog` zieht das ganze Modul samt Overlay und Scrolling mit). Wird ein Sheet geschlossen, bevor es erschienen ist, gilt das als Abbruch.
- **Hintergrundabzüge nach der ersten Seite:** `FirstRenderService.done` wird nach dem Ende der ersten Navigation und einer ruhigen Phase wahr (spätestens nach 6 s). Die Übungsbibliothek gleicht sich erst danach ab und schreibt in Stapeln zu 200 Übungen, damit keine langen Tasks entstehen. Bildschirme, die sie brauchen, rufen `refresh()` weiterhin selbst.
- **Schriften ohne `preload`:** Die beiden `<link rel="preload">` für Inter und Space Grotesk entfallen. Sie teilten sich die Leitung mit `main.js`; mit `font-display: swap` erscheint Text sofort, die Schriften folgen über das CSS.

## Verworfen

- **Chunks nach dem Build neu aufteilen** (rolldown mit `entriesAware` über die Ausgabe von Angular): weniger, größere Dateien, aber im Versuch falsche Ausführungsreihenfolge („Class extends value undefined“); mit `strictExecutionOrder` fällt `main` auseinander. Der Chunk-Optimierer von Angular ist nicht einstellbar.
- **Ganze Startseite ins main-Bundle:** über 250 KB gzip.

## Folgen

- Gemessen (Sandbox, zwei Läufe): `/welcome` 2,4 s; `/` 3,5–3,7 s, `/workout` 3,7–3,8 s, `/plans` 3,2 s, `/history` 2,8 s, `/coach` 3,1–3,2 s, `/nutrition` 3,0–3,2 s, `/gyms/:id` 4,2–4,4 s; TBT überall unter 200 ms. Vorher 4,1–5,4 s.
- Das Ziel 2,5 s ist angemeldet noch nicht erreicht. Der verbleibende Engpass sind rund 25 bis 45 kleine Lazy-Chunks je Bildschirm: Über HTTP/1.1 mit 150 ms je Anfrage und sechs Verbindungen dauert das allein über eine Sekunde, dazu rund 300 ms Rendern bei vierfacher Drosselung. `/gyms/:id` wartet zusätzlich auf die Gym-Daten vom Server, `/workout` lädt die großen Trainingsbausteine. Die vorläufigen Grenzen in `performance.e2e.ts` (`PROVISIONAL`) sind auf die neuen Messwerte gesenkt; `/welcome` hält das Budget und steht dort nicht mehr.
- Neue Sheets nehmen `SheetRef`/`SHEET_DATA`, nie `@angular/cdk/dialog` (sonst kommt der Dialog wieder in die erste Ladewelle).
