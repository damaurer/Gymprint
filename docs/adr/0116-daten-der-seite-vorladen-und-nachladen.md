# ADR 0116: Daten der Seite vorladen, Nebensächliches nachladen

- Status: angenommen
- Datum: 06.12.2026
- Aufgabe: #280 (Folge von #258 und #278)
- Anforderungen: TNFA-01 · NFA-02 · FA-DASH-08
- Bezug: ergänzt ADR 0114 (Vorabladen je Route) und nimmt deren verworfene Variante „Dashboard bzw. Snapshot im HTML vorladen“ mit Cookies statt URL-Angaben wieder auf · ADR 0049 (Dashboard) · ADR 0025 (Abgleich) · ADR 0099 (Leistung)

## Kontext

Nach #278 lagen im Leistungstest (`frontend/e2e/performance.e2e.ts`, gedrosselt wie Lighthouse „mobile“) noch drei Seiten über 2,5 s: `/` 2,9 bis 3,5 s, `/workout` 2,8 bis 2,9 s und `/gyms/:id` 2,9 bis 3,0 s. Die Zeitachsen zeigten:

- **Startseite:** Rivalen-Karte, Programmvorschlag, „anderes Gym“ und die Ernährung des Tages wurden mit dem ersten Bild gebaut (rund 0,6 s CPU bei vierfacher Drosselung). Danach wartete die Seite auf `GET /api/dashboard` und, für den Leerzustand eines neuen Kontos, auf die ganze Erstbefüllung (`/api/sync/snapshot`), beides erst nach dem Start von Angular angefragt.
- **Training:** Ohne laufendes Training zeigt `/workout` nur einen Leerzustand, lud aber den ganzen Trainingsbildschirm (`Training` mit Sheets, Timer, Sprachsteuerung) mit.
- **Gym-Seite:** Sheets (Menü, Stammdaten, Melden, Teilen, Gerät hinzufügen), Verlauf und die Liste der ausführbaren Übungen lagen im ersten Paket; `GET /api/gyms/{id}` startete erst nach dem Öffnen der lokalen Datenbank.

## Entscheidung

- **Nachladen mit `@defer`:** Auf der Startseite die Karten `gp-rival-card`, `gp-program-proposal`, `gp-other-gym-card` und `gp-nutrition-today` (`on idle`); in `/workout` der Baustein `gp-training` (`on immediate`, erst bei laufendem Training, bis dahin das Gerüst); auf der Gym-Seite `gp-executable-list` und der eingebettete Verlauf (`on idle`). `route-preload.mjs` folgt nur statischen Importen, die nachgeladenen Teile stehen deshalb nicht mehr in den Vorabladehinweisen.
- **Sheets erst beim Öffnen laden:** Die Gym-Seite importiert Menü, Stammdaten, Melden und Teilen per `import()` beim Klick; `EquipmentAdder` liegt in einer eigenen Datei (`equipment-adder.ts`) und lädt `EquipmentAddSheet` ebenso. Offline liegen die Dateien im Vorab-Cache des Service Workers.
- **Daten der Seite im HTML vorladen** (`RoutePreloads.dataFetches`): für Angemeldete, nur Abfragen, die die App beim Start ohnehin stellt, mit genau derselben Adresse:
  - `GET /api/sync/snapshot` auf jeder Seite, solange die lokale Kopie unvollständig ist,
  - `GET /api/dashboard?zone=<Zeitzone>` auf der Startseite unter derselben Bedingung (Angular kodiert `+` als `%2B`, `/` bleibt),
  - `GET /api/gyms/{id}` auf der Gym-Seite (online fragt `GymStore.load` immer den Server; die Anfrage startet jetzt vor dem Öffnen der Datenbank).
- **Zwei Cookies als Hinweis für den Server** (ein Jahr, `SameSite=Lax`, ohne Personenbezug, wie `gymprint-lang`): `gymprint-zone` mit der Zeitzone des Geräts (`PreferencesService`) und `gymprint-local=1`, solange die lokale Kopie vollständig ist (`SyncService.run` setzt bzw. löscht ihn bei jedem Abgleich). Fehlt `gymprint-local`, rechnet auch `DashboardService` schon vor dem Öffnen der Datenbank mit einer unvollständigen Kopie und nimmt die vorgeladene Antwort.
- **Leerzustand vom Server:** `GET /api/dashboard` liefert `empty` (keine Einheit, kein trainierbarer Plan, kein laufendes Training). Während der Erstbefüllung zeigt die Startseite damit `DashboardLeer` sofort (`DashboardService.emptyOnServer`), statt auf den Snapshot zu warten; danach gilt wieder die lokale Kopie.
- `PROVISIONAL` in `performance.e2e.ts` ist leer.

## Verworfen

- **Dashboard immer vorladen:** Bei vollständiger lokaler Kopie fragt die App `GET /api/dashboard` nicht ab; jeder Start der Startseite hätte den Server umsonst rechnen lassen.
- **Zeitzone aus dem Profil statt aus dem Gerät:** Die Startseite rechnet Tagesgrenzen dort, wo das Gerät ist (ADR 0049); eine andere Adresse als die der App lädt doppelt.
- **Merker der lokalen Kopie im `localStorage`:** Der Server sieht ihn nicht, und der gespeicherte Zustand der E2E-Tests trüge ihn ohne die IndexedDB mit.

## Folgen

- Gemessen (Sandbox, vier Läufe nacheinander, `--workers=1`): `/` 2,26–2,56 s, `/workout` 2,09–2,21 s, `/gyms/:id` 2,23–2,30 s, `/plans` 1,9–2,2 s, `/history` 1,8–2,0 s, `/coach` 2,2–2,25 s, `/nutrition` 2,0–2,25 s; TBT überall unter 30 ms. Initiales JavaScript 172 KB gzip. Die Startseite liegt am nächsten an der Grenze; der erste Lauf nach dem Start des Servers ist am langsamsten.
- Ein laufendes Training erscheint einen Netzweg später (der Baustein lädt, sobald das Training gelesen ist); der Service Worker hat ihn nach dem ersten Besuch im Cache.
- Zwei Cookies mehr; die Datenschutzhinweise nennen jetzt alle Cookies der App (Sitzung, CSRF, Sprache, Zeitzone, Merker der lokalen Kopie). Die neue Fassung braucht eine Veröffentlichung in der Administration.
- `auth.setup.ts` entfernt `gymprint-local` aus dem gespeicherten Zustand, weil die IndexedDB nicht dazugehört; jeder Testkontext beginnt wie ein neues Gerät.
- Neue Seitendaten im HTML nur über `RoutePreloads.dataFetches` und nur, wenn die App die Abfrage sicher und mit derselben Adresse stellt; sonst lädt der Browser doppelt und meldet eine ungenutzte Vorabladung.
