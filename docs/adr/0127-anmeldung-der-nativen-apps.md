# ADR 0127: Anmeldung der nativen Apps mit Zugriffstoken

- Status: angenommen
- Datum: 25.12.2026
- Bezug: #3442, Epic #3440, ADR 0126 (native Apps); ergänzt ADR 0017 (Sitzung) und ADR 0015 (Realm); ADR 0018, 0020, 0027, 0120

## Kontext

Die PWA meldet sich über den Backend-for-Frontend an und sieht nie ein Token (ADR 0017). Native Apps haben keinen
Browser-Speicher, in den fremde Skripte greifen, dafür Schlüsselbund und Keystore. Ein Sitzungscookie wäre für sie ein
Umweg; üblich ist die Anmeldung im System-Browser mit Zugriffstoken (RFC 8252).

## Entscheidung

1. **Client `gymprint-mobile`:** öffentlich, nur Authorization Code mit PKCE S256, feste Rückkehradresse
   `https://<Gymprint>/login/app/callback` (Punkt 9). Zugriffstokens gelten 5 Minuten und tragen die Zielgruppe
   `gymprint-api`, die sonst kein Client und kein ID-Token bekommt. Ohne den Scope `roles`, damit das Token nicht auch für die Kontoseite gilt.
2. **Eigene Filterkette:** Anfragen an `/api/**` mit `Authorization: Bearer` prüft `AppApiSecurityConfiguration` an Signatur
   (RS256), Ablauf (30 Sekunden Uhrabweichung), Aussteller und Zielgruppe, ohne Sitzung und CSRF. Ein mitgeschicktes
   Sitzungscookie zählt dort nicht und wird nicht verändert. Alles andere läuft wie bisher.
3. **Keine Administration:** `/api/admin/**` lehnt Tokens der Apps mit 403 ab, auch von Administratoren; `/management/**`
   kennt sie nicht (401).
4. **Dieselbe Person:** Der Principal ist wie bei der Sitzung ein `OidcUser`. `CurrentUserService`, Einwilligung,
   Eigentümerprinzip, Rollen und Ratenbegrenzung unterscheiden nicht. Das Profil wird einmal je Token abgeglichen.
5. **Gelöschte Konten:** Ein Zugriffstoken gilt nach der Kontolöschung noch Minuten. Fehlt das Profil, fragt der Server
   deshalb erst Keycloak (UserInfo), ob es Konto und Anmeldung noch gibt, bevor er eines anlegt.
6. **Keycloak nicht erreichbar:** Lässt sich ein Token nicht prüfen, antwortet der Server mit 503
   (`keycloak-unavailable`), nicht mit 401. 401 heißt für die App immer: Token erneuern, sonst neu anmelden.
7. **Refresh-Tokens gelten einmal:** `revokeRefreshToken` mit einer erlaubten Wiederholung. Geht die Antwort im Studio
   verloren, darf die App dieselbe Erneuerung noch einmal senden, solange das neue Token unbenutzt ist. Ein überholtes Token
   beendet die Anmeldung der App, weil es auf Diebstahl deutet.
8. **Folge für die PWA:** Keycloak kennt die Rotation nur je Realm. Die PWA schickt oft mehrere Anfragen gleichzeitig, die
   alle dasselbe Refresh-Token der Sitzung sehen. `SingleUseRefreshTokenClient` löst es nur einmal ein und gibt allen
   dieselbe Antwort.
9. **Rückkehr über https (Maurer, 25.12.2026):** Ein eigenes Schema wie `app.gymprint:` kann jede App auf dem Gerät
   anmelden. Die https-Adresse gibt das System nur an die App, die die Domain unter `/.well-known/` bestätigt (ADR 0126).
   iOS kennt das bei der Anmeldung ab 17.4, deshalb ist das die Mindestversion; jedes Gerät mit iOS 17 kann darauf
   aktualisieren. Kommt der Browser selbst auf der Adresse an, führt der Server auf die Startseite und verwirft den Code
   (`AppSignInReturnResource`). Nur der lokale Realm erlaubt zusätzlich `app.gymprint.dev:` (`GYMPRINT_KC_MOBILE_DEV_URL`),
   weil localhost kein https hat.

## Vorgaben für die Apps (#3447)

- Scopes `openid offline_access`: Ohne `openid` geht die erste Anmeldung nicht (UserInfo), ohne `offline_access` endet sie mit
  der Browser-Sitzung. Mit ihm bleibt die App angemeldet, bis sie 30 Tage nicht benutzt wurde.
- iOS: `ASWebAuthenticationSession` mit `Callback.https(host:path:)` und Associated Domain `webcredentials:<Domain>`.
- Android: Auth Tab mit `redirectHost` und `redirectPath` (Chrome ab 137, der Browser prüft die Zugehörigkeit). Sonst Custom
  Tab mit bestätigtem App-Link (`autoVerify`) genau auf die beiden Adressen unter `/login/app/`. Nie eine WebView.
- `state` und PKCE je Anmeldung neu, eine Rückkehr mit fremdem `state` verwerfen.
- Erneuerungen in der App nacheinander, das neue Refresh-Token vor der ersten Benutzung speichern.
- Abmelden: Refresh-Token am Revocation-Endpunkt widerrufen, dann die Browser-Sitzung über den Logout-Endpunkt mit
  `https://<Gymprint>/login/app/signed-out` beenden.

## Verworfen

- **Eigenes Schema als Rückkehradresse:** ginge ab iOS 17.0 und ohne bestätigte Domain, aber jede App kann es anmelden.
- **Sitzungscookie auch für die Apps:** kein Token auf dem Gerät, aber Cookies und CSRF in nativen Clients und in Widgets oder
  Hintergrundaufgaben unpraktisch.
- **Token bei jeder Anfrage in Keycloak prüfen (Introspection):** Abmelden wirkte sofort, aber jede Anfrage hinge an Keycloak.
- **Tokens an das Gerät binden (DPoP):** stärker als Rotation, aber deutlich mehr Aufwand im Kern und auf dem Server; später
  möglich, ohne die Schnittstelle zu ändern.
- **Client-Policy `suppress-refresh-token-rotation` für `gymprint-web`:** lässt nur das neue Token in der Antwort weg, das alte
  wird trotzdem entwertet.

## Folgen

- Eine Abmeldung in Keycloak wirkt in den Apps nach höchstens 5 Minuten, im Browser weiter sofort.
- Eine fremde App bekommt die Rückkehr der Anmeldung nicht mehr, solange die Domain bestätigt ist. Auf Android 9 bis 11 kann
  ohne Auth Tab und bei fehlgeschlagener Bestätigung ein Auswahldialog mit anderen Apps erscheinen; einen dort abgefangenen
  Code schützt PKCE.
- Eine gefälschte App mit nachgemachter Anmeldeseite verhindert das nicht. Dagegen helfen Passkeys, sie sind an die Domain
  von Keycloak gebunden (ADR 0120).
- Vor der ersten Testversion müssen App-ID und Fingerabdrücke je Umgebung gesetzt sein (`GYMPRINT_MOBILE_IOS_APP_IDS`,
  `GYMPRINT_MOBILE_ANDROID_CERT_FINGERPRINTS`), sonst kehrt die Anmeldung nicht in die App zurück.
- Beim Ausrollen erst Gymprint, dann den Realm (docs/betrieb/keycloak.md).
