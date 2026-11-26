# ADR 0036: Plan teilen per Link und geteilten Plan übernehmen

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #62 (Schritt 39 von 115), Epic #8 Trainingspläne und Konfigurator
- Anforderungen: FA-PLAN-08 · FR-10 · E-06 · E-07 · TNFA-05
- Bezug: docs/01 §4.3 · docs/02 §3.3 (SharedPlan), §3.6 (Teilen) · docs/04 §5.13 · docs/07 5.4 · ADR 0006 (Ratenbegrenzung) · ADR 0023 (Synchronisation) · ADR 0031 (eigene Übungen) · ADR 0033 (Trainingspläne)

## Kontext

Mitglieder sehen einander nicht (E-07). Ein Link ist der einzige Weg, einen Plan weiterzugeben (E-06). Der Link soll offline entstehen, widerrufbar und optional befristet sein und nicht verraten, wer geteilt hat. Wer ihn übernimmt, bekommt eine unabhängige Kopie samt der benötigten eigenen Übungen (FR-10).

## Entscheidung

### Token und Datenmodell

- Das Gerät erzeugt das Token mit `crypto.getRandomValues` (128 Bit, Base64url, 22 Zeichen) und eine UUID für den Link. Der Server erfährt nur die SHA-256-Prüfsumme (Hex) und speichert nur sie. Das Token steht nur im Link; das Gerät zeigt es einmal an und behält es nicht. Wer den Link verliert, legt einen neuen an.
- Entität `SharedPlan` (Tabelle `shared_plan`, Modul `plan`): Eigentümer, Plan, Prüfsumme (eindeutig), Momentaufnahme als JSON-Text, Hinweis (bis 200 Zeichen), Ablauf, widerrufen. Mit dem Plan werden seine Links gelöscht (Fremdschlüssel); die Geräte erfahren es über die Änderungsfolge.
- Die Momentaufnahme entsteht auf dem Server beim Registrieren aus dem Plan, wie er dann auf dem Server steht: Name, Beschreibung, Tags, geschätzte Dauer, Übungen wie im Protokoll und unter `ownExercises` die Definitionen der verwendeten eigenen, nicht vorgeschlagenen Übungen. Spätere Änderungen am Plan wirken nicht auf den Link. Was vor dem Teilen offline geändert wurde, steht in der Warteschlange davor und ist dabei.

### Synchronisation

- `SharedPlanSyncHandler`, Entität `shared-plan` (Bindestrich, weil das Protokoll nur `[a-z][a-z0-9-]*` erlaubt). Felder im Patch: `planId`, `tokenHash`, `note`, `expiresAt`, `revoked`.
- Nach dem Anlegen ändert sich nur `revoked`, und nur auf `true`. Ein anderer Wert für die übrigen Felder ist `error.validation`; `revoked: false` von einem älteren Stand ändert nichts. Regel `FIELD_LATEST_WINS` ohne gespeicherte Zeitpunkte, weil es nichts abzuwägen gibt.
- Ein fremder oder unbekannter Plan ergibt 404. Eine schon vergebene Prüfsumme ist `error.validation`. Ablauf höchstens 366 Tage in der Zukunft; die Oberfläche bietet nie, 7 und 30 Tage.
- Der Stand für das Gerät enthält `planId`, `note`, `expiresAt`, `revoked`, `createdAt`, nicht die Prüfsumme und nicht die Momentaufnahme. Lokal liegt der Link in der Tabelle `shared-plan` (Schema 7, Index `planId`).

### Vorschau und Übernahme

- `POST /api/shared-plans/preview` und `POST /api/shared-plans/accept`, beide nur angemeldet und online. Das Token steht im Rumpf, nicht im Pfad, damit es in keinem Zugriffsprotokoll landet. Gemeinsame Ratenbegrenzung `shared-plans` je Person (30 je Stunde) gegen Durchprobieren.
- Unbekannte, abgelaufene und widerrufene Tokens und Tokens in falscher Form ergeben dieselbe Antwort: 404 `error.share.unavailable`.
- Die Vorschau zeigt Name, Beschreibung, Tags, Dauer, den Hinweis und die Übungen mit Namen und Sätzen. Sie enthält keine Angabe zur teilenden Person, keine IDs ihres Plans oder ihrer Planübungen und keine IDs ihrer eigenen Übungen.
- Die Übernahme legt unter einer vom Gerät erzeugten ID eine Kopie mit Herkunft `shared` an. Planübungen und Gruppen bekommen neue UUIDs. Eine Wiederholung mit derselben ID (verlorene Antwort) ändert nichts. Für jede Übung (`ExerciseService.adoptShared`):
  1. Ist sie für die Person verwendbar (Übung für alle, inzwischen vorgeschlagen, oder die eigene), bleibt sie.
  2. Sonst wird eine vorhandene gleiche Übung verwendet: eine eigene der Person oder eine für alle mit gleichem deutschen oder englischen Namen (normalisiert wie die Suche, `ExerciseSearchText`). Ähnliche, aber nicht gleiche Namen reichen nicht, damit keine falsche Übung im Plan landet.
  3. Sonst entsteht eine neue eigene Übung aus der Definition in der Momentaufnahme.
- Plan und Übungen erreichen die Geräte über die Änderungsfolge; der Client gleicht nach der Übernahme ab und öffnet den Plan.

### Oberfläche

- `PlanMenue` bekommt „Teilen“. Das Sheet bietet Ablauf und Hinweis, danach den Link über die Web Share API, sonst „Link kopieren“. Offline erklärt es, dass der Link nach dem Abgleich funktioniert. Darunter stehen die eigenen Links des Plans mit Zustand (wartet auf Abgleich, aktiv, abgelaufen, widerrufen) und „Widerrufen“.
- `/share/:token` liegt außerhalb des Rahmens, damit der Bildschirm auch ohne Anmeldung erscheint („Anmelden, um den Plan zu übernehmen“). `AccountService.login(returnTo)` merkt sich den Pfad im `sessionStorage`; der Server leitet nach der Anmeldung auf `/`, und `signedInGuard` führt einmalig zurück. Nur eigene Pfade (kein `//host`). Die Einwilligung prüft `consentGuard` auch für diese Route.

### Daten der Person

- `SharedPlanDataContributor` (Abschnitt `sharedPlans`, `UserDataOrder.SHARED_PLANS` = 55): Export der Links mit Momentaufnahme, ohne Prüfsumme. Kein Import, weil eine Datei kein Token enthält. Bei der Kontolöschung werden die Links vor den Plänen gelöscht.

## Konsequenzen

- Das Teilen von Homegyms (Epic Gyms) kann dasselbe Muster nutzen: Token auf dem Gerät, Prüfsumme auf dem Server, neutrale 404.
- Ein Link lässt sich nach dem Erstellen nicht erneut anzeigen, auch nicht auf dem erzeugenden Gerät. Das ist Absicht: Das Token liegt so nirgends gespeichert.
- Verworfen: das Token im Klartext auf dem Server und im Pfad der API. Beides hätte es in Datenbank und Zugriffsprotokolle gebracht.
- Verworfen: die Momentaufnahme auf dem Gerät erstellen. Dann müsste der Server dem Gerät die Übungsdefinitionen glauben und eigene Übungen anderer Personen ungeprüft übernehmen.
