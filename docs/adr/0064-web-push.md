# ADR 0064: Web-Push-Infrastruktur und Berechtigungen

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #91 (Schritt 68 von 115), Epic #12 Benachrichtigungen und Erinnerungen
- Anforderungen: FA-NOTI-02, FA-NOTI-04, FA-NOTI-05, FA-NOTI-06, FA-SET-09 · docs/02 §3.3 (PushSubscription), §3.8 · docs/03 A10, B4, B9 · Benutzerhandbuch 10.1
- Bezug: ADR 0013 (Service Worker) · ADR 0017 (Sitzung, CSRF im Service Worker) · ADR 0021 (Uhr) · ADR 0027 (Datenauskunft und Kontolöschung)

## Kontext

Erinnerungen (#92), Planvorschläge, Antworten des KI-Trainers und der Kontrahenten-Modus brauchen Benachrichtigungen, die auch bei geschlossener App ankommen. Bisher gab es nur lokale Benachrichtigungen aus der offenen App (#66). Web Push verlangt drei Dinge: ein Abonnement je Browser beim Push-Dienst des Herstellers, VAPID (RFC 8292) zur Anmeldung des Servers und eine verschlüsselte Nutzlast (RFC 8291).

## Entscheidung

### Bibliothek oder eigene Umsetzung

Wir bauen den Versand selbst, mit JCA und dem JDK-`HttpClient`, ohne neue Abhängigkeit. Geprüft wurde `nl.martijndwars:web-push`:

- Die letzte Version (5.1.1) ist von 2021, das Projekt wird nicht mehr gepflegt.
- Sie zieht BouncyCastle, Apache HttpAsyncClient und jose4j mit, also drei weitere Bausteine für Trivy und Dependabot.
- Ihre Schnittstelle kennt weder `Urgency` noch `Topic` sauber und behandelt Antworten des Push-Dienstes nicht.

Die eigene Umsetzung ist klein:

- `WebPushEncryption` setzt RFC 8291 mit `aes128gcm` um (ECDH auf P-256, HKDF mit HMAC-SHA256, AES-128-GCM, ein Datensatz). Geprüft wird sie gegen den Testvektor aus RFC 8291 Anhang A (`WebPushEncryptionTest`).
- `VapidKeys` signiert das JWT mit `SHA256withECDSAinP1363Format` (ES256, `aud` = Ursprung des Endpoints, `exp` 12 Stunden, `sub` = Kontakt).
- Das JWT wird je Push-Dienst eine Stunde wiederverwendet.

### Abonnements (Modul `notification`)

- **Tabelle:** `push_subscription` (`OwnedEntity`) mit Endpoint (eindeutig), `p256dh`, `auth`, Gerätebezeichnung (z. B. „Pixel 8 · Chrome“), Plattform, Sprache der App und letzter Zustellung.
- **Endpunkte** unter `/api/push`:
  - `GET vapid-public-key`: 503 `push-unavailable`, wenn keine Schlüssel eingerichtet sind.
  - `POST subscriptions`: anlegen oder erneuern.
  - `GET subscriptions`: eigene Geräte, ohne Endpoint und Schlüssel.
  - `DELETE subscriptions/{id}`.
  - `POST test`: 202, an alle oder ein Gerät.
- **Anlegen und Erneuern:**
  - Mit `id` erneuert das Gerät sein bekanntes Abonnement (beim Öffnen der App). Mit `previousEndpoint` erneuert der Service Worker nach `pushsubscriptionchange`, die Bezeichnung bleibt.
  - Ist die `id` oder der alte Endpoint unbekannt, folgt 404. Dann wurde das Gerät woanders entfernt, und es abonniert nicht von selbst neu.
  - Ohne beides wird über den Endpoint angelegt oder aktualisiert.
- **Kontowechsel:** Ein Endpoint gehört höchstens einer Person (`PushSubscriptionStore.releaseEndpoint`). Meldet sich auf demselben Browser eine andere Person an, ohne dass sich die erste abgemeldet hat, erreicht die erste das Gerät nicht mehr.
- **Freigabeliste:** `gymprint.push.allowed-hosts` umfasst FCM, Apple, Mozilla und Windows. Der Server sendet nur an `https`-Endpoints dieser Dienste, sonst folgt 400 `push-endpoint-not-allowed`. So kann niemand den Server als Werkzeug gegen beliebige Adressen nutzen (SSRF). Weiterleitungen folgt der Client nicht.
- **Datenvertrag:** Abschnitt `push` im Export enthält nur Bezeichnung, Plattform und Zeitpunkte. Der Import übernimmt nichts, weil ein Abonnement nur auf seinem Gerät entstehen kann. Die Kontolöschung entfernt alle Abonnements.

### Versand

- `PushDispatcher.send(ownerId, occasion, locale -> message)` sendet an alle Geräte einer Person. Asynchron heißt: eine Zustellung je Gerät auf einem virtuellen Thread, das Ergebnis je Gerät als `CompletableFuture`.
- **Anlässe:** `PushOccasion` legt `Urgency`, `TTL` und `Topic` fest. Die Test-Nachricht ist normal mit 10 Minuten, die Erinnerung normal mit 12 Stunden, der Trainingsstart eines Kontrahenten hoch mit 15 Minuten. Das Thema ist die Art; für Kontrahenten kann es je Person gesetzt werden.
- **Antworten des Push-Dienstes:**
  - 2xx setzt die letzte Zustellung.
  - 404 und 410 löschen das Abonnement.
  - 429, 5xx und Netzfehler wiederholen bis `max-attempts` (5), mit doppeltem Abstand ab 2 s. `Retry-After` (Sekunden oder Datum) geht vor. Länger als `max-retry-delay` oder über die Lebensdauer hinaus wird nicht gewartet.
  - Andere Status (400, 403, 413) gelten als Fehlschlag ohne Wiederholung.
- **Nutzlast:** JSON mit `kind`, `title`, `body`, `url`, `tag` und optional `actions`, höchstens ein Datensatz (unter 4 KB). Die Texte entstehen auf dem Server je Gerät in der Sprache der Person: Einstellung, sonst Sprache der App beim Abonnieren, sonst Deutsch. Sie stehen unter `i18n/notification*.properties` (`spring.messages`). Ziel-Routen müssen intern sein (`PushMessage`).
- **Logs und Metriken:** Protokolliert werden nur Anlass und Status, nie Texte, Endpoints oder Schlüssel. Metriken:
  - `gymprint.push.deliveries` mit `kind` und `outcome`; daraus ergibt sich die Zustellquote für die Kennzahlen der Administration.
  - `gymprint.push.retries`, `gymprint.push.latency` und `gymprint.push.subscriptions.removed` mit `reason`.

### VAPID-Schlüssel

- `GYMPRINT_VAPID_PUBLIC_KEY` und `GYMPRINT_VAPID_PRIVATE_KEY` kommen aus dem Geheimnisspeicher (Base64url, unkomprimierter Punkt bzw. Skalar `d`), `GYMPRINT_VAPID_SUBJECT` ist die Kontaktangabe. Erzeugen mit `node frontend/tools/vapid-keys.mjs`. Beim Start prüft eine Probesignatur, dass beide zusammengehören.
- Ohne Schlüssel ist Web Push aus, und die App bietet keine Benachrichtigungen vom Server an. In `dev` und `test` erzeugt `generate-keys` ein Paar je Start.
- **Schlüsselwechsel** (docs/03 B9): Abonnements gelten für einen öffentlichen Schlüssel. Die App vergleicht beim Öffnen `applicationServerKey` mit dem Schlüssel des Servers und abonniert bei Abweichung neu (gleiche `id`). Bis dahin lehnen die Push-Dienste Zustellungen an alte Abonnements ab (403, kein Löschen).

### Client

- **Regeln und Dienst:** Die Regeln stehen in `core/notifications/push.ts` (Plattform, Bezeichnung, Anleitung bei Blockade, Erlaubnisliste der Routen), der Dienst ist `PushService`. Der Stand je Browser liegt in `localStorage` (`gp.push`: Person, Abonnement, Schlüssel, „entfernt“).
- **Erlaubnis (FA-NOTI-06):** Die App fragt nie von selbst. Gefragt wird nur im passenden Moment mit Erklärung: im ersten Training (#66, dieselbe Erlaubnis), bei der ersten Erinnerung (#92) oder unter Einstellungen → Geräte „Benachrichtigungen aktivieren“. Ist die Erlaubnis erteilt, abonniert das Gerät von selbst, außer es wurde entfernt. Beim Öffnen der App erneuert es das Abonnement.
- **Blockiert:** Ist die Erlaubnis blockiert, zeigt die App drei Schritte für die Plattform: Chrome, Firefox und Samsung Internet auf Android, installierte App auf iOS, Chrome, Edge, Firefox und Safari auf dem Desktop. Auf iOS ohne Installation (kein `PushManager`) erscheint der Installationshinweis aus #38.
- **Service Worker:** `push` zeigt immer eine Benachrichtigung, auch bei unlesbarer Nutzlast, weil `userVisibleOnly` das verlangt. `notificationclick` holt ein offenes Fenster nach vorn und navigiert, sonst öffnet es ein neues. Erlaubt sind nur Routen aus `PUSH_ROUTES`, sonst die Startseite. `pushsubscriptionchange` abonniert mit demselben Schlüssel neu und meldet den alten Endpoint (CSRF aus `gymprint-session`).
- **Einstellungen → Geräte** (`/settings/devices`): Benachrichtigungen dieses Geräts (Aktivieren, Ausschalten, Test senden), alle Geräte mit „Dieses Gerät“ und letzter Zustellung, je Gerät entfernbar (nur online). Dazu die Offline-Daten dieses Geräts: Größe, dauerhafter Speicher auf Wunsch (`LocalStore.requestPersistent`) und „Offline-Daten löschen“. Das Löschen warnt mit der Zahl nicht übertragener Änderungen und lädt danach neu. Die Zeile „Geräte“ in den Einstellungen zeigt den Kurzstand und weiter die Warteschlange.
- **Abmelden:** `SignOutService` ruft vor dem Abmelden `PushService.beforeSignOut`. Das entfernt das Abonnement auf dem Server (höchstens 3 s) und im Browser. Offline bleibt nur der Browser-Teil; der Push-Dienst meldet das alte Abonnement danach mit 410.

## Abweichungen vom Issue

- **Simulierter Push-Dienst:** Der Integrationstest (`PushIT`) nutzt einen kleinen HTTP-Server im Test (`FakePushService`, JDK `HttpServer`) statt WireMock. Antwortfolgen (429 mit `Retry-After`, 5xx, 410) und die Entschlüsselung der Nutzlast mit dem Schlüssel des simulierten Geräts lassen sich so direkt im Test prüfen. WireMock bleibt für Photon.
- **Klick im E2E-Test:** CDP kann eine Nachricht zustellen (`ServiceWorker.deliverPushMessage`), aber keine Benachrichtigung antippen. Der Playwright-Test löst `notificationclick` deshalb im Service Worker aus (wie in #66) und prüft Anzeige und Navigation.
- **Manuelle Prüfung:** Die manuelle Prüfung auf Android, installierter iOS-App und Desktop braucht die Testumgebung mit echten VAPID-Schlüsseln und steht in der Checkliste von `docs/betrieb/testumgebung.md`.

## Folgen

- Spätere Anlässe rufen nur `PushDispatcher.send` mit ihrem `PushOccasion` auf, nach dem Commit ihrer Transaktion. Ob ein Anlass eingeschaltet ist (#92 ff.), prüft der Anlass selbst.
- Neue Ziele von Benachrichtigungen brauchen einen Eintrag in `PUSH_ROUTES`, in `push.ts` und in `sw.ts`.
- Neue Push-Dienste kommen in `gymprint.push.allowed-hosts` und in die ausgehende Freigabe am Server.
