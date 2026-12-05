# ADR 0025: Synchronisation im Client und Offline-Anzeige

- Status: angenommen
- Datum: 26.11.2026
- Aufgabe: #50 (Schritt 27 von 115), Epic #6 Offline-Kern und Synchronisation
- Anforderungen: FA-PWA-03 · FA-PWA-04 · FA-PWA-05 · NFA-04
- Bezug: docs/02 §3.6 · docs/04 §4.1, §6 · ADR 0013 (Service Worker) · ADR 0023 (Server) · ADR 0024 (lokale Datenhaltung)

## Kontext

Die lokale Datenbank und die Warteschlange stehen (ADR 0024), der Server nimmt Operationen an und liefert Änderungen (ADR 0023). Es fehlt der Dienst, der beides selbstständig verbindet, und die Anzeige, damit die Person jederzeit weiß, ob sie offline ist, was aussteht und was ihre Entscheidung braucht.

## Entscheidung

### Ablauf (`SyncService`)

1. **Erstbefüllung:** Ohne gespeicherte Folge-Nummer lädt der Client `GET /api/sync/snapshot`. Er übernimmt alle Objekte der lokal bekannten Tabellen und merkt sich `seq`. Lokale Objekte, die weder auf dem Server noch in der Warteschlange stehen, entfernt er, weil sie woanders gelöscht wurden.
2. **Senden:** Die Warteschlange geht in Reihenfolge raus, je Stapel höchstens 200 Operationen. Vorher bekommen sie den Status `sending` und einen erhöhten Versuchszähler. Nach einem Absturz gehen `sending`-Einträge erneut raus; die Idempotenz verhindert doppelte Wirkung.
3. **Abholen:** `GET /api/sync/changes` liefert die Änderungen ab der Folge-Nummer seitenweise. Nach jeder Seite speichert der Client die neue Nummer in derselben Transaktion wie die Daten.

Eingehende Stände überschreiben nie Felder, die noch in der Warteschlange stehen. Diese behalten ihren lokalen Wert und ihre Feld-Uhr. Ein lokal gelöschtes Objekt bleibt gelöscht. Ein Löschen vom Server gewinnt immer.

### Antworten

| Status | Client |
|---|---|
| `APPLIED` | Eintrag raus, Serverstand und Version übernehmen. Bei `discardedFields` zusätzlich ein Hinweis „älter als auf dem Server“. |
| `CONFLICT` | Eintrag raus, Serverstand übernehmen, Konflikt mit beiden Fassungen speichern. |
| `DISCARDED` | Eintrag raus, Objekt lokal löschen, Hinweis „auf einem anderen Gerät gelöscht“. |
| `REJECTED` | Status `failed`, Hinweis mit Fehlerschlüssel. Spätere Operationen am selben Objekt warten, bis die Person den Hinweis quittiert. Ausnahme `dependencyFailed`: bleibt einfach `pending`. |
| `FAILED` | Bleibt `pending`, der Lauf endet mit Wiederholung. |

Konflikte, Verworfenes und Ablehnungen liegen in der Tabelle `conflicts` (Schemaversion 2). Ihre Anzahl zeigt die Statuszeile.

### Auslöser

- Die Datenbank ist offen, das Gerät online und die Sitzung gültig (auch nach Wiederverbindung und erneuter Anmeldung).
- 2 Sekunden nach der letzten lokalen Änderung, gebündelt.
- Rückkehr in den Vordergrund (`visibilitychange`) und alle 5 Minuten im Vordergrund.
- Background Sync (siehe unten).

Läuft schon ein Abgleich, folgt direkt danach ein zweiter, damit Änderungen während des Laufs nicht liegen bleiben.

### Fehler

- Kein Netz (Status 0): Das Gerät gilt als offline (`ConnectivityService`). Meldet der Browser selbst keine Verbindung, kommt der nächste Versuch mit der Wiederverbindung. War nur der Server nicht erreichbar (WLAN ohne Internet, Neustart), versucht es der Abgleich mit wachsendem Abstand weiter, denn erst eine Antwort des Servers hebt „offline“ wieder auf.
- 401: Die Statuszeile bietet „Erneut anmelden“ (#42), lokal bleibt alles. Danach geht es weiter.
- 403 `consent-required`: Der Interceptor führt zur Einwilligung (#45).
- Sonst (5xx, 429, `FAILED`): Die Wartezeit beginnt bei 2 s und verdoppelt sich je Fehler bis höchstens 5 Minuten. Davon wird zufällig 50 bis 100 % genommen, damit nach einem Ausfall nicht alle Geräte gleichzeitig kommen. Keine Operation verlässt die Warteschlange ohne Antwort des Servers.

### Background Sync

- Nach jeder lokalen Änderung meldet die App den Tag `gymprint-sync` an, wo der Browser es kann (Chromium).
- Ist die App offen, schickt der Service Worker ihr nur eine Nachricht.
- Ist sie geschlossen, liest er Name der Datenbank und CSRF-Token aus `gymprint-session` und überträgt die Warteschlange selbst, ohne Dexie. Die Antworten wertet er nicht aus. Beim nächsten Öffnen sendet die App dieselben Operationen erneut, und der Server wiederholt die gespeicherten Ergebnisse (Idempotenz). So gibt es die Auswertung nur einmal, in der App.
- Bei 5xx meldet der Service Worker einen Fehler, und der Browser versucht es später.
- Ohne Background Sync (Safari, Firefox) gleicht die App beim nächsten Öffnen ab.

### Anzeige

- **Statuszeile (#36):** Offline-Zustand, nicht übertragene Änderungen und Konflikte. Antippen öffnet das Sheet „Abgleich“ mit dem letzten Abgleich, einem Hinweis bei gescheitertem Versuch, der Liste der Konflikte und „Jetzt abgleichen“.
- **Konflikt-Sheet (`ConflictService`, `shared/ui/conflict`):** zwei Fassungen nebeneinander, eine wählen. Ein allgemeiner Baustein; Felder kommen schon übersetzt und formatiert herein, Pläne nutzen ihn in #59.
  - „Diese Fassung behalten“ schreibt die eigene Fassung als neue Operation auf Basis des Serverstands.
  - „Diese Fassung übernehmen“ behält den Serverstand.
- **`gpOnlineOnly`:** deaktiviert eine Schaltfläche offline und zeigt den Grund direkt darunter, verknüpft über `aria-describedby`. Links fängt die Direktive offline ab.
- **KI-Trainer:** Offline zeigt der Bereich den Leerzustand `KiTrainerOffline`.

### Entwicklung und E2E

Im Profil `dev` gilt für `sync-snapshot` eine Grenze von 1000 je Stunde. Fast jeder E2E-Test startet mit leerem IndexedDB und lädt den Stand neu; 10 je Stunde wären sofort aufgebraucht.

## Folgen

- Fachmodule brauchen nur ihre lokale Tabelle (ADR 0024) und ihren `SyncHandler` auf dem Server. Abgleich, Konflikte und Anzeige laufen ohne weiteren Code.
- Für bessere Konflikttexte geben die Module später Feldnamen und Formatierung mit. Bis dahin zeigt das Sheet die Feldnamen.
- Der E2E-Test „Änderung offline auf Gerät A erscheint nach Wiederverbindung auf Gerät B“ braucht eine echte synchronisierte Entität und kommt mit den Einstellungen in #51. Bis dahin decken die Unit-Tests des `SyncService` den Ablauf gegen nachgebildete Serverantworten ab.
